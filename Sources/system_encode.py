"""System bridge from native system decode/hardware encode to existing packet-copy mux.
No implicit software video fallback. Preserve exact original sample timing and audio/data bytes.
"""
import sys
sys.dont_write_bytecode = True  # runtime bundle stays immutable
import os,sys,json,subprocess
from pathlib import Path
from fractions import Fraction
sys.path.insert(0,str(Path(__file__).resolve().parent))
import engine as api
from vault import regular,require,stamp
HERE=Path(__file__).resolve().parent
def main():
    require(len(sys.argv)==2,'System bridge argument')
    cfgpath=Path(sys.argv[1]);folder=Path.cwd().resolve()
    require(cfgpath.parent.resolve()==folder and cfgpath.name=='system-encode.json','System bridge configuration scope')
    cfg=json.loads(cfgpath.read_text())
    src=Path(cfg['source']);dst=Path(cfg['dest']);mode=cfg['mode']
    require(src.is_absolute() and src==src.resolve() and dst.parent==folder and dst.suffix.lower() in ('.mp4','.mov') and not dst.exists(),'System bridge path')
    before=regular(src);require(before==cfg['stamp'][:4],'System bridge source changed')
    d=api.info(src);v=api.maintracks(d)[0]
    require(v['index']==0 and v.get('field_order') in ('progressive','unknown',None),'System bridge track')
    pixel={'yuv420p':'nv12','yuv420p10le':'p010','yuv422p10le':'p210','yuv444p10le':'p410'}.get(cfg['pixel'])
    require(pixel is not None,'System bridge unqualified pixel')
    if v.get('color_range')=='pc':
        require(pixel!='p410','System bridge unqualified full range')
        pixel+='full'
    codec=cfg['codec']
    if codec=='prores':
        codec={'proxy':'proresProxy','lt':'proresLT','standard':'proresStandard','hq':'proresHQ','4444':'prores4444','xq':'proresXQ'}.get(cfg.get('profile'))
        require(codec is not None,'System bridge unqualified ProRes profile')
    rate=int(cfg['value'])
    strict_hevc=cfg.get('strictHEVC',False);strict_avc=cfg.get('strictAVC',False);strict=strict_hevc or strict_avc
    require(not (strict_hevc and strict_avc),'Conflicting hardware scope')
    if strict_hevc:
        import sony_guard
        require(cfg.get('sony') is True and sony_guard.hevc_source(d) and v.get('pix_fmt')=='yuv422p10le' and cfg['pixel']=='yuv422p10le' and cfg['codec']=='hevc' and not cfg.get('size') and not cfg.get('fps'),'Strict Sony hardware decode scope')
        sony_guard.qualify(d)
        sony_guard.structure(src,native_hevc=True)
    if strict_avc:
        import canon_native
        require(cfg.get('videoOnly') is True and cfg['pixel']=='yuv422p10le' and cfg['codec']=='hevc' and not cfg.get('size') and not cfg.get('fps'),'Strict Canon hardware scope')
        canon_native.qualify(src,d)
    require(len(api.maintracks(d))==1,'System bridge only single-video ordinary/Sony')
    def scan(path,selector='v:0'):
        a=json.loads(api.run([api.FP,'-v','error','-protocol_whitelist','file','-select_streams',selector,'-show_packets','-show_streams','-show_data_hash','SHA256','-show_entries','packet=pts,dts,duration,size,data_hash:stream=time_base','-of','json',path]))
        require(len(a['streams'])==1,'System bridge media time base')
        return a['packets'],Fraction(a['streams'][0]['time_base'])
    def call(cmd):
        require(subprocess.call(cmd,env=api.ENV)==0,'System bridge subprocess failed; retained isolated evidence')
    packets,tb=scan(src)
    require(tb.numerator==1 and 0<tb.denominator<2**31 and packets,'System bridge unsupported time base')
    ticks=sorted([dict(pts=int(q['pts']),duration=int(q['duration']),scale=tb.denominator) for q in packets],key=lambda q:q['pts'])
    require(all(t['duration']>0 for t in ticks),'System bridge missing durations')
    # A system-incompatible HEVC container requires explicitly qualified lossless packet staging.
    decode_input=src
    if v.get('codec_tag_string')=='hev1':
        stage=folder/'system-compressed.mov'
        call([api.FF,'-v','error','-nostdin','-n','-copyts','-i',src,'-map','0:v:0','-c','copy','-tag:v','hvc1','-video_track_timescale',str(tb.denominator),'-map_metadata','-1',stage])
        qp,qt=scan(stage);require(qp==packets and qt==tb,'System bridge compressed staging changed packets')
        print('SYSTEM_LOSSLESS_HEVC_CONTAINER_STAGING',flush=True);decode_input=stage
    import system_timeline
    size=cfg.get('size')
    width,height=(map(int,size.split('x')) if size else (None,None))
    plan=system_timeline.plan(ticks,cfg.get('fps'),width,height)
    if strict:
        # Keep the original compressed decode order and DTS in the strict plan.
        # AVAssetReader may shift both timestamps by one edit-list constant.
        plan['compressed']=[dict(pts=int(q['pts']),dts=int(q['dts']),duration=int(q['duration']),scale=tb.denominator) for q in packets]
    timing=folder/'system-timing.json'
    with timing.open('x') as f:json.dump(plan,f)
    target_ticks=plan['outputs'];target_scale=target_ticks[0]['scale']
    video=folder/'system-video.mov'
    cmd=[str(HERE/'SystemVideoEncode'),str(decode_input),'0',pixel,codec,str(rate),str(video),str(timing),mode,'1' if cfg.get('speed') else '0']
    if strict:cmd.append('strict-hevc' if strict_hevc else 'strict-avc')
    call(cmd)
    encoded=api.info(video);ev=api.maintracks(encoded)[0]
    require(ev.get('pix_fmt')==cfg['pixel'] and ev.get('codec_name')==cfg['codec'] and (ev.get('width'),ev.get('height'))==(width or v['width'],height or v['height']),'System bridge encoded pixel/codec/size mismatch')
    for k in ('color_range','color_space','color_primaries','color_transfer','field_order','sample_aspect_ratio'):
        old,new=v.get(k),ev.get(k)
        if old in (None,'unknown','unspecified','reserved','N/A'):continue
        if k=='sample_aspect_ratio' and old=='1:1' and new is None:continue
        require(old==new,'System bridge color/field/SAR mismatch: '+k)
    vp,vt=scan(video)
    require(vt==Fraction(1,target_scale) and [(int(x['pts']),int(x['duration'])) for x in vp]==[(x['pts'],x['duration']) for x in target_ticks],'System bridge encoded timeline mismatch')
    cmd=[api.FF,'-hide_banner','-v','error','-nostdin','-n','-copyts','-i',video]
    if cfg.get('sony') or cfg.get('videoOnly'):
        cmd+=['-map','0:v:0','-c','copy','-map_metadata','-1','-map_chapters','-1','-video_track_timescale',str(tb.denominator),'-tag:v','hvc1','-write_tmcd','0']
        if cfg.get('sony'):cmd+=['-brand','XAVC']
        cmd+=['-field_order','progressive','-f','mp4']
    else:
        cmd+=['-i',src,'-map','0:v:0']
        for s in d['streams'][1:]:cmd+=['-map','1:'+str(s['index'])]
        cmd+=['-map_metadata','1']
        for i,track in enumerate(d['streams']):
            cmd+=['-map_metadata:s:'+str(i),'1:s:'+str(track['index'])]
            lang=track.get('tags',{}).get('language')
            if lang:cmd+=['-metadata:s:'+str(i),'language='+lang]
            flags=[k for k,v in track.get('disposition',{}).items() if v==1]
            cmd+=['-disposition:'+str(i),'+'.join(flags) if flags else '0']
        cmd+=['-map_chapters','-1','-c','copy','-video_track_timescale',str(target_scale),'-write_tmcd','0']
        if cfg['codec']=='hevc':cmd+=['-tag:v','hvc1']
        if v.get('field_order')=='progressive':cmd+=['-field_order','progressive']
    call([*cmd,dst])
    require(regular(src)==before,'System bridge source changed during encode')
    print('SYSTEM_NATIVE_VIDEO_COPY_MUX_PASS',flush=True)
if __name__=='__main__':main()
