from pathlib import Path
import tempfile,sys,unittest,os,json
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'outputs-release-ready/缩印室 0.7.6.app/Contents/Resources'))
from vault import Vault,stamp,identity,rename_exclusive
import sidecar
class Discard(unittest.TestCase):
 def setUp(self):
  t=tempfile.TemporaryDirectory(dir=root/'work');self.addCleanup(t.cleanup);self.p=Path(t.name)
  self.src=self.p/'C0001.MOV';self.src.write_bytes(b'ORIGINAL')
  self.xml=self.p/'C0001M01.XML';self.xml.write_bytes(b'<Original/>')
  self.folder=self.p/'Archive-test';self.folder.mkdir()
  self.dst=self.folder/self.src.name;self.dst.write_bytes(b'compressed')
  self.unrelated=self.folder/'other.mov';self.unrelated.write_bytes(b'not our product')
  self.v=Vault(self.p);proof=sidecar.export_xml(self.src,self.dst,sidecar.xml_snapshot(self.src))
  self.j=self.v.register(self.src,self.dst,stamp(self.src),{'xml':proof},'test')
 def discard(self):return self.v.discard(self.j['id'],'discard:'+self.j['id'])
 def test_exact_family(self):
  out=self.discard();self.assertEqual(out['state'],'discarded')
  f=Path(out['discardFolder']);self.assertFalse(f.exists());self.assertGreater(out['discardedLogicalBytes'],0)
  self.assertEqual(self.src.read_bytes(),b'ORIGINAL');self.assertEqual(self.xml.read_bytes(),b'<Original/>')
  self.assertEqual(self.unrelated.read_bytes(),b'not our product');self.assertFalse(self.dst.exists())
  with self.assertRaises(ValueError):self.discard()
 def test_osv_lrf_pair(self):
  src=self.p/'S01.OSV';src.write_bytes(b'OSV ORIGINAL')
  lrf=self.p/'S01.LRF';lrf.write_bytes(b'LRF ORIGINAL')
  folder=self.p/'Archive-osv';folder.mkdir();dst=folder/src.name;dst.write_bytes(b'compressed')
  proof=sidecar.export(src,dst,sidecar.snapshot(src))
  j=self.v.register(src,dst,stamp(src),{'lrf':proof},'OSV')
  result=self.v.discard(j['id'],'discard:'+j['id'])
  self.assertEqual(result['state'],'discarded')
  self.assertFalse(dst.exists());self.assertFalse((folder/lrf.name).exists())
  self.assertEqual(src.read_bytes(),b'OSV ORIGINAL');self.assertEqual(lrf.read_bytes(),b'LRF ORIGINAL')
 def test_raw_export_only(self):
  src=self.p/'raw.CRM';src.write_bytes(b'RAW ORIGINAL')
  folder=self.p/'RAW-PendingReview-unit';folder.mkdir();dst=folder/'raw.mov';dst.write_bytes(b'LT')
  j=self.v.register(src,dst,stamp(src),{'exportOnly':True},'RAW')
  result=self.v.discard(j['id'],'discard:'+j['id'])
  self.assertEqual(result['state'],'discarded');self.assertFalse(dst.exists());self.assertEqual(src.read_bytes(),b'RAW ORIGINAL')
 def test_wrong_confirmation(self):
  with self.assertRaises(ValueError):self.v.discard(self.j['id'],'discard:wrong')
  self.assertTrue(self.dst.exists())
 def test_changed_candidate(self):
  self.dst.write_bytes(b'changed')
  with self.assertRaises(ValueError):self.discard()
  self.assertEqual(self.dst.read_bytes(),b'changed')
 def test_sealed_protected(self):
  id=self.j['id'];self.v.act(id,'seal','seal:'+id)
  with self.assertRaises(ValueError):self.discard()
  self.assertEqual(self.src.read_bytes(),b'compressed');self.assertTrue(self.dst.exists())
 def test_interrupted_partial_restores(self):
  j=self.j;folder=self.folder/('.Shrinkroom-Rejected-'+j['id']);folder.mkdir()
  rows=[dict(path=str(self.dst),stamp=stamp(self.dst))]+j['verified']['xml']['candidate']
  records=[dict(**{'from':r['path'],'to':str(folder/Path(r['path']).name)},stamp=r['stamp']) for r in rows]
  j.update(discardFolder=str(folder),discardFolderID=identity(folder),discardFiles=records)
  self.v.save(j,'discarding');rename_exclusive(self.dst,folder/self.dst.name)
  out=self.v.products()[0]
  self.assertEqual(out['state'],'ready');self.assertTrue(self.dst.exists());self.assertTrue((self.folder/self.xml.name).exists())
if __name__=='__main__':unittest.main(verbosity=2)
