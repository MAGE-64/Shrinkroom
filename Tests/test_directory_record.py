"""Synthetic transaction/record tests; no production media."""
import hashlib,json,os,pathlib,sys,tempfile,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'Sources'))
import directory_record as r
from vault import Vault,stamp,regular
class TestRecord(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(dir=pathlib.Path(__file__).resolve().parents[1]/'work');p=pathlib.Path(self.t.name).resolve()
  self.root=p;self.srcDir=p/'source';self.srcDir.mkdir();self.s=self.srcDir/'A.MP4';self.s.write_bytes(b'original');(self.srcDir/'B.MOV').write_bytes(b'unprocessed')
  self.out=p/'output'/'Archive-test';self.out.mkdir(parents=True);self.c=self.out/'A.MP4';self.c.write_bytes(b'encoded');self.v=Vault(p/'profile');self.preset={'codec':'hevc','name':'ordinary','rate':50}
 def tearDown(self):self.t.cleanup()
 def get(self):return json.load(open(self.srcDir/r.NAME))
 def register(self):
  a=r.Attempt(self.s,self.preset);a.bind(stamp(self.s),{'width':32,'height':32,'sourceCodec':'h264','path':str(self.s)})
  p=self.v.register(self.s,self.c,stamp(self.s),{'output':{'width':32,'height':32},'packets':[1]},'fixture',regular(self.c));a.finish(p);return p
 def test_history_and_time(self):
  p=self.register();d=self.get();e=d['entries']['A.MP4'];self.assertEqual(e['status'],'verified_candidate');self.assertEqual(d['entries']['B.MOV']['status'],'unprocessed');self.assertEqual(e['sourceIdentity']['sha256'],p['old'][-1]);self.assertEqual(e['output']['identity']['sha256'],p['new'][-1]);self.assertEqual(e['output']['relativePath'],'Archive-test/A.MP4');self.assertNotIn(str(self.root),json.dumps(d,ensure_ascii=False));self.assertIn('utcOffset',e['attempts'][0]['startedAt']);self.assertIn('completedAt',e['attempts'][0])
  a=r.Attempt(self.s,self.preset);a.bind(stamp(self.s),{});a.fail(ValueError('HOLD · low bitrate'));d=self.get();self.assertEqual(len(d['entries']['A.MP4']['attempts']),2);self.assertEqual(d['entries']['A.MP4']['attempts'][0]['outcome'],'verified_candidate');self.assertEqual(d['entries']['A.MP4']['attempts'][1]['outcome'],'skipped')
 def test_queue_skip_existing_only_idempotent(self):
  ev='a'*32;b=self.srcDir/'B.MOV'
  self.assertFalse(r.observe_skip(b,'forced H264',ev));self.assertFalse((self.srcDir/r.NAME).exists())
  self.register();self.assertTrue(r.observe_skip(b,'forced H264',ev));self.assertTrue(r.observe_skip(b,'forced H264',ev))
  e=self.get()['entries']['B.MOV'];self.assertEqual(e['status'],'skipped');self.assertEqual(len(e['events']),1)
  self.assertTrue(r.observe_skip(self.s,'force', 'b'*32));self.assertEqual(self.get()['entries']['A.MP4']['status'],'verified_candidate')
 def test_external_change(self):
  self.register();self.s.write_bytes(b'new content')
  with self.assertRaises(ValueError):r.Attempt(self.s,self.preset)
  self.assertEqual(self.get()['entries']['A.MP4']['status'],'external_changed');self.assertEqual(self.s.read_bytes(),b'new content')
 def test_foreign_record_and_symlink(self):
  file=self.srcDir/r.NAME;file.write_text('{"foreign":true}')
  with self.assertRaises(ValueError):r.Attempt(self.s,self.preset)
  self.assertEqual(file.read_text(),'{"foreign":true}');file.unlink();t=self.root/'other';t.write_text('unchanged');file.symlink_to(t)
  with self.assertRaises(OSError):r.Attempt(self.s,self.preset)
  self.assertEqual(t.read_text(),'unchanged')
 def test_lifecycle_seal_restore_reseal_retire(self):
  p=self.register()
  for op,expected in [('seal','sealed'),('restore','restored'),('seal','sealed'),('purge','retired')]:
   r.lifecycle(p,op,'intent');p=self.v.act(p['id'],op,op+':'+p['id']);r.lifecycle(p,op,'completed');self.assertEqual(self.get()['entries']['A.MP4']['status'],expected)
  e=self.get()['entries']['A.MP4'];self.assertEqual(len([x for x in e['events'] if x.get('operation')=='seal' and x.get('outcome')=='completed']),2);self.assertEqual(self.s.read_bytes(),b'encoded');self.assertTrue(self.c.exists())
 def test_initial_marker_recovery_and_existing_revision(self):
  fd=os.open(self.srcDir,os.O_RDONLY|os.O_DIRECTORY)
  try:
   d={'format':r.FORMAT,'schemaVersion':1,'appVersion':r.VERSION,'revision':1,'entries':{}}
   b=r._encoded(d);pending='.缩印记录.'+'f'*32+'.pending';r._create(fd,pending,b);r._create(fd,r.NAME,r._encoded({'format':r.FORMAT,'schemaVersion':1,'state':'initializing','temporary':pending,'sha256':r._hash(b)}))
  finally:os.close(fd)
  a=r.Attempt(self.s,self.preset);a.fail(ValueError('fixture'));d=self.get();self.assertGreaterEqual(d['revision'],3);self.assertFalse((self.srcDir/pending).exists())
if __name__=='__main__':unittest.main(verbosity=2)
