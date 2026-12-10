"""Regression checks for native formats and the asset-free packaged runtime."""
import struct,tempfile,unittest
from pathlib import Path
import numpy as np
from standalone.model import quantize
from standalone.msh import Scene,Node,read,save,crc
from standalone.readers import Binary,fbx_tree,read_jka,read_bh,read_fbx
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

 def test_fbx_preserves_asymmetric_uvs_through_msh_export(self):
  """Independent binary fixture: the FBX-to-MSH boundary must not invert V."""
  from PIL import Image
  def node(name,props=(),children=()):return name,props,children
  def property(value):
   if isinstance(value,str):data=value.encode();return b'S'+struct.pack('<I',len(data))+data
   if isinstance(value,int):return b'L'+struct.pack('<q',value)
   array=np.asarray(value);kind=b'i' if array.dtype.kind in 'iu' else b'd';data=array.astype('<i4' if kind==b'i' else '<f8').tobytes();return kind+struct.pack('<III',array.size,0,len(data))+data
  def encode(n,at):
   name,props,children=n;name=name.encode();data=b''.join(property(p) for p in props);cursor=at+13+len(name)+len(data);body=b''
   for child in children:raw=encode(child,cursor);body+=raw;cursor+=len(raw)
   body+=b'\0'*13;return struct.pack('<IIIB',cursor+13,len(props),len(data),len(name))+name+data+body
  expected=np.array([[.13,.21],[.87,.32],[.24,.91]])
  geometry=node('Geometry',(3,'sample_mesh','Mesh'),[
   node('Vertices',([0.,0,0,1,0,0,0,1,0],)),node('PolygonVertexIndex',([0,1,-3],)),
   node('LayerElementNormal',(0,),[node('MappingInformationType',('ByPolygonVertex',)),node('ReferenceInformationType',('Direct',)),node('Normals',([0.,0,1]*3,))]),
   node('LayerElementUV',(0,),[node('MappingInformationType',('ByPolygonVertex',)),node('ReferenceInformationType',('IndexToDirect',)),node('UV',(expected.ravel(),)),node('UVIndex',([0,1,2],))])])
  objects=node('Objects',(),[node('Model',(1,'sample_mesh','Mesh')),node('Model',(2,'pelvicJNT','LimbNode')),geometry,node('Deformer',(4,'skin','Skin')),node('Deformer',(5,'cluster','Cluster'),[node('Indexes',([0,1,2],)),node('Weights',([1.,1,1],)),node('Transform',(np.eye(4).ravel(),)),node('TransformLink',(np.eye(4).ravel(),))]),node('Material',(6,'testmat','Material'))])
  connections=node('Connections',(),[node('C',('OO',a,b)) for a,b in [(3,1),(4,3),(5,4),(2,5),(6,1)]])
  data=b'Kaydara FBX Binary  \0\x1a\0'+struct.pack('<I',7400)
  for n in (objects,connections):data+=encode(n,len(data))
  data+=b'\0'*13
  with tempfile.TemporaryDirectory() as tmp:
   folder=Path(tmp);path=folder/'fixture.fbx';path.write_bytes(data);Image.new('RGB',(4,4),'red').save(folder/'testmat.png');source=read_fbx(path)
   np.testing.assert_array_equal(source.meshes[0].uv,expected)
   sc=Scene('uv_fixture',[Node('pelvicJNT',local=np.eye(4),kind=3),Node('body',local=np.eye(4),kind=1,meshes=source.meshes)],source.materials);out=folder/'fixture.msh';save(out,sc)
   np.testing.assert_allclose(read(out).nodes[1].meshes[0].uv,expected,atol=1e-7)

if __name__=='__main__':unittest.main()
