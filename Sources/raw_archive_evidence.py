"""Generate actual machine evidence; never use a caller-supplied relink/quality assertion."""
import json,math,os,re,shutil,subprocess as sp,tempfile,time,uuid
from pathlib import Path
from vault import local,regular,stamp,require
import resolve_raw

def quality(api,j):
    c=local(j['candidate']);p=j['verified'];prof=p['rawAutoProfile'];w,h,n=prof['width'],prof['height'],prof['frames'];ids=sorted({round((n-1)*f/4) for f in range(5)})
    require(0<n and w%2==0 and h%2==0 and w*h<=40_000_000,'HOLD · unsupported RAW QA raster')
    developed=local(c.parent/'developed'/c.name);require(stamp(developed)[-1]==p['development']['intermediate'] and stamp(c)==j['new'],'HOLD · developed reference changed')
    qa=Path(tempfile.mkdtemp(prefix='RAW-archive-QA-',dir=c.parent));q1=qa/'reference.yuv';q2=qa/'candidate.yuv';size=w*h*4*len(ids);require(shutil.disk_usage(qa).free>size*2+512*1024**2,'HOLD · RAW QA space')
    filt="select='"+'+'.join('eq(n,%d)'%i for i in ids)+"',scale=in_range=full:out_range=tv:out_color_matrix=bt2020:flags=accurate_rnd+full_chroma_int,format=yuv422p10le"
    # r210 reference is independently developed, no new software decoder is introduced. Candidate uses AVFoundation.
    ref=[api.FF,'-hide_banner','-v','error','-nostdin','-n','-protocol_whitelist','file','-i',str(developed),'-map','0:v:0','-vf',filt,'-fps_mode','passthrough','-frames:v',str(len(ids)),'-f','rawvideo',str(q1)]
    sp.run(ref,env=api.ENV,capture_output=True,timeout=300,check=True)
    helper=Path(__file__).with_name('RawArchiveFrameProbe');regular(helper);r=sp.run([str(helper),str(c),str(q2),','.join(map(str,ids))],env=api.ENV,capture_output=True,text=True,timeout=300,check=True);require('RAW_QA_FRAME_PASS' in r.stdout,'HOLD · system frame decode failed')
    require(q1.stat().st_size==q2.stat().st_size==size,'HOLD · QA sampled bytes mismatch')
    cmd0=[api.FF,'-hide_banner','-v','error','-nostdin','-f','rawvideo','-pixel_format','yuv422p10le','-video_size',f'{w}x{h}','-framerate','1','-i',str(q1),'-f','rawvideo','-pixel_format','yuv422p10le','-video_size',f'{w}x{h}','-framerate','1','-i',str(q2)]
    for filt,log in [('psnr','psnr.log'),('ssim','ssim.log')]:sp.run([*cmd0,'-lavfi',filt+'=stats_file='+log,'-f','null','-'],env=api.ENV,cwd=qa,capture_output=True,timeout=180,check=True)
    def rows(name):
        text=(qa/name).read_text();return [{k:(float(v) if v!='inf' else 999.) for k,v in re.findall(r'(\w+):([0-9.]+|inf)',l)} for l in text.splitlines()]
    ps=rows('psnr.log');ss=rows('ssim.log');require(len(ps)==len(ss)==len(ids),'HOLD · QA result count mismatch')
    require(all(x.get('psnr_y',0)>=35 and x.get('psnr_u',0)>=32 and x.get('psnr_v',0)>=32 for x in ps) and all(x.get('All',0)>=0.95 for x in ss),'HOLD · RAW developed-reference sampled quality below conservative gate')
    require(stamp(developed)[-1]==p['development']['intermediate'] and stamp(c)==j['new'],'HOLD · media changed during QA')
    # Record exact sample/metric evidence; the bulky raw sample extracts are reproducible scratch, not unique media.
    return dict(status='PASS',referenceSHA256=p['development']['intermediate'],frameIndices=ids,psnr=ps,ssim=ss,method='RGB10 developed reference transformed to BT2020 TV yuv422p10le; system-decoded output p210',logs=[str(qa/'psnr.log'),str(qa/'ssim.log')])

def relink(source,target,prof):
    source,target=local(source),local(target);require(resolve_raw.RESOLVE.is_file() and resolve_raw.MCP.is_file() and not resolve_raw.running(),'HOLD · close existing Resolve session before isolated relink')
    # Only owned test project on an idle local Disk library starting at Untitled. Never load a user project.
    name='Shrinkroom_RAW_Relink_'+uuid.uuid4().hex[:12];folder=Path(tempfile.mkdtemp(prefix='RAW-relink-',dir=source.parent if source.parent.name.startswith('.ArchiveVault-RAW-') else target.parent));started=client=None;old=None
    with (folder/'resolve.log').open('xb') as log:
        try:
            started=sp.Popen([resolve_raw.RESOLVE,'-nogui'],stdin=sp.DEVNULL,stdout=log,stderr=log,start_new_session=True);time.sleep(5);require(started.poll() is None,'HOLD · Resolve startup failed');client=resolve_raw.Client(log)
            deadline=time.monotonic()+45
            while time.monotonic()<deadline:
                require(started.poll() is None,'HOLD · Resolve exited before relink')
                if client.call('get_resolve_status',{},15).get('running'):break
                time.sleep(.5)
            else:raise TimeoutError('HOLD · Resolve not ready')
            old=client.script("pm=resolve.GetProjectManager()\np=pm.GetCurrentProject()\nresult={'name':p.GetName() if p else None,'busy':p.IsRenderingInProgress() if p else False,'database':pm.GetCurrentDatabase()}")
            require(not old['busy'] and old.get('database',{}).get('DbType')=='Disk' and old.get('name') in (None,'Untitled Project'),'HOLD · idle Untitled local Disk project required')
            settings=dict(timelineResolutionWidth=str(prof['width']),timelineResolutionHeight=str(prof['height']),timelineFrameRate=prof['resolveFps'],timelineDropFrameTimecode='1' if ';' in prof['timecode'] else '0',colorScienceMode='davinciYRGB')
            script=f"""pm=resolve.GetProjectManager()
proj=pm.CreateProject({name!r})
assert proj and proj.GetName()=={name!r}
assert all(proj.SetSetting(k,v) for k,v in {settings!r}.items())
pool=proj.GetMediaPool()
clips=pool.ImportMedia([{str(source)!r}]);assert len(clips)==1
clip=clips[0];before=clip.GetClipProperty()
assert before.get('Frames')=={str(prof['frames'])!r} and before.get('Start TC')=={prof['timecode']!r}
tl=pool.CreateTimelineFromClips('RAW archival relink test',clips);assert tl and tl.SetStartTimecode({prof['timecode']!r})
assert tl.GetEndFrame()-tl.GetStartFrame()=={prof['frames']}
assert proj.GetName()=={name!r} and clip.ReplaceClip({str(target)!r}), 'ReplaceClip target failed'
items=tl.GetItemListInTrack('video',1);assert len(items)==1
new=items[0].GetMediaPoolItem().GetClipProperty();assert new.get('File Path')=={str(target)!r},str(new.get('File Path'))
assert new.get('Frames')=={str(prof['frames'])!r} and new.get('Resolution')=={str(prof['width'])+'x'+str(prof['height'])!r} and new.get('Start TC')=={prof['timecode']!r}
assert tl.GetEndFrame()-tl.GetStartFrame()=={prof['frames']}
assert proj.GetName()=={name!r} and items[0].GetMediaPoolItem().ReplaceClip({str(source)!r}), 'Reverse ReplaceClip failed'
last=tl.GetItemListInTrack('video',1)[0].GetMediaPoolItem().GetClipProperty();assert last.get('File Path')=={str(source)!r} and last.get('Frames')=={str(prof['frames'])!r} and last.get('Start TC')=={prof['timecode']!r}
result={{'actualPath':new.get('File Path'),'sourcePath':last.get('File Path'),'frames':new.get('Frames'),'resolution':new.get('Resolution'),'timecode':new.get('Start TC'),'timelineFrames':tl.GetEndFrame()-tl.GetStartFrame(),'project':proj.GetName()}}"""
            r=client.script(script,60);require(r['actualPath']==str(target) and r['sourcePath']==str(source) and r['project']==name,'HOLD · relink path evidence invalid');return dict(status='PASS',isolatedProject=name,**r)
        finally:
            if client:
                try:
                    client.script(f"pm=resolve.GetProjectManager()\np=pm.GetCurrentProject()\nresult=bool(pm.LoadProject({old.get('name')!r})) if p and p.GetName()=={name!r} and not p.IsRenderingInProgress() and {bool(old and old.get('name'))!r} else False",10)
                    if started and started.poll() is None:client.script('result=resolve.Quit()',10)
                except Exception:pass
                client.close()
            if started and started.poll() is None:
                try:started.wait(timeout=8)
                except sp.TimeoutExpired:
                    started.terminate()
                    try:started.wait(timeout=5)
                    except sp.TimeoutExpired:started.kill();started.wait()

def prepare(api,j,binding):
    q=quality(api,j);r=relink(j['source'],j['candidate'],j['verified']['rawAutoProfile']);return dict(binding=binding,quality=q,relink=r)
