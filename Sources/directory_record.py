"""One durable, inspectable per-source-directory record. It is evidence only.

This record never grants permission to replace, restore or retire media.
Product Vault journals remain authoritative for file transactions.
"""
import contextlib, datetime as dt, fcntl, hashlib, json, os, re, stat, uuid
from pathlib import Path
from vault import local,regular,require
NAME='缩印记录.json'
LOCK='.缩印记录.lock'
ACTIVE='.缩印记录.active'
FORMAT='ShrinkroomDirectoryRecord'
VERSION='0.7.11'
MEDIA={'.mp4','.mov','.osv','.mxf','.crm','.braw','.r3d','.ari','.arx','.nev','.vrw','.cine','.rmf','.cri','.cdx','.dng','.avi','.mkv','.mts','.m2ts','.webm','.mpg','.mpeg'}
def now():
    x=dt.datetime.now().astimezone()
    return {'utc':x.astimezone(dt.timezone.utc).isoformat(timespec='milliseconds'),'local':x.isoformat(timespec='milliseconds'),'utcOffset':x.strftime('%z')}
def _meta(s):return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def _identity(st):
    return {'device':st[0],'inode':st[1],'bytes':st[2],'mtime_ns':st[3],**({'sha256':st[-1]} if isinstance(st[-1],str) else {})}
def _summary(d):
    return {k:d[k] for k in ('size','seconds','width','height','fps','bitrate','pixel','sourceCodec','format','rawKind','details','protection','xmlFiles','lrfBytes','xmlBytes','cpfFiles','cpfBytes','intraStatus','intraReason') if k in d}
def _relative(name):
    require(isinstance(name,str) and name not in ('','.','..') and '/' not in name and '\\' not in name and '\x00' not in name,'Record relative filename invalid')
    return name
def _encoded(data):return (json.dumps(data,ensure_ascii=False,allow_nan=False,indent=2,sort_keys=True)+'\n').encode('utf-8')
def _hash(b):return hashlib.sha256(b).hexdigest()
def _reason(x,parent):
    text=str(x or '')[:800].replace(str(parent)+'/','').replace(str(parent),'.')
    return re.sub(r'/(?:Users|Volumes|private|tmp|var)/[^\n ]+', '[external path]',text)
def _fsync(fd):
    os.fsync(fd)
    fcntl.fcntl(fd,51) # Actual Darwin F_FULLFSYNC; fail if unsupported.
def _read(fd,name):
    try:x=os.open(name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=fd)
    except FileNotFoundError:return None,None
    try:
        a=os.fstat(x);require(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<64*1024**2,'Record is not a valid ordinary file')
        with os.fdopen(x,'rb',closefd=False) as f:b=f.read()
        require(_meta(os.fstat(x))==_meta(a) and _meta(os.stat(name,dir_fd=fd,follow_symlinks=False))==_meta(a),'Record changed while reading')
        return b,_meta(a)
    finally:os.close(x)
def _create(fd,name,data):
    x=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
    try:
        with os.fdopen(x,'wb',closefd=False) as f:f.write(data);f.flush();_fsync(x)
    finally:os.close(x)
def _same(fd,name,old,oldstat):
    b,s=_read(fd,name)
    return b==old and s==oldstat
@contextlib.contextmanager
def _locked(parent):
    parent=local(parent);fd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    lock=None
    try:
        lock=os.open(LOCK,os.O_WRONLY|os.O_CREAT|os.O_NOFOLLOW,0o600,dir_fd=fd)
        s=os.fstat(lock)
        require(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and _meta(os.stat(LOCK,dir_fd=fd,follow_symlinks=False))==_meta(s),'Record lock changed')
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        require(_meta(os.stat(LOCK,dir_fd=fd,follow_symlinks=False))==_meta(s),'Record lock replaced')
        yield fd
    finally:
        if lock is not None:os.close(lock)
        os.close(fd)
def _load(fd):
    raw,ident=_read(fd,NAME)
    if raw is None:return {'format':FORMAT,'schemaVersion':1,'appVersion':VERSION,'revision':0,'entries':{}},None,None
    data=json.loads(raw)
    if data.get('format')==FORMAT and data.get('state')=='initializing':
        # ExFAT lacks atomic no-replace publication. An exclusive reservation is
        # itself recoverable: only its exact complete owned temporary may commit.
        temp=data.get('temporary','')
        require(re.fullmatch(r'\.缩印记录\.[a-f0-9]{32}\.pending',temp or ''),'Record recovery marker invalid')
        b,_=_read(fd,temp)
        require(b is not None and _hash(b)==data.get('sha256') and _same(fd,NAME,raw,ident),'Record initialization interrupted; keep files')
        new=json.loads(b)
        require(new.get('format')==FORMAT and new.get('schemaVersion')==1 and new.get('revision')==1 and isinstance(new.get('entries'),dict),'Record recovery invalid')
        os.replace(temp,NAME,src_dir_fd=fd,dst_dir_fd=fd);os.fsync(fd)
        raw,ident=_read(fd,NAME);require(raw==b,'Record recovery verification failed')
        data=new
    require(data.get('format')==FORMAT and data.get('schemaVersion')==1 and isinstance(data.get('entries'),dict) and isinstance(data.get('revision'),int),'Existing 缩印记录 is unrecognized; not overwritten')
    return data,raw,ident
def _commit(fd,data,raw,ident):
    data['revision']+=1;data['appVersion']=VERSION;data['updatedAt']=now()
    b=_encoded(data);temp='.缩印记录.'+uuid.uuid4().hex+'.pending'
    _create(fd,temp,b);os.fsync(fd)
    # Exclusive reservation protects a new record even on exFAT. Existing record
    # replacement is atomic under cooperative writer lock, and external edits
    # observed before replace fail closed. Crash marker keeps full temporary.
    if raw is None:
        marker=_encoded({'format':FORMAT,'state':'initializing','schemaVersion':1,'temporary':temp,'sha256':_hash(b)})
        _create(fd,NAME,marker);os.fsync(fd)
        raw,ident=_read(fd,NAME);require(raw==marker,'Record initial reservation changed')
    require(_same(fd,NAME,raw,ident),'Record changed externally; retained pending update')
    os.replace(temp,NAME,src_dir_fd=fd,dst_dir_fd=fd);os.fsync(fd)
    verify,_=_read(fd,NAME);require(verify==b,'Record commit verification failed')
@contextlib.contextmanager
def _mutate(parent):
    with _locked(parent) as fd:
        d,raw,ident=_load(fd)
        before=_encoded(d)
        yield d
        if _encoded(d)!=before or raw is None:_commit(fd,d,raw,ident)

def _discover(d,parent,discoveries):
    entries=d['entries']
    declared={}
    for r in discoveries or []:
        if isinstance(r,dict) and isinstance(r.get('name'),str):
            try:declared[_relative(r['name'])]=r
            except ValueError:continue
    for p in parent.iterdir():
        if p.name.startswith('.') or p.suffix.lower() not in MEDIA:continue
        try:cur=_identity(regular(p))
        except (ValueError,OSError):continue
        name=_relative(p.name);e=entries.get(name)
        if e is None:
            e={'relativePath':name,'status':'unprocessed','discoveredAt':now(),'sourceIdentity':cur,'attempts':[],'events':[]}
            entries[name]=e
        elif e.get('status') not in ('processing','external_changed'):
            expected=e.get('installedIdentity') or e.get('sourceIdentity',{})
            if any(expected.get(k)!=cur.get(k) for k in ('device','inode','bytes','mtime_ns')):
                e['observedIdentity']=cur;e['status']='external_changed'
                e['events'].append({'operation':'external_change_detected','at':now()})
        if e['status'] in ('unprocessed','skipped'):
            r=declared.get(name,{})
            if r.get('status') in ('failed','skipped','cancelled'):
                e['status']='skipped';e['reason']=_reason(r.get('reason'),parent)
            if isinstance(r.get('media'),dict):e['sourceSpec']=_summary(r['media'])
    for name,e in entries.items():
        if e.get('status') not in ('processing','external_changed','external_missing','raw-sealed','raw-verified','raw-retired') and not os.path.lexists(parent/name):
            e['status']='external_missing';e['events'].append({'operation':'external_missing_detected','at':now()})
    # Record unbound CPF files without creating separate encode jobs or
    # treating them as safe to delete. Only names and stat identity go here.
    import sidecar
    review=[];primaries={};profiles={}
    for q in parent.iterdir():
        suffix=q.suffix.lower();k=sidecar.key(q.stem)
        if suffix in sidecar.CPF_PRIMARY:primaries.setdefault(k,[]).append(q)
        elif suffix=='.cpf' and not q.name.startswith('.'):profiles.setdefault(k,[]).append(q)
    for p in (q for matches in profiles.values() for q in matches):
        k=sidecar.key(p.stem);siblings=primaries.get(k,[]);matches=profiles[k]
        status='bound' if len(siblings)==len(matches)==1 and siblings[0].stem==p.stem else ('orphan' if not siblings else 'ambiguous')
        try:ident=_identity(regular(p))
        except (ValueError,OSError):ident=None;status='unsafe'
        review.append({'relativePath':_relative(p.name),'primaryRelativePath':_relative(siblings[0].name) if status=='bound' else None,'identity':ident,'status':status})
    if review or 'cpfDiscovery' in d:d['cpfDiscovery']=sorted(review,key=lambda x:x['relativePath'])
    return entries

class Attempt:
    def __init__(self,source,preset,discoveries=None,kind='encode'):
        self.source=local(source);self.parent=self.source.parent;self.name=_relative(self.source.name)
        self.id=uuid.uuid4().hex;self.kind=kind
        self.activeFD=os.open(self.parent/ACTIVE,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
        try:
            lockstat=os.fstat(self.activeFD)
            require(stat.S_ISREG(lockstat.st_mode) and lockstat.st_nlink==1,'Record active lock invalid')
            slot=int(hashlib.sha256(self.name.encode('utf-8')).hexdigest()[:8],16)%2147483647
            fcntl.lockf(self.activeFD,fcntl.LOCK_EX|fcntl.LOCK_NB,1,slot,os.SEEK_SET)
        except Exception:
            self.close();raise
        issue=None
        try:
            self._begin(preset,discoveries,kind)
        except Exception:
            self.close();raise
    def close(self):
        if getattr(self,'activeFD',None) is not None:
            os.close(self.activeFD);self.activeFD=None
    def __del__(self):
        self.close()
    def _begin(self,preset,discoveries,kind):
        issue=None
        with _mutate(self.parent) as d:
            e=_discover(d,self.parent,discoveries).get(self.name)
            require(e is not None,'Record source was not discovered')
            if e.get('status') in ('external_changed','external_missing'):issue='Record source identity changed externally; retained prior history'
            elif e.get('status')=='processing':
                # A previous interrupted attempt is retained; a fresh authorized
                # encode begins only if the observed original is still exact.
                prev=e['attempts'][-1];prev.setdefault('completedAt',now());prev['outcome']='interrupted'
            if not issue:
                e['status']='processing'
                e['attempts'].append({'id':self.id,'operation':kind,'startedAt':now(),'preset':{k:v for k,v in preset.items() if k in ('name','codec','mode','pixel','size','fps','rate','quality','custom','proresProfile')},'outcome':'processing'})
        require(not issue,'HOLD · '+str(issue))
    def _entry(self,d):
        e=d['entries'][self.name];a=next((x for x in e['attempts'] if x['id']==self.id),None)
        require(a is not None and a.get('outcome')=='processing','Record attempt missing or terminal')
        return e,a
    def bind(self,stamp,summary):
        with _mutate(self.parent) as d:
            e,a=self._entry(d)
            old=e.get('sourceIdentity',{});new=_identity(stamp)
            require(all(old.get(k)==new.get(k) for k in ('device','inode','bytes','mtime_ns')),'Record source identity changed before compression')
            if old.get('sha256'):require(old['sha256']==new.get('sha256'),'Record source content changed')
            e['sourceIdentity']=new;e['sourceSpec']=_summary(summary);a['sourceIdentity']=new
    def finish(self,product):
        with _mutate(self.parent) as d:
            e,a=self._entry(d);v=product['verified']
            source=Path(product['source']);c=Path(product['candidate'])
            require(source==self.source,'Record product source mismatch')
            ident=_identity(product['old'])
            previous=e['sourceIdentity'];require(all(previous.get(k)==ident.get(k) for k in ('device','inode','bytes','mtime_ns')),'Record original changed')
            e['sourceIdentity']=ident
            # Relative to the selected output root; not an absolute, nonportable path.
            e['output']={'rootKind':'selectedOutput','rootName':_relative(c.parent.parent.name),'relativePath':_relative(c.parent.name)+'/'+_relative(c.name),'identity':_identity(product['new']),'spec':_summary(v.get('output',{}))}
            if 'sourceSpec' not in e:e['sourceSpec']={'size':product['old'][2],'rawKind':v.get('rawKind','')}
            proof={'status':'PASS','exportOnly':bool(v.get('exportOnly',False)),'verificationDigest':_hash(_encoded(v)),'sonyNativeHardwareDecode':bool(v.get('sonyNativeHardwareDecode',False))}
            if 'cpf' in v:
                proof['cpfCompanions']=[{'relativePath':_relative(Path(x['path']).name),'sourceIdentity':_identity(x['stamp']),'candidateIdentity':_identity(y['stamp']),'status':'byte_exact'}
                                        for x,y in zip(v['cpf']['source'],v['cpf']['candidate'])]
            if v.get('canonHardwareProof'):proof['canonHardwareProof']=v['canonHardwareProof']
            if v.get('canonSampledQuality'):proof['canonSampledQuality']=v['canonSampledQuality']
            if v.get('sonySampledQuality'):proof['sonySampledQuality']=v['sonySampledQuality']
            if v.get('sonyHardwareProof'):proof['sonyHardwareProof']=v['sonyHardwareProof']
            e['status']='verified_candidate';e['lastVerifiedStatus']='verified_candidate';e['productID']=product['id'];e['verification']=proof
            a.update(outcome='verified_candidate',completedAt=now(),productID=product['id'],output=e['output'],verification=proof)
            e['events'].append({'id':product['id']+':ready','operation':'verify','at':now(),'status':'verified_candidate'})
        self.close()
    def fail(self,error):
        with _mutate(self.parent) as d:
            e,a=self._entry(d);reason=_reason(error,self.parent)
            status='skipped' if '低码率' in reason or 'Low bitrate' in reason or 'HOLD' in reason else ('cancelled' if isinstance(error,InterruptedError) else 'failed')
            a.update(outcome=status,completedAt=now(),reason=reason);e.update(status=status,reason=reason)
        self.close()
def observe_inspection(src,summary=None,error=None):
    """Read-only inspection does not start a new record."""
    src=local(src);parent=src.parent
    if not os.path.lexists(parent/NAME):return
    with _mutate(parent) as d:
        e=_discover(d,parent,None).get(src.name)
        if e and e['status'] not in ('external_changed','processing','verified_candidate','sealed','restored','retired'):
            if summary:e['sourceSpec']=_summary(summary)
            if error or summary and str(summary.get('protection','')).startswith('HOLD'):
                e['status']='skipped';e['reason']=_reason(error or summary['protection'],parent)
def observe_skip(src,reason,event_id):
    # A rejected queue item never creates a new directory record. For an already
    # recorded directory, preserve successful evidence and append a unique skip.
    src=local(src);parent=src.parent
    require(isinstance(event_id,str) and re.fullmatch(r'[0-9A-Fa-f-]{32,36}',event_id),'Invalid skip event')
    if not os.path.lexists(parent/NAME):return False
    with _mutate(parent) as d:
        e=_discover(d,parent,None).get(src.name)
        if not e or e.get('status') in ('external_changed','external_missing','processing'):return False
        if any(x.get('id')==event_id for x in e['events']):return True
        why=_reason(reason,parent);e['events'].append({'id':event_id,'operation':'queue_skip','at':now(),'reason':why})
        if e['status'] not in ('verified_candidate','sealed','restored','retired','raw-sealed','raw-verified','raw-restored','raw-retired'):
            e['status']='skipped';e['reason']=why
        return True

def lifecycle(product,operation,outcome):
    """Journal is authority. Before authorized file action store intent, after
    observed terminal state reconcile. Evidence never triggers media actions."""
    src=Path(product['source']);parent=src.parent;name=_relative(src.name);p=product['id'];state=product.get('state','unknown')
    if not os.path.lexists(parent/NAME):return
    with _mutate(parent) as d:
        e=d['entries'].get(name)
        if e is None:return
        pending=e.get('pendingOperation')
        if outcome=='intent':
            if pending:
                require(pending.get('operation')==operation and pending.get('state')==state,'Unreconciled record operation')
                return
            ev={'id':uuid.uuid4().hex,'operation':operation,'outcome':'intent','state':state,'productID':p,'at':now()}
            e['events'].append(ev);e['pendingOperation']=ev
            return
        if not pending:
            return
        require(pending.get('operation')==operation and pending.get('productID')==p,'Record operation identity conflict')
        key=pending['id']+':'+outcome
        if any(x.get('id')==key for x in e['events']):return
        ev={'id':key,'operation':operation,'outcome':outcome,'state':state,'productID':p,'at':now()}
        for q in ('rawArchiveProof',):
            if outcome!='failed' and isinstance(product.get(q),dict):
                pf=product[q];ev['verification']={'quality':pf.get('quality',{}).get('status'),'relink':pf.get('relink',{}).get('status'),'digest':_hash(_encoded(pf))}
        post=(product.get('rawArchive') or {}).get('postRelink')
        if outcome!='failed' and post:ev['postRelinkDigest']=_hash(_encoded(post))
        e['events'].append(ev)
        if outcome=='failed':e.pop('pendingOperation',None);e['lastOperationFailure']=ev
        else:
            e.pop('pendingOperation',None);e['productID']=p;e['status']={'ready':'verified_candidate','raw-ready':'verified_candidate'}.get(state,state)
            if state in ('sealed','retired') and product.get('stage'):
                e['installedIdentity']=_identity(product['stage'])
            raw=product.get('rawArchive') or {}
            if state in ('raw-sealed','raw-verified','raw-retired') and raw.get('stage'):
                e['installedIdentity']=_identity(raw['stage'])
                e['replacementRelativePath']=_relative(Path(raw['target']).name)
            if state in ('restored','raw-restored'):
                e.pop('installedIdentity',None);e.pop('replacementRelativePath',None)


def reconcile(product):
    """Resolve only an already recorded pending journal operation, never create
    a record during a listing and never move media."""
    src=Path(product['source']);parent=src.parent
    if not os.path.lexists(parent/NAME):return
    with _mutate(parent) as d:
        e=d['entries'].get(src.name)
        if not e or not e.get('pendingOperation'):return
        pending=e['pendingOperation']
        if pending.get('productID')!=product['id']:return
        state=product['state'];op=pending['operation']
        accepted={'seal':{'sealed'},'restore':{'restored'},'purge':{'retired'},'discard':{'discarded'},
                  'rawArchivePrepare':{'ready'},'rawArchiveSeal':{'raw-sealed'},'rawArchiveRestore':{'raw-restored'},
                  'rawArchiveVerify':{'raw-verified'},'rawArchivePurge':{'raw-retired'}}
        if op=='rawArchivePrepare':
            proof=product.get('rawArchiveProof') or {}
            if proof.get('quality',{}).get('status')!='PASS' or proof.get('relink',{}).get('status')!='PASS':
                return
        if state not in accepted.get(op,set()):
            # Conflict/pending is intentionally retained for review, not marked successful.
            return
    lifecycle(product,op,'reconciled')
