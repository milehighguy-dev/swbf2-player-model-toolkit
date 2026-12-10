import unittest
import numpy as np
from scipy.spatial.transform import Rotation
from standalone.calibration import support_normal,palm_center
from standalone.model import Mesh

class CalibrationTests(unittest.TestCase):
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
