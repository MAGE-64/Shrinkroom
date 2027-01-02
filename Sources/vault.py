"""Durable per-product journals. Never move the source into an empty path."""
import ctypes, fcntl, hashlib, json, os, re, shutil, stat, uuid, tempfile
from pathlib import Path
from contextlib import contextmanager

lib = ctypes.CDLL(None, use_errno=True)
def require(ok, why):
    if not ok:
        raise ValueError(why)

def local(p):
    p=Path(p)
    require(p.is_absolute() and p.resolve(strict=True)==p and p.stat().st_dev==os.lstat(p).st_dev,
            '仅接受真实本地路径 / No symlinks or aliases')
    # NSURL volume checks in the GUI are complemented by Darwin getmntinfo via statfs.
    buf=ctypes.create_string_buffer(4096)
    require(lib.statfs(os.fsencode(p),buf)==0 and
            int.from_bytes(buf.raw[64:68],'little') & 0x1000,
            '只允许本地卷 / Local volumes only')
    return p

def regular(p):
    s=os.lstat(p)
    require(stat.S_ISREG(s.st_mode) and s.st_nlink==1,'拒绝链接或非普通文件 / Links or non-file')
    return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns]

def stamp(p):
    meta=regular(p)
    with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW),'rb') as f:
        digest=hashlib.file_digest(f,'sha256').hexdigest()
        require(os.fstat(f.fileno()).st_ino==meta[1] and regular(p)==meta,'文件有变 / File changed')
    return meta+[digest]

def syncdir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)

def write(p,data):
    temp=p.parent/(uuid.uuid4().hex+'.tmp')
    with temp.open('x') as f:
        json.dump(data,f,ensure_ascii=False,allow_nan=False)
        f.flush()
        fcntl.fcntl(f,51) # Darwin F_FULLFSYNC
    os.replace(temp,p)
    syncdir(p.parent)

def identity(folder):
    s=os.lstat(local(folder))
    require(stat.S_ISDIR(s.st_mode),'目录失效 / Directory changed')
    return [s.st_dev,s.st_ino]

def exchange(a,b):
    # Darwin RENAME_SWAP is atomic. No non-atomic fallback.
    if lib.renamex_np(os.fsencode(a),os.fsencode(b),2):
        raise OSError(ctypes.get_errno(),'原子交换失败 / Atomic exchange failed')
    syncdir(a.parent)
    syncdir(b.parent)

def rename_exclusive(a,b):
    # Darwin RENAME_EXCL — never replace an existing object.
    if lib.renamex_np(os.fsencode(a),os.fsencode(b),4):
        raise OSError(ctypes.get_errno(),'Exclusive move failed')
    syncdir(a.parent);syncdir(b.parent)

def transaction_capability(parent,operation):
    """Only assistant-created tiny files on the actual selected volume.
    No unsupported filesystem fallback or media movement."""
    parent=local(parent)
    folder=Path(tempfile.mkdtemp(prefix='.Shrinkroom-FS-Probe-',dir=parent))
    a,b=folder/'a',folder/'b'
    try:
        a.write_bytes(b'a')
        if operation=='swap':
            b.write_bytes(b'b');exchange(a,b)
            require(a.read_bytes()==b'b' and b.read_bytes()==b'a','Atomic swap probe failed')
        elif operation=='exclusive':
            rename_exclusive(a,b);require(not a.exists() and b.read_bytes()==b'a','Exclusive rename probe failed')
        else:raise ValueError('Unknown filesystem probe')
    except (OSError,ValueError) as exc:
        raise ValueError('HOLD · 当前磁盘不支持安全原子文件事务；原片未移动 / Volume lacks required safe atomic media transaction; source retained') from exc
    finally:
        for p in (a,b):
            if p.exists():p.unlink()
        folder.rmdir();syncdir(parent)


def copy_candidate(src,dst):
    if lib.clonefile(os.fsencode(src),os.fsencode(dst),1):
        with dst.open('xb') as out, src.open('rb') as f:
            shutil.copyfileobj(f,out,4*1024**2)
    with dst.open('rb') as f: os.fsync(f.fileno())
    syncdir(dst.parent)

class Vault:
    def __init__(self,base):
        self.root=Path(base)/'Products'
        self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        local(self.root)

    @contextmanager
    def lock(self):
        with (self.root/'lock').open('a') as f:
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            yield

    def path(self,key):
        require(re.fullmatch('[a-f0-9]{32}',key),'Invalid product ID')
        return self.root/(key+'.json')

    def save(self,j,state):
        j['state']=state
        write(self.path(j['id']),j)
        return j

    def register(self,src,dst,old,verified,preset,binding=None,queueName=None):
        with self.lock():
            require(stamp(src)==old,'原片已变 / Source changed')
            j=dict(id=uuid.uuid4().hex,source=str(src),candidate=str(dst),old=old,
                   new=stamp(dst),parent=identity(src.parent),verified=verified,preset=preset,
                   compatible=src.suffix==dst.suffix and not verified.get("exportOnly",False),backup='',originalBytes=old[2],queueName=queueName)
            require(binding is None or j['new'][:4]==binding,'候选核验时有变 / Candidate changed during verification')
            from sidecar import check
            check(j,'register')
            return self.save(j,'ready')

    def paths(self,j):
        src=Path(j['source'])
        require(identity(src.parent)==j['parent'],'原目录已变 / Source directory changed')
        b=Path(j['backup'])
        require(b.parent.parent==src.parent and b.parent.name.startswith('.ArchiveVault-')
                and b.name==src.name and identity(b.parent)==j['folder'],
                '备份目录已变 / Backup directory changed')
        return src,b

    def recover(self,j):
        action=j['state']
        if action.startswith('raw-'):
            import raw_archive
            with raw_archive.parent_lock(Path(j['source'])):return raw_archive.recover(self,j)
        if action=='discard_deleting':return self.finish_discard(j)
        if action=='discarding':
            folder=local(j['discardFolder'])
            require(identity(folder)==j['discardFolderID'],'Discard directory changed')
            rows=j['discardFiles']
            # Restore a partially interrupted discard using only exact bound files.
            moved=[]
            for r in rows:
                a,b=Path(r['from']),Path(r['to'])
                require(b.parent==folder and a.parent==folder.parent,'Discard path mismatch')
                if os.path.lexists(b):
                    require(not os.path.lexists(a) and stamp(local(b))==r['stamp'],'Discard conflict')
                    moved.append((a,b))
                else:require(stamp(local(a))==r['stamp'],'Discard source changed')
            if len(moved)==len(rows):
                self.save(j,'discard_deleting')
                return self.finish_discard(j)
            for a,b in reversed(moved):rename_exclusive(b,a)
            require(not any(folder.iterdir()),'Discard folder contains unknown files')
            folder.rmdir();syncdir(folder.parent)
            return self.save(j,'ready')
        if action not in ('swapping','restoring','purging'): return j
        a,b=self.paths(j)
        if action=='purging' and not os.path.lexists(b) and stamp(a)==j['stage']:
            j['retiredLogicalBytes']=j['old'][2]
            j.pop('observedFreeDeltaBytes',None)  # Crash recovery has no attributable volume observation.
            return self.save(j,'retired')
        if stamp(a)==j['stage'] and stamp(b)==j['old']:
            return self.save(j,'sealed')
        if action!='purging' and stamp(a)==j['old'] and stamp(b)==j['stage']:
            return self.save(j,'restored' if action=='restoring' else 'ready')
        raise ValueError('事务冲突，保留两份 / Recovery conflict, both retained')

    def products(self):
        with self.lock():
            items=[]
            for file in sorted(self.root.glob('*.json'),key=lambda p:p.stat().st_mtime_ns,reverse=True):
                j=json.loads(file.read_text())
                try: self.recover(j)
                except (ValueError,OSError) as e: j.update(state='conflict',warning=str(e))
                import raw_archive
                j['rawArchiveEligible']=raw_archive.eligible(j)
                items.append(j)
            return items

    def finish_discard(self,j):
        # User explicitly chose permanent deletion of a generated, unsealed result.
        # Journal precedes unlink; exact generated files only, never inspect/delete original.
        a=Path(j['source']);folder=Path(j['discardFolder']);rows=j['discardFiles']
        require(regular(local(a))==j['old'][:4],'Original missing or changed')
        require(folder.name=='.Shrinkroom-Rejected-'+j['id'] and folder.parent==Path(j['candidate']).parent,'Discard folder mismatch')
        require(all(not os.path.lexists(Path(r['from'])) and Path(r['to']).parent==folder for r in rows),'Discard source path conflict')
        if os.path.lexists(folder):
            require(identity(folder)==j['discardFolderID'],'Discard folder changed')
            names={Path(r['to']).name for r in rows}
            require({p.name for p in folder.iterdir()}<=names,'Unexpected files in discard folder')
            for r in rows:
                dst=Path(r['to'])
                if os.path.lexists(dst):
                    require(regular(local(dst))==r['stamp'][:4],'Discarded file changed')
            for r in rows:
                dst=Path(r['to'])
                if os.path.lexists(dst):
                    require(regular(dst)==r['stamp'][:4] and regular(a)==j['old'][:4],'Discard identity conflict')
                    dst.unlink();syncdir(folder)
            folder.rmdir();syncdir(folder.parent)
        j['discardedLogicalBytes']=sum(r['stamp'][2] for r in rows)
        return self.save(j,'discarded')

    def discard(self,key,confirmation):
        require(confirmation=='discard:'+key,'Explicit discard confirmation required')
        with self.lock():
            j=self.recover(json.loads(self.path(key).read_text()))
            require(j['id']==key and j['state']=='ready' and not j.get('backup'),'Only unsealed candidates can be discarded')
            a,c=map(Path,(j['source'],j['candidate']))
            require(a!=c and a.parent!=c.parent and c.parent.name.startswith(('Archive-','RAW-PendingReview-')),'Candidate must be in an owned product folder')
            require(identity(a.parent)==j['parent'] and regular(local(a))==j['old'][:4],'Original changed')
            require(regular(local(c))==j['new'][:4],'Candidate changed')
            from sidecar import check
            check(j,'discard')
            rows=[dict(path=str(c),stamp=j['new'])]
            proof=j['verified']
            lrf=proof.get('lrf') or {}
            if lrf.get('candidate'):rows.append(lrf['candidate'])
            rows.extend((proof.get('xml') or {}).get('candidate',[]))
            rows.extend((proof.get('cpf') or {}).get('candidate',[]))
            paths=[Path(r['path']) for r in rows]
            require(len(set(paths))==len(paths) and all(p.parent==c.parent and p!=a for p in paths),'Companion path mismatch')
            for r,p in zip(rows,paths):require(regular(local(p))==r['stamp'][:4],'Candidate family changed')
            transaction_capability(c.parent,'exclusive')
            folder=c.parent/('.Shrinkroom-Rejected-'+key)
            folder.mkdir(mode=0o700)
            syncdir(c.parent)
            records=[dict(**{'from':str(p),'to':str(folder/p.name)},stamp=r['stamp']) for p,r in zip(paths,rows)]
            j.update(discardFolder=str(folder),discardFolderID=identity(folder),discardFiles=records)
            self.save(j,'discarding')
            try:
                for r in records:
                    src,dst=Path(r['from']),Path(r['to'])
                    require(identity(folder)==j['discardFolderID'] and regular(src)==r['stamp'][:4],'Discard path changed')
                    rename_exclusive(src,dst)
                require(regular(local(a))==j['old'][:4] and all(regular(local(Path(r['to'])))==r['stamp'][:4] for r in records),'Discard verification failed')
                self.save(j,'discard_deleting')
                return self.finish_discard(j)
            except Exception:
                self.recover(json.loads(self.path(key).read_text()))
                raise

    def act(self,key,action,confirmation):
        require(confirmation==action+':'+key and action in ('seal','restore','purge'),
                '需要独立确认 / Explicit confirmation required')
        with self.lock():
            j=self.recover(json.loads(self.path(key).read_text()))
            require(j['id']==key,'Journal mismatch')
            a,c=Path(j['source']),Path(j['candidate'])
            from sidecar import check
            check(j,action)
            if action!='restore':
                require(not (j['verified'].get('sonyPrivate') or j['verified'].get('exportOnly')),'Export-only proof')
                require(stamp(local(c))==j['new'],'Candidate changed or missing')
            if action in ('seal','restore'):transaction_capability(a.parent,'swap')
            if action=='seal':
                require(j['state'] in ('ready','restored') and j['compatible'] and a.suffix==c.suffix,
                        '容器、扩展名或状态不兼容 / Incompatible container, extension or state')
                require(identity(a.parent)==j['parent'] and stamp(local(a))==j['old'] and
                        stamp(local(c))==j['new'],'原片或候选已变 / Source or candidate changed')
                folder=a.parent/('.ArchiveVault-'+uuid.uuid4().hex)
                folder.mkdir(mode=0o700)
                syncdir(a.parent)
                b=folder/a.name
                copy_candidate(c,b)
                stage=stamp(b)
                require(stage[-1]==j['new'][-1] and stage[0]==j['old'][0],'候选副本异常 / Staging mismatch')
                j.update(backup=str(b),stage=stage,folder=identity(folder))
                before,after,phase,done=j['old'],stage,'swapping','sealed'
            else:
                require(j['state']=='sealed','备份未处于可操作状态 / No sealed original')
                a,b=self.paths(j)
                require(stamp(a)==j['stage'] and stamp(b)==j['old'],'原路径或备份有变 / Conflict, retained')
                before,after,phase,done=j['stage'],j['old'],'restoring','restored'
                if action=='purge':
                    check(j,action)
                    j['purgeFreeBefore']=shutil.disk_usage(a.parent).free
                    self.save(j,'purging')
                    self.paths(j)
                    require(regular(a)==before[:4] and regular(b)==after[:4],'Conflict')
                    b.unlink()
                    syncdir(b.parent)
                    j['retiredLogicalBytes']=after[2]
                    j['observedFreeDeltaBytes']=shutil.disk_usage(a.parent).free-j['purgeFreeBefore']
                    return self.save(j,'retired')
            check(j,action)
            self.save(j,phase)
            try:
                self.paths(j)
                require(regular(a)==before[:4] and regular(b)==after[:4],'路径冲突 / Path conflict')
                exchange(a,b)
                require(regular(a)==after[:4] and regular(b)==before[:4],'交换核验失败 / Exchange mismatch')
                check(j,action)
                return self.save(j,done)
            except Exception:
                if regular(a)==after[:4] and regular(b)==before[:4]:
                    exchange(a,b)
                self.recover(json.loads(self.path(key).read_text()))
                raise
