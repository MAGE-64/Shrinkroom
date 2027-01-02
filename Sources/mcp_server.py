"""Local MCP stdio adapter. The sole queue owner is the visible Shrinkroom instance."""
import sys
sys.dont_write_bytecode = True  # runtime bundle stays immutable
import argparse,fcntl,hashlib,json,os,re,selectors,stat,subprocess,sys,time,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from vault import local
VERSION='0.7.11'
PROTOCOLS=('2025-11-25','2025-06-18','2025-03-26','2024-11-05')
PATH={'type':'string','description':'Relative MOV, MP4 or OSV within the configured input directory.'}
ID={'type':'string','description':'Exact queue job ID from queue_status.'}
DEFS={}
def define(name,description,props=None,required=(),readonly=True):
    DEFS[name]=dict(name=name,description=description,inputSchema=dict(type='object',
        properties=props or {},required=list(required),additionalProperties=False),
        annotations=dict(readOnlyHint=readonly,destructiveHint=False,openWorldHint=False))
define('capabilities','Read version, hardware trial results, configured limits and readiness.')
define('list_presets','List the presets and IDs used by the current Shrinkroom window.')
define('list_queues','List distinct work queues and their current/active selection.')
define('queue_create','Create and select a named independent queue.',{'name':{'type':'string'}},['name'],False)
define('queue_select','Select a queue without starting or redoing work.',{'id':ID},['id'],False)
define('inspect_media','Probe one authorized local movie, including its companion status.',{'path':PATH},['path'])
define('queue_add','Add one movie while paused, using an existing preset ID or automatic selection. LRF, XML and CPF companions are implicit.',
       {'path':PATH,'preset_id':{'type':'string'}},['path'],False)
define('queue_status','Read the shared live queue, progress, encoding speed and current stage.')
define('queue_start','Start or resume waiting jobs in this workspace. Never seals or deletes.',readonly=False)
define('queue_pause','Pause after the current job.',readonly=False)
define('queue_cancel','Cancel exactly the active job and pause later work. Source is untouched.',{'id':ID},['id'],False)
define('queue_retry','Return a failed or cancelled job to the paused queue.',{'id':ID},['id'],False)
define('products','Read registered candidates, companions and review states.')
define('raw_export_start','Start export-only RAW wide-gamut Log processing via native or installed headless Resolve. No original replacement.',{'path':{'type':'string','description':'Relative vendor-listed video RAW file within the configured input root.'},'codec':{'type':'string','enum':['lt','hevc']},'bitrate':{'type':'string','description':'Required Mbps for HEVC, 20–1000.'}},['path','codec'],False)
define('raw_status','Read RAW export progress and its latest local result.')
define('raw_cancel','Stop the currently running RAW export; source remains untouched.',readonly=False)
define('job_log','Latest local event log for this workspace. No arbitrary log paths.')
define('transaction_plan','Read-only transaction plan. Manual confirmation in Products is always required.',
       {'product_id':{'type':'string'},'action':{'type':'string','enum':['seal','restore','purge']}},['product_id','action'])

def require(ok,why):
    if not ok:raise ValueError(why)
def canonical(s):
    p=Path(s)
    require(p.is_absolute() and p.is_dir() and p.resolve(strict=True)==p and len(p.parts)>2
            and p!=Path.home() and not Path.home().is_relative_to(p),'Choose a narrow real directory')
    return local(p)
def movie(root,s):
    require(s and not s.startswith('/') and not any(t in ('','.','..') or t.startswith('.') for t in s.split('/'))
            and not any(ord(c)<32 for c in s),'Expected relative path without hidden components')
    p=root/s
    require(p.suffix.lower() in ('.mov','.mp4','.osv') and p.resolve(strict=True)==p and
            p.is_file() and p.stat().st_nlink==1 and p.stat().st_dev==root.stat().st_dev,'Not a permitted local movie')
    with p.open('rb') as f:require(f.read(8)[4:8] in [b'ftyp',b'wide',b'moov',b'mdat',b'free'],'Not ISO BMFF / QuickTime')
    return str(p)

def raw_movie(root,s):
    require(s and not s.startswith('/') and not any(t in ('','.','..') or t.startswith('.') for t in s.split('/')) and not any(ord(c)<32 for c in s),'Expected a relative RAW clip')
    p=root/s
    from raw_catalog import SINGLE
    require(p.suffix.lower().lstrip('.') in SINGLE and p.resolve(strict=True)==p and p.is_file() and p.stat().st_nlink==1 and p.stat().st_dev==root.stat().st_dev,'Not a scoped RAW candidate')
    return str(local(p))

class GUI:
    def __init__(self,root,output,review):
        self.root=root
        require(not root.is_relative_to(output) and not output.is_relative_to(root),'Input and output must be disjoint')
        require(not any(root.samefile(p) for p in (output,*output.parents)) and not any(output.samefile(p) for p in root.parents),'Overlapping directories')
        pid=hashlib.sha256(os.fsencode(root)).hexdigest()[:24]
        profile=output/('.ArchiveStudio-SR071Internal-'+pid)
        profile.mkdir(mode=0o700,exist_ok=True)
        require(profile.resolve()==profile and profile.stat().st_uid==os.getuid() and not profile.stat().st_mode&0o077,'Private workspace required')
        for item in ('owner.lock','Library.json','Products','History.log'):
            f=profile/item
            require(not f.is_symlink() and (not f.is_file() or f.stat().st_nlink==1),'Unsafe workspace entry')
        lock=os.open(profile/'owner.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        self.lock=lock
        executable=Path(__file__).resolve().parents[1]/'MacOS'/'ArchiveStudio'
        env=dict(HOME=str(Path.home()),PATH='/usr/bin:/bin:/usr/sbin:/sbin',LANG='en_US.UTF-8',
                 ARCHIVE_SCOPE=str(root),ARCHIVE_OUT=str(output),ARCHIVE_PROFILE=str(profile))
        self.app=subprocess.Popen([executable,'--mcp-review' if review else '--mcp-worker'],
            stdin=subprocess.DEVNULL if review else subprocess.PIPE,stdout=subprocess.DEVNULL if review else subprocess.PIPE,
            stderr=subprocess.DEVNULL,env=env,pass_fds=(lock,),bufsize=0)
        self.blocked=False
        self.buffer=b''
    def call(self,name,args):
        require(not self.blocked and self.app.poll() is None,'Workspace disconnected. Inspect state before reconnecting.')
        if 'path' in args:args=dict(args,path=(raw_movie if name=='raw_export_start' else movie)(self.root,args['path']))
        tag=uuid.uuid4().hex
        body=json.dumps(dict(tool=name,args=args,tag=tag),ensure_ascii=False).encode()+b'\n'
        self.blocked=True
        with memoryview(body) as view:
            written=0
            while written<len(view):
                n=self.app.stdin.write(view[written:])
                if not n:raise RuntimeError('Pipe closed')
                written+=n
        limit=time.monotonic()+65
        with selectors.DefaultSelector() as sel:
            sel.register(self.app.stdout,selectors.EVENT_READ)
            while time.monotonic()<limit:
                if b'\n' not in self.buffer:
                    if not sel.select(max(0,limit-time.monotonic())):break
                    chunk=os.read(self.app.stdout.fileno(),65536)
                    if not chunk:break
                    self.buffer+=chunk
                    if len(self.buffer)>32*1024**2:break
                    continue
                line,self.buffer=self.buffer.split(b'\n',1)
                if not line.startswith(b'ARCHIVE_RESULT '):continue
                r=json.loads(line[15:])
                if r.get('tag')!=tag:continue
                self.blocked=False
                if 'error' in r:raise ValueError(r['error'])
                return r['value']
        raise ValueError('Worker timed out or closed. Outcome unknown. Check the window and history before retrying.')

def send(x):
    print(json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':')),flush=True)
def serve(gui):
    state=0
    for raw in sys.stdin.buffer:
        try:msg=json.loads(raw)
        except (UnicodeError,ValueError):
            send(dict(jsonrpc='2.0',id=None,error=dict(code=-32700,message='Parse error')));continue
        if not isinstance(msg,dict) or msg.get('jsonrpc')!='2.0' or not isinstance(msg.get('method'),str):
            if isinstance(msg,dict) and ('result' in msg or 'error' in msg):continue
            send(dict(jsonrpc='2.0',id=None,error=dict(code=-32600,message='Invalid request')));continue
        method=msg['method'];params=msg.get('params',{})
        if 'id' not in msg:
            if method=='notifications/initialized' and state==1:state=2
            continue
        answer=dict(jsonrpc='2.0',id=msg['id'])
        try:
            require(isinstance(params,dict),'Invalid params')
            if method=='initialize':
                require(state==0,'Already initialized')
                v=params.get('protocolVersion')
                require(isinstance(v,str),'Missing protocolVersion')
                answer['result']=dict(protocolVersion=v if v in PROTOCOLS else PROTOCOLS[0],capabilities={'tools':{'listChanged':False}},
                    serverInfo=dict(name='shrinkroom',version=VERSION),instructions='Local scoped queue. Review and all original-file operations require manual GUI confirmation.')
                state=1
            elif method=='ping':answer['result']={}
            elif state!=2:answer['error']=dict(code=-32002,message='Not initialized')
            elif method=='tools/list':answer['result']={'tools':list(DEFS.values())}
            elif method=='tools/call':
                name=params.get('name')
                require(isinstance(name,str) and name in DEFS,'Unknown tool')
                args=params.get('arguments',{})
                schema=DEFS[name]['inputSchema']
                require(isinstance(args,dict) and set(schema['required'])<=set(args)<=set(schema['properties']),'Invalid arguments')
                for key,value in args.items():
                    require(isinstance(value,str) and 0<len(value)<=4096 and value in schema['properties'][key].get('enum',[value]),'Invalid parameter')
                try:
                    obj=gui.call(name,args)
                    text=json.dumps(obj,ensure_ascii=False,allow_nan=False)
                    error=False
                except ValueError as exc:text=str(exc);error=True
                except (OSError,RuntimeError):text='Input unavailable, unauthorized, or workspace closed.';error=True
                answer['result']=dict(content=[dict(type='text',text=text)],isError=error)
            else:answer['error']=dict(code=-32601,message='Method not found')
        except ValueError as e:answer['error']=dict(code=-32602,message=str(e))
        send(answer)

if __name__=='__main__':
    os.umask(0o077)
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',required=True)
    ap.add_argument('--output',required=True)
    ap.add_argument('--review',action='store_true')
    args=ap.parse_args()
    try:
        gui=GUI(canonical(args.root),canonical(args.output),args.review)
        if args.review:sys.exit(gui.app.wait())
        try:serve(gui)
        finally:gui.app.stdin.close()
    except BlockingIOError:sys.exit('This workspace already has an active owner')
    except (ValueError,OSError) as e:sys.exit('Cannot open scoped workspace: '+str(e))
