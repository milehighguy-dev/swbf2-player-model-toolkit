"""Packed-bank pose rules, independent of the converter's Rig pose sampler."""
import unittest,struct
import numpy as np
from scipy.spatial.transform import Rotation
from standalone.msh import Scene,Node,crc,chunk,C4
from standalone.native_ground import bank_joints,bank_pose
from standalone.rig import GROUND_PARENT

def matrix(xyz=(0,0,0),angle=0):
 m=np.eye(4);m[:3,3]=xyz;m[:3,:3]=Rotation.from_euler('z',angle,degrees=True).as_matrix();return m

class NativeGroundTests(unittest.TestCase):
 def test_sdk_helpers_collapse_into_retained_motion_channels(self):
  scene=Scene('motion',[Node('DummyRoot'),Node('bone_root','DummyRoot'),Node('root_helper','bone_root',matrix(angle=40)),Node('bone_head','root_helper',matrix((0,0,.8),20))],animation={crc('bone_root'):([(0,np.array([.2,.3,1.]))],[]),crc('root_helper'):([],[(0,Rotation.from_euler('z',70,degrees=True).as_quat())])})
  joints={crc('DummyRoot'):(0,matrix()),crc('bone_root'):(crc('DummyRoot'),matrix((0,0,1))),crc('bone_head'):(crc('bone_root'),matrix((0,0,.8)))}
  pose=bank_pose(joints,scene,0)
  np.testing.assert_allclose(pose[crc('bone_head')],matrix((.2,.3,1.8),90),atol=1e-12)

 def test_static_ground_and_animated_root_have_different_translation_rules(self):
  for low in (False,True):
   root='bone_pelvis' if low else 'bone_root';dummy=crc('DummyRoot');ground=crc(GROUND_PARENT);r=crc(root);head=crc('bone_head');hp=crc('hp_weapons')
   joints={dummy:(0,matrix((99,99,99))),ground:(dummy,matrix((0,0,-.08))),r:(ground,matrix((0,0,1.08))),head:(r,matrix((0,0,.7))),hp:(head,matrix((.1,0,0)))}
   clip=Scene('motion',[],animation={r:([(0,np.array([.3,.2,.9]))],[(0,Rotation.from_euler('z',60,degrees=True).as_quat())]),head:([(0,np.array([99,99,99]))],[]),hp:([(0,np.array([.2,0,0]))],[])})
   actual=bank_pose(joints,clip,0,low);control=bank_pose(joints,clip,0,low,True)
   for key in (r,head,hp):np.testing.assert_allclose(actual[key][:3,3]-control[key][:3,3],[0,0,-.08],atol=1e-12)
   np.testing.assert_allclose(actual[r][:3,3],[.3,.2,.82]);self.assertAlmostEqual(actual[head][2,3],1.52)
   np.testing.assert_allclose(actual[dummy],np.eye(4));np.testing.assert_allclose(actual[ground],matrix((0,0,-.08)))

 def test_native_joint_decoder_and_duplicate_rejection(self):
  key=crc(GROUND_PARENT);native=matrix((.1,.2,.3),35);q=Rotation.from_matrix(native[:3,:3]).as_quat()
  row=chunk(b'TNOJ',struct.pack('<I7f3I',key,*q,*native[:3,3],0,0,0));body=chunk(b'BIN_',chunk(b'LEKS',row))
  decoded=bank_joints(body);self.assertEqual(decoded[key][0],0);np.testing.assert_allclose(decoded[key][1],C4@native@C4,atol=5e-8)
  with self.assertRaisesRegex(ValueError,'Duplicate'):bank_joints(chunk(b'BIN_',chunk(b'LEKS',row+row)))

if __name__=='__main__':unittest.main()
