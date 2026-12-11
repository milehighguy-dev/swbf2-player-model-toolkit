"""Asset-free first-person extraction and source-geometry regressions."""
import copy,unittest
from unittest.mock import patch
import numpy as np
from standalone.firstperson import arm_vertex_mask,export
from standalone.model import Mesh,Material
from standalone.msh import Scene,Node

def frame(x):
 m=np.eye(4);m[0,3]=x;return m

def fixture():
 bind={};nodes=[Node('dummyroot'),Node('bone_shoulders','dummyroot')];meshes=[]
 for side,sign in [('l',-1),('r',1)]:
  upper,fore,hand=[f'bone_{side}_{n}' for n in ['upperarm','forearm','hand']]
  bind.update({upper:frame(0),fore:frame(sign),hand:frame(sign*2)})
  nodes.extend([Node(fore,'bone_shoulders',frame(sign)),Node(f'bone_{side}_wrist',fore,frame(sign))])
  columns=[.2,.65,1.2,1.75,1.9,2.05,2.3];positions=[];uv=[];weights=[]
  for i,x in enumerate(columns):
   for y in [-.1,.1]:
    positions.append([sign*x,y,0]);uv.append([i/6,float(y>0)])
    weights.append({upper:1.} if x<1 else {fore:1.} if x<1.9 else {fore:.5,hand:.5} if x<2 else {hand:1.})
  tris=[[i*2,i*2+1,i*2+2] for i in range(6)]+[[i*2+1,i*2+3,i*2+2] for i in range(6)]
  meshes.append(Mesh(side,np.array(positions),np.tile([0.,0,1],(14,1)),np.array(uv),np.array(tris),weights,'outfit'))
 nodes.append(Node('hp_weapons','bone_r_wrist'))
 return Scene('reference',nodes),meshes,bind,{'outfit':Material('outfit')}

class FirstPersonTests(unittest.TestCase):
 def test_upper_arm_included_but_shoulder_excluded(self):
  _,meshes,bind,_=fixture()
  for mesh,side in zip(meshes,['l','r']):
   selected=arm_vertex_mask(mesh.positions,mesh.weights,bind,side)
   self.assertFalse(selected[:2].any())
   self.assertTrue(selected[2:].all())
   self.assertFalse(arm_vertex_mask(mesh.positions,mesh.weights,bind,'r' if side=='l' else 'l').any())

 def test_bent_distal_hand_is_retained(self):
  _,meshes,bind,_=fixture();mesh=meshes[0]
  mesh.positions[-1]=[0,0,0]  # Hand folds back past the shoulder cutoff plane.
  self.assertTrue(arm_vertex_mask(mesh.positions,mesh.weights,bind,'l')[-1])

 def test_degenerate_upper_arm_fails_clearly(self):
  _,meshes,bind,_=fixture();bind['bone_l_forearm']=bind['bone_l_upperarm'].copy()
  with self.assertRaisesRegex(ValueError,'shoulder and elbow'):arm_vertex_mask(meshes[0].positions,meshes[0].weights,bind,'l')

 def test_export_keeps_source_topology_uvs_and_wrist_crossing(self):
  reference,meshes,bind,materials=fixture();before=copy.deepcopy(meshes)
  with patch('standalone.firstperson.read',return_value=reference):scene,report=export('unused',meshes,bind,materials,'test','bone')
  output=scene.nodes[-1].meshes
  self.assertEqual([len(m.triangles) for m in output],[10,10])
  for original,arm,side in zip(meshes,output,['l','r']):
   np.testing.assert_array_equal(arm.uv,original.uv[2:])
   self.assertTrue(all(n.startswith(f'bone_{side}_') for row in arm.weights for n in row))
   self.assertGreater(report[side]['wristCrossingTriangles'],0)
   self.assertEqual(report[side]['introducedWristBoundaryEdges'],0)
   self.assertFalse(report[side]['stockGeometrySubstituted'])
  for a,b in zip(meshes,before):
   np.testing.assert_array_equal(a.positions,b.positions);np.testing.assert_array_equal(a.triangles,b.triangles)

 def test_named_presets_do_not_run_local_wrist_sculpting(self):
  reference,meshes,bind,materials=fixture()
  for profile in ['quarren','klatooinian']:
   with patch('standalone.firstperson.read',return_value=reference) as reader:
    scene,report=export('unused',meshes,bind,materials,'test',profile)
   self.assertEqual(reader.call_count,1)  # No rifle-idle animation or repair pass.
   self.assertEqual([len(m.triangles) for m in scene.nodes[-1].meshes],[10,10])
   self.assertTrue(all(not row['wristVolumeCorrectionApplied'] for row in report.values()))
   self.assertTrue(all(row['sourceGeometryRetained'] for row in report.values()))

if __name__=='__main__':unittest.main()
