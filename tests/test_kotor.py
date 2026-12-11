"""Independent PC MDL/MDX fixtures and TPC payloads; no game/plugin assets."""
import struct,tempfile,unittest
from pathlib import Path
import numpy as np
from standalone.kotor import read_kotor,tpc,missing_normals
from standalone.readers import load

def texture(path,encoding=2,compressed=False):
 pixels=bytes([255,0,0,0,255,0,0,0,255,255,255,255]);w=h=2;size=0
 if compressed:
  w=h=4;pixels=struct.pack('<HHI',0xf800,0x7e0,0)
  if encoding==4:pixels=bytes([255,0])+b'\0'*6+pixels
  size=len(pixels)
 header=bytearray(128);struct.pack_into('<IfHHBB',header,0,size,1.,w,h,encoding,1);path.write_bytes(header+pixels)

def fixture(root,k2=False):
 mdl=bytearray(1600);mdx=bytearray(192);struct.pack_into('<3I',mdl,0,0,len(mdl)-12,len(mdx));struct.pack_into('<2I',mdl,12,4285200 if k2 else 4273776,4216320 if k2 else 4216096);mdl[20:27]=b'fixture';struct.pack_into('<2I',mdl,52,512,5);mdl[88]=2;struct.pack_into('<I',mdl,188,len(mdx));struct.pack_into('<3I',mdl,196,240,2,2);struct.pack_into('<2I',mdl,252,260,276);mdl[272:281]=b'rootdummy';mdl[288:292]=b'body'
 for at,flags,number,name,position in [(524,1,0,0,(1.,2.,0.)),(652,0x61,1,1,(0.,0.,1.))]:
  struct.pack_into('<4H2I3f4f',mdl,at,flags,number,name,0,512,0,*position,1.,0.,0.,0.)
 struct.pack_into('<3I',mdl,568,400,1,1);struct.pack_into('<I',mdl,412,640)
 mesh=732;struct.pack_into('<3I',mdl,mesh+8,1200,1,1);mdl[mesh+88:mesh+92]=b'test';struct.pack_into('<2I',mdl,mesh+252,64,0x23);struct.pack_into('<4I',mdl,mesh+260,0,12,0xffffffff,24);struct.pack_into('<H',mdl,mesh+304,3);mdl[mesh+313]=1
 skin=mesh+332+(8 if k2 else 0);struct.pack_into('<4I',mdl,skin+12,32,48,1240,2);struct.pack_into('<2f',mdl,1252,0.,-1.);struct.pack_into('<4fI6H',mdl,1212,0.,0.,1.,0.,0,65535,65535,65535,0,1,2)
 for i,p in enumerate([(0.,0.,0.),(.3,0.,0.),(0.,.2,0.)]):struct.pack_into('<16f',mdx,i*64,*p,0.,0.,1.,.1+i*.2,.2+i*.1,1.,0.,0.,0.,0.,-1.,-1.,-1.)
 path=root/'model.mdl';path.write_bytes(mdl);path.with_suffix('.mdx').write_bytes(mdx);texture(root/'test.tpc');return path

class KotorTests(unittest.TestCase):
 def test_zero_normals_with_opposed_faces_preserve_authored_normals_and_geometry(self):
  points=np.array([[0.,0.,0.],[1.,0.,0.],[0.,1.,0.]]);triangles=np.array([[0,1,2],[1,0,2]]);normals=np.array([[1.,0.,0.],[0.,1.,0.],[0.,0.,0.]])
  p=points.copy();t=triangles.copy();n=normals.copy();result,count=missing_normals(normals,points,triangles)
  self.assertEqual(count,1);np.testing.assert_array_equal(result[:2],normals[:2]);np.testing.assert_array_equal(result[2],[0.,0.,1.]);np.testing.assert_array_equal(points,p);np.testing.assert_array_equal(triangles,t);np.testing.assert_array_equal(normals,n)
  with tempfile.TemporaryDirectory() as tmp:
   path=fixture(Path(tmp));raw=bytearray(path.with_suffix('.mdx').read_bytes());struct.pack_into('<3f',raw,12,0.,0.,0.);path.with_suffix('.mdx').write_bytes(raw);source=read_kotor(path)
   self.assertEqual(source.metadata['repairedZeroNormals'],{'body':1});np.testing.assert_allclose(source.meshes[0].normals[0],[0.,0.,1.])

 def test_both_pc_headers_hierarchy_skin_uv_and_rigid_vertices(self):
  for k2 in (False,True):
   with tempfile.TemporaryDirectory() as tmp:
    p=fixture(Path(tmp),k2);s=load(p);self.assertEqual(s.metadata['sourceVersion'],'KOTOR II' if k2 else 'KOTOR I');self.assertEqual(len(s.meshes),1);m=s.meshes[0]
    np.testing.assert_allclose(s.world['body'][:3,3],[1,2,1]);np.testing.assert_allclose(m.positions,[[1,2,1],[1.3,2,1],[1,2.2,1]],atol=1e-7);np.testing.assert_allclose(m.uv,[[.1,.2],[.3,.3],[.5,.4]],atol=1e-7);np.testing.assert_array_equal(m.triangles,[[0,1,2]]);self.assertEqual(m.weights,[{'rootdummy':1.}]*3)
    raw=bytearray(p.with_suffix('.mdx').read_bytes());struct.pack_into('<4f',raw,32,0.,0.,0.,0.);p.with_suffix('.mdx').write_bytes(raw);self.assertEqual(read_kotor(p).meshes[0].weights[0],{'body':1.})

 def test_duplicate_mesh_names_are_distinct_by_identity(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=fixture(Path(tmp));raw=bytearray(p.read_bytes());struct.pack_into('<H',raw,656,0);p.write_bytes(raw);s=read_kotor(p);self.assertEqual(len(s.world),2);self.assertTrue(s.meshes[0].name.startswith('rootdummy__node_'));self.assertEqual(len(s.metadata['sourceNodeNames']),2)

 def test_missing_mdx_console_and_truncation_rejected(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=fixture(Path(tmp));p.with_suffix('.mdx').unlink()
   with self.assertRaisesRegex(FileNotFoundError,'matching'):read_kotor(p)
   p=fixture(Path(tmp));raw=bytearray(p.read_bytes());struct.pack_into('<I',raw,12,4254992);p.write_bytes(raw)
   with self.assertRaisesRegex(ValueError,'PC binary'):read_kotor(p)
   p=fixture(Path(tmp));p.write_bytes(p.read_bytes()[:-1])
   with self.assertRaisesRegex(ValueError,'size mismatch'):read_kotor(p)

 def test_cycles_bad_channels_and_skin_indices_rejected(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);p=fixture(root);raw=bytearray(p.read_bytes());struct.pack_into('<I',raw,412,512);p.write_bytes(raw)
   with self.assertRaisesRegex(ValueError,'Cyclic'):read_kotor(p)
   p=fixture(root);raw=bytearray(p.read_bytes());struct.pack_into('<I',raw,732+260,64);p.write_bytes(raw)
   with self.assertRaisesRegex(ValueError,'channel'):read_kotor(p)
   p=fixture(root);raw=bytearray(p.with_suffix('.mdx').read_bytes());struct.pack_into('<f',raw,48,7.);p.with_suffix('.mdx').write_bytes(raw)
   with self.assertRaisesRegex(ValueError,'bone map'):read_kotor(p)

 def test_alpha_controller_hides_mesh(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=fixture(Path(tmp));raw=bytearray(p.read_bytes());struct.pack_into('<3I',raw,652+56,1300,1,1);struct.pack_into('<3I',raw,652+68,1320,2,2);struct.pack_into('<I4HB3s',raw,1312,132,0,1,0,1,1,b'\0'*3);struct.pack_into('<2f',raw,1332,0.,0.);p.write_bytes(raw)
   with self.assertRaisesRegex(ValueError,'No visible'):read_kotor(p)

 def test_external_appearance_texture_needs_explicit_override(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);p=fixture(root);raw=bytearray(p.read_bytes());raw[820:852]=b'NULL'+b'\0'*28;p.write_bytes(raw)
   with self.assertRaisesRegex(ValueError,'Diffuse override'):read_kotor(p)
   source=read_kotor(p,diffuse_override=root/'test.tpc');self.assertEqual(len(source.meshes),1);self.assertEqual(source.materials['test'].texture,root/'test.tpc')

 def test_tpc_orientation_and_dxt1_dxt5(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'image.tpc';texture(p);image,txi=tpc(p);self.assertEqual(image.getpixel((0,0)),(0,0,255,255));self.assertEqual(image.getpixel((0,1)),(255,0,0,255));self.assertEqual(txi,'')
   for encoding in (2,4):
    texture(p,encoding,True);image,_=tpc(p);self.assertEqual(image.size,(4,4));self.assertEqual(image.getpixel((2,2)),(255,0,0,255))
   p.write_bytes(p.read_bytes()[:-1])
   with self.assertRaises(ValueError):tpc(p)

if __name__=='__main__':unittest.main()
