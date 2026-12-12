"""A rig family is shared by compatible anatomy, not input/model filenames."""
from pathlib import Path
import copy,json,tempfile,unittest
import numpy as np
from standalone.rig_families import read_manifest,verify,signature,signature_error,select,copy_family,skin_matrices,blended,posed
from standalone.runtime import bundled_root
from standalone.rig import Rig,GROUND_PARENT
from standalone.model import Mesh

class RigFamilyTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.rig=Rig(bundled_root());cls.root,cls.manifest=read_manifest()

 def fixture(self):
  entry=next(e for e in self.manifest['families'] if e['name']=='bf2-jka-skeleton')
  data=json.loads((self.root/entry['descriptor']).read_text());high={n:np.array(m) for n,m in data['high'].items()};low={n:np.array(m) for n,m in data['low'].items()}
  mesh=Mesh('any_character',np.array([[0.,0.,.1],[.03,0,.1],[0,.03,.1]]),np.tile([0.,0.,1.],(3,1)),np.zeros((3,2)),np.array([[0,1,2]]),[{'bone_r_forearm':1.}]*3,'mat')
  return entry,high,low,[mesh],[copy.deepcopy(mesh)]

 def test_bundle_contains_generic_full_low_sources_and_native_banks(self):
  self.assertGreaterEqual(verify()['families'],4)
  for family in self.manifest['families']:
   self.assertTrue(family['name'].startswith('bf2-'));self.assertNotIn('_',family['name']);self.assertLessEqual(len(family['name']+'lz'),31)
   for bank in (family['name'],family['name']+'lz'):
    self.assertTrue((self.root/bank/'basepose.msh').is_file());self.assertTrue((self.root/(bank+'.zafbin')).is_file())

 def test_multiple_characters_select_identical_generic_family(self):
  entry,high,low,hm,lm=self.fixture()
  for name in ['rodian','gran','downloaded_mercenary']:
   hm[0].name=name
   result=select(self.rig,'jka','jka','stock',high,low,hm,lm)
   self.assertEqual(result[4]['name'],'bf2-jka-skeleton');self.assertEqual(result[5]['mode'],'bundled')
   np.testing.assert_allclose(result[2][0].positions,hm[0].positions,atol=1e-10)

 def test_small_ground_calibration_preserves_neutral_surface(self):
  entry,high,low,hm,lm=self.fixture();high[GROUND_PARENT][2,3]+=.0003;low[GROUND_PARENT][2,3]+=.0003
  new,_,meshes,_,selected,report=select(self.rig,'jka','jka','stock',high,low,hm,lm)
  self.assertEqual(selected['name'],entry['name']);self.assertLess(report['maximumMotionDifferenceMeters'],.002)
  a,_=skin_matrices(self.rig,high);b,_=skin_matrices(self.rig,new)
  np.testing.assert_allclose(posed(hm[0].positions,blended(hm[0].weights,a)),posed(meshes[0].positions,blended(meshes[0].weights,b)),atol=1e-10)

 def test_different_proportions_or_original_height_use_custom_fallback(self):
  _,high,low,hm,lm=self.fixture();high['bone_r_hand'][0,3]+=.03
  self.assertIsNone(select(self.rig,'jka','jka','stock',high,low,hm,lm)[4])
  self.assertIsNone(select(self.rig,'jka','jka','original',high,low,hm,lm)[4])

 def test_wrong_game_does_not_reuse_an_identical_body(self):
  _,high,low,hm,lm=self.fixture()
  self.assertIsNone(select(self.rig,'swbh','swbh','stock',high,low,hm,lm)[4])

 def test_requested_family_does_not_select_a_different_family(self):
  _,high,low,hm,lm=self.fixture()
  self.assertEqual(select(self.rig,'jka','jka','stock',high,low,hm,lm,requested='bf2-jka-skeleton')[4]['name'],'bf2-jka-skeleton')
  self.assertIsNone(select(self.rig,'jka','jka','stock',high,low,hm,lm,requested='bf2-bh-skeleton')[4])

 def test_copy_keeps_shared_names_and_binary_contents(self):
  entry,*_=self.fixture()
  with tempfile.TemporaryDirectory() as tmp:
   copy_family(entry,tmp)
   for bank in (entry['name'],entry['name']+'lz'):
    self.assertEqual((Path(tmp)/'skeleton_banks'/bank/'basepose.msh').read_bytes(),(self.root/bank/'basepose.msh').read_bytes())
    self.assertEqual((Path(tmp)/'precompiled_skeletons'/(bank+'.zafbin')).read_bytes(),(self.root/(bank+'.zafbin')).read_bytes())

 def test_signature_ignores_actor_translation_but_preserves_bone_lengths(self):
  _,high,*_=self.fixture();other=copy.deepcopy(high)
  for matrix in other.values():matrix[:3,3]+=[4,5,6]
  self.assertLess(signature_error(signature(high),signature(other)),1e-10)
  other['bone_head'][2,3]+=.02;self.assertGreater(signature_error(signature(high),signature(other)),.01)

 def test_manifest_traversal_is_rejected(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp);(p/'manifest.json').write_text(json.dumps(dict(families=[dict(name='bf2-test',descriptor='bf2-test.json')],files={'../outside':dict(bytes=0,sha256='')})))
   with self.assertRaisesRegex(ValueError,'family path'):verify(p)

if __name__=='__main__':unittest.main()
