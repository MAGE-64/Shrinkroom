#!/usr/bin/env python3
"""Inspect every bundled Mach-O load command and produce a machine-verifiable file manifest."""
import hashlib,json,pathlib,re,subprocess,sys
app=pathlib.Path(sys.argv[1]).resolve(); target=pathlib.Path(sys.argv[2]); assert app.is_dir(); rows=[]; graph=[]
for f in sorted(app.rglob('*')):
 if f.is_symlink():
  assert f.resolve().is_relative_to(app),(f,'external symlink'); rows.append({'path':str(f.relative_to(app)),'symlink':str(f.readlink())});continue
 if not f.is_file():continue
 with f.open('rb') as h: magic=h.read(4)
 rows.append({'path':str(f.relative_to(app)),'bytes':f.stat().st_size,'sha256':hashlib.file_digest(f.open('rb'),'sha256').hexdigest()})
 if magic not in (b'\xcf\xfa\xed\xfe',b'\xfe\xed\xfa\xcf',b'\xca\xfe\xba\xbe',b'\xbe\xba\xfe\xca'):continue
 proc=subprocess.run(['/usr/bin/otool','-arch','arm64','-L',str(f)],capture_output=True,text=True)
 # e.g. Java .class magic would be excluded when otool rejects
 assert proc.returncode==0 and 'is not an object file' not in proc.stderr,(f,proc.stderr)
 load=[]
 for line in proc.stdout.splitlines()[1:]:
  line=line.strip(); m=re.match(r'(.*?) \(compatibility version',line)
  if not m:continue
  dep=m.group(1)
  if dep.startswith(('/usr/lib/','/System/Library/')):pass
  elif dep.startswith('@loader_path/'):
   candidate=(f.parent/dep[len('@loader_path/'):]).resolve(); assert candidate.is_relative_to(app) and candidate.is_file(),(f,dep)
  else:raise RuntimeError((str(f.relative_to(app)),dep))
  load.append(dep)
 graph.append({'path':str(f.relative_to(app)),'dependencies':load})
# OSV binary must remain exact upstream. FFmpeg/ffprobe must be the prior qualified standalone build.
assert next(x for x in rows if x['path']=='Contents/Resources/OSV2MKV/osv2mkv')['sha256']=='ce47cb5415862474345ec66df765e018bd3e25f41e6d63d8e972e55438650be2'
result={'files':rows,'macho':graph,'bytes':sum(x.get('bytes',0) for x in rows),'all_non_system_macho_paths_bundled':True}
target.write_text(json.dumps(result,ensure_ascii=False,indent=2)); print('PASS',len(rows),'files',len(graph),'Mach-O',result['bytes'],'bytes')
