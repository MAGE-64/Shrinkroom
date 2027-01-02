"""Explicit external development only. No plug-ins, DLL loading, network or camera mutation."""
import hashlib,json,os,shutil,signal,subprocess as sp,tempfile
from fractions import Fraction as F
from pathlib import Path
from vault import Vault,local,regular,stamp,require,write,syncdir
import sidecar

def identify(path,d,v):
    # Never infer recording technology from a filename, extension or camera make alone.
    tag=v.get('codec_tag_string','').lower()
    codec=v.get('codec_name','')
    ext=path.suffix.lower()
    if ext=='.crm' and tag=='craw' and 'mov' in d['format']['format_name'].split(','):
        return 'Canon Cinema RAW Light'
    if ext=='.mov' and tag in ('aprn','aprh') and codec=='prores_raw':
        return 'Apple ProRes RAW' # no attribution to Sony from a MOV tag
    if ext=='.mxf':
        require(d['format']['format_name']=='mxf','HOLD · MXF container mismatch')
        # MXF OP1a is shared by XAVC, RAW and X-OCN. Do not equate an arbitrary UL with Sony.
        require(codec not in ('h264','hevc','mpeg2video','prores'),'HOLD · compressed MXF / XAVC')
        raise ValueError('HOLD · Sony MXF 需实片核实编码标识 / Sony RAW or X-OCN essence not qualified')
    raise ValueError('HOLD · 缺少 RAW 码流证据 / Missing RAW stream signature')

def one(api,d):
    streams=api.maintracks(d)
    require(len(streams)==1,'HOLD · 需要单路可识别视频 / Expected a single identified video track')
    return streams[0]

def tc(d,v):
    tags=[t.get('tags',{}) for t in [d['format'],v,*[s for s in d['streams'] if s.get('codec_tag_string')=='tmcd']]]
    codes=set(t['timecode'] for t in tags if t.get('timecode'))
    require(len(codes)==1,'HOLD · 需要唯一原始时间码 / Missing or conflicting timecode')
    return codes.pop()

def timeline(api,path,v):
    # Compare PTS and duration for every video packet, without a rounded FPS surrogate.
    tb=F(v['time_base']);rate=F(v['avg_frame_rate'])
    require(rate>0 and tb>0,'HOLD · unknown frame rate')
    cmd=[api.FP,'-v','error','-fflags','+noparse+nofillin','-protocol_whitelist','file','-select_streams',str(v['index']),
         '-show_packets','-show_entries','packet=pts,duration','-of','compact=p=0',path]
    count=0;h=hashlib.sha256()
    with sp.Popen(cmd,env=api.ENV,stdout=sp.PIPE,text=True,start_new_session=True) as proc:
        api.running=proc
        try:
            for line in proc.stdout:
                row=dict(x.split('=',1) for x in line.strip().split('|') if '=' in x)
                if 'pts' not in row:continue
                pts=int(row['pts'])*tb;duration=int(row['duration'])*tb
                require(pts==count/rate and duration==1/rate,'HOLD · irregular or shifted time axis')
                h.update(f'{pts}/{duration}|'.encode());count+=1
            require(proc.wait()==0 and count>0,'HOLD · video packet scan failed')
        finally:
            if proc.poll() is None:proc.kill()
            api.running=None
    if v.get('nb_frames'):require(count==int(v['nb_frames']),'HOLD · incomplete video')
    return [v['width'],v['height'],str(rate),count,h.hexdigest()]

def audio(api,path,d):
    # PCM packet boundaries may change on mux. Verify actual source bytes and sampling instants.
    result=[]
    for s in d['streams']:
        if s['codec_type']!='audio':continue
        codec=s.get('codec_name','')
        require(codec in ('pcm_s16le','pcm_s16be','pcm_s24le','pcm_s24be','pcm_s32le','pcm_s32be'),'HOLD · unsupported source audio')
        channels=int(s['channels']);hz=int(s['sample_rate']);tb=F(s['time_base'])
        unit=channels*int(codec[5:7])//8
        cmd=[api.FP,'-v','error','-fflags','+noparse+nofillin','-protocol_whitelist','file','-select_streams',str(s['index']),
             '-show_packets','-show_entries','packet=pos,size,pts,dts,duration','-of','compact=p=0',path]
        h=hashlib.sha256();samples=0
        with path.open('rb') as f,sp.Popen(cmd,env=api.ENV,stdout=sp.PIPE,text=True,start_new_session=True) as proc:
            api.running=proc
            try:
                for line in proc.stdout:
                    r=dict(x.split('=',1) for x in line.strip().split('|') if '=' in x)
                    if 'pos' not in r:continue
                    n=int(r['size']);duration=int(r['duration'])*tb*hz
                    require(0<n<=16*1024**2 and int(r['pts'])*tb*hz==int(r['dts'])*tb*hz==samples and duration*unit==n and duration.denominator==1,'HOLD · PCM time axis')
                    f.seek(int(r['pos']));data=f.read(n);require(len(data)==n,'PCM truncated')
                    h.update(data);samples+=int(duration)
                require(proc.wait()==0 and samples>0,'HOLD · PCM scan failed')
            finally:
                if proc.poll() is None:proc.kill()
                api.running=None
        result.append([codec,channels,hz,samples,h.hexdigest()])
    return result

def colors(v):
    fields=[v.get(k) for k in ('color_space','color_primaries','color_transfer','color_range')]
    require(fields==['bt709','bt709','bt709','tv'],'HOLD · 桥接仅支持有标记的 Rec.709 视频范围 / Tagged Rec.709 video range required')
    return fields

def process(api,cmd,log,total):
    with sp.Popen(cmd,env=api.ENV,stdout=sp.PIPE,stderr=log,text=True,start_new_session=True) as p:
        api.running=p
        try:
            frames=0
            for line in p.stdout:
                if line.startswith('frame='):
                    frames=int(line.split('=')[1]);api.send(progress=min(frames/total,1))
            require(p.wait()==0 and frames==total,'HOLD · 帧数不符或处理失败 / Incomplete encode or decode')
        finally:
            if p.poll() is None:p.kill()
            api.running=None

def transcode(api,source,developed,folder,sd,md,axis,code):
    # External development supplies video only. Every PCM track is copied directly from the camera.
    video=one(api,md);color=colors(video)
    dst=folder/(source.stem+'.mov')
    require(not dst.exists(),'Destination conflict')
    args=api.codecargs('prores','yuv422p10le',dict(mode='Profile',proresProfile='lt'))
    base=[api.FF,'-hide_banner','-v','error','-nostdin','-xerror','-n','-progress','pipe:1']
    inp=['-protocol_whitelist','file','-noautorotate','-i']
    cmd=[*base,'-copyts',*inp,developed,*inp,source,'-map','0:v:0','-map','1:a?','-map_chapters','-1',
         '-map_metadata','-1','-map_metadata:s:v:0','-1','-timecode',code,'-c:a','copy',
         '-vf','format=p210le,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709',*args,'-fps_mode','passthrough','-enc_time_base:v','demux',
         '-color_range','tv','-colorspace','bt709','-bsf:v','prores_metadata=color_primaries=bt709:color_trc=bt709:colorspace=bt709','-movflags','+write_colr','-color_primaries','bt709','-color_trc','bt709']
    if sd['format'].get('tags',{}).get('creation_time'):
        cmd+=['-metadata','creation_time='+sd['format']['tags']['creation_time']]
    cmd+=[dst]
    with (folder/'encode.log').open('x') as log:
        print(repr(cmd),file=log,flush=True)
        process(api,cmd,log,axis[3])
        import system_decode
        tracks=system_decode.check(api,dst,axis[3]);print("SYSTEM_DECODE_PASS videoTracks="+str(tracks)+" frames="+str(axis[3]),file=log,flush=True)
    od=api.info(dst);v=one(api,od)
    require(v['codec_name']=='prores' and v['codec_tag_string']=='apcs' and v['pix_fmt']=='yuv422p10le','HOLD · LT proof failed')
    require(colors(v)==color and timeline(api,dst,v)==axis and tc(od,v)==code,'HOLD · color, timeline or timecode mismatch')
    pcm=audio(api,source,sd)
    require(audio(api,dst,od)==pcm,'HOLD · PCM mismatch')
    return dst,dict(exportOnly=True,output=api.describe(dst,od),videoAxis=axis,sourcePCM=pcm,timecode=code,developedColor=color)

def export(api,base,q,guard):
    src=local(q['path']);dev=local(q['developed']);out=local(q['output'])
    require(out.is_dir() and out not in (src.parent,dev.parent) and src!=dev,'HOLD · 请选择独立输出目录 / Use a separate output directory')
    require(src.stem==dev.stem and dev.suffix.lower()=='.mov','HOLD · 同名显影 MOV 必需 / Matching developed MOV name required')
    before=stamp(src);db=stamp(dev);xml=sidecar.xml_snapshot(src);cpf=sidecar.cpf_snapshot(src)
    sd=api.info(src);sv=one(api,sd);kind=identify(src,sd,sv)
    md=api.info(dev);mv=one(api,md)
    require(mv.get('codec_tag_string')=='v210' and mv.get('codec_name')=='v210' and mv.get('pix_fmt')=='yuv422p10le' and not mv.get('side_data_list'),'HOLD · 需要未压缩 v210 / Uncompressed v210 only')
    colors(mv)
    code=tc(sd,sv);axis=timeline(api,src,sv)
    require(tc(md,mv)==code and timeline(api,dev,mv)==axis,'HOLD · Source/developed mismatch')
    require(shutil.disk_usage(out).free>db[2]+before[2]+512*1024**2,'HOLD · Insufficient space')
    guard.check()
    folder=Path(tempfile.mkdtemp(prefix='RAW-Review-',dir=out))
    dst,proof=transcode(api,src,dev,folder,sd,md,axis,code)
    binding=regular(dst)
    proof.update(rawBridge=kind,developedSHA256=db[-1],originalSHA256=before[-1],
                 sourceTracks=sd['streams'],sourceTags=sd['format'].get('tags',{}),
                 xml=sidecar.export_xml(src,dst,xml),cpf=sidecar.export_cpf(src,dst,cpf))
    proof['output']=api.describe(dst,api.info(dst))
    require(stamp(dev)==db and stamp(src)==before,'HOLD · Input changed')
    guard.check()
    write(folder/'RAW-evidence.json',dict(proof=proof,candidateSHA256=stamp(dst)[-1]))
    syncdir(folder)
    signal.signal(signal.SIGTERM,signal.SIG_IGN)
    return Vault(base).register(src,dst,before,proof,'RAW → ProRes 422 LT · Rec.709',binding,'RAW · Export only')

def review(api,src,dst,sd,od,proof):
    sv=one(api,sd);v=one(api,od)
    require(identify(src,sd,sv)==proof['rawBridge'] and proof['exportOnly'],'RAW identity changed')
    require(v['codec_tag_string']=='apcs' and colors(v)==proof['developedColor'],'LT output mismatch')
    require(timeline(api,src,sv)==timeline(api,dst,v)==proof['videoAxis'] and tc(sd,sv)==tc(od,v)==proof['timecode'],'RAW timeline mismatch')
    require(audio(api,src,sd)==audio(api,dst,od)==proof['sourcePCM'],'RAW PCM mismatch')
