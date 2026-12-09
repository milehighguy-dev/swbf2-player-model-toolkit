import json,tempfile,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from settings import Settings,ROOT

class SettingsTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
 def config(self,rows,**overrides):
  (self.root/'roster.json').write_text(json.dumps(rows))
  data=dict(blender='blender.exe',sdk='sdk',output='out',roster='roster.json');data.update(overrides)
  p=self.root/'config.json';p.write_text(json.dumps(data));return Settings(p)
 def row(self,**extra):
  row=dict(key='pirate',name='Pirate',game='goh',blend='model.blend');row.update(extra);return row
 def test_paths_follow_config_and_roster_not_current_directory(self):
  cfg=self.config([self.row()]);self.assertEqual(cfg.output,self.root/'out');self.assertEqual(Path(cfg.roster()[0]['blend']),self.root/'model.blend')
 def test_duplicate_keys_fail(self):
  with self.assertRaisesRegex(ValueError,'Duplicate'):self.config([self.row(),self.row()]).roster()
 def test_profile_bank_collision_fails(self):
  rows=[self.row(skeleton_profile='one',skeleton_bank='p001'),self.row(key='other',skeleton_profile='two',skeleton_bank='p001')]
  with self.assertRaisesRegex(ValueError,'Two profiles'):self.config(rows).roster()
 def test_exactly_one_source_is_required(self):
  with self.assertRaisesRegex(ValueError,'exactly one'):self.config([self.row(source='model.fbx')]).roster()
 def test_unsupported_game_fails(self):
  with self.assertRaisesRegex(ValueError,'Supported games'):self.config([self.row(game='other')]).roster()
 def test_unsafe_identifiers_fail(self):
  with self.assertRaisesRegex(ValueError,'Invalid model key'):self.config([self.row(key='../outside')]).roster()
 def test_output_cannot_be_source_root(self):
  with self.assertRaisesRegex(ValueError,'Output'):self.config([self.row()],output=str(ROOT))
 def test_source_specific_paths_and_bank_are_resolved(self):
  cfg=self.config([self.row(skeleton_profile='large',skeleton_bank='pbig',texture_root='textures')]);r=cfg.roster()[0]
  self.assertEqual(r['skeleton_bank'],'pbig');self.assertEqual(Path(r['texture_root']),self.root/'textures')

if __name__=='__main__':unittest.main()
