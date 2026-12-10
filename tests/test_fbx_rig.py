"""Asset-free FBX graph and socket regressions: no source game files needed."""
import copy,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from scipy.spatial.transform import Rotation
from PIL import Image
from standalone.readers import read_fbx,fbx_local
from standalone.calibration import socket_attachment,twist_degrees,roll_hand_preserving_attachment,calibrate_wrist_roll
from standalone.rig import Rig
from standalone.msh import Scene,crc


def node(name,props=(),children=()):return name,list(props),list(children)
def properties(**values):return node('Properties70',children=[node('P',(key,'Vector3D','','A',*value)) for key,value in values.items()])
def model(i,name,parent_translation=(0,0,0)):
 return node('Model',(i,name,'LimbNode'),[properties(**{'Lcl Translation':parent_translation})])
def cluster(i,boneworld):
 return node('Deformer',(i,'skin_cluster','Cluster'),[node('Indexes',([0,1,2],)),node('Weights',([1.,1,1],)),node('Transform',(np.linalg.inv(boneworld).T.ravel(),)),node('TransformLink',(boneworld.T.ravel(),))])
def geometry(i,name):
 return node('Geometry',(i,name,'Mesh'),[node('Vertices',([0.,0,0,1,0,0,0,1,0],)),node('PolygonVertexIndex',([0,1,-3],))])
def fixture():
 bind=np.eye(4);bind[:3,:3]=Rotation.from_euler('z',30,degrees=True).as_matrix();bind[:3,3]=[2,3,4]
 # Deliberately different scene pose: the socket must follow skin bind data.
 objects=[model(1,'Scaler'),model(2,'Right_elbwJNT'),model(3,'Right_wrstJNT',(9,9,9)),model(4,'Right_wpn_offsetJNT',(0,.02,0)),model(5,'Right_wpnJNT',(.08,0,0)),model(6,'body'),geometry(7,'body'),node('Deformer',(8,'skin','Skin')),cluster(9,bind),node('Material',(10,'mat','Material'))]
 # The wrist has THREE outgoing links. Deformer links must not replace parent.
 links=[(2,1),(3,2),(4,3),(5,4),(6,1),(7,6),(8,7),(9,8),(3,9),(10,6),(3,11)]
 objects.append(node('Deformer',(11,'second_cluster','Cluster'),[node('Indexes',([],)),node('Weights',([],)),node('Transform',(np.linalg.inv(bind).T.ravel(),)),node('TransformLink',(bind.T.ravel(),))]))
 return objects,links,bind

class FbxGraphTests(unittest.TestCase):
 def load(self,objects,links):
  with tempfile.TemporaryDirectory() as tmp:
   Image.new('RGB',(4,4),'red').save(Path(tmp)/'mat.png')
   tree=[node('Objects',children=objects),node('Connections',children=[node('C',('OO',a,b)) for a,b in links])]
   with patch('standalone.readers.fbx_tree',return_value=tree):return read_fbx(Path(tmp)/'renamed.fbx')

 def test_skin_connections_cannot_replace_bone_parents(self):
  objects,links,bind=fixture();source=self.load(objects,links)
  self.assertEqual(source.parents['Right_wrstJNT'],'Right_elbwJNT')
  self.assertEqual(source.parents['Right_wpnJNT'],'Right_wpn_offsetJNT')
  local=np.linalg.inv(source.world['Right_wrstJNT'])@source.world['Right_wpnJNT']
  np.testing.assert_allclose(local[:3,3],[.08,.02,0],atol=1e-12)
  np.testing.assert_allclose(local[:3,:3],np.eye(3),atol=1e-12)
  reverse=self.load(list(reversed(objects)),list(reversed(links)))
  self.assertEqual(source.parents,reverse.parents)
  for name in source.world:np.testing.assert_allclose(source.world[name],reverse.world[name],atol=1e-12)

 def test_socket_descendant_weapon_is_excluded(self):
  objects,links,_=fixture();objects.extend([model(12,'weapon'),geometry(13,'weapon')]);links.extend([(12,5),(13,12),(8,13),(10,12)])
  source=self.load(objects,links);self.assertEqual(len(source.meshes),1);self.assertEqual(source.metadata['excludedWeaponMeshes'],['weapon'])

 def test_skinned_weapon_is_excluded_even_outside_socket_hierarchy(self):
  objects,links,bind=fixture();objects.extend([model(12,'weapon'),geometry(13,'weapon'),node('Deformer',(14,'weapon_skin','Skin')),cluster(15,bind)])
  links.extend([(12,1),(13,12),(14,13),(15,14),(5,15),(10,12)])
  source=self.load(objects,links);self.assertEqual(len(source.meshes),1);self.assertEqual(source.metadata['excludedWeaponMeshes'],['weapon'])

 def test_mixed_body_and_weapon_surface_keeps_only_body_triangles(self):
  objects,links,bind=fixture()
  objects[6]=node('Geometry',(7,'body','Mesh'),[node('Vertices',([0.,0,0,1,0,0,0,1,0,0,0,1,1,0,1,0,1,1],)),node('PolygonVertexIndex',([0,1,-3,3,4,-6],))])
  gun=cluster(15,bind);gun[2][0][1][0]=np.array([3,4,5])
  objects.append(gun);links.extend([(15,8),(5,15)])
  source=self.load(objects,links);self.assertEqual(len(source.meshes[0].triangles),1);self.assertEqual(source.metadata['excludedWeaponTriangles'],{'body':1})

 def test_secondary_rig_does_not_replace_primary_semantic_names(self):
  objects,links,_=fixture();objects.extend([model(20,'Scaler'),model(21,'Right_wrstJNT')]);links.append((21,20))
  source=self.load(objects,links);self.assertEqual(source.parents['Right_wrstJNT'],'Right_elbwJNT');self.assertEqual(source.metadata['primaryRig'],'Scaler')
  self.assertEqual(len([n for n in source.world if n.startswith('Right_wrstJNT#')]),1)

 def test_conflicting_model_parents_are_rejected(self):
  objects,links,_=fixture();links.append((3,1))
  with self.assertRaisesRegex(ValueError,'multiple model parents'):self.load(objects,links)

 def test_inconsistent_bind_matrices_are_rejected(self):
  objects,links,_=fixture();bad=np.eye(4);bad[:3,3]=[99,99,99];objects[-1]=cluster(11,bad)
  with self.assertRaisesRegex(ValueError,'Inconsistent FBX bone bind'):self.load(objects,links)

 def test_rotation_stack_honors_pivots_and_post_inverse(self):
  m=fbx_local({'Lcl Rotation':[0,0,90],'PreRotation':[0,0,20],'PostRotation':[0,0,20],'RotationPivot':[1,0,0]})
  np.testing.assert_allclose(m[:3,:3],Rotation.from_euler('z',90,degrees=True).as_matrix(),atol=1e-12)
  np.testing.assert_allclose((m@np.array([1,0,0,1]))[:3],[1,0,0],atol=1e-12)

 def test_non_xyz_rotation_order_keeps_angles_on_their_named_axes(self):
  expected=Rotation.from_euler('xzy',[10,30,20],degrees=True).as_matrix()
  np.testing.assert_allclose(fbx_local({'RotationOrder':[1],'Lcl Rotation':[10,20,30]})[:3,:3],expected,atol=1e-12)


class SocketTransferTests(unittest.TestCase):
 def test_socket_translation_and_orientation_follow_source_not_mesh(self):
  wrist=np.eye(4);wrist[:3,:3]=Rotation.from_euler('xyz',[20,-30,10],degrees=True).as_matrix();wrist[:3,3]=[1,2,3]
  local=np.eye(4);local[:3,3]=[-.08,.02,.03];local[:3,:3]=Rotation.from_euler('z',15,degrees=True).as_matrix()
  source=SimpleNamespace(world={'Right_wrstJNT':wrist,'Right_wpnJNT':wrist@local},parents={'Right_wpnJNT':'Right_wrstJNT'},metadata={'weaponSockets':{'r':'Right_wpnJNT'}})
  stockhand=np.eye(4);stockhp=np.eye(4);stockhp[:3,3]=[-.16,0,-.04];rig=SimpleNamespace(stock={'bone_r_hand':stockhand,'hp_weapons':stockhp});fit=np.eye(4);fit[:3,:3]=Rotation.from_euler('x',50,degrees=True).as_matrix();fit[:3,3]=[4,5,6];contact=np.array([-.09,0,0]);rest={'bone_r_hand':fit@wrist}
  hand,hp,report=socket_attachment(rig,source,{'bone_r_hand':'Right_wrstJNT'},{'bone_r_hand':fit},rest,'r',contact)
  delta=stockhp.copy();delta[:3,3]-=contact
  np.testing.assert_allclose(hand,fit@wrist,atol=1e-12);np.testing.assert_allclose(hp,fit@wrist@local@delta,atol=1e-12)
  moved=copy.deepcopy(source);moved.world['Right_wpnJNT'][:3,3]+=wrist[:3,:3]@np.array([.01,0,0])
  _,changed,_=socket_attachment(rig,moved,{'bone_r_hand':'Right_wrstJNT'},{'bone_r_hand':fit},rest,'r',contact)
  np.testing.assert_allclose(changed[:3,3]-hp[:3,3],fit[:3,:3]@wrist[:3,:3]@np.array([.01,0,0]),atol=1e-12)

 def test_missing_socket_fails_instead_of_guessing_a_grip(self):
  source=SimpleNamespace(world={},metadata={})
  with self.assertRaisesRegex(ValueError,'missing'):socket_attachment(None,source,{'bone_r_hand':'wrist'},{},{},'r',None)

class WristRollTests(unittest.TestCase):
 def test_swing_is_separated_from_joint_axis_roll(self):
  swing=Rotation.from_euler('z',35,degrees=True);roll=Rotation.from_euler('x',-56,degrees=True)
  self.assertAlmostEqual(twist_degrees((swing*roll).as_matrix()),-56,places=10)
  self.assertAlmostEqual(twist_degrees(swing.as_matrix()),0,places=10)

 def test_held_prop_is_not_a_firearm_grip_reference(self):
  hand=np.eye(4);fore=np.eye(4);hp=np.eye(4);stock={};world={};inverse={};poses={}
  for side,word in [('l','Left'),('r','Right')]:
   h=f'bone_{side}_hand';f=f'bone_{side}_forearm';stock[h]=hand.copy();stock[f]=fore.copy();stock['hp_weapons' if side=='r' else 'hp_weapons_l']=hp.copy();inverse[h]=word+'_wrstJNT';inverse[f]=word+'_elbwJNT';world[inverse[h]]=hand.copy();world[inverse[f]]=fore.copy()
   local=np.eye(4);local[:3,:3]=Rotation.from_euler('x',-60,degrees=True).as_matrix();poses[side]={'parent':inverse[f],'localMatrix':local.tolist(),'heldSocketChildren':['cup_prop_pre']}
  rig=SimpleNamespace(stock=stock,pose=lambda _:stock);source=SimpleNamespace(world=world,metadata={'prefabWristPose':poses});out=copy.deepcopy(stock)
  report=calibrate_wrist_roll(rig,source,inverse,out)
  self.assertEqual(report['r']['appliedDegrees'],0);self.assertEqual(report['l']['appliedDegrees'],0)
  poses['r']['heldSocketChildren']=['rfl_example_pre'];report=calibrate_wrist_roll(rig,source,inverse,out)
  self.assertAlmostEqual(report['r']['appliedDegrees'],-60,places=10);self.assertEqual(report['l']['appliedDegrees'],0)

 def test_inverse_bind_roll_preserves_absolute_animated_weapon_tracks(self):
  fore=np.eye(4);fore[:3,3]=[.2,.3,1.2];hand=fore.copy();hand[:3,3]+=[.3,0,0];hp=hand.copy();hp[:3,3]+=[.12,.02,-.03]
  stock={'bone_r_forearm':fore,'bone_r_hand':hand,'hp_weapons':hp};rig=Rig.__new__(Rig);rig.stock=stock;rig.parents={'bone_r_forearm':None,'bone_r_hand':'bone_r_forearm','hp_weapons':'bone_r_hand'}
  changed=copy.deepcopy(stock);roll_hand_preserving_attachment(changed,'r',-46.)
  self.assertAlmostEqual(twist_degrees(np.linalg.inv(hand)@changed['bone_r_hand']),46.,places=10)
  np.testing.assert_allclose(np.linalg.inv(changed['bone_r_hand'])@changed['hp_weapons'],np.linalg.inv(hand)@hp,atol=1e-12)
  for angle in (-90,-20,0,35,120):
   clip=Scene('clip',[]);clip.animation={crc(n):([(0,[.1,.2,.3])],[(0,Rotation.from_euler('xyz',[angle,15,-30],degrees=True).as_quat())]) for n in stock};rig.clip=clip
   before=rig.pose(stock);after=rig.pose(changed)
   np.testing.assert_allclose(before['hp_weapons'],after['hp_weapons'],atol=1e-12)
   np.testing.assert_allclose(before['bone_r_hand'],after['bone_r_hand'],atol=1e-12)

if __name__=='__main__':unittest.main()
