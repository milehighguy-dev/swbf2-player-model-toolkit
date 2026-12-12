"""Source hand variants, guided choices and unchanged authored geometry."""
import copy,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image
from standalone.goh_hands import hand_key,select
from standalone.readers import read_fbx
from standalone.workflow import NeedsInput,Cancelled
from test_fbx_rig import fixture,node,model,geometry,cluster


def record(i,name,active=None,enabled=True,parent='actor',**kw):
    info={} if active is None else dict(object=name,active=active,effectiveActive=active,enabled=enabled,hierarchy=[name,parent],file='original_bundle')
    return dict(id=i,name=name,hierarchy=[name,parent],info=info,visible=None,**kw)


class HandSelectionTests(unittest.TestCase):
    def pair(self):return [record(1,'sample_hand_l_mesh',True),record(2,'sample_fist_l_mesh',False)]

    def test_source_naming_conventions_pair_without_actor_rules(self):
        for a,b,side in [('any_hand_l_mesh','any_fist_l_mesh','left'),('other_r_hand_mesh','other_r_fist_mesh','right'),('third_lefthand_mesh','third_leftfist_mesh','left'),('fourth_handopen_mesh','fourth_handclosed_mesh','both')]:
            ka,sa,pa=hand_key(a);kb,sb,pb=hand_key(b)
            self.assertEqual(ka,kb);self.assertEqual((sa,sb),(side,side));self.assertEqual((pa,pb),('open','closed'))
        self.assertIsNone(hand_key('handgun_mesh'));self.assertIsNone(hand_key('body'))

    def test_original_prefab_default_and_explicit_inactive_alternative(self):
        rs=self.pair();selected,report=select(rs,{},'source');self.assertEqual(selected,{1:True,2:False});self.assertEqual(report['choices'][0]['sourceDefault'],'open')
        selected,report=select(rs,{},'closed');self.assertEqual(selected,{1:False,2:True});self.assertFalse(report['geometryChanged'])

    def test_questions_choose_each_hand_and_cache_on_dependency_retry(self):
        rs=self.pair()+[record(3,'sample_hand_r_mesh',False),record(4,'sample_fist_r_mesh',True)];questions=[];answers={}
        def answer(q):questions.append(q);return 'open' if 'left' in q['id'] else 'closed'
        selected,_=select(rs,{},'ask',answer,answers);self.assertEqual(selected,{1:True,2:False,3:False,4:True});self.assertEqual(len(questions),2)
        select(rs,{},'ask',lambda q:self.fail('Repeated hand question'),answers)
        self.assertEqual([q['default'] for q in questions],['open','closed'])
        self.assertTrue(all(q['kind']=='choice' for q in questions))

    def test_no_alternatives_never_prompts_or_changes_source(self):
        selected,report=select([self.pair()[0],record(3,'body',True)],{},'ask',lambda _:self.fail('No pair'))
        self.assertFalse(selected);self.assertFalse(report['choices'])

    def test_missing_original_state_offers_a_choice_without_inventing_default(self):
        rs=[record(1,'sample_hand_l_mesh'),record(2,'sample_fist_l_mesh')]
        with self.assertRaises(NeedsInput):select(rs,{},'ask')
        with self.assertRaisesRegex(ValueError,'enabled state'):select(rs,{},'source')
        _,r=select(rs,{},'ask',lambda _:'closed');self.assertIsNone(r['choices'][0]['sourceDefault']);self.assertEqual(r['choices'][0]['selected'],'closed')
        with self.assertRaises(Cancelled):select(rs,{},'ask',lambda _:None)

    def test_disabled_parent_costume_is_not_activated(self):
        rs=self.pair();inventory=dict(objects=[dict(name='actor',file='original_bundle',active=False)])
        selected,r=select(rs,inventory,'closed');self.assertFalse(selected);self.assertFalse(r['choices'])

    def test_different_costumes_and_lods_are_not_paired(self):
        rs=[record(1,'sample_hand_l_mesh',True,parent='costume_a'),record(2,'sample_fist_l_mesh',False,parent='costume_b'),record(3,'sample_hand_l_LOD0',True),record(4,'sample_fist_l_LOD1',True)]
        selected,r=select(rs,{},'ask',lambda _:self.fail('Unrelated surfaces paired'));self.assertFalse(selected)

    def test_multiple_source_poses_choose_one_and_do_not_invent_a_closed_hand(self):
        rs=[record(1,'actor_openhand_mesh',skinSide='left'),record(2,'actor_pointhand_mesh',skinSide='left'),record(3,'actor_kisshand_mesh',skinSide='left')]
        selected,r=select(rs,{},'open');self.assertEqual(selected,{1:True,2:False,3:False});self.assertEqual(r['choices'][0]['side'],'left')
        with self.assertRaisesRegex(ValueError,'No closed hand mesh'):select(rs,{},'closed')
        questions=[]
        answers={}
        def answer(q):questions.append(q);return 'point'
        selected,r=select(rs,{},'ask',answer,answers);self.assertEqual(selected,{1:False,2:True,3:False});self.assertEqual(len(questions),1)
        self.assertEqual(questions[0]['kind'],'choice')
        self.assertEqual(questions[0]['choices'],[dict(value='open',label='actor_openhand_mesh'),dict(value='point',label='actor_pointhand_mesh'),dict(value='kiss',label='actor_kisshand_mesh')])
        select(rs,{},'ask',lambda _:self.fail('Repeated pose question'),answers)
        with self.assertRaises(Cancelled):select(rs,{},'ask',lambda _:None)
        with self.assertRaisesRegex(ValueError,'must be one of'):select(rs,{},'ask',lambda _:'closed')

    def test_unnamed_sides_use_skin_binding_and_cannot_pair_opposite_hands(self):
        rs=[record(1,'actor_openhand_mesh',skinSide='left'),record(2,'actor_closedhand_mesh',skinSide='right')]
        selected,_=select(rs,{},'ask',lambda _:self.fail('Opposite hands paired'));self.assertFalse(selected)


class FbxHandSelectionTests(unittest.TestCase):
    def scene(self,folder,mode='source',question=None,only_open=False,with_inventory=True,socket_hands=False):
        objects,links,bind=fixture();states=[]
        for i,name,active in [(20,'actor_hand_l_mesh',True),(22,'actor_fist_l_mesh',False),(24,'unrelated_variant_mesh',False)]:
            if only_open and i==22:continue
            objects.extend([model(i,name),geometry(i+1,name)]);links.extend([(i,1),(i+1,i),(10,i)]);states.append(dict(object=name,active=active,effectiveActive=active,enabled=active))
            if socket_hands and 'variant' not in name:
                frame=bind.copy();offset=np.eye(4);offset[:3,3]=[.08,.02,0];frame=frame@offset;skin=i+100;cid=i+200
                objects.extend([node('Deformer',(skin,'hand_skin','Skin')),cluster(cid,frame)]);links.extend([(skin,i+1),(cid,skin),(5,cid)])
            else:links.append((8,i+1))
        inventory=folder/'asset_inventory.json';inventory.write_text(json.dumps(dict(renderers=states)))
        Image.new('RGB',(4,4),'red').save(folder/'mat.png')
        tree=[node('Objects',children=objects),node('Connections',children=[node('C',('OO',a,b)) for a,b in links])]
        with patch('standalone.readers.fbx_tree',return_value=tree):return read_fbx(folder/'actor.fbx',hand_pose=mode,question=question,**({'asset_inventory':inventory} if with_inventory else {}))

    def test_reader_activates_only_selected_hand_and_keeps_other_variants_hidden(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);source=self.scene(folder);closed=self.scene(folder,'closed')
            self.assertEqual([m.name for m in source.meshes],['body_0','actor_hand_l_mesh_0'])
            self.assertEqual([m.name for m in closed.meshes],['body_0','actor_fist_l_mesh_0'])
            self.assertEqual(closed.metadata['gohHandVariants']['choices'][0]['selected'],'closed')

    def test_selected_hand_keeps_original_positions_normals_uvs_and_weights(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);selected=self.scene(folder,'open');original=self.scene(folder,only_open=True)
            for a,b in zip(selected.meshes,original.meshes):
                self.assertEqual(a.name,b.name)
                for field in ['positions','normals','uv','triangles']:np.testing.assert_array_equal(getattr(a,field),getattr(b,field))
                self.assertEqual(a.weights,b.weights)

    def test_fbx_pairs_are_usable_even_without_extraction_sidecar(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=self.scene(Path(tmp),'ask',lambda q:'closed',with_inventory=False)
            self.assertIn('actor_fist_l_mesh_0',[m.name for m in source.meshes]);self.assertIsNone(source.metadata['gohHandVariants']['choices'][0]['sourceDefault'])

    def test_socket_weighted_flesh_is_retained_in_confirmed_hand_variants(self):
        with tempfile.TemporaryDirectory() as tmp:
            for mode,name in [('open','actor_hand_l_mesh_0'),('closed','actor_fist_l_mesh_0')]:
                source=self.scene(Path(tmp),mode,socket_hands=True)
                hand=next(m for m in source.meshes if m.name==name);self.assertEqual(len(hand.triangles),1)
                self.assertTrue(all(row.get('Right_wpnJNT')==1 for row in hand.weights))
                self.assertFalse(source.metadata['excludedWeaponTriangles'])
