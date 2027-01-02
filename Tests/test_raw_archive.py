"""Synthetic file-transaction tests only. Actual media gates mocked, never production evidence."""
import pathlib,sys,tempfile,unittest,json,os
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'Sources'))
import raw_archive as r
from vault import Vault,stamp
class TestRAW(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.base=pathlib.Path(self.t.name).resolve();self.source=self.base/'source';self.source.mkdir();self.out=self.base/'RAW-PendingReview-fixture';self.out.mkdir();self.profile=self.base/'profile';self.profile.mkdir();self.s=self.source/'A.CRM';self.s.write_bytes(b'RAW immutable fixture');self.c=self.out/'A.mov';self.c.write_bytes(b'MOV verified fixture');self.v=Vault(self.profile)
  proof=dict(rawAuto=True,exportOnly=True,rawCodec='lt',rawAutoProfile=dict(backend='resolve',kind='canon_crm'),videoAxis=[1],timecode='00:00:00:00',sourcePCM=[],privateEvidence='synthetic',xml={'source':[],'candidate':[]},output={})
  self.j=self.v.register(self.s,self.c,stamp(self.s),proof,'synthetic fixture');self.key=self.j['id'];self.old=self.j['old'];self.new=self.j['new'];self.target=self.s.with_suffix('.mov')
  self.g1=patch('raw_archive.check_ready_proof');self.g1.start();self.g2=patch('raw_archive.verify_export');self.g2.start()
 def tearDown(self):self.g2.stop();self.g1.stop();self.t.cleanup()
 def act(self,op):return r.act(None,self.v,self.key,op,op+':'+self.key)
 def record(self):return self.v.products()[0]
 def test_cycle(self):
  j=self.act('rawArchiveSeal');self.assertEqual(j['state'],'raw-sealed');self.assertFalse(self.s.exists());self.assertEqual(stamp(pathlib.Path(j['backup'])),self.old);self.assertEqual(stamp(self.target)[-1],self.new[-1]);self.assertEqual(stamp(self.c),self.new)
  j=self.act('rawArchiveRestore');self.assertEqual(j['state'],'raw-restored');self.assertEqual(stamp(self.s),self.old);self.assertFalse(self.target.exists());self.assertEqual(stamp(self.c),self.new)
 def test_collision(self):
  p=self.source/'a.MOV';p.write_bytes(b'other')
  with self.assertRaises(ValueError):self.act('rawArchiveSeal')
  self.assertEqual(stamp(self.s),self.old);self.assertEqual(p.read_bytes(),b'other')
 def test_recover_backup_boundary(self):
  real=r.move
  def interrupted(a,b,aid,bid):real(a,b,aid,bid);raise RuntimeError('simulated process stop')
  with patch('raw_archive.move',side_effect=interrupted):
   with self.assertRaises(RuntimeError):self.act('rawArchiveSeal')
  j=self.record();self.assertEqual(j['state'],'raw-prepared');self.assertEqual(stamp(self.s),self.old);self.assertFalse(self.target.exists());self.assertEqual(stamp(self.c),self.new);self.assertEqual(self.act('rawArchiveSeal')['state'],'raw-sealed')
 def test_recover_install_boundary(self):
  real=r.move;count=0
  def interrupted(a,b,aid,bid):
   nonlocal count;count+=1;real(a,b,aid,bid)
   if count==2:raise RuntimeError('simulated process stop')
  with patch('raw_archive.move',side_effect=interrupted):
   with self.assertRaises(RuntimeError):self.act('rawArchiveSeal')
  j=self.record();self.assertEqual(j['state'],'raw-sealed');self.assertEqual(stamp(pathlib.Path(j['backup'])),self.old);self.assertEqual(stamp(self.target)[-1],self.new[-1])
 def test_recover_restore_boundary(self):
  self.act('rawArchiveSeal');real=r.move
  def interrupted(a,b,aid,bid):real(a,b,aid,bid);raise RuntimeError('simulated process stop')
  with patch('raw_archive.move',side_effect=interrupted):
   with self.assertRaises(RuntimeError):self.act('rawArchiveRestore')
  self.assertEqual(self.record()['state'],'raw-restored');self.assertEqual(stamp(self.s),self.old);self.assertFalse(self.target.exists())
 def test_uncertainty_and_purge_gate(self):
  j=self.act('rawArchiveSeal');
  with self.assertRaises(ValueError):self.act('rawArchivePurge')
  self.assertEqual(stamp(pathlib.Path(j['backup'])),self.old)
  self.target.write_bytes(b'changed externally');j=self.record();self.assertEqual(j['state'],'conflict');self.assertEqual(stamp(pathlib.Path(j['backup'])),self.old)
 def test_explicit_synthetic_purge(self):
  j=self.act('rawArchiveSeal');backup=pathlib.Path(j['backup'])
  with patch('raw_archive_evidence.relink',return_value={'status':'PASS','actualPath':str(self.target)}):
   j=self.act('rawArchiveVerify')
  self.assertEqual(j['state'],'raw-verified');self.assertTrue(backup.exists())
  with self.assertRaises(ValueError):r.act(None,self.v,self.key,'rawArchivePurge','wrong')
  self.assertTrue(backup.exists());j=self.act('rawArchivePurge');self.assertEqual(j['state'],'raw-retired');self.assertFalse(backup.exists());self.assertEqual(stamp(self.c),self.new);self.assertEqual(stamp(self.target)[-1],self.new[-1]);self.assertEqual(self.record()['state'],'raw-retired')
 def test_no_savings_gate(self):
  src=self.source/'B.CRM';src.write_bytes(b'RAW');cand=self.out/'B.mov';cand.write_bytes(b'larger developed MOV fixture')
  j=self.v.register(src,cand,stamp(src),self.j['verified'],'synthetic larger')
  self.assertGreater(j['new'][2],j['old'][2]);self.assertTrue(r.eligible(j))
  key=j['id'];j=r.act(None,self.v,key,'rawArchiveSeal','rawArchiveSeal:'+key)
  self.assertEqual(j['state'],'raw-sealed');self.assertTrue(pathlib.Path(j['backup']).is_file());self.assertTrue(src.with_suffix('.mov').is_file())
  j=r.act(None,self.v,key,'rawArchiveRestore','rawArchiveRestore:'+key);self.assertEqual(j['state'],'raw-restored');self.assertEqual(src.read_bytes(),b'RAW')
 def test_confirm_and_original_api_protect(self):
  with self.assertRaises(ValueError):r.act(None,self.v,self.key,'rawArchiveSeal','wrong')
  with self.assertRaises(ValueError):self.v.act(self.key,'seal','seal:'+self.key)
  self.assertEqual(stamp(self.s),self.old)
if __name__=='__main__':unittest.main()
