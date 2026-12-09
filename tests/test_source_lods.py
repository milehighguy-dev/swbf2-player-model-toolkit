import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from porter.source_lods import choose,level_from_metadata,BH_FLAGS,jka_high_peer

def record(name,level,triangles,visible=False,enabled=True):return dict(name=name,level=level,triangles=triangles,visible=visible,enabled=enabled)

class SourceLODTests(unittest.TestCase):
 def test_coarsest_authored_level_and_shared_accessory(self):
  rs=[record('body0',0,1000,True),record('body1',1,500),record('body2',2,250),record('eye',None,12,True),record('off_variant',None,900)]
  high,low,info=choose(rs,{})
  self.assertEqual(high,['eye','body0']);self.assertEqual(low,['eye','body2']);self.assertEqual(info['selectedLevel'],2);self.assertEqual(info['sourceTriangles'],262)
 def test_explicit_level_is_respected(self):
  rs=[record('a',0,1000,True),record('b',1,500),record('c',2,100)]
  self.assertEqual(choose(rs,{'source_lod':1})[1],['b'])
 def test_hidden_variants_are_not_source_lods(self):
  rs=[record('body',None,1000,True),record('variant',None,100)]
  self.assertEqual(choose(rs,{})[2]['mode'],'generated')
 def test_disabled_and_empty_surfaces_never_export(self):
  rs=[record('body0',0,1000,True),record('body1',1,300),record('cap1',1,12,enabled=False),record('empty1',1,0)]
  self.assertEqual(choose(rs,{})[1],['body1'])
 def test_generation_can_be_forced(self):
  rs=[record('a',0,1000,True),record('b',1,500)]
  self.assertEqual(choose(rs,{'lod_mode':'generate'})[1],[])
 def test_required_or_explicit_missing_source_fails(self):
  rs=[record('body',None,1000,True)]
  for options in [{'lod_mode':'source'},{'source_lod':1}]:
   with self.assertRaises(ValueError):choose(rs,options)
 def test_duplicate_or_nonreduced_geometry_is_not_a_lower_lod(self):
  rs=[record('a',0,1000,True),record('b',1,1000),record('c',2,1100)]
  self.assertEqual(choose(rs,{})[2]['mode'],'generated')
 def test_explicit_blender_mesh_groups(self):
  rs=[record('detailed',None,900,True),record('authored',None,200)]
  high,low,info=choose(rs,{'source_lod_meshes':{'0':['detailed'],'1':['authored']}})
  self.assertEqual(high,['detailed']);self.assertEqual(low,['authored']);self.assertEqual(info['mode'],'source')
 def test_missing_explicit_mesh_fails(self):
  with self.assertRaisesRegex(ValueError,'missing'):choose([record('body',None,100,True)],{'source_lod_meshes':{'1':['absent']}})
 def test_jka_hierarchy_and_surface_metadata(self):
  self.assertEqual(level_from_metadata('jka','torso_2',{},['model_root_2'],'torso'),2)
  self.assertEqual(level_from_metadata('jka','head_1',{},[],'head'),1)
  self.assertIsNone(level_from_metadata('goh','pirate_01_mesh'))
 def test_jka_prepared_surface_matches_same_variant_at_lod_zero(self):
  self.assertEqual(jka_high_peer('torso_armor_3',3),'torso_armor_0')
  self.assertEqual(jka_high_peer('head_2.001',2),'head_0.001')
 def test_explicit_goh_names_and_metadata(self):
  self.assertEqual(level_from_metadata('goh','body_LOD2'),2)
  self.assertEqual(level_from_metadata('goh','body',{'PORT_source_lod':1}),1)
  self.assertIsNone(level_from_metadata('goh','body',{'lod_level':True}))
 def test_bh_flags_have_explicit_levels(self):
  self.assertEqual([BH_FLAGS[n] for n in [0x00804040,0x01004040,0x02004040]],[0,1,2]);self.assertNotIn(0x4140,BH_FLAGS)

if __name__=='__main__':unittest.main()
