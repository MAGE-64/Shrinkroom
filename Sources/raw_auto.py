"""Qualified RAW, export-only. Native DJI decoder or installed local -nogui Resolve.
No arbitrary decoder, executable, color transform, remote library or source substitution.
"""
import hashlib,json,math,os,re,shutil,signal,subprocess as sp,tempfile,time
from fractions import Fraction as F
from pathlib import Path
from vault import Vault,local,regular,stamp,require,write,syncdir
import raw_bridge as rb,raw_evidence as ev,sidecar,resolve_raw,raw_catalog
MATRIX='BT.2020 non-constant'
MAX_CLIP_AVG=1e-6
MAX_CLIP_FRAME=1e-5

def profile(api,src,sd):
    v=rb.one(api,sd)
    tag=v.get('codec_tag_string','').lower()
    if src.suffix.lower()=='.mxf':
        xml=src.with_name(src.stem+'M01.xml');qual=ev.sony_xocn_xt(src,local(xml))
        require(sd['format']['tags'].get('company_name')=='Sony' and sd['format']['tags'].get('product_name','').strip()=='AXS','Unqualified Sony device')
        require(v['r_frame_rate']==qual['rate'] and int(v['duration_ts'])==qual['frames'],'Sony timeline metadata mismatch')
        return dict(kind='sony_xocn_xt',width=4096,height=2160,rate=qual['rate'],frames=qual['frames'],resolveFps='23.976',timecode=sd['format']['tags']['timecode'],
                    gamut='Sony S-Gamut3.Cine',gamma='S-Log3',clipGamut='S-Gamut3.Cine',backend='resolve',sony=qual)
    axis=rb.timeline(api,src,v);tc=rb.tc(sd,v)
    w,h,r,n,_=axis
    require(w>0 and h>0 and w%2==0 and h%2==0,'Unsupported source raster')
    if tag=='craw' and src.suffix.lower()=='.crm':
        require(r=='30000/1001' and [w,h]==[4096,2160],'HOLD · Canon CRM mode not yet qualified')
        return dict(kind='canon_crm',width=w,height=h,rate=r,frames=n,resolveFps='29.97',timecode=tc,gamut='Canon Cinema Gamut',gamma='Canon Log 2',clipGamut='Canon Cinema Gamut',backend='resolve',axis=axis)
    if tag in ('aprn','aprh') and src.suffix.lower()=='.mov':
        require(v.get('codec_name')=='prores_raw' and sd['format'].get('tags',{}).get('encoder')=='DJI RONIN 4D' and [w,h]==[6008,3168] and r=='30000/1001','HOLD · Unqualified ProRes RAW camera or mode')
        return dict(kind='dji_ronin_raw',width=w,height=h,rate=r,frames=n,timecode=tc,gamut='DJI D-Gamut',gamma='DJI D-Log native mathematical curve',backend='native',axis=axis)
    raise ValueError('HOLD · RAW format not qualified')

def pcm(api,path,d):
    result=[]
    for s in d['streams']:
        if s['codec_type']!='audio':continue
        codec=s.get('codec_name','');require(codec in ('pcm_s16le','pcm_s16be','pcm_s24le','pcm_s24be','pcm_s32le','pcm_s32be'),'Unsupported PCM')
        hz=int(s['sample_rate']);channels=int(s['channels']);tb=F(s['time_base']);unit=channels*int(codec[5:7])//8;n=0
        p=sp.run([api.FP,'-v','error','-select_streams',str(s['index']),'-show_packets','-show_entries','packet=pts,dts,duration,size','-of','json',str(path)],env=api.ENV,capture_output=True,timeout=180,check=True)
        for x in json.loads(p.stdout)['packets']:
            dur=int(x['duration'])*tb*hz;require(dur.denominator==1 and dur*unit==int(x['size']) and int(x['pts'])*tb*hz==int(x['dts'])*tb*hz==n,'PCM timeline mismatch');n+=int(dur)
        h=hashlib.sha256();count=0
        with tempfile.TemporaryFile() as err,sp.Popen([api.FF,'-v','error','-nostdin','-protocol_whitelist','file','-i',str(path),'-map','0:'+str(s['index']),'-c:a','copy','-f',codec[4:],'-'],env=api.ENV,stdout=sp.PIPE,stderr=err,start_new_session=True) as proc:
            api.running=proc
            try:
                while True:
                    data=proc.stdout.read(1024**2)
                    if not data:break
                    count+=len(data);h.update(data)
                require(proc.wait()==0 and count==n*unit,'PCM content read failed')
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
                api.running=None
        result.append([codec,channels,hz,n,h.hexdigest()])
    return result

def verify(api,src,dst,sd,od,prof,codec,reference=None):
    v=rb.one(api,od);axis=rb.timeline(api,dst,v)
    require(axis[:4]==[prof['width'],prof['height'],prof['rate'],prof['frames']] and rb.tc(od,v)==prof['timecode'],'RAW raster/cadence/timecode mismatch')
    if prof.get('axis'):require(axis==prof['axis'],'RAW exact video axis mismatch')
    require(v.get('pix_fmt')=='yuv422p10le' and v.get('color_space')=='bt2020nc' and v.get('color_range')=='tv','YUV output mismatch')
    expected='apcs' if codec=='lt' else 'hvc1';require(v.get('codec_tag_string')==expected,'Hardware output codec mismatch')
    require(v.get('color_primaries') in (None,'unknown','unspecified') and v.get('color_transfer') in (None,'unknown','unspecified'),'Proprietary gamut/log incorrectly labeled')
    tags=od['format'].get('tags',{});require(tags.get('com.shrinkroom.color_primaries')==prof['gamut'] and tags.get('com.shrinkroom.color_transfer')==prof['gamma'] and tags.get('com.shrinkroom.yuv_matrix')==MATRIX,'Wide gamut/Log metadata mismatch')
    if prof.get('bridgeAudio'):
        require(reference is not None,'Decoded audio reference missing');before=reference
        require(sum(row[1] for row in before)==prof['audioChannels'],'Resolve audio channel count mismatch')
    elif prof.get('sourceAudio',True):before=pcm(api,src,sd)
    else:before=[]
    require(pcm(api,dst,od)==before,'PCM content mismatch')
    return dict(videoAxis=axis,sourcePCM=before,timecode=prof['timecode'])

def encode(api,src,folder,prof,codec,bitrate):
    dst=folder/(src.stem+'.mov');require(not dst.exists(),'Output conflict')
    decoder=None;decode_log=None;raw_input=None
    if prof['backend']=='resolve':
        developed,devproof=resolve_raw.develop(api,src,folder/'developed',prof)
        md=api.info(developed);mv=rb.one(api,md)
        require(mv.get('codec_name')=='r210' and mv.get('pix_fmt')=='gbrp10le' and rb.tc(md,mv)==prof['timecode'] and rb.timeline(api,developed,mv)[:4]==[prof['width'],prof['height'],prof['rate'],prof['frames']],'Resolve RGB10 provenance or timing mismatch')
        require(mv.get('color_primaries') in (None,'unknown','unspecified') and mv.get('color_transfer') in (None,'unknown','unspecified'),'Unexpected RGB10 color tags')
        raw_input=['-protocol_whitelist','file','-i',str(developed)];prefix='';devproof['intermediate']=stamp(developed)[-1]
    else:
        helper=Path(__file__).resolve().with_name('RawRenderWide');regular(helper)
        require(os.access(helper,os.X_OK),'Native RAW renderer unavailable')
        fps=F(prof['rate']);decode_log=(folder/'native-decode.log').open('xb')
        decoder=sp.Popen([helper,str(src),str(prof['width']),str(prof['height']),str(prof['frames']),str(fps.numerator),str(fps.denominator)],env=api.ENV,stdout=sp.PIPE,stderr=decode_log,start_new_session=True)
        raw_input=['-f','rawvideo','-pixel_format','rgba64le','-video_size',f"{prof['width']}x{prof['height']}",'-framerate',prof['rate'],'-i','pipe:0']
        prefix='vflip,';devproof=dict(native=True,decode='AVFoundation RGBAHalf linear BT.2020 -> D-Gamut/D-Log',matrix=MATRIX)
    try:
        if codec=='lt':enc=['-c:v','prores_videotoolbox','-allow_sw','0','-profile:v','lt','-pix_fmt','p210le','-bsf:v','prores_metadata=colorspace=bt2020nc']
        else:
            require(codec=='hevc' and type(bitrate) in (int,float) and math.isfinite(bitrate) and 20<=bitrate<=1000,'Explicit RAW HEVC rate 20–1000 Mbps required')
            enc=['-c:v','hevc_videotoolbox','-allow_sw','0','-profile:v','main42210','-pix_fmt','p210le','-tag:v','hvc1','-b:v',str(round(bitrate*1e6)),'-bf','0']
        vf=prefix+'scale=in_range=full:out_range=tv:out_color_matrix=bt2020:flags=accurate_rnd+full_chroma_int,format=p210le,setparams=range=tv:color_primaries=unknown:color_trc=unknown:colorspace=bt2020nc'
        if prof.get('bridgeAudio'):audio_input=[];audio_map=['-map','0:a?']
        elif prof.get('sourceAudio',True):audio_input=['-protocol_whitelist','file','-i',str(src)];audio_map=['-map','1:a?']
        else:audio_input=[];audio_map=['-an']
        cmd=[api.FF,'-hide_banner','-v','warning','-nostdin','-n','-copyts','-progress','pipe:1',*raw_input,*audio_input,'-map','0:v:0',*audio_map,'-map_chapters','-1','-map_metadata','-1','-timecode',prof['timecode'],'-c:a','copy','-vf',vf,*enc,'-fps_mode','passthrough','-video_track_timescale',str(F(prof['rate']).numerator),'-color_range','tv','-colorspace','bt2020nc','-color_primaries','2','-color_trc','2','-movflags','+write_colr+use_metadata_tags','-metadata','com.shrinkroom.color_primaries='+prof['gamut'],'-metadata','com.shrinkroom.color_transfer='+prof['gamma'],'-metadata','com.shrinkroom.yuv_matrix='+MATRIX,str(dst)]
        with (folder/'encode.log').open('xb') as log:
            log.write((repr(cmd)+'\n').encode());log.flush()
            with sp.Popen(cmd,env=api.ENV,stdin=decoder.stdout if decoder else sp.DEVNULL,stdout=sp.PIPE,stderr=log,text=True,start_new_session=True) as proc:
                api.running=proc
                if decoder:decoder.stdout.close()
                try:
                    frames=0
                    for line in proc.stdout:
                        if line.startswith('frame='):
                            frames=int(line.split('=')[1]);api.send(progress=0.45+0.45*min(1,frames/prof['frames']))
                    require(proc.wait()==0 and frames==prof['frames'],'Hardware output incomplete')
                    if decoder:require(decoder.wait()==0,'Native RAW development incomplete')
                finally:
                    if proc.poll() is None:proc.kill();proc.wait()
                    api.running=None
        if decoder:
            decode_log.close();decode_log=None;text=(folder/'native-decode.log').read_text()
            m=re.search(r'averageClippedPixelFraction=([0-9.eE+-]+) negativeFraction=([0-9.eE+-]+) highlightFraction=([0-9.eE+-]+) worstFrameFraction=([0-9.eE+-]+)',text)
            require(m,'Native color range evidence missing');avg,neg,high,worst=map(float,m.groups())
            require(0<=avg<=MAX_CLIP_AVG and high==0 and 0<=worst<=MAX_CLIP_FRAME,'HOLD · Log range outliers exceed reviewed limit')
            devproof.update(clippingFraction=avg,negativeFraction=neg,highlightFraction=high,worstFrameFraction=worst)
        return dst,devproof
    finally:
        if decoder and decoder.poll() is None:decoder.terminate();decoder.wait(timeout=10)
        if decode_log:decode_log.close()

def export(api,base,q,guard):
    src=local(q['path']);out=local(q['output']);require(out.is_dir() and out!=src.parent,'Separate output directory required')
    choice=q.get('codec','lt');require(choice in ('lt','hevc'),'Unknown RAW output policy')
    before=stamp(src);xml=sidecar.xml_snapshot(src);cpf=sidecar.cpf_snapshot(src)
    folder=Path(tempfile.mkdtemp(prefix='RAW-PendingReview-',dir=out))
    try:sd=api.info(src)
    except Exception:sd={'streams':[],'format':{}}
    try:prof=profile(api,src,sd)
    except Exception:
        require(raw_catalog.candidate(src,sd),'HOLD · Not a vendor-listed RAW format')
        props=resolve_raw.probe(api,src,folder/'resolve-probe.log')
        prof=raw_catalog.make_profile(src,sd,props)
        # If independently readable, bind the exact axis and reject mismatching decoder metadata.
        vv=api.maintracks(sd)
        if len(vv)==1 and vv[0].get('width') and vv[0].get('avg_frame_rate') not in (None,'0/0'):
            try:axis=rb.timeline(api,src,vv[0])
            except Exception:axis=None
            if axis is not None:
                require(axis[:4]==[prof['width'],prof['height'],prof['rate'],prof['frames']],'Independent source axis mismatch')
                prof['axis']=axis
        write(folder/'resolve-source-probe.json',dict(profile=prof,properties=props))
    stages=prof['width']*prof['height']*4*prof['frames'] if prof['backend']=='resolve' else 0
    require(shutil.disk_usage(out).free>stages+max(before[2]*2,512*1024**2)+1024**3,'HOLD · RAW output/intermediate space insufficient');guard.check()
    dst,development=encode(api,src,folder,prof,choice,q.get('bitrate'));guard.check()
    od=api.info(dst)
    with (folder/'decode.log').open('xb') as log:
        import system_decode
        tracks=system_decode.check(api,dst,prof['frames']);log.write(('SYSTEM_DECODE_PASS videoTracks='+str(tracks)+' frames='+str(prof['frames'])+'\n').encode())
    reference=None
    if prof.get('bridgeAudio'):
        developed=folder/'developed'/src.with_suffix('.mov').name
        reference=pcm(api,developed,api.info(developed))
        development['audioProofScope']='Resolve decoded reference; not original packet byte equivalence'
    else:development['audioProofScope']='Native source PCM' if prof.get('sourceAudio',True) else 'No source audio reported'
    proof=verify(api,src,dst,sd,od,prof,choice,reference)
    private=folder/'RAW-Metadata';private.mkdir()
    if prof['kind']=='sony_xocn_xt':privateproof=ev.sony_xocn_xt(src,src.with_name(src.stem+'M01.xml'),private)
    else:privateproof=ev.mov_private(api,src,private,sd['streams'])
    write(private/'manifest.json',privateproof)
    proof.update(exportOnly=True,rawAuto=True,rawAutoProfile=prof,rawCodec=choice,development=development,privateEvidence=stamp(private/'manifest.json')[-1],xml=sidecar.export_xml(src,dst,xml),cpf=sidecar.export_cpf(src,dst,cpf),output=api.describe(dst,od),savingsBytes=before[2]-dst.stat().st_size)
    require(stamp(src)==before,'Original changed');guard.check();write(folder/'RAW-evidence.json',dict(proof=proof,sourceSHA256=before[-1],candidateSHA256=stamp(dst)[-1]))
    syncdir(folder);signal.signal(signal.SIGTERM,signal.SIG_IGN)
    return Vault(base).register(src,dst,before,proof,'RAW → '+('ProRes 422 LT' if choice=='lt' else 'H.265 10-bit 4:2:2')+' · Wide gamut / Log',regular(dst),'RAW · Export only')

def review(api,src,dst,sd,od,proof):
    prof=proof['rawAutoProfile'] if proof['rawAutoProfile'].get('kind')=='resolve_catalog' else profile(api,src,sd)
    require(prof==proof['rawAutoProfile'] and proof.get('exportOnly'),'RAW profile changed')
    result=verify(api,src,dst,sd,od,prof,proof['rawCodec'],proof['sourcePCM'] if prof.get('bridgeAudio') else None)
    require(all(result[k]==proof[k] for k in result),'RAW proof changed')
    private=dst.parent/'RAW-Metadata';manifest=private/'manifest.json';require(stamp(manifest)[-1]==proof['privateEvidence'],'Private evidence manifest changed')
    j=json.loads(manifest.read_text());tracks=j['tracks'] if isinstance(j,dict) else j
    for track in tracks:
        require(stamp(private/track['name'])[-1]==track['sha256'],'Private payload sidecar changed')
