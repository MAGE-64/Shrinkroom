"""Explicit RAW -> MOV archival transaction. Never called by ordinary seal/purge.
RAW remains at original name or private backup until distinct post-verification purge.
"""
import ctypes,fcntl,hashlib,json,os,shutil,stat,time,unicodedata,uuid
from pathlib import Path
from contextlib import contextmanager
from vault import local,regular,stamp,identity,write,syncdir,require,lib,transaction_capability
import sidecar
POLICY='RAW_ARCHIVE_V1'
RAW_STATES={'raw-prepared','raw-backup-intent','raw-install-intent','raw-sealed','raw-verified','raw-restore-intent','raw-restore-source-intent','raw-restored','raw-purge-intent','raw-retired'}

def eligible(j):
    p=j.get('verified') or {};prof=p.get('rawAutoProfile') or {};s,c=map(Path,(j.get('source',''),j.get('candidate','')))
    # Narrow initially: two qualified single-file Resolve-backed source profiles, independent native PCM proof.
    return bool(p.get('rawAuto') and p.get('exportOnly') and p.get('rawCodec')=='lt' and prof.get('backend')=='resolve' and
                prof.get('kind') in ('canon_crm','sony_xocn_xt') and not prof.get('bridgeAudio') and prof.get('sourceAudio',True) and
                p.get('sourcePCM') is not None and p.get('videoAxis') and p.get('timecode') and p.get('privateEvidence') and
                {'canon_crm':'.crm','sony_xocn_xt':'.mxf'}.get(prof.get('kind'))==s.suffix.lower() and c.suffix=='.mov' and s.stem==c.stem and s.parent!=c.parent)

def norm(n):return unicodedata.normalize('NFC',n).casefold()
def absent(p):
    return not os.path.lexists(p) and not any(norm(v.name)==norm(p.name) for v in p.parent.iterdir())
def match(p,b):
    return os.path.lexists(p) and stamp(local(p))==b

def fsid(fd):
    x=os.fstat(fd);return [x.st_dev,x.st_ino]

def move(a,b,aid,bid):
    # Pin both directories; Darwin RENAME_EXCL refuses any existing destination.
    x=os.open(a.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);y=os.open(b.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        require(fsid(x)==aid and fsid(y)==bid and identity(a.parent)==aid and identity(b.parent)==bid and absent(b),'HOLD · directory or destination changed')
        if lib.renameatx_np(x,os.fsencode(a.name),y,os.fsencode(b.name),4):raise OSError(ctypes.get_errno(),'Exclusive RAW move failed')
        os.fsync(x);os.fsync(y)
    finally:os.close(x);os.close(y)

@contextmanager
def parent_lock(src):
    # One lock shared by all cooperating profiles on this source directory.
    path=src.parent/'.Shrinkroom-RAW-Archive.lock';fd=os.open(path,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        s=os.fstat(fd);require(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_uid==os.getuid() and not s.st_mode&0o077,'Unsafe RAW archive lock')
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);yield
    finally:os.close(fd)

def verify_export(api,j,source=None):
    require(eligible(j),'HOLD · RAW archive format/backend not qualified')
    import raw_auto
    src=Path(source or j['source']);c=Path(j['candidate']);require(stamp(local(src))==j['old'] and stamp(local(c))==j['new'],'HOLD · RAW or candidate changed')
    sidecar.check(j,'register');sd=api.info(src);od=api.info(c)
    # Backup path for post-install proof is same filename, but Sony qualification relies on independent XML in original dir.
    # For that reason post-install technical verification checks original proof/hashes and only full raw review before seal.
    raw_auto.review(api,src,c,sd,od,j['verified'])
    proof=Path(c.parent/'RAW-evidence.json');data=json.loads(proof.read_text());require(data.get('sourceSHA256')==j['old'][-1] and data.get('candidateSHA256')==j['new'][-1] and data['proof']==j['verified'],'HOLD · RAW receipt mismatch')
    return stamp(proof)

def proof_binding(j):
    c=Path(j['candidate']);return {'policy':POLICY,'productID':j['id'],'sourceSHA256':j['old'][-1],'candidateSHA256':j['new'][-1],'source':j['source'],'candidate':j['candidate'],'rawEvidence':stamp(c.parent/'RAW-evidence.json')}

def check_ready_proof(j):
    p=j.get('rawArchiveProof') or {};require(p.get('binding')==proof_binding(j),'HOLD · missing/stale RAW archival evidence')
    require(p.get('quality',{}).get('status')=='PASS' and p.get('relink',{}).get('status')=='PASS' and p.get('relink',{}).get('actualPath')==j['candidate'],'HOLD · real quality and isolated Resolve relink required')
    # Bind exact receipt, not a caller-supplied boolean or acknowledgement.
    f=Path(j['candidate']).parent/'RAW-archive-preflight.json';require(stamp(local(f))==p['receipt'] and json.loads(f.read_text())=={k:v for k,v in p.items() if k!='receipt'},'HOLD · preflight receipt changed')

def paths(j):
    src=Path(j['source']);c=Path(j['candidate']);a=j['rawArchive'];target=src.with_suffix('.mov');folder=Path(a['folder'])
    require(str(target)==a['target'] and a['folder']==str(src.parent/('.ArchiveVault-RAW-'+j['id'])) and identity(src.parent)==j['parent'] and identity(folder)==a['folderID'],'HOLD · RAW path identity changed')
    require(folder.stat().st_uid==os.getuid() and not folder.stat().st_mode&0o077,'HOLD · unprotected RAW vault')
    b=folder/src.name;stage=folder/'staged.mov';retained=folder/'restored-result.mov';require(str(b)==j['backup'] and c!=target and c!=src,'RAW path mismatch')
    originals=(j['verified'].get('xml') or {}).get('source',[])
    require({(x['path'],tuple(x['stamp'])) for x in originals}=={(x['original'],tuple(x['originalStamp'])) for x in a.get('backupSidecars',[])},'HOLD · incomplete protected RAW XML mapping')
    for item in a.get('backupSidecars',[]):
        origin=Path(item['original']);copy=Path(item['copy']);require(origin.parent==src.parent and copy.parent==folder and origin.name==copy.name and copy.suffix.lower()=='.xml' and match(origin,item['originalStamp']) and match(copy,item['copyStamp']) and item['originalStamp'][-1]==item['copyStamp'][-1],'HOLD · protected RAW XML changed')
    return src,c,target,folder,b,stage,retained

def save(v,j,state):return v.save(j,state)

def recover(v,j):
    state=j['state'];
    if state not in RAW_STATES:return j
    s,c,t,f,b,p,r=paths(j);old=j['old'];st=j['rawArchive']['stage'];sid=j['parent'];fid=j['rawArchive']['folderID']
    require(match(c,j['new']),'HOLD · independent RAW export changed');sidecar.check(j,'restore')
    has=lambda x:os.path.lexists(x)
    # Purge is NEVER retried automatically. Only recognize an already-completed unlink.
    if state=='raw-purge-intent':
        require(match(t,st) and not has(s) and not has(p) and not has(r),'HOLD · RAW purge conflict')
        if not has(b):j['retiredLogicalBytes']=old[2];return save(v,j,'raw-retired')
        require(match(b,old),'HOLD · RAW backup changed');return save(v,j,'raw-verified')
    if state=='raw-retired':require(not has(s) and not has(b) and match(t,st),'HOLD · retired layout changed');return j
    if state in ('raw-sealed','raw-verified'):
        require(not has(s) and match(b,old) and match(t,st) and not has(p) and not has(r),'HOLD · installed RAW layout changed');return j
    if state in ('raw-restore-intent','raw-restore-source-intent'):
        if match(t,st) and match(b,old) and absent(s) and absent(r):return save(v,j,'raw-sealed')
        if absent(t) and match(r,st) and match(b,old) and absent(s):move(b,s,fid,sid)
        if absent(t) and match(r,st) and match(s,old) and absent(b):return save(v,j,'raw-restored')
        raise ValueError('HOLD · RAW restore recovery conflict, retained')
    if state=='raw-restored':require(match(s,old) and absent(t) and absent(b) and match(r,st),'HOLD · restored RAW changed');return j
    if state in ('raw-prepared','raw-backup-intent','raw-install-intent'):
        if match(s,old) and absent(b) and absent(t) and match(p,st):return save(v,j,'raw-prepared')
        if absent(s) and match(b,old) and absent(t) and match(p,st):move(b,s,fid,sid);return save(v,j,'raw-prepared')
        if absent(s) and match(b,old) and match(t,st) and absent(p):return save(v,j,'raw-sealed')
    raise ValueError('HOLD · RAW transaction uncertain; both retained')

def stage_copy(c,p):
    with c.open('rb') as src,p.open('xb') as dest:
        shutil.copyfileobj(src,dest,4*1024**2);dest.flush();fcntl.fcntl(dest,51)
    syncdir(p.parent)

def act(api,v,key,op,confirmation):
    require(confirmation==op+':'+key,'Explicit RAW archival confirmation required')
    with v.lock():
        j=json.loads(v.path(key).read_text());require(j['id']==key and eligible(j),'HOLD · RAW eligibility missing')
        src=Path(j['source']);c=Path(j['candidate']);t=src.with_suffix('.mov')
        with parent_lock(src):
            j=recover(v,j)
            if op=='rawArchivePrepare':
                require(j['state']=='ready','HOLD · prepare only unsealed RAW')
                binding=proof_binding(j);verify_export(api,j)
                # Local machine evidence only; no caller-provided proof fields.
                from raw_archive_evidence import prepare
                q=prepare(api,j,binding);require(q.get('quality',{}).get('status')=='PASS' and q.get('relink',{}).get('status')=='PASS','HOLD · quality or isolated relink failed')
                verify_export(api,j);require(proof_binding(j)==binding,'HOLD · RAW evidence changed')
                f=c.parent/'RAW-archive-preflight.json';require(absent(f),'HOLD · existing proof needs review');write(f,q);j['rawArchiveProof']={**q,'receipt':stamp(f)};return save(v,j,'ready')
            if op=='rawArchiveSeal':
                transaction_capability(src.parent,'exclusive')
                require(j['state'] in ('ready','raw-prepared'),'HOLD · RAW archive state conflict');check_ready_proof(j);verify_export(api,j)
                require(absent(t),'HOLD · MOV target already exists, no overwrite')
                if j['state']=='ready':
                    f=src.parent/('.ArchiveVault-RAW-'+key);require(absent(f),'HOLD · existing transaction folder');f.mkdir(mode=0o700);syncdir(src.parent);p=f/'staged.mov';b=f/src.name
                    stage_copy(c,p);s1=stamp(p);require(s1[-1]==j['new'][-1] and s1[0]==j['old'][0] and match(src,j['old']) and match(c,j['new']),'HOLD · staged copy mismatch')
                    protected=[]
                    for row in (j['verified'].get('xml') or {}).get('source',[]):
                        original=Path(row['path']);dest=f/original.name
                        require(original.parent==src.parent and original.suffix.lower()=='.xml' and match(original,row['stamp']) and absent(dest),'HOLD · RAW XML identity/target conflict')
                        stage_copy(original,dest);cp=stamp(dest);require(cp[-1]==row['stamp'][-1] and cp[0]==j['old'][0],'HOLD · RAW XML protected copy mismatch')
                        protected.append(dict(original=str(original),copy=str(dest),originalStamp=row['stamp'],copyStamp=cp))
                    j.update(backup=str(b),rawArchive={'folder':str(f),'folderID':identity(f),'target':str(t),'stage':s1,'backupSidecars':protected});save(v,j,'raw-prepared')
                s,c,t,f,b,p,r=paths(j);st=j['rawArchive']['stage'];sid=j['parent'];fid=j['rawArchive']['folderID']
                require(match(s,j['old']) and match(p,st) and absent(b) and absent(t),'HOLD · RAW pre-seal conflict')
                save(v,j,'raw-backup-intent');move(s,b,sid,fid);require(match(b,j['old']) and absent(s),'RAW backup check failed')
                save(v,j,'raw-install-intent');move(p,t,fid,sid);require(match(t,st) and match(b,j['old']) and absent(s),'RAW installation check failed')
                return save(v,j,'raw-sealed')
            s,c,t,f,b,p,r=paths(j);st=j['rawArchive']['stage'];sid=j['parent'];fid=j['rawArchive']['folderID']
            if op=='rawArchiveRestore':
                transaction_capability(src.parent,'exclusive')
                require(j['state'] in ('raw-sealed','raw-verified') and match(t,st) and match(b,j['old']) and absent(s) and absent(r),'HOLD · RAW restore conflict')
                save(v,j,'raw-restore-intent');move(t,r,sid,fid);save(v,j,'raw-restore-source-intent');move(b,s,fid,sid);require(match(s,j['old']) and match(r,st) and absent(t) and absent(b),'RAW restore verification failed');return save(v,j,'raw-restored')
            if op=='rawArchiveVerify':
                require(j['state']=='raw-sealed','HOLD · only installed RAW waiting for verification');check_ready_proof(j)
                from raw_archive_evidence import relink
                require(match(b,j['old']) and match(t,st) and match(c,j['new']),'HOLD · installed RAW evidence changed');sidecar.check(j,'restore')
                evidence=relink(b,t,j['verified']['rawAutoProfile']);require(evidence.get('status')=='PASS' and evidence.get('actualPath')==str(t),'HOLD · real installed MOV relink not proven')
                require(match(b,j['old']) and match(t,st) and match(c,j['new']),'HOLD · installed evidence changed');j['rawArchive']['postRelink']={'proof':evidence,'stage':st,'original':j['old'],'policy':POLICY};return save(v,j,'raw-verified')
            if op=='rawArchivePurge':
                # A separate confirmation is required by both UI and backend; no automatic queue entry.
                require(j['state']=='raw-verified','HOLD · installed relink required');check_ready_proof(j);x=j['rawArchive'].get('postRelink') or {};require(x.get('policy')==POLICY and x.get('stage')==st and x.get('original')==j['old'] and x.get('proof',{}).get('status')=='PASS' and x['proof'].get('actualPath')==str(t),'HOLD · installed relink stale')
                require(match(b,j['old']) and match(t,st) and match(c,j['new']) and absent(s),'HOLD · RAW purge conflict');sidecar.check(j,'restore');save(v,j,'raw-purge-intent');require(regular(b)==j['old'][:4] and regular(t)==st[:4] and identity(f)==fid,'HOLD · RAW identity changed');fd=os.open(f,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
                try:
                    require(fsid(fd)==fid and regular(b)==j['old'][:4] and regular(t)==st[:4],'HOLD · RAW purge identity changed')
                    os.unlink(b.name,dir_fd=fd);os.fsync(fd)
                finally:os.close(fd)
                j['retiredLogicalBytes']=j['old'][2];return save(v,j,'raw-retired')
            raise ValueError('Unknown RAW archive command')
