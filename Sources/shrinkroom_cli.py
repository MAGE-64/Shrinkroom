"""Shrinkroom headless archival encoding. Explicit local scopes; no original mutation commands."""
import sys
sys.dont_write_bytecode = True  # runtime bundle stays immutable
import argparse,fcntl,hashlib,json,math,os,signal,subprocess,sys,time,stat
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mcp_server import canonical,movie,raw_movie,require
from vault import regular,local
import sidecar,travel
from source_codec_policy import cli_target
from vault import identity,write,stamp,syncdir
from runtime_paths import PYTHON
PY=str(PYTHON);ENGINE=Path(__file__).with_name('engine.py')

def invoke(profile,q,progress=False):
    p=subprocess.Popen([PY,'-IB',str(ENGINE),str(profile)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
    result=None;error=None
    try:
        p.stdin.write(json.dumps(q));p.stdin.close()
        for line in p.stdout:
            event=json.loads(line)
            if progress:print(line.rstrip(),flush=True)
            if 'result' in event:result=event['result']
            if 'error' in event:error=event['error']
        code=p.wait()
        if error:raise ValueError(error)
        require(code==0 and result is not None,'Engine did not return a result')
        return result
    finally:
        if p.poll() is None:
            p.terminate()
            try:p.wait(timeout=15)
            except subprocess.TimeoutExpired:p.kill();p.wait()

def candidate_dir(name):return name.startswith('Archive-') or name.endswith('_缩印候选') or name.lower().endswith('_pendingreview')
def entries(root):
    for d,dirs,files in os.walk(root,followlinks=False):
        dirs[:]=sorted(n for n in dirs if not n.startswith('.') and not candidate_dir(n) and not (Path(d)/n).is_symlink())
        for fname in sorted(files):
            p=Path(d)/fname
            if fname.startswith('.') or p.suffix.lower() not in ('.mov','.mp4','.osv'):continue
            try:yield Path(movie(root,str(p.relative_to(root))))
            except (ValueError,OSError):continue

def fingerprint(p):
    files=[p]
    if p.suffix.lower()=='.osv':
        pair=sidecar.locate(p)
        if pair:files.append(pair)
    else:files+=sidecar.locate_xml(p)+sidecar.locate_cpf(p)
    return tuple((str(x),*regular(x)) for x in files)

def preset_for(m,p,policy,rate,allow_special):
    osv=p.suffix.lower()=='.osv';src=m['sourceCodec']
    codec,pixel=('hevc','') if osv else cli_target(src,m.get('pixel'),policy)
    area=m['width']*m['height'];hd=1920*1080;uhd=3840*2160
    if osv:default=40
    elif area>hd*1.25 and m['fps'] in (100,120000/1001,120):default=120*area/uhd
    elif area<=hd*1.25 and m['fps'] in (240000/1001,240):
        standard=30*math.sqrt(area/hd) if area<=hd else 30+20*(area-hd)/(uhd-hd)
        default=120*standard/30
    elif area<=hd*1.25 and m['fps'] in (50,60000/1001,60):
        standard=30*math.sqrt(area/hd) if area<=hd else 30+20*(area-hd)/(uhd-hd)
        default=40*standard/30
    elif m['fps']>30.01:default=80*area/uhd
    elif area<=hd:default=30*math.sqrt(area/hd)
    elif area<=uhd:default=30+20*(area-hd)/(uhd-hd)
    else:default=50*area/uhd
    return dict(name='CLI '+policy,codec=codec,mode='ABR',pixel=pixel,container='',size='',fps='',rate=rate if rate is not None else max(1,round(default,1)),quality=65,gop=0,speed=False,custom=allow_special)

def product_status(profile,p):
    for j in invoke(profile,{'op':'list'}):
        if j.get('source')==str(p):
            if j.get('state') in ('ready','restored') and list(j.get('old',[]))[:4]==regular(p) and Path(j['candidate']).is_file() and list(j.get('new',[]))[:4]==regular(Path(j['candidate'])):
                sidecar.check(j,'dedup')
                require(stamp(p)==j['old'] and stamp(local(j['candidate']))==j['new'],'HOLD · binding changed')
                return 'already-complete'
            return 'existing-record-review-required'
    return None

def do_encode(profile,p,out,args):
    travel.stable(args.rootPath,out,args.binding)
    require(not args.ac_only or travel.ac_power(),'HOLD · AC required')
    existing=product_status(profile,p)
    if existing:print(json.dumps({'status':existing,'path':str(p)},ensure_ascii=False),flush=True);return
    media=invoke(profile,{'op':'inspect','path':str(p)})
    preset=preset_for(media,p,args.codec,args.rate,args.allow_special)
    travel.stable(args.rootPath,out,args.binding)
    if args.op=='watch':
        require(fingerprint(p)==args.guard,'HOLD · Inputs changed during probe')
    invoke(profile,{'binding':media['binding'],'acOnly':args.ac_only,'op':'encode','path':str(p),'output':str(out),'preset':preset,'codecPolicy':args.codec,'queueName':'CLI'},True)

def monitor(profile,root,out,args):
    seen={};finished=set();checkpoint=profile/'watch-pending.json'
    if not args.include_existing:finished.update(entries(root))
    prior=None
    if os.path.lexists(checkpoint):
        regular(local(checkpoint))
        pending=json.loads(checkpoint.read_text())
        prior=Path(movie(root,pending['path']))
        if product_status(profile,prior)=='already-complete':
            finished.add(prior);checkpoint.unlink();syncdir(profile)
        else:
            require(args.resume,'HOLD · Interrupted watch job. Inspect the partial output before choosing --resume.')
            require(pending['codec']==args.codec and pending['rate']==args.rate and pending['allow']==args.allow_special
                    and pending['stamp']==[list(x) for x in fingerprint(prior)],'HOLD · Interrupted source or settings changed')
            finished.discard(prior)
            seen[prior]=(fingerprint(prior),time.monotonic())
    print(json.dumps({'status':'watching','source':str(root),'output':str(out),'stable_seconds':args.stable},ensure_ascii=False),flush=True)
    paused=False
    while True:
        if args.parent and os.getppid()!=args.parent:return
        travel.stable(root,out,args.binding)
        if args.ac_only and not travel.ac_power():
            if not paused:print('{"status":"waiting-for-AC"}',flush=True)
            paused=True;seen.clear()
            if args.once:return
            time.sleep(5);continue
        if paused:print('{"status":"watching"}',flush=True);paused=False
        current=set()
        for p in entries(root):
            if args.parent and os.getppid()!=args.parent:return
            if p in finished or (prior and prior not in finished and p!=prior):continue
            current.add(p)
            try:
                fp=fingerprint(p);prev=seen.get(p);now=time.monotonic()
                if prev is None or fp!=prev[0]:seen[p]=(fp,now);continue
                if now-prev[1]<args.stable:continue
                if fingerprint(p)!=fp:seen.pop(p,None);continue
                travel.stable(root,out,args.binding)
                if args.ac_only and not travel.ac_power():break
                write(checkpoint,dict(path=str(p.relative_to(root)),stamp=fp,codec=args.codec,rate=args.rate,allow=args.allow_special))
                args.guard=fp
                try:do_encode(profile,p,out,args)
                except ValueError as e:
                    if any(key in str(e) for key in ('HOLD','low bitrate','Unsupported','unsupported','Private box','Private or HDR')):
                        travel.stable(root,out,args.binding)
                        print(json.dumps(dict(status='held',path=str(p),error=str(e)),ensure_ascii=False),flush=True)
                    else:raise
                finished.add(p)
                checkpoint.unlink();syncdir(profile)
            except (ValueError,OSError) as e:
                print(json.dumps({'status':'held','path':str(p),'error':str(e)},ensure_ascii=False),flush=True)
                if checkpoint.exists():raise
                finished.add(p)
        seen={p:fp for p,fp in seen.items() if p in current and p not in finished}
        if args.once:return
        time.sleep(5)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',required=True);ap.add_argument('--output',required=True)
    ap.add_argument('--codec',choices=['preserve','hevc','h264'],default='preserve');ap.add_argument('--rate',type=float);ap.add_argument('--allow-special',action='store_true')
    ap.add_argument('--ac-only',action='store_true')
    subs=ap.add_subparsers(dest='op',required=True);p=subs.add_parser('inspect');p.add_argument('path');p=subs.add_parser('encode');p.add_argument('path');subs.add_parser('list');p=subs.add_parser('raw');p.add_argument('path');p.add_argument('--raw-codec',choices=['lt','hevc'],default='lt');p.add_argument('--bitrate',type=float);p=subs.add_parser('watch');p.add_argument('--resume',action='store_true');p.add_argument('--parent',type=int,help=argparse.SUPPRESS);p.add_argument('--include-existing',action='store_true');p.add_argument('--stable',type=int,default=60);p.add_argument('--once',action='store_true',help='Read one scan only; never start unstable files')
    args=ap.parse_args();require(args.rate is None or math.isfinite(args.rate) and args.rate>0,'Positive finite bitrate only')
    root,out=canonical(args.root),canonical(args.output);require(not root.is_relative_to(out) and not out.is_relative_to(root),'Disjoint input/output required')
    require(not any(root.samefile(x) for x in (out,*out.parents)) and not any(out.samefile(x) for x in root.parents),'Overlapping directories')
    args.rootPath=root;args.binding=(identity(root),identity(out))
    profile=out/('.ArchiveStudio-SR071Internal-'+hashlib.sha256(os.fsencode(root)).hexdigest()[:24]);profile.mkdir(mode=0o700,exist_ok=True)
    require(profile.resolve()==profile and profile.stat().st_uid==os.getuid() and not profile.stat().st_mode&0o077,'Private workspace required')
    lock=os.open(profile/'owner.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        require(stat.S_ISREG(os.fstat(lock).st_mode) and os.fstat(lock).st_nlink==1,'Invalid lock')
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.op=='list':print(json.dumps(invoke(profile,{'op':'list'}),ensure_ascii=False,indent=2))
        elif args.op=='inspect':print(json.dumps(invoke(profile,{'op':'inspect','path':movie(root,args.path)}),ensure_ascii=False,indent=2))
        elif args.op=='encode':do_encode(profile,Path(movie(root,args.path)),out,args)
        elif args.op=='raw':
            travel.stable(root,out,args.binding);require(not args.ac_only or travel.ac_power(),'HOLD · AC required')
            src=Path(raw_movie(root,args.path));existing=product_status(profile,src)
            if existing: print(json.dumps({'status':existing,'path':str(src)},ensure_ascii=False))
            else:
                require(args.raw_codec=='lt' or args.bitrate is not None and math.isfinite(args.bitrate) and 20<=args.bitrate<=1000,'Explicit HEVC bitrate required')
                invoke(profile,dict(op='rawAuto',path=str(src),output=str(out),codec=args.raw_codec,bitrate=args.bitrate),True)

        else:require(30<=args.stable<=3600,'Watch stability must be 30–3600 seconds');monitor(profile,root,out,args)
    finally:os.close(lock)
if __name__=='__main__':
    os.umask(0o077)
    signal.signal(signal.SIGTERM,lambda *_:sys.exit(143))
    try:main()
    except KeyboardInterrupt:print('Stopped; originals retained',file=sys.stderr);sys.exit(130)
    except (ValueError,OSError) as e:print(str(e),file=sys.stderr);sys.exit(1)
