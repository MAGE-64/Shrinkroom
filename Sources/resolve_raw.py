"""Use an installed, licensed DaVinci Resolve's documented -nogui and local MCP.
No copying binaries, no global configuration, no use of the user's running session.
"""
import json,os,select,signal,subprocess as sp,time,uuid
from pathlib import Path
from vault import require,local,regular
APP=Path('/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents')
RESOLVE=APP/'MacOS/Resolve'
MCP=APP/'Applications/ResolveMCP'

class Client:
    def __init__(self,log):
        self.p=sp.Popen([MCP],stdin=sp.PIPE,stdout=sp.PIPE,stderr=log,bufsize=0,start_new_session=True)
        self.buf=b'';self.i=0
        self.rpc('initialize',dict(protocolVersion='2024-11-05',capabilities={},clientInfo={'name':'shrinkroom-local-raw','version':'0.7.6'}),30)
        self._send(dict(jsonrpc='2.0',method='notifications/initialized',params={}))
    def _send(self,m):
        self.p.stdin.write((json.dumps(m,ensure_ascii=False)+'\n').encode());self.p.stdin.flush()
    def rpc(self,method,params,timeout=60):
        self.i+=1;seq=self.i
        self._send(dict(jsonrpc='2.0',id=seq,method=method,params=params))
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            if b'\n' in self.buf:
                line,self.buf=self.buf.split(b'\n',1)
                try:r=json.loads(line)
                except ValueError:continue
                if r.get('id')==seq:
                    require(not r.get('error'),str(r.get('error'))[:500]);return r['result']
            elif select.select([self.p.stdout],[],[],max(0,end-time.monotonic()))[0]:
                data=os.read(self.p.stdout.fileno(),65536);require(data,'Resolve MCP closed')
                self.buf+=data;require(len(self.buf)<8*1024**2,'Oversized Resolve response')
            else:break
        raise TimeoutError('Resolve scripting timeout')
    def call(self,name,args,timeout=60):
        r=self.rpc('tools/call',dict(name=name,arguments=args),timeout)
        require(not r.get('isError'),str(r.get('content'))[:500])
        return json.loads(r['content'][0]['text'])
    def script(self,code,timeout=45):
        r=self.call('run_script',dict(script=code,timeout=timeout),timeout+10)
        require('result' in r,str(r)[:500]);return r['result']
    def close(self):
        if self.p.poll() is None:
            self.p.terminate()
            try:self.p.wait(timeout=5)
            except sp.TimeoutExpired:self.p.kill();self.p.wait()

def running():
    result=sp.run(['/bin/ps','-axo','command='],capture_output=True,text=True,timeout=5,check=True)
    return any(row.strip()==str(RESOLVE) or row.strip().startswith(str(RESOLVE)+' ') for row in result.stdout.splitlines())

def develop(api,source,folder,profile):
    require(RESOLVE.is_file() and MCP.is_file(),'HOLD · 需要已安装的 DaVinci Resolve / Installed Resolve required')
    require(not running(),'HOLD · 请先退出正在使用的达芬奇 / Close the running Resolve instance first')
    name='Shrinkroom_RAW_'+uuid.uuid4().hex[:12]
    folder=Path(folder);folder.mkdir(mode=0o700,exist_ok=False)
    settings=dict(timelineResolutionWidth=str(profile['width']),timelineResolutionHeight=str(profile['height']),
                  timelineFrameRate=profile['resolveFps'],timelineDropFrameTimecode='1' if ';' in profile['timecode'] else '0',colorScienceMode='davinciYRGB')
    wide=dict(separateColorSpaceAndGamma='1',colorSpaceTimeline=profile['gamut'],colorSpaceTimelineGamma=profile['gamma'],videoDataLevels='Full')
    started=None;client=None;old=None
    with (folder/'resolve.log').open('xb') as log:
        try:
            started=sp.Popen([RESOLVE,'-nogui'],stdin=sp.DEVNULL,stdout=log,stderr=log,start_new_session=True)
            api.running=started
            # Allow startup before attaching to the owned process; no existing instance was present.
            time.sleep(5)
            require(started.poll() is None,'Resolve failed to launch headless')
            client=Client(log)
            deadline=time.monotonic()+45
            while time.monotonic()<deadline:
                require(started.poll() is None,'Resolve failed to launch')
                if client.call('get_resolve_status',{},15).get('running'):break
                time.sleep(0.5)
            else:raise TimeoutError('Resolve not ready')
            old=client.script("pm=resolve.GetProjectManager()\np=pm.GetCurrentProject()\ndb=pm.GetCurrentDatabase()\nresult={'name':p.GetName() if p else None,'busy':p.IsRenderingInProgress() if p else False,'database':db}")
            require(not old['busy'] and old.get('database',{}).get('DbType')=='Disk','HOLD · 必须是空闲的本地项目库 / Idle local Disk project library required')
            setup=f"""pm=resolve.GetProjectManager()
test=pm.CreateProject({name!r})
assert test and test.GetName()=={name!r}, 'isolated project creation failed'
settings={settings!r}
wide={wide!r}
applied={{k:test.SetSetting(k,v) for k,v in settings.items()}}
actual={{k:test.GetSetting(k) for k in settings}}
wide_applied={{k:test.SetSetting(k,v) for k,v in wide.items()}}
wide_actual={{k:test.GetSetting(k) for k in wide}}
assert all(applied.values()) and all(wide_applied.values()), str([actual,wide_actual])
assert all(wide_actual[k]==v for k,v in wide.items()), str(wide_actual)
pool=test.GetMediaPool()
clips=pool.ImportMedia([{str(source)!r}])
assert clips and len(clips)==1,'RAW import failed'
clip=clips[0]
props=clip.GetClipProperty()
assert props.get('Frames')=={str(profile['frames'])!r}
assert props.get('Resolution')=={str(profile['width'])+'x'+str(profile['height'])!r}
assert props.get('Start TC')=={profile['timecode']!r}
assert props.get('Input Gamma')=={profile['gamma']!r}
assert {profile['clipGamut']!r} in props.get('Input Color Space','')
tl=pool.CreateTimelineFromClips('Shrinkroom Export Only',clips)
assert tl and tl.SetStartTimecode({profile['timecode']!r})
assert tl.GetEndFrame()-tl.GetStartFrame()=={profile['frames']}
assert test.GetRenderCodecs('mov').get('Uncompressed RGB 10-bit')=='RGB10'
result={{'settings':actual,'wide':wide_actual,'sourceProperties':{{k:props.get(k) for k in ['Resolution','Frames','Start TC','Input Color Space','Input Gamma','Bit Depth','Data Level']}},'timelineFrames':tl.GetEndFrame()-tl.GetStartFrame()}}"""
            proof=client.script(setup)
            require(proof['settings']['colorScienceMode']=='davinciYRGB' and proof['wide']==wide,'Unexpected color settings')
            out=folder/source.with_suffix('.mov').name
            options=dict(SelectAllFrames=True,TargetDir=str(folder),CustomName=source.stem,ExportVideo=True,ExportAudio=bool(profile.get('bridgeAudio')),ColorSpaceTag=profile['gamut'],GammaTag=profile['gamma'],FormatWidth=profile['width'],FormatHeight=profile['height'])
            if profile.get('bridgeAudio'):
                options.update(AudioCodec='pcm',AudioBitDepth=profile.get('audioBits',24),AudioSampleRate=profile.get('audioRate',48000))
            job=client.script(f"""assert project.GetName()=={name!r}
assert project.SetCurrentRenderFormatAndCodec('mov','RGB10')
assert project.SetCurrentRenderMode(1)
settings={{k:project.SetRenderSettings({{k:v}}) for k,v in {options!r}.items()}}
assert all(settings.values()), str(settings)
job=project.AddRenderJob()
assert job and project.StartRendering([job],False)
result=job""")
            while True:
                require(started.poll() is None,'Resolve exited during render')
                status=client.script(f"assert project.GetName()=={name!r}\nresult={{'busy':project.IsRenderingInProgress(),'status':project.GetRenderJobStatus({job!r})}}",20)
                api.send(progress=min(0.45,0.45*float(status['status'].get('CompletionPercentage',0))/100))
                if not status['busy']:break
                time.sleep(0.7)
            require(status['status'].get('JobStatus')=='Complete','RAW development failed')
            regular(out)
            proof.update(project=name,headless=True,codec='r210',renderStatus=status['status'],renderSettings=options)
            return out,proof
        finally:
            if client:
                try:
                    if old and started and started.poll() is None:
                        client.script(f"pm=resolve.GetProjectManager()\np=pm.GetCurrentProject()\nresult=bool(pm.LoadProject({old.get('name')!r})) if p and p.GetName()=={name!r} and not p.IsRenderingInProgress() and {bool(old.get('name'))!r} else False",10)
                    if started and started.poll() is None:client.script("result=resolve.Quit()",10)
                except Exception:pass
                client.close()
            if started and started.poll() is None:
                try:started.wait(timeout=8)
                except sp.TimeoutExpired:
                    started.terminate()
                    try:started.wait(timeout=5)
                    except sp.TimeoutExpired:started.kill();started.wait()
            api.running=None

def probe(api,source,log_path):
    """Metadata discovery for vendor-listed video RAW; import-only, no render.
    Caller treats metadata as Resolve's reported capability, not independent camera proof.
    """
    require(RESOLVE.is_file() and MCP.is_file(),'Installed Resolve required')
    require(not running(),'HOLD · 请先退出正在使用的达芬奇 / Close the running Resolve instance first')
    name='Shrinkroom_RAW_Probe_'+uuid.uuid4().hex[:12];started=None;client=None;old=None
    with Path(log_path).open('xb') as log:
        try:
            started=sp.Popen([RESOLVE,'-nogui'],stdin=sp.DEVNULL,stdout=log,stderr=log,start_new_session=True);api.running=started
            time.sleep(5);require(started.poll() is None,'Resolve failed to launch')
            client=Client(log)
            deadline=time.monotonic()+45
            while time.monotonic()<deadline:
                require(started.poll() is None,'Resolve exited')
                if client.call('get_resolve_status',{},15).get('running'):break
                time.sleep(0.5)
            else:raise TimeoutError('Resolve not ready')
            old=client.script("pm=resolve.GetProjectManager()\np=pm.GetCurrentProject()\nresult={'name':p.GetName() if p else None,'busy':p.IsRenderingInProgress() if p else False,'database':pm.GetCurrentDatabase()}")
            require(not old['busy'] and old.get('database',{}).get('DbType')=='Disk','Idle local Disk project library required')
            code=f"""pm=resolve.GetProjectManager()
test=pm.CreateProject({name!r})
assert test and test.GetName()=={name!r}
clips=test.GetMediaPool().ImportMedia([{str(source)!r}])
assert clips and len(clips)==1,'Resolve did not import this RAW clip'
props=clips[0].GetClipProperty()
result={{k:props.get(k) for k in ['Resolution','Frames','FPS','Start TC','Input Color Space','Input Gamma','Bit Depth','Audio Ch','Audio Bit Depth','Audio Sample Rate','Camera Manufacturer','Camera Type','Camera Format','Codec','Video Codec','Format','Media Type','File Path']}}"""
            return client.script(code)
        finally:
            if client:
                try:
                    if old and started and started.poll() is None:
                        client.script(f"pm=resolve.GetProjectManager()\np=pm.GetCurrentProject()\nresult=bool(pm.LoadProject({old.get('name')!r})) if p and p.GetName()=={name!r} and not p.IsRenderingInProgress() and {bool(old.get('name'))!r} else False",10)
                    if started and started.poll() is None:client.script("result=resolve.Quit()",10)
                except Exception:pass
                client.close()
            if started and started.poll() is None:
                try:started.wait(timeout=8)
                except sp.TimeoutExpired:
                    started.terminate()
                    try:started.wait(timeout=5)
                    except sp.TimeoutExpired:started.kill();started.wait()
            api.running=None
