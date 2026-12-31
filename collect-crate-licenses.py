import concurrent.futures,hashlib, pathlib, subprocess, tarfile,tomllib,json
p=pathlib.Path(__file__).resolve().parent; data=tomllib.loads((p/'work/osv2mkv-0.2.0/Cargo.lock').read_text()); d=p/'source-archives/crates'; d.mkdir(exist_ok=True)
def one(item):
 name,ver,sha=item['name'],item['version'],item['checksum'];f=d/(name+'-'+ver+'.crate')
 if not f.exists(): subprocess.run(['/usr/bin/curl','-fsSL','--max-time','30',f'https://static.crates.io/crates/{name}/{name}-{ver}.crate','-o',str(f)],check=True)
 assert hashlib.sha256(f.read_bytes()).hexdigest()==sha,(name,ver)
 with tarfile.open(f) as t:
  base=f'{name}-{ver}/'; cargo=tomllib.loads(t.extractfile(base+'Cargo.toml').read().decode()); lic=cargo['package'].get('license','')
  matches=[m for m in t.getmembers() if m.isfile() and m.name.startswith(base) and pathlib.PurePosixPath(m.name).name.upper().startswith(('LICENSE','COPYING','NOTICE','COPYRIGHT'))]
  out=d/(name+'-'+ver+'-notices');out.mkdir(exist_ok=True)
  for m in matches:
   rel=pathlib.PurePosixPath(m.name[len(base):]);assert '..' not in rel.parts
   dst=out.joinpath(*rel.parts);dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(t.extractfile(m).read())
 return {'name':name,'version':ver,'license':lic,'sha256':sha,'notices':len(matches)}
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex: rows=list(ex.map(one,[x for x in data['package'] if x.get('source','').startswith('registry+')]))
(d/'manifest.json').write_text(json.dumps(rows,indent=2)); print(*rows,sep='\n')
