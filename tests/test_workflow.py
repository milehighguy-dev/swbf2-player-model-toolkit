"""Guided workflow: discovery, safe decisions and noninteractive recovery."""
import io,json,tempfile,unittest
from contextlib import redirect_stderr,redirect_stdout
from pathlib import Path
from unittest.mock import patch
from standalone.workflow import select_model,NeedsInput,Cancelled,guided_convert,MARKER,choose
from standalone.archive import prepared_jka_input
from test_archive import glm,archive,self_contained
from toolkit import main

def sdk(root,compilers=True):
 root=Path(root)
 for name in [MARKER,'assets/Animations/SoldierAnimationBank/humanlz/basepose.msh']:
  p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'reference fixture')
 if compilers:
  from native_build import REQUIRED_TOOLS
  for name in REQUIRED_TOOLS:
   p=root/'ToolsFL/Bin'/(name+'.exe');p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'fixture')
 return root

class WorkflowTests(unittest.TestCase):
 def setUp(self):
  for target in ('standalone.workflow.read_settings','standalone.archive.discover_jka'):
   p=patch(target,return_value={} if target.endswith('read_settings') else None);p.start();self.addCleanup(p.stop)

 def test_default_uses_bundle_and_ignores_old_sdk_preferences(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);source=root/'sample.fbx';source.touch();output=root/'out'
   def fake(source,reference,output,**opts):
    from standalone.runtime import bundled_root
    self.assertEqual(reference,bundled_root());output.mkdir();return {'compile':opts['compile_native']}
   with patch('standalone.workflow.read_settings',return_value={'sdk':'missing old SDK'}),patch('standalone.convert.convert',side_effect=fake),patch('standalone.workflow.save_settings'),patch.dict('os.environ',{'SWBF2_SDK':'missing','BF2_MODTOOLS':'missing'}):
    report=guided_convert(source,output,question=lambda q:self.fail('Unexpected setup question: '+q['text']),log=lambda _:None)
   self.assertTrue(report['referenceData']['bundled']);self.assertTrue(report['compile'])

 def test_multiple_characters_are_yes_no_and_rejecting_all_cancels(self):
  root=Path('assets');models=[root/'b/model.glm',root/'a/model.glm'];questions=[]
  def answer(q):questions.append(q);return len(questions)==2
  self.assertEqual(select_model(models,root,answer),models[0]);self.assertTrue(all(q['kind']=='yes_no' for q in questions));self.assertIn('a/model.glm',questions[0]['text'])
  with self.assertRaises(Cancelled):select_model(models,root,lambda q:False)
  with self.assertRaises(NeedsInput):select_model(models,root)

 def test_direct_glm_uses_relative_references_and_preserves_sources(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);source=root/'models/players/test/model.glm'
   for name,data in self_contained().items():
    p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
   with patch('standalone.archive.discover_jka',return_value=None),patch('standalone.archive.read_settings',create=True,return_value={}):
    with prepared_jka_input(source,log=lambda _:None) as (chosen,stage,report):
     self.assertEqual(chosen.read_bytes(),glm());self.assertEqual(report['inputType'],'file');self.assertFalse(report['stockDependencies'])
   self.assertEqual(source.read_bytes(),glm())

 def test_archive_selection_can_use_questions(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'models.pk3';files=self_contained();files['models/players/second/model.glm']=glm();archive(p,files)
   with prepared_jka_input(p,question=lambda q:'players/test/' in q['text'],log=lambda _:None) as (model,_,report):self.assertEqual(model.parent.name,'test')

 def test_missing_jka_game_can_be_selected_after_yes(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);p=root/'download.pk3';archive(p,{'models/players/test/model.glm':glm()})
   base=root/'installed/base';base.mkdir(parents=True);files=self_contained();files.pop('models/players/test/model.glm');archive(base/'assets0.pk3',files)
   questions=[]
   def answer(q):questions.append(q);return str(base) if q['kind']=='directory' else True
   with patch('standalone.archive.discover_jka',return_value=None),patch('standalone.workflow.read_settings',return_value={}):
    with prepared_jka_input(p,question=answer,log=lambda _:None) as (_,__,report):self.assertEqual(len(report['stockDependencies']),2)
   self.assertEqual([q['kind'] for q in questions],['yes_no','directory'])

 def test_existing_output_is_preserved_and_native_compilation_is_automatic(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);source=root/'sample.fbx';source.write_bytes(b'fixture');output=root/'output';output.mkdir();(output/'keep.txt').write_text('keep');sdkroot=sdk(root/'SDK')
   def fake_convert(source,sdk,output,**options):output.mkdir();return {'compile':options['compile_native']}
   with patch('standalone.convert.convert',side_effect=fake_convert),patch('standalone.workflow.save_settings'):
    report=guided_convert(source,output,sdk=sdkroot,question=lambda q:True,log=lambda _:None)
   self.assertEqual((output/'keep.txt').read_text(),'keep');self.assertTrue(report['compile']);self.assertTrue(Path(report['output']).samefile(output/'sample'))

 def test_missing_bundle_stops_without_writing_output_or_requesting_sdk(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);source=root/'sample.fbx';source.touch();out=root/'result'
   with patch('standalone.runtime.resolve',side_effect=FileNotFoundError('Bundled references missing')),self.assertRaisesRegex(FileNotFoundError,'Bundled references'):guided_convert(source,out,log=lambda _:None)
   self.assertFalse(out.exists())
   with patch('standalone.runtime.resolve',side_effect=FileNotFoundError('Bundled references missing')),self.assertRaises(FileNotFoundError):guided_convert(source,out,question=lambda q:False,log=lambda _:None)
   self.assertFalse(out.exists())

 def test_missing_compilers_offer_editable_sources(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);source=root/'sample.fbx';source.touch();sdkroot=sdk(root/'SDK',False);questions=[]
   def answer(q):questions.append(q);return True
   def fake(source,sdk,output,**opts):output.mkdir();return {'compile':opts['compile_native']}
   with patch('standalone.convert.convert',side_effect=fake),patch('standalone.workflow.save_settings'):
    report=guided_convert(source,root/'out',sdk=sdkroot,question=answer,log=lambda _:None)
   self.assertFalse(report['compile']);self.assertEqual(questions[0]['id'],'sources_only')

 def test_missing_source_dependency_leaves_no_partial_output(self):
  from standalone.convert import convert
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);source=root/'sample.fbx';source.touch();out=root/'out'
   with patch('standalone.convert.load',side_effect=FileNotFoundError('missing texture')),self.assertRaises(NeedsInput):
    convert(source,root,out,question=lambda q:(_ for _ in ()).throw(NeedsInput(q)),log=lambda _:None)
   self.assertFalse(out.exists())

 def test_cli_minimal_positional_and_input_alias(self):
  for args in [['sample.fbx','result'],['--input','sample.fbx','--output','result']]:
   with patch('standalone.workflow.guided_convert',return_value={'output':'result'}) as convert,redirect_stdout(io.StringIO()):
    self.assertEqual(main(args),0);self.assertIsNone(convert.call_args.kwargs['sdk']);self.assertIsNone(convert.call_args.kwargs['compile_native'])

 def test_cli_exposes_goh_hand_choice_and_optional_inventory(self):
  with patch('standalone.workflow.guided_convert',return_value={'output':'result'}) as convert,redirect_stdout(io.StringIO()):
   self.assertEqual(main(['sample.fbx','result','--hands','closed','--asset-inventory','source.json']),0)
   self.assertEqual(convert.call_args.kwargs['hand_pose'],'closed');self.assertEqual(convert.call_args.kwargs['asset_inventory'],'source.json')
  with patch('standalone.workflow.guided_convert',return_value={'output':'result'}) as convert,redirect_stdout(io.StringIO()):
   self.assertEqual(main(['sample.fbx','result']),0);self.assertEqual(convert.call_args.kwargs['hand_pose'],'ask')

 def test_cli_returns_structured_question_and_accepts_resumed_answer(self):
  q=dict(id='model_123',text='Use character A?',kind='yes_no',default=False)
  def fake(*args,question=None,**kwargs):
   if question(q):return {'output':'result'}
   raise Cancelled('No character selected.')
  with patch('standalone.workflow.guided_convert',side_effect=fake),redirect_stderr(io.StringIO()) as err:
   self.assertEqual(main(['a.pk3','result','--non-interactive']),2)
   result=json.loads(err.getvalue());self.assertEqual(result['status'],'needs_input');self.assertEqual(result['question']['id'],q['id'])
  with patch('standalone.workflow.guided_convert',side_effect=fake),redirect_stdout(io.StringIO()):
   self.assertEqual(main(['a.pk3','result','--non-interactive','--answer','model_123=yes']),0)

 def test_cli_choice_exposes_full_options_and_accepts_option_value(self):
  options=[dict(value='open',label='original_full_openhand_mesh'),dict(value='point',label='original_full_pointhand_mesh')]
  def fake(*args,question=None,**kwargs):
   self.assertEqual(choose(question,'hand_123','Choose a hand.',options,'open'),'point')
   return {'output':'result'}
  with patch('standalone.workflow.guided_convert',side_effect=fake),redirect_stderr(io.StringIO()) as err:
   self.assertEqual(main(['a.fbx','result','--non-interactive']),2)
   q=json.loads(err.getvalue())['question'];self.assertEqual(q['kind'],'choice');self.assertEqual(q['choices'],options)
  with patch('standalone.workflow.guided_convert',side_effect=fake),redirect_stdout(io.StringIO()):
   self.assertEqual(main(['a.fbx','result','--non-interactive','--answer','hand_123=point']),0)
  with patch('standalone.workflow.guided_convert',side_effect=fake),redirect_stderr(io.StringIO()) as err:
   self.assertEqual(main(['a.fbx','result','--non-interactive','--answer','hand_123=yes']),1)
   self.assertIn('must be one of',err.getvalue())

 def test_cli_choice_lists_names_and_retries_invalid_number(self):
  options=[dict(value='open',label='complete_openhand_mesh'),dict(value='kiss',label='complete_kisshand_mesh')]
  def fake(*args,question=None,**kwargs):
   self.assertEqual(choose(question,'hand','Choose a hand.',options,'open'),'kiss')
   return {'output':'result'}
  with patch('standalone.workflow.guided_convert',side_effect=fake),patch('builtins.input',side_effect=['99','2']),redirect_stdout(io.StringIO()) as out:
   self.assertEqual(main(['a.fbx','result','--interactive']),0)
   self.assertIn('1. complete_openhand_mesh',out.getvalue());self.assertIn('2. complete_kisshand_mesh',out.getvalue())
   self.assertIn('Choose a listed number',out.getvalue())

if __name__=='__main__':unittest.main()
