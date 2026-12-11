import unittest
import numpy as np
from scipy.spatial.transform import Rotation
from standalone.calibration import support_normal,palm_center,calibrate_feet
from standalone.model import Mesh

class CalibrationTests(unittest.TestCase):
 def test_bh_shoulder_accessory_weights_follow_arm_without_replacing_arm_landmark(self):
  from standalone.rig import weight_bone
  parents={'shoulder_L':None,'arm_L1':'shoulder_L','shoulder_pad_L':'shoulder_L','pad_child':'shoulder_pad_L'};mapping={'shoulder_L':'bone_l_clavicle','arm_L1':'bone_l_upperarm'}
  self.assertEqual(weight_bone('shoulder_pad_L',parents,mapping,'swbh'),'bone_l_upperarm');self.assertEqual(weight_bone('pad_child',parents,mapping,'swbh'),'bone_l_upperarm');self.assertEqual(weight_bone('shoulder_L',parents,mapping,'swbh'),'bone_l_clavicle')
  self.assertEqual(weight_bone('shoulder_pad_L',parents,mapping,'jka'),'bone_l_clavicle');self.assertEqual(mapping,{'shoulder_L':'bone_l_clavicle','arm_L1':'bone_l_upperarm'})

 def test_measured_ankle_correction_levels_both_soles_without_changing_mesh(self):
  rest={};pose={};points=[];triangles=[];weights=[]
  for side,x,angle in [('l',-.15,11.),('r',.15,-13.)]:
   foot='bone_'+side+'_foot';toe='bone_'+side+'_toe';m=np.eye(4);m[:3,3]=[x,0,.12];rest[foot]=m.copy();rest[toe]=m.copy();rotation=Rotation.from_euler('xy',[angle,7.],degrees=True).as_matrix()
   for n in [foot,toe]:pose[n]=m.copy();pose[n][:3,:3]=rotation
   base=len(points);points.extend([[x-.06,-.1,0],[x+.06,-.1,0],[x+.06,.14,0],[x-.06,.14,0]]);triangles.extend([[base,base+2,base+1],[base,base+3,base+2]]);weights.extend([{foot:1.}]*4)
  class Rig:
   def pose(self,unused):return pose
  mesh=Mesh('boots',np.array(points),np.tile([0.,0.,-1.],(8,1)),np.zeros((8,2)),np.array(triangles),weights,'boots');original=mesh.positions.copy();out,report=calibrate_feet(Rig(),rest,[mesh])
  for side in ['l','r']:
   self.assertGreater(report[side]['correctionDegrees'],10.);self.assertLess(report[side]['finalSoleTiltDegrees'],1e-5)
  np.testing.assert_array_equal(mesh.positions,original);self.assertEqual(mesh.weights,weights)

 def test_support_uses_sole_not_upper_boot(self):
  p=np.array([[-.08,-.1,-.1],[.08,-.1,-.1],[.08,.16,-.1],[-.08,.16,-.1],[-.08,-.1,.05],[.08,-.1,.05],[.08,.16,.05],[-.08,.16,.05]])
  r=Rotation.from_euler('xy',[8,-6],degrees=True).as_matrix();p=p@r.T
  normal,detail=support_normal(p,np.array([[0,2,1],[0,3,2],[4,5,6],[4,6,7]]),np.zeros(3))
  np.testing.assert_allclose(normal,r@np.array([0,0,-1]),atol=1e-12);self.assertEqual(detail['faces'],2)

 def test_attachment_measurement_is_hand_local(self):
  local=np.array([[x,y,z] for x in (-.10,-.08,-.06) for y in (-.02,.02) for z in (-.01,.01)])
  rest=np.eye(4);rest[:3,:3]=Rotation.from_euler('xyz',[30,20,-10],degrees=True).as_matrix();rest[:3,3]=[1,2,3];p=local@rest[:3,:3].T+rest[:3,3]
  mesh=Mesh('hand',p,np.zeros_like(p),np.zeros((len(p),2)),np.empty((0,3),int),[{'hand':1.} for _ in p],'material')
  center,count=palm_center([mesh],{'hand':rest},'hand');np.testing.assert_allclose(center,np.median(local,axis=0),atol=1e-12);self.assertEqual(count,len(p))

 def test_unreliable_support_is_rejected(self):
  with self.assertRaisesRegex(ValueError,'reliable'):support_normal(np.zeros((3,3)),np.array([[0,1,2]]),np.zeros(3))
