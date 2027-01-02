"""Local JSON-line bridge. No shell interpretation, external services or software video encoders."""
import sys
sys.dont_write_bytecode = True  # runtime bundle stays immutable
import json, os, sys, re, hashlib, tempfile, signal, shutil, subprocess as sp, time, struct, math
from fractions import Fraction as F
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from vault import Vault, local, regular, stamp, identity, require, syncdir

import sidecar
import sony_native,canon_native
from source_codec_policy import effective_preset,requires_hevc,MESSAGE
TOOLS=Path(__file__).resolve().parent/'FFmpeg'
FF=str(TOOLS/'ffmpeg')
FP=str(TOOLS/'ffprobe')
from runtime_paths import OSV, ADAPTER, SYSTEM_PATH, PYTHON
OSV_HASH='ce47cb5415862474345ec66df765e018bd3e25f41e6d63d8e972e55438650be2'
ENV={'PATH':SYSTEM_PATH,'LANG':'C','LC_ALL':'C'}
PIX={'yuv420p':('nv12','main'),'yuv420p10le':('p010le','main10'),'yuv422p10le':('p210le','main42210'),
     'yuv444p10le':('p410le','4444')}
FORMATS={'hevc':['yuv420p','yuv420p10le','yuv422p10le'],'h264':['yuv420p'],'prores':['yuv422p10le','yuv444p10le']}
running=None
def send(**d): print(json.dumps(d,ensure_ascii=False),flush=True)

def cancel(sig,frame):
    if running and running.poll() is None:
        try: os.killpg(running.pid,signal.SIGKILL)
        except ProcessLookupError: pass
        running.wait()
    raise InterruptedError('已取消 / Cancelled')

def run(cmd,**kw):
    p=sp.run(cmd,capture_output=True,env=ENV,timeout=45,**kw)
    require(not p.returncode,p.stderr.decode(errors='replace')[-800:] or 'Tool failed')
    return p.stdout.decode(errors='replace')

def info(p):
    d=json.loads(run([FP,'-v','error','-protocol_whitelist','file','-show_format','-show_streams',
                           '-show_chapters','-show_data_hash','sha256','-of','json',p]))
    import system_header_metadata as header
    for s in d['streams']:
        try:
            if s.get('codec_name') in ('h264','hevc'):
                s.update(header.metadata(FF,ENV,p,s))
            elif s.get('codec_name')=='prores' and not s.get('pix_fmt'):
                s.update(header.prores422_metadata(FP,ENV,p,s))
        except header.HeaderHold as e:
            raise ValueError('HOLD · System decode metadata unsupported / 系统解码元数据未验证: '+str(e)) from e
    return d

def maintracks(data):
    return [s for s in data['streams'] if s['codec_type']=='video' and not s['disposition']['attached_pic']]

def raw_kind(p,v):
    tag=str(v.get('codec_tag_string','')).lower()
    codec=str(v.get('codec_name','')).lower()
    if tag=='craw':return 'canon_crm'
    if p.suffix.lower()=='.crm':return 'unknown_raw'
    if p.suffix.lower() in ('.braw','.r3d','.ari','.arx','.nev','.vrw','.cine','.rmf','.cri','.cdx','.dng'):return 'resolve_raw_candidate'
    if codec=='prores_raw' or tag in ('aprn','aprh'):return 'prores_raw'
    if p.suffix.lower()=='.mxf' and not codec:return 'sony_raw_unqualified'
    return ''

def protection(p,d):
    if canon_native.recognized(p,d):
        try:canon_native.qualify(p,d)
        except (ValueError,OSError,KeyError,TypeError) as exc:return 'HOLD · Canon '+str(exc)
        return 'Canon XFVC · 仅独立导出，保持 HEVC 10-bit 4:2:2 / Canon export only, preserve HEVC 10-bit 4:2:2'

    if p.suffix.lower()=='.osv':return ''
    tags=d['format'].get('tags',{})
    codecs={s.get('codec_tag_string','').lower() for s in d['streams']}
    if tags.get('major_brand')=='XAVC' or 'rtmd' in codecs:
        if not sony_native.recognized(p,d):return 'HOLD · Sony XAVC / RTMD layout'
        try:
            sony_native.sony_guard.qualify(d)
            sony_native.sony_guard.structure(p,native_hevc=sony_native.sony_guard.hevc_source(d))
        except Exception as e:return 'HOLD · Sony '+str(e)[:160]
        return ('Sony XAVC · 仅独立导出，H.264 10-bit 4:2:2 自动 HEVC / Export only, auto HEVC 10-bit 4:2:2' if requires_hevc(d['streams'][0].get('codec_name'),d['streams'][0].get('pix_fmt')) else 'Sony XAVC 原生 HEVC · 仅独立导出，保持 HEVC 10-bit 4:2:2 / Native HEVC export only, preserve 10-bit 4:2:2')
    signals=' '.join([p.stem,*map(str,tags.values()),*(str(v) for t in d['streams'] for v in t.get('tags',{}).values())]).lower()
    if codecs.intersection({'djmd','dbgi','gpmd'}) or any(t in signals for t in ('dji','osmo','pocket','gopro','action cam')):
        return 'HOLD · 运动相机私有数据未验证 / Unverified camera metadata'
    if p.suffix.lower() in ('.mov','.mp4') and any(x.suffix.lower()=='.lrf' and sidecar.key(x.stem)==sidecar.key(p.stem) for x in p.parent.iterdir()):
        return 'HOLD · 非 OSV 配套 LRF 未验证 / Unverified non-OSV companion'
    return ''

def intra_classification(p,d):
    tracks=maintracks(d)
    if len(tracks)!=1:return ('unknown','')
    v=tracks[0];codec=str(v.get('codec_name') or '').lower();profile=str(v.get('profile') or '').strip().lower()
    if raw_kind(p,v):return ('unknown','')
    profiles={
        'h264':{'high 10 intra','high 4:2:2 intra','high 4:4:4 intra','cavlc 4:4:4 intra'},
        'hevc':{'main intra','main 10 intra','main 4:2:2 10 intra','main 4:4:4 intra','main 4:4:4 10 intra','main 4:4:4 12 intra'}}
    if (profile in profiles.get(codec,set()) or codec=='dnxhd' or codec=='mjpeg' or
         (codec=='prores' and v.get('codec_tag_string') in ('apco','apcs','apcn','apch','ap4h','ap4x'))):
        return ('confirmedIntra',codec+' / '+str(v.get('profile') or v.get('codec_tag_string') or codec))
    return ('unconfirmed' if codec else 'unknown','')
def describe(p,d):
    rows=[]
    for s in d['streams']:
        tags=s.get('tags',{})
        rows.append(' · '.join(str(v) for v in [
            '#'+str(s['index']),s['codec_type'],s.get('codec_name',s.get('codec_tag_string')),s.get('profile'),
            (str(s['width'])+'×'+str(s['height'])) if 'width' in s else '',
            (s['avg_frame_rate']+' fps') if s.get('avg_frame_rate','0/0')!='0/0' else '',
            s.get('pix_fmt'),s.get('color_range'),s.get('color_space'),s.get('color_transfer'),s.get('color_primaries'),
            s.get('channel_layout'),s.get('sample_rate'),tags.get('language'),
            str(round(int(s['bit_rate'])/1e6,3))+' Mb/s' if s.get('bit_rate') else '',
            tags.get('timecode')] if v))
    v=maintracks(d)
    require(v,'未识别视频 / No video')
    x=v[0]
    rate=float(F(x.get('avg_frame_rate','0/0'))) if x.get('avg_frame_rate')!='0/0' else 0
    meta=d['format']
    lrf=sidecar.locate(p) if p.suffix.lower()=='.osv' else None
    xml=sidecar.locate_xml(p)
    cpf=sidecar.locate_cpf(p)
    intra,intraReason=intra_classification(p,d)
    return dict(binding=regular(p),protection=protection(p,d),sourceCodec=x.get("codec_name",""),intraStatus=intra,intraReason=intraReason,rawKind=raw_kind(p,x),path=str(p),lrfBytes=lrf.stat().st_size if lrf else 0,xmlFiles=[x.name for x in xml],xmlBytes=sum(x.stat().st_size for x in xml),cpfFiles=[x.name for x in cpf],cpfBytes=sum(x.stat().st_size for x in cpf),size=p.stat().st_size,seconds=float(meta.get('duration',0)),
                details='\n'.join(rows),width=x['width'],height=x['height'],fps=rate,
                bitrate=sum(int(s.get('bit_rate',0)) for s in v)/1e6,
                format=meta.get('format_long_name',''),pixel=x.get('pix_fmt','?'),
                device=' '.join(str(val) for k,val in meta.get('tags',{}).items()
                                if any(t in k.lower() for t in ['model','make','encoder'])))

def codecargs(codec,pixel,c):
    require(codec in FORMATS and pixel in FORMATS[codec],'不支持该位深/色度 / Unsupported pixel format: '+pixel)
    pix,profile=PIX[pixel]
    a=['-c:v',codec+'_videotoolbox','-allow_sw','0','-pix_fmt',pix]
    if codec=='hevc': a+=['-profile:v',profile,'-tag:v','hvc1']
    if codec=='prores':
        require(c['mode']=='Profile','ProRes requires profile mode')
        profile=c.get('proresProfile') or ('4444' if '444' in pixel else 'standard')
        require(profile in (('4444','xq') if '444' in pixel else ('proxy','lt','standard','hq')),'ProRes profile incompatible with pixel format')
        return a+['-profile:v',profile]
    require(c['mode'] in ('ABR','CBR','Quality'),'Invalid rate control')
    if c['mode']=='Quality':
        require(1<=c['quality']<=100,'Quality 1–100')
        a+=['-q:v',str(int(c['quality']))]
    else:
        require(0<c['rate']<float('inf'),'Mbps > 0')
        a+=['-b:v',str(round(c['rate']*1e6))]
        if c['mode']=='CBR': a+=['-constant_bit_rate','1']
    if c['speed']: a+=['-prio_speed','1']
    # Legacy GOP fields are accepted but hardware controls the interval.
    return a+['-bf','0']

def trial(folder,codec,pixel,c,size='640x360',fps='30',container='mov'):
    out=folder/('probe.'+container)
    try:
        pix=PIX[pixel][0]
        args=codecargs(codec,pixel,c)
        log=sp.run([FF,'-v','warning','-nostdin','-n','-f','lavfi','-i',
             'testsrc2=size='+size+':rate='+fps+',format='+pix,'-frames:v','4',*args,out],
             env=ENV,capture_output=True,timeout=25)
        errors=log.stderr.decode(errors='replace')
        require(log.returncode==0 and not re.search('unsupported|ignoring|not supported|cannot set|failed|incompatible',errors,re.I),
                errors[-600:] or 'VideoToolbox rejected settings')
        v=maintracks(info(out))[0]
        require(v['codec_name']==codec and v['pix_fmt']==pixel and
                str(v['width'])+'x'+str(v['height'])==size,'硬件改变了规格 / Hardware negotiated another format')
    finally:
        out.unlink(missing_ok=True)

def capabilities(base):
    encoders=run([FF,'-hide_banner','-encoders'])
    caps=[]
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        for codec,pixels in FORMATS.items():
            if codec+'_videotoolbox' not in encoders: continue
            for pix in pixels:
                modes=[]
                fast=False
                for mode in (['Profile'] if codec=='prores' else ['ABR','CBR','Quality']):
                    c=dict(mode=mode,rate=3,quality=60,speed=False,gop=0)
                    try: trial(Path(tmp),codec,pix,c)
                    except ValueError: continue
                    modes.append(mode)
                    if mode=='ABR':
                        try:
                            trial(Path(tmp),codec,pix,dict(c,speed=True))
                            fast=True
                        except ValueError: pass
                if modes: caps.append(dict(codec=codec,pixel=pix,modes=modes,fast=fast))
    require(caps,'未发现可用硬件编码 / No hardware encoder passed')
    return caps

def boxes(path,osv=False):
    result=[]
    with path.open('rb') as f:
        n=path.stat().st_size
        while f.tell()<n:
            start=f.tell()
            sz,typ=struct.unpack('>I4s',f.read(8))
            if sz==1: sz=struct.unpack('>Q',f.read(8))[0]
            if sz==0: sz=n-start
            require(f.tell()-start<=sz<=n-start,'无效容器 / Invalid container')
            if not osv:
                require(typ in (b'ftyp',b'free',b'wide',b'moov',b'mdat',b'skip'),
                        '特殊容器数据 / Private box: '+repr(typ))
            if typ==b'ftyp':
                result.append(f.read(4))
            elif typ==b'camd':
                f.seek(start)
                h=hashlib.sha256()
                left=sz
                while left:
                    data=f.read(min(left,2**20))
                    require(data,'Truncated camd')
                    left-=len(data)
                    h.update(data)
                result.append(h.hexdigest())
            elif typ==b'moov' and not osv:
                require(sz<=256*1024**2,'Huge moov')
                data=f.read(start+sz-f.tell())
                require(not any(x in data for x in [b'uuid',b'djmd',b'dbgi',b'gpmd',b'dvcC',b'dvvC',b'mdcv',b'clli',b'sv3d',b'st3d']),
                        '含未支持的私有或 HDR 数据 / Private or HDR metadata')
            f.seek(start+sz)
    return result

def container(path,osv):
    b=boxes(path,osv)
    require(b and b[0] in [b'qt  ',b'isom',b'mp41',b'mp42',b'iso2',b'iso4',b'iso5',b'iso6',b'avc1',b'XAVC'],
            '无法确认容器 / Unknown container')
    ext=path.suffix.lower()
    require((ext=='.mov' and b[0]==b'qt  ') or
            (ext in ('.mp4','.osv') and b[0]!=b'qt  '),'容器与扩展名不一致 / Container mismatch')
    if osv: require(len(b)>=2,'缺失 camd / Missing camd')
    return b

def packets(path,d,osv,skip_video):
    global running
    vids={s['index'] for s in maintracks(d)}
    out=[hashlib.sha256() for s in d['streams']]
    counts=[0 for s in out]
    times=[F(s['time_base']) for s in d['streams']]
    hashes=[0 for s in out]
    ordered=[]
    cmd=[FP,'-v','error','-protocol_whitelist','file','-show_packets','-show_entries',
         'packet=stream_index,pts,dts,duration,data_hash:packet_side_data=','-show_data_hash','sha256','-of','compact=p=0',path]
    with sp.Popen(cmd,stdout=sp.PIPE,text=True,env=ENV,start_new_session=True) as proc:
        running=proc
        current=None
        for line in proc.stdout:
            vals=dict(s.split('=',1) for s in line.strip().split('|') if '=' in s)
            if 'stream_index' in vals:
                current=i=int(vals['stream_index'])
                counts[i]+=1
                if i in vids and not osv:
                    if not skip_video: ordered.append((int(vals['pts']),int(vals['duration'])))
                else:
                    ts=[vals.get(k,'N/A') for k in ('pts','dts','duration')]
                    if not osv: ts=[str(int(t)*times[i]) if t!='N/A' else t for t in ts]
                    out[i].update(repr(ts).encode())
            if current is not None and current not in vids and 'data_hash' in vals:
                require(re.fullmatch('SHA256:[a-fA-F0-9]{64}',vals['data_hash']),'Packet hash absent')
                hashes[current]+=1
                out[current].update(vals['data_hash'].encode())
        require(proc.wait()==0,'包校验失败 / Packet scan failed')
        running=None
    require(all(hashes[i]==counts[i] for i in range(len(out)) if i not in vids),'Missing nonvideo packet hashes')
    if not osv and not skip_video:
        i=next(iter(vids))
        for pts,duration in sorted(ordered):
            out[i].update(f'{pts*times[i]}/{duration*times[i]}|'.encode())
    return [None if skip_video and i in vids else [counts[i],h.hexdigest()] for i,h in enumerate(out)]

def checked_tags(a,b):
    ignored={'major_brand','minor_version','compatible_brands','encoder','vendor_id'}
    for key,value in a.get('tags',{}).items():
        if key=='language' and value=='und' and key not in b.get('tags',{}): continue
        require(key in ignored or b.get('tags',{}).get(key)==value,'标签未保留 / Tag changed: '+key)

def verify(src,d,dst,osv,c,size,fps,pixel,orig_boxes):
    result=info(dst)
    target=container(dst,osv)
    if osv: require(orig_boxes==target,'camd changed')
    require(len(d['streams'])==len(result['streams']),'轨道数变化 / Track count changed')
    checked_tags(d['format'],result['format'])
    vids={s['index'] for s in maintracks(d)}
    for i,(a,b) in enumerate(zip(d['streams'],result['streams'])):
        checked_tags(a,b)
        keys=['codec_type','disposition','side_data_list']
        if i in vids:
            keys+=['color_space','color_transfer','color_primaries','color_range','field_order','sample_aspect_ratio']
            require((b['width'],b['height'])==size and b['pix_fmt']==pixel and b['codec_name']==c['codec'],
                    '视频规格改变 / Video mismatch')
            require(F(b['avg_frame_rate'])==fps,'帧率改变 / Frame rate mismatch')
            if osv: keys+=['time_base','profile','codec_tag_string']
        else:
            keys+=['codec_name','codec_tag_string','sample_rate','channels','channel_layout','extradata_hash']
            if osv: keys+=['time_base']
        for k in keys:
            if k in ('field_order','sample_aspect_ratio','color_range') and a.get(k) in (None,'unknown','N/A'): continue
            if k=='sample_aspect_ratio' and a.get(k)=='1:1' and k not in b: continue
            require(a.get(k)==b.get(k),f'轨道字段改变 / Track {i}: {k} {a.get(k)} → {b.get(k)}')
    x=packets(src,d,osv,bool(c['fps']))
    y=packets(dst,result,osv,bool(c['fps']))
    require(all(entry is None or entry[0]>0 for entry in x),'空轨道 / Empty track')
    require(x==y,'音轨、数据包或时间轴不一致 / Packet or timeline mismatch')
    require(abs(float(d['format']['duration'])-float(result['format']['duration']))<=max(.002,1/float(fps)),
            '时长不一致 / Duration mismatch')
    return dict(packets=x,camd=target[1:] if osv else [],output=describe(dst,result))

def system_command(src,v,c,folder,dst,old,sony=False,strict_hevc=False,strict_avc=False,video_only=False):
    cfg=dict(source=str(src),dest=str(dst),stamp=old,mode=c['mode'],pixel=c['pixel'] or v['pix_fmt'],codec=c['codec'],
             profile=c.get('proresProfile') or ('4444' if '444' in (c['pixel'] or v['pix_fmt']) else 'standard'),
             value=int(c['quality']) if c['mode']=='Quality' else (1 if c['mode']=='Profile' else round(c['rate']*1e6)),
             speed=bool(c.get('speed')),sony=sony,strictHEVC=bool(strict_hevc),strictAVC=bool(strict_avc),videoOnly=bool(video_only),size=c.get('size',''),fps=c.get('fps',''))
    path=folder/'system-encode.json'
    with path.open('x') as f:json.dump(cfg,f)
    return [str(PYTHON),'-IB',str(TOOLS.parent/'system_encode.py'),str(path)]

def encode_command(src,d,v,c,folder,osv,old=None):
    pixel=c['pixel'] or v['pix_fmt']
    size=(v['width'],v['height'])
    if c['size']:
        require(c.get('custom') is True,'只允许开启自定义后缩放 / Enable custom processing before resizing')
        require(re.fullmatch(r'[1-9]\d*x[1-9]\d*',c['size']),'请填宽x高 / Enter widthxheight')
        size=tuple(map(int,c['size'].split('x')))
    if c['fps']:
        require(c.get('custom') is True and not osv,'帧率修改需显式开启自定义 / Custom FPS required')
        require(re.fullmatch(r'[0-9]+(?:[.][0-9]+|/[1-9][0-9]*)?',c['fps']) is not None and len(c['fps'])<=24,'Invalid FPS')
        require(not any(s.get('codec_tag_string') in ('tmcd','rtmd','djmd','dbgi','gpmd') for s in d['streams']),'禁止更改该素材时间轴 / Protected timeline')
    fps=F(c['fps'] or v['avg_frame_rate'])
    require(fps>0,'帧率无效 / Invalid frame rate')
    require(len(c['fps'])<32 and re.fullmatch(r'[\d./]*',c['fps']),'FPS: 30 or 30000/1001')
    require(c['container'] in ('','mov','mp4'),'Unsupported container')
    ext=src.suffix if not c['container'] or c['container']==src.suffix.lower()[1:] else '.'+c['container']
    dest=folder/('result'+ext if osv else src.stem+ext)
    env=ENV.copy()
    if osv:
        require(stamp(OSV)[-1]==OSV_HASH,'OSV2MKV 0.2.0 changed')
        require(c['codec']=='hevc' and c['mode']=='ABR' and c['rate']>0 and
                not any(c[k] for k in ('size','pixel','fps','speed','container','gop')),
                'OSV 仅允许修改每路目标码率 / Only per-lens bitrate can change')
        m=maintracks(d)
        require(len(m)==2 and [s['index'] for s in m]==[0,1] and all(s.get('codec_name')=='hevc'
                and s['width']==s['height'] and s['pix_fmt']=='yuv420p10le' and
                all(s[k]==v[k] for k in ['width','height','time_base','avg_frame_rate','nb_frames']) for s in m)
                and F(v['time_base']).numerator==1,'OSV 双镜头规格不兼容 / Unsupported lens pair')
        s=src.stat()
        env['ARCHIVE_OSV']=json.dumps(dict(source=str(src),cwd=str(folder),did=identity(folder),
            sid=regular(src)+[s.st_ctime_ns],kbps=round(c['rate']*1000),scale=F(v['time_base']).denominator))
        cmd=[OSV,'compress-osv','--ffmpeg',ADAPTER,'--ffprobe',FP,'--crf','20','--preset','medium',src,dest.name]
    else:
        require(len(maintracks(d))==1 and v['index']==0 and all(s['codec_type']=='audio'
                or s.get('codec_tag_string')=='tmcd' for s in d['streams'][1:]) and not d.get('chapters'),
                '特殊轨道、章节或多视频未支持 / Unsupported track layout')
        require(v.get('field_order','progressive') in ('unknown','progressive') and
                not v.get('side_data_list') and v.get('color_transfer') not in ('smpte2084','arib-std-b67'),
                '隔行、旋转、HDR 或附加数据未支持 / Unsupported interlace, rotation, HDR or side data')
        require(not c['fps'] or not any('timecode' in s.get('tags',{}) for s in d['streams']),
                '更改帧率不兼容时间码 / Cannot retime timecode')
        require(c['codec']!='prores' or ext.lower()=='.mov','ProRes → MOV')
        trial(folder,c['codec'],pixel,c,'%dx%d'%size,str(fps),ext[1:].lower())
        if v.get('codec_name') in ('h264','hevc','prores'):
            return system_command(src,v,c,folder,dest,old or stamp(src)),env,dest,size,fps,pixel
        filters=[]
        if c['size']:
            filters.append('scale=%d:%d'%size)
            sar=v.get('sample_aspect_ratio','1:1')
            if not re.fullmatch(r'[1-9]\d*:[1-9]\d*',sar):sar='1:1'
            filters.append('setsar='+sar.replace(':','/'))
        if c['fps']: filters.append('fps='+str(fps))
        filters.append('format='+PIX[pixel][0])
        cmd=[FF,'-hide_banner','-nostdin','-loglevel','warning','-n','-progress','pipe:1',
             '-protocol_whitelist','file','-copyts','-noautorotate','-i',src,'-map','0','-map_metadata','0',
             '-c','copy','-vf',','.join(filters),*codecargs(c['codec'],pixel,c),'-fps_mode','passthrough']
        if c['fps']:
            require(max(fps.numerator,fps.denominator)<2**31,'帧率超出容器范围 / FPS outside container limits')
            cmd+=['-video_track_timescale',str(fps.numerator),'-enc_time_base:v',str(fps.denominator)+'/'+str(fps.numerator)]
        if not c['fps'] and F(v['time_base']).numerator==1:
            cmd+=['-video_track_timescale',str(F(v['time_base']).denominator),'-enc_time_base:v','demux']
        for key,opt in [('color_range','-color_range'),('color_space','-colorspace'),('color_primaries','-color_primaries'),('color_transfer','-color_trc')]:
            if v.get(key) not in (None,'unknown','reserved'): cmd+=[opt,v[key]]
        if c['codec']=='h264' and v.get('color_range') in ('tv','pc'):
            cmd+=['-bsf:v','h264_metadata=video_full_range_flag='+('1' if v['color_range']=='pc' else '0')]
        cmd+=[dest]
    return cmd,env,dest,size,fps,pixel

def encode(base,q):
    global running
    src=local(q['path'])
    started=time.monotonic()
    require(src.suffix.lower() not in ('.lrf','.xml','.cpf'),'附属文件仅跟随视频 / Select primary media; sidecar is copy-only')
    old=stamp(src)
    if q.get('binding'):require(old[:4]==q['binding'],'HOLD · 源文件已变更，请重新添加 / Reimport changed source')
    d=info(src)
    summary=describe(src,d)
    if q.get('_record'):q['_record'].bind(old,summary)
    osv=src.suffix.lower()=='.osv'
    if summary.get('rawKind'):raise ValueError('HOLD · RAW 仅限外部显影桥接 / RAW requires externally developed input')
    require(src.suffix.lower() in ('.osv','.mp4','.mov'),'仅分析，暂不支持此容器 / Inspect only')
    pair=sidecar.snapshot(src) if osv else None
    xmlBefore=sidecar.xml_snapshot(src) if not osv else []
    cpfBefore=sidecar.cpf_snapshot(src) if not osv else []
    require(not summary['protection'].startswith('HOLD'),summary['protection'])
    sony=not osv and sony_native.recognized(src,d)
    canon=not osv and canon_native.recognized(src,d)
    orig=None if sony or canon else container(src,osv)
    c=dict(q['preset'],gop=0)
    require(not c['size'] or c.get('custom') is True,'只允许开启自定义后缩放 / Enable custom processing before resizing')
    v=maintracks(d)[0]
    policy=q.get('codecPolicy','preserve')
    if sony and sony_native.sony_guard.hevc_source(d):
        require(policy in ('preserve','hevc') and c.get('pixel') in (None,'','yuv422p10le'),
          'Sony HOLD · 原生 HEVC 10-bit 4:2:2 不能强制 H.264 或降低位深色度 / Native HEVC requires HEVC and exact 10-bit 4:2:2')
    c,policy_receipt=effective_preset(v.get('codec_name'),v.get('pix_fmt'),policy,c,ordinary=not osv)
    if policy_receipt:
        send(stage='policy',codecPolicyNotice=MESSAGE,codecPolicyReceipt=policy_receipt)
    if c['fps'] or c['size']:
        require(c.get('custom') is True and not sony and not osv and not any(s.get('codec_tag_string') in ('tmcd','rtmd','djmd','dbgi','gpmd') or 'timecode' in s.get('tags',{}) for s in d['streams']),'自定义尺寸或帧率与受保护轨道冲突 / Protected geometry or timeline')
    if not c['custom']:
        require(osv or (summary['bitrate']>c['rate'] and v.get('pix_fmt') in FORMATS['hevc']
                and v['codec_name'] in ('hevc','h264','prores')),
                '低码率或特殊素材，请明确选自定义 / Select Custom for low bitrate or special inputs')
    if sony:return sony_native.encode(sys.modules[__name__],base,q,src,d,old,c,xmlBefore,cpfBefore,started,policy_receipt)
    if canon:return canon_native.encode(sys.modules[__name__],base,q,src,d,old,c,xmlBefore,cpfBefore,started,policy_receipt)
    out=local(q['output'])
    require(out.is_dir(),'请选择输出目录 / Choose an output directory')
    estimate=summary['seconds']*c['rate']*125000*(2 if osv else 1)
    video_bps=sum(int(v.get('bit_rate') or 0) for v in maintracks(d) if str(v.get('bit_rate','')).isdigit())
    other=max(0,summary['size']-summary['seconds']*video_bps/8) if video_bps else summary['size']
    estimate=estimate+other
    if c['mode'] not in ('ABR','CBR'): estimate=max(estimate,summary['size'])
    required=int((pair['stamp'][2] if pair else 0)+sum(x['stamp'][2] for x in xmlBefore+cpfBefore)+estimate*(4 if osv else 2.2)+(summary['size'] if osv or v.get('codec_tag_string')=='hev1' else 0)+128*1024**2)
    available=shutil.disk_usage(out).free-256*1024**2
    require(available>required,f'输出盘空间不足 / Output volume space: need ~{required/1e9:.2f} GB; available {available/1e9:.2f} GB (estimate)')
    folder=out/('Archive-'+time.strftime('%Y%m%d-%H%M%S')+'-'+os.urandom(5).hex())
    folder.mkdir(mode=0o700)
    if osv:
        # Native publication uses a no-overwrite hardlink. Fail before the long encode on unsupported volumes.
        a,b=folder/'.link-preflight',folder/'.link-preflight-copy'
        try:
            with a.open('xb') as f: f.write(b'probe')
            os.link(a,b,follow_symlinks=False)
        except OSError as exc:
            raise ValueError('OSV 输出卷不支持安全发布，请选择 APFS 本地卷 / OSV output requires safe link publication') from exc
        finally:
            for p in (b,a):
                if p.exists():p.unlink()
    send(stage='prepare',folder=str(folder))
    cmd,env,dst,size,fps,pixel=encode_command(src,d,v,c,folder,osv,old)
    start=time.monotonic()
    hardware=not osv
    with (folder/'encode.log').open('x') as log:
        if policy_receipt:log.write('CODEC_POLICY '+json.dumps(policy_receipt,ensure_ascii=False)+'\n')
        log.write(repr(cmd)+'\n')
        log.write('START '+str(time.time())+'\n')
        log.flush()
        with sp.Popen(cmd,cwd=folder,env=env,stdout=sp.PIPE,stderr=sp.STDOUT,text=True,
                      errors='replace',start_new_session=True) as proc:
            running=proc
            frames=0
            tail=''
            for line in proc.stdout:
                log.write(line)
                tail=(tail+line)[-1100:]
                if line.strip()=='VT_ADAPTER_EXACT_SYSTEM_DECODE_HARDWARE_NO_FALLBACK': hardware=True
                frame=re.match(r'frame=\s*(\d+)',line)
                if frame: frames=int(frame.group(1))
                if line.startswith('out_time_us=') and line.strip()[12:].isdigit():
                    sec=max(int(line.strip()[12:])/1e6,frames/float(fps))
                    log.flush()
                    send(stage='encode',progress=min(.97,sec/max(.01,summary['seconds'])*.97),
                         speed=sec/max(.01,time.monotonic()-start))
            rc=proc.wait()
            running=None
            require(rc==0 and hardware,tail)
    encodeElapsed=time.monotonic()-start
    send(stage='verify',progress=.98)
    if osv and dst.name!=src.name:
        # The trusted adapter writes its fixed private result.OSV, then publish without replacement.
        final=folder/src.name
        os.link(dst,final,follow_symlinks=False)
        dst.unlink()
        syncdir(folder)
        dst=final
    if osv:
        pairInfo=sidecar.export(src,dst,pair)
    else:
        xmlInfo=sidecar.export_xml(src,dst,xmlBefore)
        cpfInfo=sidecar.export_cpf(src,dst,cpfBefore)
    binding=regular(dst)
    verified=verify(src,d,dst,osv,c,size,fps,pixel,orig)
    if osv:verified['lrf']=pairInfo
    else:verified.update(xml=xmlInfo,cpf=cpfInfo)
    verified['retimed']=bool(c['fps'])
    if policy_receipt:verified['codecPolicyReceipt']=policy_receipt
    if c['codec']=='prores' and c.get('proresProfile')=='lt':
        outprobe=info(dst);require(maintracks(outprobe)[0].get('codec_tag_string')=='apcs', 'ProRes LT profile verification failed')
    verified.update(encodingAndMuxSeconds=encodeElapsed,throughVerificationSeconds=time.monotonic()-started)
    with dst.open('rb') as f: os.fsync(f.fileno())
    syncdir(folder)
    q['_volume'].check()
    signal.signal(signal.SIGTERM,signal.SIG_IGN)
    journal=Vault(base).register(src,dst,old,verified,c['name'],binding,q.get('queueName'))
    with (folder/'encode.log').open('a') as log:
        log.write('REGISTERED '+json.dumps(dict(id=journal['id'],seconds=time.monotonic()-started,osv=osv,paired=bool(pair)))+'\n')
    return journal

def dispatch(base,q):
    op=q['op']
    if op in ('rawAuto','rawBridge'):
        import raw_auto,raw_bridge,directory_record
        from travel import VolumeGuard
        signal.signal(signal.SIGTERM,cancel)
        src=local(q['path'])
        attempt=directory_record.Attempt(src,q.get('preset',{}),q.get('recordDiscoveries'),op)
        try:
            with VolumeGuard(src,q['output']) as guard:
                product=(raw_auto.export if op=='rawAuto' else raw_bridge.export)(sys.modules[__name__],base,q,guard)
            attempt.finish(product)
            return product
        except Exception as e:
            try:attempt.fail(e)
            except Exception as record_error:raise ValueError('Record persistence failed; media and product journal retained: '+str(record_error)) from e
            raise
    if op=='technical':
        from technical import inspect
        signal.signal(signal.SIGTERM,cancel)
        return inspect(sys.modules[__name__],base,q)
    if op=='caps': return capabilities(base)
    if op=='inspect':
        p=local(q['path'])
        regular(p)
        require(p.suffix.lower() not in ('.lrf','.xml','.cpf'),'附属文件仅跟随视频 / Select primary media; sidecar is copy-only')
        result=describe(p,info(p))
        import directory_record
        try:directory_record.observe_inspection(p,result)
        except Exception as err:result['recordWarning']='Record not updated; retained: '+str(err)
        return result
    if op=='recordSkipped':
        import directory_record
        return {'recorded':directory_record.observe_skip(q['path'],q['reason'],q['eventID'])}
    if op=='list':
        import directory_record
        products=Vault(base).products()
        for product in products:
            try:directory_record.reconcile(product)
            except Exception as err:product['warning']='Record reconciliation pending; product journal retained: '+str(err)
        return products
    if op=='encode':
        from travel import VolumeGuard,ac_power
        signal.signal(signal.SIGTERM,cancel)
        if q.get('acOnly'):require(ac_power(),'HOLD · 请接电 / AC required')
        import directory_record
        src=local(q['path']);attempt=directory_record.Attempt(src,q.get('preset',{}),q.get('recordDiscoveries'),'encode')
        q['_record']=attempt
        try:
            with VolumeGuard(src,q['output']) as guard:
                q['_volume']=guard
                product=encode(base,q)
            attempt.finish(product)
            return product
        except Exception as e:
            try:attempt.fail(e)
            except Exception as record_error:raise ValueError('Record persistence failed; media and product journal retained: '+str(record_error)) from e
            raise
    if op.startswith('rawArchive') or op in ('discard','seal','restore','purge'):
        import directory_record,raw_archive
        # The underlying Vault action retains its existing independent explicit
        # confirmation and fail-closed media transaction. Record is not authority.
        vault=Vault(base);product=json.loads(vault.path(q['id']).read_text())
        require(product.get('id')==q['id'],'Journal mismatch')
        # Confirmations are validated by Vault/raw_archive; do not write a record
        # intent for a rejected or absent confirmation token.
        require(q.get('confirmation')==op+':'+q['id'],'Explicit confirmation required')
        directory_record.lifecycle(product,op,'intent')
        try:
            if op.startswith('rawArchive'):
                signal.signal(signal.SIGTERM,cancel)
                result=raw_archive.act(sys.modules[__name__],vault,q['id'],op,q['confirmation'])
            elif op=='discard':result=vault.discard(q['id'],q['confirmation'])
            else:result=vault.act(q['id'],op,q['confirmation'])
        except Exception:
            directory_record.lifecycle(product,op,'failed')
            raise
        directory_record.lifecycle(result,op,'completed')
        return result
    raise ValueError('Invalid command')

if __name__=='__main__':
    os.umask(0o077)
    try:
        base=local(sys.argv[1])
        send(result=dispatch(base,json.load(sys.stdin)))
    except Exception as e:
        send(error=str(e) or type(e).__name__)
        sys.exit(1)
