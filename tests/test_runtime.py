"""The shipped bundle must be sufficient and fail clearly if damaged."""
from pathlib import Path
from types import SimpleNamespace
import hashlib,json,tempfile,unittest
from unittest.mock import patch
from standalone.runtime import bundled_root,verify,resolve
from standalone.rig import Rig

class RuntimeTests(unittest.TestCase):
 def test_shipped_skeletons_hand_references_and_compilers_are_complete(self):
  root=bundled_root();result=verify();self.assertGreater(result['files'],10);self.assertTrue(resolve()[1]['bundled'])
  rig=Rig(root);self.assertIn('hp_weapons',rig.stock);self.assertIn('bone_pelvis',rig.lowstock)
  for name in ('PC_ModelMunge','PC_TextureMunge','ZenAsset','binmunge'):self.assertEqual((root/'ToolsFL/Bin'/(name+'.exe')).read_bytes()[:2],b'MZ')
  for name in ['assets/sides/IMP/msh/imp_inf_stormtrooper.msh','assets/sides/all/msh/PC/all_1st_trooper.msh']:self.assertTrue((root/name).is_file())

 def test_damaged_or_missing_bundle_is_an_error_not_an_sdk_prompt(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)
   with self.assertRaisesRegex(FileNotFoundError,'complete toolkit package'):verify(root)
   name='reference.msh';(root/name).write_bytes(b'good');(root/'manifest.json').write_text(json.dumps(dict(id='fixture',files={name:dict(bytes=4,sha256=hashlib.sha256(b'good').hexdigest())})))
   self.assertEqual(verify(root)['files'],1);(root/name).write_bytes(b'evil')
   with self.assertRaisesRegex(ValueError,'damaged'):verify(root)

 def test_reference_manifest_cannot_escape_bundle(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'manifest.json').write_text(json.dumps(dict(id='fixture',files={'../outside':dict(bytes=0,sha256='')})))
   with self.assertRaisesRegex(ValueError,'reference path'):verify(root)

 def test_native_build_removes_intermediates_and_keeps_outputs(self):
  from native_build import compile_models
  with tempfile.TemporaryDirectory() as tmp:
   output=Path(tmp);stages=[]
   def build(settings,stage):
    stages.append(stage);(stage/'scratch').write_text('temporary');(output/'native_build.json').write_text(json.dumps({'stage':str(stage)}))
   with patch('native_build._compile_models',side_effect=build):compile_models(SimpleNamespace(output=output))
   self.assertFalse(stages[0].exists());self.assertTrue(json.loads((output/'native_build.json').read_text())['temporaryStageRemoved'])

 def test_failed_native_build_also_removes_intermediates(self):
  from native_build import compile_models
  with tempfile.TemporaryDirectory() as tmp:
   stages=[]
   def fail(settings,stage):stages.append(stage);raise RuntimeError('fixture failure')
   with patch('native_build._compile_models',side_effect=fail),self.assertRaisesRegex(RuntimeError,'fixture failure'):compile_models(SimpleNamespace(output=Path(tmp)))
   self.assertFalse(stages[0].exists())

if __name__=='__main__':unittest.main()
