"""Collapsed rigs must reproduce the neutral full-rig surface at blended seams."""
import unittest
import numpy as np
from scipy.spatial.transform import Rotation
from standalone.rig import Rig
from standalone.model import Mesh,transform

def frame(angle,translation):
 m=np.eye(4);m[:3,:3]=Rotation.from_euler('z',angle,degrees=True).as_matrix();m[:3,3]=translation;return m

class LowTransferTests(unittest.TestCase):
 def test_blended_neck_seam_and_collapsed_hand_match_full_neutral_pose(self):
  rig=Rig.__new__(Rig);rig.lowmap={'neck':'neck','head':'head','hand':'forearm'}
  high={'neck':frame(15,[0,0,.3]),'head':frame(-25,[.1,0,.4]),'hand':frame(35,[.2,.1,0])};low={'neck':frame(55,[0,0,.5]),'head':frame(-70,[.2,0,.9]),'forearm':frame(-15,[.3,0,0])}
  mesh=Mesh('seam',np.array([[.2,.1,1],[.3,.2,1.1],[.2,.3,1.2]]),np.tile([0.,0,1.],(3,1)),np.array([[.1,.2],[.3,.4],[.5,.6]]),np.array([[0,1,2]]),[{'neck':.5,'head':.5},{'head':1.},{'hand':.7,'neck':.3}],'skin')
  result=rig.low_meshes([mesh],{'high':high,'low':low})[0]
  for i,row in enumerate(mesh.weights):
   expected=sum((transform(mesh.positions[i],high[n])*w for n,w in row.items()),np.zeros(3));actual=sum((transform(result.positions[i],low[n])*w for n,w in result.weights[i].items()),np.zeros(3));np.testing.assert_allclose(actual,expected,atol=1e-12)
  np.testing.assert_array_equal(result.triangles,mesh.triangles);np.testing.assert_array_equal(result.uv,mesh.uv);np.testing.assert_allclose(np.linalg.norm(result.normals,axis=1),1.)

 def test_singular_low_skin_is_rejected(self):
  rig=Rig.__new__(Rig);rig.lowmap={'head':'head'};mesh=Mesh('bad',np.zeros((1,3)),np.array([[0.,0,1.]]),np.zeros((1,2)),np.empty((0,3),int),[{'head':1.}],'skin')
  with self.assertRaisesRegex(ValueError,'singular'):rig.low_meshes([mesh],{'high':{'head':np.eye(4)},'low':{'head':np.zeros((4,4))}})

if __name__=='__main__':unittest.main()
