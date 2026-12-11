import unittest,copy,tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from standalone.model import Source,Mesh
from standalone.convert import scaled_source,fit_height
from standalone.rig import Rig
from toolkit import main

class HeightTests(unittest.TestCase):
 def source(self):
  m=Mesh('body',np.array([[0.,0,0],[0,0,1],[.2,0,.5]]),np.eye(3),np.zeros((3,2)),np.array([[0,1,2]]),[{'bone_head':1.}]*3,'mat')
  a=np.eye(4);a[:3,3]=[1,2,3];local=a.copy()
  return Source([m],{}, {'wrist':a},{'wrist':None},{'prefabWristPose':{'r':{'localMatrix':local.tolist()}}})

 def test_uniform_scale_preserves_axes_weights_normals_and_source(self):
  original=self.source();scaled=scaled_source(original,1.25)
  np.testing.assert_allclose(scaled.meshes[0].positions,original.meshes[0].positions*1.25)
  np.testing.assert_allclose(scaled.world['wrist'][:3,3],original.world['wrist'][:3,3]*1.25)
  np.testing.assert_array_equal(scaled.world['wrist'][:3,:3],original.world['wrist'][:3,:3])
  np.testing.assert_array_equal(scaled.meshes[0].normals,original.meshes[0].normals)
  self.assertEqual(scaled.meshes[0].weights,original.meshes[0].weights)
  self.assertEqual(scaled.metadata['prefabWristPose']['r']['localMatrix'][0][3],1.25)
  self.assertEqual(original.world['wrist'][0,3],1.)

 def fake_rig(self):
  class Fake:
   def __init__(self):self.calls=[];self.stock={'height':2.}
   def build(self,src,*args):self.calls.append(src);return {'height':src.world['wrist'][0,3]},{},src.meshes,{},{}
   def skeletal_height(self,rest):return rest['height']
  return Fake()

 def test_default_matches_stock_and_original_mode_preserves_size(self):
  rig=self.fake_rig();result=fit_height(rig,self.source());self.assertEqual(len(rig.calls),2);self.assertEqual(result[4]['height']['uniformScale'],2.);self.assertEqual(result[4]['height']['convertedSkeletalHeight'],2.)
  rig=self.fake_rig();result=fit_height(rig,self.source(),mode='original');self.assertEqual(len(rig.calls),1);self.assertEqual(result[4]['height']['uniformScale'],1.)
  np.testing.assert_array_equal(result[2][0].positions,self.source().meshes[0].positions)

 def test_skeletal_height_averages_ankles_and_ignores_root_lift(self):
  rest={n:np.eye(4) for n in ('bone_head','bone_l_foot','bone_r_foot')}
  rest['bone_head'][2,3]=2.2;rest['bone_l_foot'][2,3]=.1;rest['bone_r_foot'][2,3]=.3
  self.assertAlmostEqual(Rig.skeletal_height(rest),2.)
  for m in rest.values():m[2,3]+=100.
  self.assertAlmostEqual(Rig.skeletal_height(rest),2.)

 def test_antenna_or_mesh_height_cannot_change_scale(self):
  source=self.source();antenna=copy.deepcopy(source);antenna.meshes[0].positions[2]=[0,0,1000.]
  a=fit_height(self.fake_rig(),source);b=fit_height(self.fake_rig(),antenna)
  self.assertEqual(a[4]['height'],b[4]['height'])
  self.assertEqual(a[0]['height'],b[0]['height'])

 def test_invalid_skeletal_measurement_is_rejected(self):
  with self.assertRaisesRegex(ValueError,'both ankle'):Rig.skeletal_height({})
  rest={n:np.eye(4) for n in ('bone_head','bone_l_foot','bone_r_foot')}
  with self.assertRaisesRegex(ValueError,'Invalid upright'):Rig.skeletal_height(rest)

 def test_cli_height_default_and_original_override(self):
  args=['--source','sample.fbx','--sdk','SDK','--output','output']
  with patch('standalone.workflow.guided_convert',return_value={'output':'output'}) as call:
   self.assertEqual(main(args),0);self.assertEqual(call.call_args.kwargs['height_mode'],'stock')
  with patch('standalone.workflow.guided_convert',return_value={'output':'output'}) as call:
   self.assertEqual(main(args+['--height','original']),0);self.assertEqual(call.call_args.kwargs['height_mode'],'original')

if __name__=='__main__':unittest.main()
