"""Regression checks for native formats and the asset-free packaged runtime."""
import struct,tempfile,unittest
from pathlib import Path
import numpy as np
from standalone.model import quantize
from standalone.msh import Scene,Node,read,save,crc
from standalone.readers import Binary,fbx_tree,read_jka,read_bh
from standalone.selftest import run

class StandaloneTests(unittest.TestCase):
 def test_packaged_runtime_roundtrip(self):self.assertTrue(run()['passed'])

 def test_quantized_skin_budget(self):
  row=quantize({'a':.333,'b':.222,'c':.111,'d':.0001})
  self.assertEqual(len(row),3);self.assertAlmostEqual(sum(row.values()),1)
  self.assertEqual(sum(round(v*255) for v in row.values()),255)
  with self.assertRaisesRegex(ValueError,'Unweighted'):quantize({})

 def test_native_hierarchy_cycle(self):
  sc=Scene('cycle',[Node('a','b',np.eye(4)),Node('b','a',np.eye(4))])
  with self.assertRaisesRegex(ValueError,'cycle'):sc.worlds()

 def test_skeleton_tracks_exclude_ik_helpers(self):
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'bank.msh';sc=Scene('bank',[Node('DummyRoot',local=np.eye(4)),Node('bone_root','DummyRoot',np.eye(4),3),Node('root_ik','bone_root',np.eye(4)),Node('hp_weapons','bone_root',np.eye(4))]);save(path,sc,True);out=read(path)
   self.assertEqual(set(out.animation),{crc('DummyRoot'),crc('bone_root'),crc('hp_weapons')})

 def test_truncated_source_reads_are_rejected(self):
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'bad.bin';path.write_bytes(b'\0'*20);b=Binary(path)
   with self.assertRaises(ValueError):b.read('<I',18)
   with self.assertRaises(ValueError):b.arr(0,10,3)
   for reader in (read_jka,read_bh):
    with self.assertRaises(ValueError):reader(path)

 def test_fbx_invalid_element_end_rejected(self):
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'bad.fbx';path.write_bytes(b'Kaydara FBX Binary  \0\x1a\0'+struct.pack('<I',7400)+struct.pack('<IIIB',9999,0,0,1)+b'X')
   with self.assertRaisesRegex(ValueError,'bounds'):fbx_tree(path)

if __name__=='__main__':unittest.main()
