"""User-visible export layout and naming, including failure diagnostics."""
from pathlib import Path
import tempfile,unittest
from unittest.mock import patch
from PIL import Image
from standalone.naming import output_names
from standalone.materials import prepare
from standalone.model import Material
from standalone.delivery import publish
from standalone.convert import convert

class DeliveryTests(unittest.TestCase):
 def test_common_character_name_does_not_rename_a_shared_family(self):
  with tempfile.TemporaryDirectory() as tmp:
   source=Path(tmp)/'character.glm';out=Path(tmp)/'out'
   with patch('standalone.convert._convert',return_value={'skeletonBank':'bf2-jka-skeleton'}),patch('standalone.delivery.publish'),patch('standalone.delivery.write_log'):
    report=convert(source,out,key='my_actor',log=lambda _:None)
   self.assertEqual(report['names']['model'],'my_actor');self.assertEqual(report['names']['skeleton'],'bf2-jka-skeleton')

 def test_names_are_inferred_or_optionally_overridden(self):
  a=output_names(Path('actors/rodian/model.glm'));self.assertEqual(a,dict(model='rodian',skeleton='rodian-skeleton',texturePrefix=''))
  b=output_names('source.fbx','My Pirate');self.assertEqual(b,dict(model='my_pirate',skeleton='my-pirate-skeleton',texturePrefix='my_pirate'))
  c=output_names('source.fbx','common','actor','skin','rig');self.assertEqual(c,dict(model='actor',skeleton='rig',texturePrefix='skin'))
  self.assertLessEqual(len(output_names('x'*90+'.fbx')['skeleton']+'lz'),31)
  self.assertEqual(output_names('actor.fbx',skeleton_name='my_custom_rig')['skeleton'],'my-custom-rig')

 def test_source_texture_names_survive_filetype_conversion(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);source=root/'source';source.mkdir();target=root/'out';target.mkdir();p=source/'Original_Body.png';Image.new('RGBA',(4,4),'red').save(p)
   mats,mp,_,_=prepare({'body':Material('body',p)},target,'port');self.assertEqual(mats[mp['body']].texture,Path('Original_Body.tga'))
   self.assertTrue((target/'Original_Body.tga.option').is_file())

 def test_conflicting_texture_names_get_stable_suffix_without_overwriting(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);target=root/'out';target.mkdir();materials={}
   for name,color in [('a','red'),('b','blue')]:
    folder=root/name;folder.mkdir();p=folder/'body.png';Image.new('RGBA',(4,4),color).save(p);materials[name]=Material(name,p)
   mats,mp,_,_=prepare(materials,target,'p');self.assertEqual([str(mats[mp[n]].texture) for n in ['a','b']],['body.tga','body_2.tga']);self.assertNotEqual((target/'body.tga').read_bytes(),(target/'body_2.tga').read_bytes())

 def test_common_texture_prefix_keeps_original_stem(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);p=root/'body.png';Image.new('RGBA',(4,4),'red').save(p);target=root/'out';target.mkdir();mats,mp,_,_=prepare({'b':Material('b',p)},target,'p','pirate');self.assertEqual(str(mats[mp['b']].texture),'pirate_body.tga')

 def test_publish_copies_only_assets_and_requested_folders(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);stage=root/'private';out=root/'out';(stage/'msh').mkdir(parents=True);(stage/'skeleton_banks/actor_skeleton').mkdir(parents=True);(stage/'compiled/FPM').mkdir(parents=True)
   for name in ['actor.msh','actor.msh.option','body.tga','body.tga.option']:(stage/'msh'/name).write_bytes(b'asset')
   (stage/'skeleton_banks/actor_skeleton/basepose.msh').write_bytes(b'pose');(stage/'compiled/actor_skeleton.zafbin').write_bytes(b'bank');(stage/'compiled/models.lvl').write_bytes(b'level');(stage/'compiled/FPM/actor_1st.lvl').write_bytes(b'firstperson');(stage/'report.json').write_text('{}')
   publish(stage,out,{'modelName':'actor'});self.assertEqual({p.name for p in out.iterdir()},{'actor.msh','actor.msh.option','body.tga','body.tga.option','skeleton_source','munged'});self.assertTrue((out/'munged/actor_skeleton.zafbin').is_file());self.assertTrue((out/'skeleton_source/actor_skeleton/basepose.msh').is_file());self.assertTrue((out/'munged/actor.lvl').is_file());self.assertFalse(list(out.rglob('*.json')))

 def test_failed_conversion_has_one_error_log_and_no_internal_reports(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);source=root/'actor.fbx';source.touch();out=root/'out'
   with patch('standalone.convert.load',side_effect=ValueError('broken source fixture')),self.assertRaisesRegex(ValueError,'broken source fixture'):convert(source,out,log=lambda _:None)
   self.assertEqual([p.name for p in out.iterdir()],['conversion.log']);self.assertIn('ERROR: broken source fixture',(out/'conversion.log').read_text())

if __name__=='__main__':unittest.main()
