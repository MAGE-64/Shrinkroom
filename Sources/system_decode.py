"""Opt-in system decode check for migrated codec families; packet QA remains separate."""
import json,subprocess,tempfile
from pathlib import Path
from fractions import Fraction
from vault import require,regular
HERE=Path(__file__).resolve().parent
CRITICAL={'h264','hevc','prores','prores_raw','aac'}
def check(api,path,expected=None,work=None):
    p=Path(path);before=regular(p);d=api.info(p);videos=api.maintracks(d)
    audios=[x for x in d['streams'] if x['codec_type']=='audio']
    require(videos,'System decode check: no video')
    osu=p.suffix.lower()=='.osv'
    use_stage=osu or any(v.get('codec_tag_string')=='hev1' for v in videos)
    from contextlib import nullcontext
    if use_stage:
        require(work is not None,'System decode staging requires isolated evidence workspace')
        Path(work).mkdir(parents=True,exist_ok=True)
        td=tempfile.mkdtemp(prefix='system-decode-check-',dir=work)
    else:td=None
    with nullcontext(td):
        source=p
        def packets(q,selector):
            a=json.loads(api.run([api.FP,'-v','error','-protocol_whitelist','file','-select_streams',selector,'-show_packets','-show_streams','-show_data_hash','SHA256','-show_entries','packet=pts,dts,duration,size,data_hash:stream=time_base','-of','json',q]))
            require(len(a['streams'])==1,'System decode packet layout')
            return a['packets'],Fraction(a['streams'][0]['time_base'])
        def run(cmd):
            with subprocess.Popen(cmd,env=api.ENV,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True) as proc:
                api.running=proc
                try:
                    out,err=proc.communicate();require(proc.returncode==0,'System decode failed: '+err[-500:].decode(errors='replace'))
                    return out.decode('utf-8','replace')
                finally:api.running=None
        if use_stage:
            stage=Path(td)/'compressed.mov'
            cmd=[api.FF,'-v','error','-nostdin','-n','-copyts','-i',p]
            for v in videos+audios:cmd+=['-map','0:'+str(v['index'])]
            cmd+=['-c','copy','-map_metadata','-1','-map_chapters','-1']
            for i,v in enumerate(videos):
                if v.get('codec_name')=='hevc':cmd+=['-tag:v:'+str(i),'hvc1']
            tbs={Fraction(v['time_base']) for v in videos}
            require(len(tbs)==1 and next(iter(tbs)).numerator==1,'System decode staging time base')
            cmd+=['-video_track_timescale',str(next(iter(tbs)).denominator),stage];run(cmd)
            for kind,rows in [('v',videos),('a',audios)]:
                for i,s in enumerate(rows):
                    require(packets(p,str(s['index']))==packets(stage,kind+':'+str(i)),'System decode staging changed packets')
            source=stage
        for i,v in enumerate(videos):
            if v.get('codec_name') in CRITICAL:
                pixel={'yuv420p':'nv12','yuv420p10le':'p010','yuv422p10le':'p210'}.get(v.get('pix_fmt'))
                require(pixel,'HOLD · system decoder pixel not qualified')
                if v.get('color_range')=='pc':pixel+='full'
                out=run([str(HERE/'SystemDecodeProbe'),str(source),'video',str(i),pixel])
                rows=[json.loads(x) for x in out.splitlines()]
                ps,tb=packets(p,str(v['index']))
                pts=sorted(int(x['pts'])*tb for x in ps)
                got=[Fraction(x['pts']['value'],x['pts']['scale']) for x in rows if x.get('kind')=='video']
                require(got==pts and len(got)>0,'System decode PTS/frame count mismatch')
                if expected is not None:require(len(got)==expected,'System decode frame count differs')
            else:
                run([api.FF,'-v','error','-nostdin','-xerror','-err_detect','explode','-protocol_whitelist','file','-i',p,'-map','0:'+str(v['index']),'-f','null','-'])
        for i,a in enumerate(audios):
            if a.get('codec_name')=='aac' or str(a.get('codec_name')).startswith('pcm_'):
                out=run([str(HERE/'SystemDecodeProbe'),str(source),'audio',str(i),'pcm'])
                rows=[json.loads(x) for x in out.splitlines()]
                require(rows[-1].get('audioSamples',0)>0,'System audio decode empty')
            else:
                run([api.FF,'-v','error','-nostdin','-xerror','-err_detect','explode','-protocol_whitelist','file','-i',p,'-map','0:'+str(a['index']),'-f','null','-'])
    require(regular(p)==before,'System decode candidate changed')
    return len(videos)
