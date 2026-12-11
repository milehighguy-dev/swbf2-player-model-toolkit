"""Root-free contact must be one translation, never a deformation or motion scale."""
import copy,tempfile,unittest
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from standalone.rig import Rig,GROUND_PARENT
from standalone.model import Mesh
from standalone.msh import Scene,crc,save,read
from standalone.convert import skeleton_bank_name

class GroundBakeTests(unittest.TestCase):
 def fixture(self,low=False):
  rig=Rig.__new__(Rig);root='bone_pelvis' if low else 'bone_root';foot='bone_l_calf' if low else 'bone_l_foot';hand='bone_r_forearm' if low else 'bone_r_hand'
  parents={root:None,'bone_head':root,foot:root,hand:root,'hp_weapons':hand};rest={n:np.eye(4) for n in parents};rest[root][2,3]=1.;rest['bone_head'][2,3]=1.8;rest[foot][2,3]=.12;rest[hand][:3,3]=[.3,0,1.3];rest['hp_weapons'][:3,3]=[.35,.2,1.3]
  clip=Scene('test',[],animation={crc(root):([(0,np.array([0.,0,1.])),(10,np.array([.3,.2,.5]))],[(0,np.array([0.,0,0,1.])),(10,Rotation.from_euler('z',85,degrees=True).as_quat())]),crc(foot):([(0,np.array([99.,0,-99.]))],[(0,np.array([0.,0,0,1.]))])})
  if low:rig.lowparents=parents;rig.lowstock=copy.deepcopy(rest);rig.lowclip=clip
  else:rig.parents=parents;rig.stock=copy.deepcopy(rest);rig.clip=clip
  mesh=Mesh('feet',np.array([[0.,0,.06],[.1,0,.06],[0,.1,.06]]),np.tile([0.,0,1],(3,1)),np.zeros((3,2)),np.array([[0,1,2]]),[{foot:1.}]*3,'')
  return rig,rest,mesh,root,foot

 def test_bake_preserves_mesh_and_existing_bind_worlds(self):
  for low in [False,True]:
   rig,rest,mesh,_,_=self.fixture(low);before=copy.deepcopy(mesh);baked,report=rig.bake_ground([mesh],rest,low)
   self.assertAlmostEqual(rig.sole_height([mesh],baked,low),0.,places=12)
   self.assertEqual(report['nativeRootScale'],1.)
   for n in rest:np.testing.assert_array_equal(rest[n],baked[n])
   np.testing.assert_array_equal(mesh.positions,before.positions);np.testing.assert_array_equal(mesh.normals,before.normals);np.testing.assert_array_equal(mesh.uv,before.uv);self.assertEqual(mesh.weights,before.weights)

 def test_every_joint_gets_identical_offset_in_every_pose(self):
  for low in [False,True]:
   rig,rest,mesh,root,_=self.fixture(low);baked,report=rig.bake_ground([mesh],rest,low);shift=np.eye(4);shift[:3,3]=report['offsetMeters']
   for frame in [0,2,5,10]:
    old=rig.pose(rest,low,frame=frame);new=rig.pose(baked,low,frame=frame)
    for n in old:np.testing.assert_allclose(new[n],shift@old[n],atol=1e-12)
   old0=rig.pose(rest,low,frame=0)[root][:3,3];old10=rig.pose(rest,low,frame=10)[root][:3,3];new0=rig.pose(baked,low,frame=0)[root][:3,3];new10=rig.pose(baked,low,frame=10)[root][:3,3]
   np.testing.assert_allclose(new10-new0,old10-old0,atol=1e-12)

 def test_scene_and_bank_have_same_static_parent_and_preserve_binds(self):
  for low in [False,True]:
   rig,rest,mesh,root,_=self.fixture(low);baked,_=rig.bake_ground([mesh],rest,low)
   for bank in [False,True]:
    scene=rig.scene('test',baked,[],{},low,bank);nodes={n.name:n for n in scene.nodes};world=scene.worlds();self.assertEqual(nodes[root].parent,GROUND_PARENT)
    for n in rest:np.testing.assert_allclose(world[n],rest[n],atol=1e-12)
    with tempfile.TemporaryDirectory() as d:
     p=Path(d)/'pose.msh';save(p,scene,animation=bank);readback=read(p);np.testing.assert_allclose(readback.worlds()[root],rest[root],atol=1e-7)
     if bank:self.assertIn(crc(GROUND_PARENT),readback.animation)

 def test_low_limb_translation_tracks_are_ignored(self):
  rig,rest,_,root,foot=self.fixture(True);pose=rig.pose(rest,True);np.testing.assert_allclose(pose[foot][:3,3],rest[foot][:3,3],atol=1e-12)
  np.testing.assert_allclose(pose[root][:3,3],[0,0,1],atol=1e-12)

 def test_double_bake_and_missing_support_are_rejected(self):
  rig,rest,mesh,_,_=self.fixture();baked,_=rig.bake_ground([mesh],rest)
  with self.assertRaisesRegex(ValueError,'already'):rig.bake_ground([mesh],baked)
  mesh.weights=[{'bone_head':1.}]*3
  with self.assertRaisesRegex(ValueError,'support feet'):rig.bake_ground([mesh],rest)

 def test_bank_identity_tracks_baked_state(self):
  rig,rest,mesh,_,_=self.fixture();baked,_=rig.bake_ground([mesh],rest);a=skeleton_bank_name('unit','.fbx',rest,rest);b=skeleton_bank_name('unit','.fbx',baked,rest)
  self.assertNotEqual(a,b);self.assertEqual(b,skeleton_bank_name('unit','.fbx',dict(reversed(list(baked.items()))),rest))

if __name__=='__main__':unittest.main()
