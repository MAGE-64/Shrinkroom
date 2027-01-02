"""Synthetic opaque CPF and real Vault file transactions; never production media."""
import pathlib,sys,tempfile,unittest,os
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'Sources'))
import sidecar,directory_record as r
from vault import Vault,stamp,regular
class CPF(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=pathlib.Path(__file__).resolve().parents[1]/'work')
  self.root=pathlib.Path(self.tmp.name); self.src=self.root/'source';self.dst=self.root/'output'/'Archive-fixture';self.src.mkdir();self.dst.mkdir(parents=True)
  self.s=self.src/'A.MP4';self.s.write_bytes(b'original');self.c=self.dst/'A.MP4';self.c.write_bytes(b'candidate')
  self.p=self.src/'A.CpF';self.raw=b'\0\x81CPF\x00\xff';self.p.write_bytes(self.raw)
 def tearDown(self):self.tmp.cleanup()
 def pair(self):return sidecar.export_cpf(self.s,self.c,sidecar.cpf_snapshot(self.s))
 def register(self):
  a=r.Attempt(self.s,{});a.bind(stamp(self.s),{'cpfFiles':[self.p.name]})
  cpf=self.pair();v=Vault(self.root/'profile');p=v.register(self.s,self.c,stamp(self.s),{'output':{'cpfFiles':[self.p.name]},'cpf':cpf},'fixture',regular(self.c));a.finish(p);return v,p
 def test_binding_copy_and_no_overwrite(self):
  pair=self.pair();self.assertEqual(self.p.read_bytes(),(self.dst/self.p.name).read_bytes());self.assertEqual(pair['source'][0]['stamp'][-1],pair['candidate'][0]['stamp'][-1])
  with self.assertRaises(ValueError):self.pair()
 def test_ambiguous_and_orphan(self):
  (self.src/'A.MOV').write_bytes(b'other')
  with self.assertRaises(ValueError):sidecar.locate_cpf(self.s)
  (self.src/'A.MOV').unlink(); self.p.rename(self.src/'a.CpF')
  with self.assertRaises(ValueError):sidecar.locate_cpf(self.s)
  a=r.Attempt(self.s,{});a.fail(ValueError('fixture'));import json
  record=json.load(open(self.src/r.NAME));self.assertEqual(record['cpfDiscovery'][0]['status'],'ambiguous')
 def test_orphan(self):
  (self.src/'orphan.CPF').write_bytes(b'opaque')
  a=r.Attempt(self.s,{});a.fail(ValueError('fixture'));import json
  d=json.load(open(self.src/r.NAME));self.assertNotIn('orphan.CPF',d['entries']);self.assertEqual([x['status'] for x in d['cpfDiscovery'] if x['relativePath']=='orphan.CPF'],['orphan'])
 def test_changed_missing_legacy(self):
  pair=self.pair();j={'source':str(self.s),'candidate':str(self.c),'verified':{'cpf':pair}}
  sidecar.check(j,'register')
  self.p.write_bytes(b'changed')
  with self.assertRaises(ValueError):sidecar.check(j,'seal')
  self.p.unlink()
  with self.assertRaises(ValueError):sidecar.check(j,'purge')
  self.p.write_bytes(self.raw)
  with self.assertRaises(ValueError):sidecar.check({'source':str(self.s),'candidate':str(self.c),'verified':{}},'seal')
 def test_real_synthetic_lifecycle_retains_original(self):
  v,p=self.register()
  for op in ('seal','restore','seal','purge'):
   p=v.act(p['id'],op,op+':'+p['id']);self.assertEqual(self.p.read_bytes(),self.raw)
 def test_discard_candidate_only(self):
  v,p=self.register();v.discard(p['id'],'discard:'+p['id']);self.assertFalse((self.dst/self.p.name).exists());self.assertEqual(self.p.read_bytes(),self.raw);self.assertTrue(self.s.exists())
 def test_raw_extension_copy(self):
  raw=self.src/'A.CRM';self.s.rename(raw);mov=self.dst/'A.MOV';self.c.rename(mov)
  q=sidecar.export_cpf(raw,mov,sidecar.cpf_snapshot(raw));self.assertEqual(q['source'][0]['stamp'][-1],q['candidate'][0]['stamp'][-1])
 def test_nonregular(self):
  self.p.unlink();self.p.symlink_to(self.s)
  with self.assertRaises((ValueError,OSError)):sidecar.locate_cpf(self.s)
if __name__=='__main__':unittest.main()
