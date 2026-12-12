"""Standalone player-model converter. Run without arguments for the desktop app."""
import argparse,json,sys
from pathlib import Path

from standalone import __version__ as VERSION

def main(argv=None):
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--version',action='version',version=VERSION)
 p.add_argument('input_path',nargs='?',type=Path,help='Input model, JKA download, or source folder')
 p.add_argument('output_path',nargs='?',type=Path,help='Destination folder')
 p.add_argument('--source','--input',type=Path,help='Original FBX/GLM/BIN/MDL, JKA ZIP/PK3, or source folder')
 p.add_argument('--sdk',type=Path,help=argparse.SUPPRESS)
 p.add_argument('--output',type=Path,help='New or empty destination folder')
 p.add_argument('--name',help='Optional base name for models, skeleton and texture prefix; otherwise inferred')
 p.add_argument('--model-name',help='Optional model base-name override')
 p.add_argument('--texture-name',help='Optional texture prefix; source texture names are kept by default')
 p.add_argument('--skeleton-name',help='Optional skeleton base-name override')
 p.add_argument('--textures',type=Path,help='Optional extracted texture folder')
 p.add_argument('--diffuse',type=Path,help='Optional KOTOR appearance diffuse override (TPC/TGA/PNG/DDS)')
 p.add_argument('--asset-root',type=Path,help='JKA extracted root containing models/')
 p.add_argument('--gla',type=Path,help='Optional explicit JKA GLA skeleton')
 p.add_argument('--skin',default='default',help='JKA skin name (default: default)')
 p.add_argument('--model',help='Relative GLM path in a ZIP/PK3/folder containing multiple models')
 p.add_argument('--jka-game',type=Path,help='Optional JKA install/GameData/base folder; detected automatically for archive dependencies')
 p.add_argument('--height',choices=['stock','original'],default='stock',help='Match stock infantry skeleton height (default), or retain source height')
 p.add_argument('--hands',choices=['ask','source','open','closed'],default='ask',help='GOH alternate hand meshes, when available (default: ask per hand)')
 p.add_argument('--asset-inventory',type=Path,help='Optional extracted GOH renderer metadata; detected nearby by default')
 p.add_argument('--profile',help='Optional existing skeleton calibration profile')
 p.add_argument('--first-person',default='auto',choices=['auto','none','bone','rodian','gran','weequay','nikto','hondo','quarren','klatooinian'],help='Complete-arm calibration (auto uses shared GOH bone frames; named presets are explicit legacy options)')
 p.add_argument('--prefix',default='port',help=argparse.SUPPRESS)
 build=p.add_mutually_exclusive_group()
 build.add_argument('--compile',action='store_const',const=True,default=None,help='Compile native BF2 resources (default)')
 build.add_argument('--sources-only',action='store_const',dest='compile',const=False,help='Export editable sources without native compilation')
 p.add_argument('--answer',action='append',default=[],metavar='ID=VALUE',help='Answer a guided question (yes/no, an option value, or a requested path); repeatable')
 mode=p.add_mutually_exclusive_group()
 mode.add_argument('--interactive',action='store_true',help='Ask guided questions even when stdin is redirected')
 mode.add_argument('--non-interactive',action='store_true',help='Return a structured needs_input question with exit code 2')
 p.add_argument('--validate',type=Path,help='Developer check of an existing compiled output')
 p.add_argument('--audit-level',type=Path,help='Check local custom skeleton banks load before their unit classes in a packed side')
 p.add_argument('--require-bank',action='append',default=[],help='For --audit-level, require this local skeleton bank (repeatable)')
 p.add_argument('--self-test',action='store_true',help=argparse.SUPPRESS)
 args=p.parse_args(argv)
 args.source=args.source or args.input_path;args.output=args.output or args.output_path
 if argv is None and len(sys.argv)>1:
  from standalone.console import attach
  attach()
 if args.self_test:
  from standalone.selftest import run
  print(json.dumps(run()));return 0
 if args.audit_level:
  from porter.ucfb import resources,unpack
  from porter.native_dependencies import audit_skeleton_dependencies
  from porter.native_resources import audit_model_skeleton_pairs
  try:
   rows=list(resources(unpack(args.audit_level.read_bytes())));result=audit_skeleton_dependencies(rows,args.require_bank);result['modelSkeletonPairs']=audit_model_skeleton_pairs(rows)
  except (ValueError,OSError) as exc:print('Level audit failed: '+str(exc),file=sys.stderr);return 1
  print(json.dumps(result,indent=2));return 0
 if args.validate:
  from standalone.validate import validate
  print(json.dumps(validate(args.validate),indent=2));return 0
 if not args.source:
  from standalone.app import launch
  launch();return 0
 if not args.output:p.error('Choose an output folder: --output PATH, or INPUT OUTPUT.')
 options={'height_mode':args.height,'skin':args.skin,'first_person_profile':args.first_person,'hand_pose':args.hands}
 for field in ('model_name','texture_name','skeleton_name'):
  if getattr(args,field):options[field]=getattr(args,field)
 for key,value in [('texture_root',args.textures),('diffuse_override',args.diffuse),('asset_root',args.asset_root),('gla',args.gla),('calibration_profile',args.profile),('archive_model',args.model),('jka_game',args.jka_game),('asset_inventory',args.asset_inventory)]:
  if value:options[key]=str(value)
 from standalone.workflow import guided_convert,NeedsInput,Cancelled
 answers={}
 for value in args.answer:
  if '=' not in value:p.error('--answer must be ID=VALUE')
  k,v=value.split('=',1);answers[k]=v
 def question(q):
  value=answers.get(q['id'])
  if value is None:
   if args.non_interactive or not (args.interactive or (sys.stdin and sys.stdin.isatty())):raise NeedsInput(q)
   if q['kind']=='yes_no':
    while True:
     value=input(q['text']+(' [Y/n] ' if q['default'] else ' [y/N] ')).strip().lower()
     if not value:return q['default']
     if value in ('y','yes','n','no'):break
     print('Please answer yes or no.')
   elif q['kind']=='choice':
    print(q['text'])
    for i,option in enumerate(q['choices'],1):print(str(i)+'. '+option['label']+' ('+option['value']+')')
    while True:
     value=input('Choose an option'+(' ['+str(q['default'])+']' if q.get('default') else '')+': ').strip()
     if not value and q.get('default'):value=q['default']
     if value.isdigit() and 1<=int(value)<=len(q['choices']):value=q['choices'][int(value)-1]['value']
     if any(option['value']==value for option in q['choices']):break
     print('Choose a listed number or option value.')
   else:value=input(q['text']+' ').strip().strip('"')
  if q['kind']!='yes_no':return value or None
  if value.lower() not in ('yes','y','true','no','n','false'):raise ValueError('Answer '+q['id']+' must be yes or no.')
  return value.lower() in ('yes','y','true')
 try:
  report=guided_convert(args.source,args.output,sdk=args.sdk,key=args.name,prefix=args.prefix,compile_native=args.compile,question=question,**options)
  print('Conversion complete: '+report['output'])
 except NeedsInput as exc:
  print(json.dumps(dict(status='needs_input',question=exc.question,resume='Repeat this command with --answer '+exc.question['id']+'=VALUE')),file=sys.stderr);return 2
 except Cancelled as exc:print(str(exc),file=sys.stderr);return 3
 except Exception as exc:print('Conversion failed: '+str(exc),file=sys.stderr);return 1
 return 0

if __name__=='__main__':raise SystemExit(main())
