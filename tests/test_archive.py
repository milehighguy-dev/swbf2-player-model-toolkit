import io,json,struct,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from standalone.archive import prepared_archive,asset_name,discover_jka

def glm(shader='models/players/test/body.tga'):
 h=struct.pack('<4si64s64s7i',b'2LGM',6,b'test',b'models/players/_humanoid/_humanoid',0,1,1,0,1,164,0)
 return h+struct.pack('<I',4)+b'torso'.ljust(64,b'\0')+struct.pack('<I',0)+shader.encode().ljust(64,b'\0')

def archive(path,files):
 with zipfile.ZipFile(path,'w') as z:
  for name,data in files.items():z.writestr(name,data)

def self_contained():return {'models/players/test/model.glm':glm(),'models/players/_humanoid/_humanoid.gla':b'skeleton fixture','models/players/test/body.tga':b'texture fixture'}

class ArchiveTests(unittest.TestCase):
 def setUp(self):
  settings=patch('standalone.workflow.read_settings',return_value={});settings.start();self.addCleanup(settings.stop)

 def test_self_contained_pk3_works_without_game_and_preserves_model_bytes(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'model.pk3';files=self_contained();archive(p,files)
   with patch('standalone.archive.discover_jka',return_value=None):
    with prepared_archive(p,log=lambda s:None) as (model,root,report):
     self.assertEqual(model.read_bytes(),files['models/players/test/model.glm']);self.assertFalse(report['stockDependencies']);staged=root
   self.assertFalse(staged.exists())

 def test_nested_download_zip_resolves_game_skeleton_and_shader_textures(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);base=root/'GameData/base';base.mkdir(parents=True);archive(base/'assets0.pk3',{'models/players/_humanoid/_humanoid.gla':b'gla','shaders/body.shader':'models/players/test/body { { map textures/body.jpg } { map textures/spec.png alphaGen lightingSpecular blendFunc GL_SRC_ALPHA GL_ONE } }','textures/body.jpg':b'body','textures/spec.png':b'spec'})
   stream=io.BytesIO();archive(stream,{'models/players/test/model.glm':glm()});p=root/'download.zip';archive(p,{'readme.txt':'ignored','pack.pk3':stream.getvalue()})
   with prepared_archive(p,jka_game=root,log=lambda s:None) as (model,staged,report):
    self.assertEqual(model.read_bytes(),glm());self.assertEqual((staged/'textures/spec.png').read_bytes(),b'spec');self.assertEqual(len(report['stockDependencies']),4)

 def test_download_texture_takes_precedence_over_stock(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);base=root/'base';base.mkdir();archive(base/'assets0.pk3',{'models/players/test/body.tga':b'stock'})
   p=root/'model.zip';files=self_contained();files['models/players/test/body.tga']=b'mod';archive(p,files)
   with prepared_archive(p,jka_game=root,log=lambda s:None) as (model,staged,report):self.assertEqual((staged/'models/players/test/body.tga').read_bytes(),b'mod')

 def test_missing_skeleton_is_an_actionable_error(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'model.zip';archive(p,{'models/players/test/model.glm':glm()})
   with patch('standalone.archive.discover_jka',return_value=None),self.assertRaisesRegex(FileNotFoundError,'--jka-game'):
    with prepared_archive(p,log=lambda s:None):pass

 def test_multiple_models_require_selection(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'model.zip';files=self_contained();files['models/players/other/model.glm']=glm();archive(p,files)
   with patch('standalone.archive.discover_jka',return_value=None):
    with self.assertRaisesRegex(ValueError,'--model'):
     with prepared_archive(p,log=lambda s:None):pass
    with prepared_archive(p,model='models/players/other/model.glm',log=lambda s:None) as (model,_,__):self.assertEqual(model.parent.name,'other')

 def test_archive_traversal_and_absolute_paths_are_rejected(self):
  for name in ['../models/evil.glm','/models/evil.glm','C:/models/evil.glm','a\\..\\models/evil.glm']:
   with self.subTest(name=name),self.assertRaisesRegex(ValueError,'Unsafe'):asset_name(name)

 def test_unpacked_pk3_folder_uses_the_same_preparation_without_editing_sources(self):
  with tempfile.TemporaryDirectory() as tmp:
   source=Path(tmp)/'unpacked';source.mkdir();files=self_contained()
   for name,data in files.items():p=source/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
   with patch('standalone.archive.discover_jka',return_value=None):
    with prepared_archive(source,log=lambda s:None) as (model,root,report):self.assertEqual(report['inputType'],'directory');self.assertEqual(model.read_bytes(),glm());self.assertIsNone(report['archiveSHA256']);self.assertEqual(len(report['directorySHA256']),64)
   self.assertEqual({p.relative_to(source).as_posix():p.read_bytes() for p in source.rglob('*') if p.is_file()},files)

 def test_folder_with_multiple_models_supports_relative_selection(self):
  with tempfile.TemporaryDirectory() as tmp:
   source=Path(tmp);files=self_contained();files['models/players/second/model.glm']=glm()
   for name,data in files.items():p=source/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
   with patch('standalone.archive.discover_jka',return_value=None):
    with self.assertRaisesRegex(ValueError,'--model'):
     with prepared_archive(source,log=lambda s:None):pass
    with prepared_archive(source,model='models/players/second/model.glm',log=lambda s:None) as (model,_,__):self.assertEqual(model.parent.name,'second')

 def test_steam_library_and_manifest_discovery(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);steam=root/'Steam';library=root/'Library';(steam/'steamapps').mkdir(parents=True);base=library/'steamapps/common/Custom Jedi Name/GameData/base';base.mkdir(parents=True);(base/'assets0.pk3').write_bytes(b'fixture');(library/'steamapps/appmanifest_6020.acf').write_text('"installdir" "Custom Jedi Name"');(steam/'steamapps/libraryfolders.vdf').write_text('"path" '+json.dumps(str(library)))
   self.assertEqual(discover_jka([steam]),base.resolve())

if __name__=='__main__':unittest.main()
