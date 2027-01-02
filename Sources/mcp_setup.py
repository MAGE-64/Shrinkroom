"""Create a scoped MCP configuration; never register unless explicitly selected."""
import sys
sys.dont_write_bytecode = True  # runtime bundle stays immutable
import argparse, hashlib, json, os, subprocess, sys, stat, tempfile, datetime, fcntl
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mcp_server import canonical, require

from runtime_paths import PYTHON
PYTHON=str(PYTHON)
# External, optional client only; never bootstrap or install it.
import shutil
CODEX=next((str(p) for p in (Path(shutil.which('codex') or '/nonexistent'),Path('/opt/homebrew/bin/codex'),Path('/usr/local/bin/codex')) if p.is_file()),'/nonexistent')
def config(root,out):
    require(not root.is_relative_to(out) and not out.is_relative_to(root),'Input/output directories must be disjoint')
    require(not any(root.samefile(p) for p in (out,*out.parents)) and not any(out.samefile(p) for p in root.parents),'Overlapping directories')
    server=Path(__file__).resolve().parent/'mcp_server.py'
    require(server.is_file(),'MCP server not installed')
    ident=hashlib.sha256(os.fsencode(root)+b'\0'+os.fsencode(out)).hexdigest()[:12]
    name='shrinkroom_071_'+ident
    return name,dict(command=PYTHON,args=['-IB',str(server),'--root',str(root),'--output',str(out)])
def run(args):
    return subprocess.run([CODEX,'mcp',*args],capture_output=True,text=True,timeout=25)
def existing(name):
    r=run(['list','--json'])
    require(r.returncode==0,'Could not read local Codex server configuration')
    entries=json.loads(r.stdout)
    require(isinstance(entries,list),'Unexpected Codex MCP config listing')
    for entry in entries:
        if entry.get('name')==name:return entry
    return None
def match(entry,expected):
    transport=entry.get('transport',entry)
    return transport.get('command')==expected['command'] and transport.get('args')==expected['args']
def dsh_entry(name,expected):
    return {'insert':[{'id':'mcp-'+name.replace('_','-'),'name':'@deepseek-ai/dsh-mcp-client','config':{'serverName':name,'transport':'stdio','command':expected['command'],'args':expected['args'],'toolCallTimeoutMs':180000}}]}
def dsh_snippet(name,expected):
    # JSON is syntactically valid YAML; emit one top-level insertion block.
    return '- '+json.dumps(dsh_entry(name,expected),ensure_ascii=False)+'\n'
def register_dsh(path,name,expected):
    import yaml
    require(path.is_file() and not path.is_symlink() and path.resolve()==path,'No regular local DSH profile; copy snippet instead')
    row=dsh_entry(name,expected); new=row['insert'][0]; ident=new['id']
    fd=os.open(path,os.O_RDWR|os.O_NOFOLLOW)
    with os.fdopen(fd,'r+b') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        before=os.fstat(f.fileno());require(stat.S_ISREG(before.st_mode) and before.st_nlink==1,'DSH profile must be an unlinked regular file')
        data=f.read();require(len(data)<8*1024*1024,'DSH profile too large')
        old=yaml.safe_load(data);require(isinstance(old,list),'Unexpected DSH profile structure')
        existing=[]
        for obj in old:
            if not isinstance(obj,dict):continue
            if obj.get('id')==ident:existing.append(obj)
            for entry in obj.get('insert',[]) or []:
                if isinstance(entry,dict) and entry.get('id')==ident:existing.append(entry)
        if existing:
            require(existing==[new],'Existing DSH MCP entry conflicts; no changes');return 'already'
        suffix=('\n' if not data.endswith(b'\n') else '')+dsh_snippet(name,expected)
        updated=data+suffix.encode('utf-8');require(yaml.safe_load(updated)==old+[row],'DSH YAML validation failed; no changes')
        backup=path.with_name('cordis.patch.'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.archive-studio.bak.yml')
        bfd=os.open(backup,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(bfd,'wb') as bf:bf.write(data);bf.flush();os.fsync(bf.fileno())
        tf,temp=tempfile.mkstemp(prefix='.archive-studio-mcp-',dir=path.parent)
        try:
            os.fchmod(tf,stat.S_IMODE(before.st_mode)&0o777)
            with os.fdopen(tf,'wb') as t:t.write(updated);t.flush();os.fsync(t.fileno())
            now=path.lstat();require((now.st_dev,now.st_ino,now.st_size,now.st_mtime_ns)==(before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns),'DSH profile changed; no changes')
            os.replace(temp,path)
            require(path.read_bytes()==updated,'DSH profile post-write verification failed; backup retained')
        finally:
            if os.path.exists(temp):os.unlink(temp)
        return 'registered'
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',required=True);p.add_argument('--output',required=True);p.add_argument('--install',action='store_true');p.add_argument('--client',choices=['codex','dsh','generic'],default='codex')
    a=p.parse_args()
    try:
        root,out=canonical(a.root),canonical(a.output)
        name,expected=config(root,out);status='preview'
        if a.install and a.client=='dsh':
            status=register_dsh(Path.home()/'.dsh/profiles/web/cordis.patch.yml',name,expected)
        elif a.install and a.client=='generic':
            raise ValueError('Generic client: copy configuration into your client')
        elif a.install:
            require(Path(CODEX).is_file(),'Local Codex CLI not installed')
            old=existing(name)
            if old:
                require(match(old,expected),'Existing server name conflict; no changes')
                status='already'
            else:
                r=run(['add',name,'--',expected['command'],*expected['args']])
                require(r.returncode==0,'Codex registration failed; inspect local config before retrying')
                e=existing(name)
                require(e and match(e,expected),'Registration not verified; inspect local config before retrying')
                status='registered'
        print(json.dumps(dict(status=status,name=name,config=dsh_snippet(name,expected) if a.client=='dsh' else json.dumps({'mcpServers':{name:expected}},ensure_ascii=False,indent=2)),ensure_ascii=False))
    except Exception as e:
        print(json.dumps(dict(status='error',error=str(e)),ensure_ascii=False));sys.exit(1)
if __name__=='__main__':main()
