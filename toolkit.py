"""Standalone player-model converter. Run without arguments for the desktop app."""
import argparse,json,sys
from pathlib import Path

from standalone import __version__ as VERSION

def main(argv=None):
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--version',action='version',version=VERSION)
 p.add_argument('--source',type=Path,help='Original FBX/GLM/BIN/MDL, JKA ZIP/PK3, or unpacked JKA folder')
 p.add_argument('--sdk',type=Path,help='BF2_ModTools folder containing assets and ToolsFL')
 p.add_argument('--output',type=Path,help='New or empty destination folder')
 p.add_argument('--name',help='Output character name')
 p.add_argument('--textures',type=Path,help='Optional extracted texture folder')
 p.add_argument('--diffuse',type=Path,help='Optional KOTOR appearance diffuse override (TPC/TGA/PNG/DDS)')
 p.add_argument('--asset-root',type=Path,help='JKA extracted root containing models/')
 p.add_argument('--gla',type=Path,help='Optional explicit JKA GLA skeleton')
 p.add_argument('--skin',default='default',help='JKA skin name (default: default)')
 p.add_argument('--model',help='Relative GLM path in a ZIP/PK3/folder containing multiple models')
 p.add_argument('--jka-game',type=Path,help='Optional JKA install/GameData/base folder; detected automatically for archive dependencies')
 p.add_argument('--height',choices=['stock','original'],default='stock',help='Match stock infantry skeleton height (default), or retain source height')
 p.add_argument('--profile',help='Optional existing skeleton calibration profile')
 p.add_argument('--first-person',default='auto',choices=['auto','none','bone','rodian','gran','weequay','nikto','hondo','quarren','klatooinian'],help='Complete-arm calibration (auto uses shared GOH bone frames; named presets are explicit legacy options)')
 p.add_argument('--prefix',default='port',help='Short output filename prefix')
 p.add_argument('--compile',action='store_true',help='Also compile and validate native BF2 resources')
 p.add_argument('--validate',type=Path,help='Validate an existing compiled output')
 p.add_argument('--audit-level',type=Path,help='Check local custom skeleton banks load before their unit classes in a packed side')
 p.add_argument('--require-bank',action='append',default=[],help='For --audit-level, require this local skeleton bank (repeatable)')
 p.add_argument('--self-test',action='store_true',help=argparse.SUPPRESS)
 args=p.parse_args(argv)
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
 if not args.sdk or not args.output:p.error('--source requires --sdk and --output')
 options={'height_mode':args.height,'skin':args.skin,'first_person_profile':args.first_person}
 for key,value in [('texture_root',args.textures),('diffuse_override',args.diffuse),('asset_root',args.asset_root),('gla',args.gla),('calibration_profile',args.profile),('archive_model',args.model),('jka_game',args.jka_game)]:
  if value:options[key]=str(value)
 from standalone.convert import convert
 try:convert(args.source,args.sdk,args.output,key=args.name,prefix=args.prefix,compile_native=args.compile,**options)
 except Exception as exc:print('Conversion failed: '+str(exc),file=sys.stderr);return 1
 return 0

if __name__=='__main__':raise SystemExit(main())
