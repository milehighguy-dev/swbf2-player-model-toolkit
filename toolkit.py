"""Convert, export complete first-person arms, compile and validate local models."""
import argparse,os,subprocess,sys,json
from pathlib import Path
from settings import Settings,CONFIG_ENV,ROOT

def doctor(settings):
 issues=[]
 def check(ok,message):
  print(('OK  ' if ok else 'FAIL')+' '+message)
  if not ok:issues.append(message)
 check(settings.blender.is_file(),'Blender executable')
 check((settings.animations/'human_0/basepose.msh').is_file(),'SWBF2 stock full-detail base pose')
 check((settings.animations/'humanlz/basepose.msh').is_file(),'SWBF2 stock low-detail base pose')
 msh=settings.dependencies.get('msh');check(bool(msh and (msh/'msh_scene_save.py').is_file()),'SWBF-msh-Blender-IO package')
 try:items=settings.roster()
 except (OSError,ValueError) as exc:print('FAIL '+str(exc));return 1
 for item in items:
  check(Path(item.get('blend') or item['source']).is_file(),item['key']+' source')
  if item.get('source'):
   if item['game']=='swbh':
    folder=settings.dependencies.get('swbh');check(bool(folder and (folder/'swbh_character_rig.py').is_file()),'SWBH Art Tools source modules')
    check(bool(settings.swbh_data and settings.swbh_data.is_dir()),'SWBH extracted data root')
   if item['game']=='jka':
    folder=settings.dependencies.get('jka');check(bool(folder and (folder/'JAG2GLM.py').is_file()),'Jedi Academy import tools package')
    check(bool(item.get('asset_root') and Path(item['asset_root']).is_dir()),'JKA extracted asset root')
   if item['game']=='goh':check(bool(item.get('material_profiles') and Path(item['material_profiles']).is_file()),'GOH material profile JSON')
 return int(bool(issues))

def blender_stage(settings,stage):
 env=os.environ.copy();env[CONFIG_ENV]=str(settings.path)
 logs=settings.output/'logs';logs.mkdir(parents=True,exist_ok=True);log=logs/(stage+'.log')
 cmd=[str(settings.blender),'-b','--factory-startup','-t',str(settings.data.get('threads',6)),'--python-exit-code','1','--python',str(ROOT/'porter'/(stage+'.py'))]
 with log.open('w',encoding='utf-8') as f:process=subprocess.run(cmd,cwd=ROOT,env=env,stdout=f,stderr=subprocess.STDOUT)
 if process.returncode:raise RuntimeError(f'{stage} failed (exit {process.returncode}); see {log}')
 print('Completed '+stage)

def main(argv=None):
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--config',required=True,type=Path)
 parser.add_argument('command',choices=['doctor','convert','firstperson','compile','validate']);args=parser.parse_args(argv);settings=Settings(args.config)
 if args.command=='doctor':return doctor(settings)
 if args.command=='convert':
  if doctor(settings):return 1
  for name in ['convert','skeleton_banks','skeleton_templates','measure_ground','handoff','validate_sources']:blender_stage(settings,name)
 elif args.command=='firstperson':
  for name in ['firstperson','validate_firstperson','handoff']:blender_stage(settings,name)
 elif args.command=='compile':
  if (settings.output/'firstperson_manifest.json').exists():blender_stage(settings,'validate_firstperson')
  from native_build import compile_models
  compile_models(settings);blender_stage(settings,'validate_native')
 elif args.command=='validate':
  blender_stage(settings,'validate_sources')
  if (settings.output/'firstperson_manifest.json').exists():blender_stage(settings,'validate_firstperson')
  if (settings.output/'native_build.json').exists():blender_stage(settings,'validate_native')
 return 0

if __name__=='__main__':
 try:sys.exit(main())
 except (OSError,ValueError,RuntimeError) as exc:print(str(exc),file=sys.stderr);sys.exit(1)
