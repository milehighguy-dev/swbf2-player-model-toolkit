import unittest,tempfile,copy,struct
from pathlib import Path
import numpy as np
from standalone.height import surface_quantile
from standalone.msh import Scene,Node,save,read,crc,fields
from standalone.rig import Rig
from standalone.model import Mesh
from porter.native_bake import edit,GROUND


class NativeScaleTests(unittest.TestCase):
 def test_surface_quantile_is_independent_of_tessellation(self):
  tri=np.array([[[0.,0,0],[1,0,1],[0,1,1]]]);a,b,c=tri[0];ab=(a+b)/2;ac=(a+c)/2;bc=(b+c)/2
  split=np.array([[a,ab,ac],[ab,b,bc],[ac,bc,c],[ab,bc,ac]])
  self.assertAlmostEqual(surface_quantile(tri),surface_quantile(split),places=12)
  self.assertAlmostEqual(surface_quantile(tri),np.sqrt(.9),places=12)

 def test_thin_antenna_does_not_define_body_top(self):
  head=np.array([[[0.,0,1.],[1,0,2],[0,1,2]]]);antenna=np.array([[[0.,0,2],[.00001,0,20],[0,.00001,20]]])
  self.assertLess(abs(surface_quantile(np.concatenate([head,antenna]))-surface_quantile(head)),.001)

 def test_native_bake_preserves_bind_worlds_and_adds_matching_base_keys(self):
  nodes=[Node('DummyRoot'),Node('body','DummyRoot'),Node('bone_root','body'),Node('bone_head','bone_root')];nodes[2].local[2,3]=1.;nodes[3].local[2,3]=.5
  with tempfile.TemporaryDirectory() as d:
   path=Path(d)/'basepose.msh';save(path,Scene('fixture',nodes),animation=True);data=path.read_bytes();old=read(path);path.write_bytes(edit(data,1.2,ground_offset=[0,0,-.2]));new=read(path)
   for n in ('bone_root','bone_head'):np.testing.assert_allclose(new.worlds()[n][:3,3],old.worlds()[n][:3,3]*1.2,atol=1e-7)
   np.testing.assert_allclose(new.worlds()[GROUND][:3,3],[0,0,-.2],atol=1e-7)
   root=next(n for n in new.nodes if n.name=='bone_root');self.assertEqual(root.parent,GROUND)
   np.testing.assert_allclose(new.animation[crc('bone_root')][0][0][1],root.local[:3,3],atol=1e-7)
   with self.assertRaisesRegex(ValueError,'already baked'):edit(path.read_bytes(),ground_offset=[0,0,0])

 def test_inserted_parent_is_ordered_and_vertex_envelopes_keep_bone_names(self):
  mesh=Mesh('body',np.array([[0.,0,0],[1,0,0],[0,1,0]]),np.tile([0.,0,1.],(3,1)),np.zeros((3,2)),np.array([[0,1,2]]),[{'bone_root':1.}]*3,'mat')
  from standalone.model import Material
  scene=Scene('fixture',[Node('DummyRoot'),Node('body','DummyRoot',kind=1,meshes=[mesh]),Node('bone_root','body')],{'mat':Material('mat')})
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'test.msh';save(p,scene);p.write_bytes(edit(p.read_bytes(),ground_offset=[0,0,-.2]));result=read(p);indices={n.name:i for i,n in enumerate(result.nodes)}
   for n in result.nodes:
    if n.parent:self.assertLess(indices[n.parent],indices[n.name])
   self.assertEqual(next(m for n in result.nodes for m in n.meshes).weights,mesh.weights)

 def test_offset_bake_preserves_opaque_cloth_payload(self):
  # A synthetic opaque scene field ensures the field editor does not re-export cloth.
  from standalone.msh import chunk
  nodes=[Node('DummyRoot'),Node('bone_root','DummyRoot')]
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'test.msh';save(p,Scene('fixture',nodes));root=dict(fields(p.read_bytes()))[b'HEDR'];data=chunk(b'HEDR',root+chunk(b'CLTH',b'opaque cloth bytes'))
   baked=edit(data,ground_offset=[0,0,.1]);self.assertIn(chunk(b'CLTH',b'opaque cloth bytes'),baked)
   with self.assertRaisesRegex(ValueError,'Scaling opaque cloth'):edit(data,1.1)

 def fake_rig(self):
  rig=Rig.__new__(Rig);rig.parents={'bone_root':None,'bone_head':'bone_root','bone_l_foot':'bone_root','bone_r_foot':'bone_root','bone_r_hand':'bone_root','hp_weapons':'bone_r_hand'};rig.stock={n:np.eye(4) for n in rig.parents};rig.stock['bone_root'][2,3]=1.;rig.stock['bone_head'][2,3]=2.;rig.stock['bone_r_hand'][2,3]=1.5
  for n in ('bone_l_foot','bone_r_foot'):rig.stock[n][2,3]=.1
  rig.clip=Scene('clip',[],animation={crc('bone_root'):([(0,np.array([0.,0,1.]))],[(0,np.array([0.,0,0,1.]))])});return rig

 def test_ground_bake_uses_default_root_scale_and_preserves_root_motion(self):
  rig=self.fake_rig();rest=copy.deepcopy(rig.stock);mesh=Mesh('foot',np.array([[0.,0,.05],[.1,0,.05],[0,.1,.05]]),np.tile([0.,0,1.],(3,1)),np.zeros((3,2)),np.array([[0,1,2]]),[{'bone_l_foot':1.}]*3,'')
  baked,report=rig.bake_ground([mesh],rest);self.assertEqual(report['nativeRootScale'],1.);self.assertAlmostEqual(rig.sole_height([mesh],baked),0.,places=12)
  a=rig.pose(baked)['bone_head'][:3,3];rig.clip.animation[crc('bone_root')][0][0][1][2]+=.2;b=rig.pose(baked)['bone_head'][:3,3];np.testing.assert_allclose(b-a,[0,0,.2],atol=1e-12)

 def test_low_pose_uses_base_limb_translations_and_absolute_pelvis_track(self):
  rig=Rig.__new__(Rig);rig.lowparents={'bone_pelvis':None,'bone_r_forearm':'bone_pelvis','bone_l_calf':'bone_pelvis','hp_weapons':'bone_r_forearm'};rig.lowstock={n:np.eye(4) for n in rig.lowparents};rig.lowstock['bone_pelvis'][2,3]=1.;rig.lowstock['bone_l_calf'][2,3]=.5
  rest=copy.deepcopy(rig.lowstock);rest['bone_l_calf'][2,3]=.4
  rig.lowclip=Scene('low',[],animation={crc('bone_pelvis'):([(0,np.array([0.,0,1.]))],[]),crc('bone_l_calf'):([(0,np.array([0.,0,-99.]))],[])})
  posed=rig.pose(rest,low=True);self.assertAlmostEqual(posed['bone_l_calf'][2,3],.4)
