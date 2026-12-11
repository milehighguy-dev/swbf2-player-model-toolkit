"""Shared, guided input/output workflow for the desktop app and command line.

Discovery reads bounded, nearby folders; it never downloads assets or changes
source files. Questions have stable IDs so unattended callers can resume.
"""
from pathlib import Path
import hashlib,json,os,sys

MARKER='assets/Animations/SoldierAnimationBank/human_0/basepose.msh'
MODELS={'.fbx','.glm','.bin','.mdl'}

class NeedsInput(Exception):
 def __init__(self,question):self.question=question;super().__init__(question['text'])

class Cancelled(Exception):pass

def question_id(kind,value):
 return kind+'_'+hashlib.sha256(str(value).encode()).hexdigest()[:12]

def ask(callback,id,text,default=False,kind='yes_no',**extra):
 q=dict(id=id,text=text,kind=kind,default=default,**extra)
 if callback is None:raise NeedsInput(q)
 answer=callback(q)
 if answer is None:raise Cancelled('Conversion cancelled.')
 return answer

def select_model(models,root,callback=None):
 models=sorted(models);root=Path(root)
 if len(models)==1:return models[0]
 if not models:raise ValueError('No supported character model was found in this folder or download.')
 for p in models:
  relative=p.relative_to(root).as_posix()
  if ask(callback,question_id('model',relative),f'This input contains {len(models)} models. Convert {relative}?',False):return p
 raise Cancelled('No character selected; nothing was converted.')

def settings_path():
 return Path(os.environ.get('LOCALAPPDATA',Path.home()))/'SWBF2PlayerToolkit/settings.json'

def read_settings():
 try:
  value=json.loads(settings_path().read_text(encoding='utf-8'))
  return value if isinstance(value,dict) else {}
 except (OSError,ValueError):return {}

def save_settings(**values):
 data=read_settings();data.update({k:str(v) for k,v in values.items() if v is not None})
 try:
  p=settings_path();p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(data,indent=2),encoding='utf-8')
 except OSError:pass

def sdk_folder(path):
 if not path:return None
 p=Path(os.path.expandvars(str(path))).expanduser()
 for c in (p,p/'BF2_ModTools',p/'SWBF2_ModTools/BF2_ModTools'):
  if (c/MARKER).is_file() and (c/'assets/Animations/SoldierAnimationBank/humanlz/basepose.msh').is_file():return c.resolve()
 return None

def discover_sdk(source=None,explicit=None,settings=None,anchors=None):
 if explicit:
  found=sdk_folder(explicit)
  if not found:raise ValueError('The selected Mod Tools folder is missing the full/low infantry reference skeletons.')
  return found
 settings=read_settings() if settings is None else settings
 candidates=[os.environ.get(k) for k in ('SWBF2_SDK','BF2_MODTOOLS','SWBF2_MODTOOLS')]+[settings.get('sdk')]
 if anchors is None:
  anchors=[Path(sys.executable).parent,Path.cwd()]
  if source:anchors.insert(0,Path(source).resolve().parent)
 for anchor in anchors:
  for parent in [Path(anchor),*list(Path(anchor).parents)[:4]]:
   candidates.extend([parent,parent/'SDK',parent/'ModTools'])
 candidates.extend([Path('C:/SWBF2_ModTools/BF2_ModTools'),Path('C:/BF2_ModTools')])
 for candidate in candidates:
  found=sdk_folder(candidate)
  if found:return found
 return None

def path_question(callback,id,text,directory=True):
 if not ask(callback,id,text,True):raise Cancelled('The required files were not selected; nothing was converted.')
 value=ask(callback,id+'_path','Select the folder.' if directory else 'Select the file.',kind='directory' if directory else 'file')
 p=Path(str(value)).expanduser().resolve()
 if not (p.is_dir() if directory else p.is_file()):raise ValueError('Selected path does not exist: '+str(p))
 return p

def guided_convert(source,output,sdk=None,compile_native=None,question=None,log=print,**options):
 """Only input/output are required. All decisions are shared by GUI and CLI."""
 from contextlib import ExitStack
 from .convert import convert
 source=Path(source).expanduser().resolve();output=Path(output).expanduser().resolve()
 if not source.exists():raise FileNotFoundError('Input does not exist: '+str(source))
 sdk=discover_sdk(source,sdk)
 if sdk is None:
  sdk=discover_sdk(explicit=path_question(question,'sdk','BF2 Mod Tools was not found nearby or in saved locations. Browse for your Mod Tools folder?'))
 log('Detected BF2 Mod Tools: '+str(sdk))
 if compile_native is not False:
  from native_build import REQUIRED_TOOLS
  missing=[n for n in REQUIRED_TOOLS if not (sdk/'ToolsFL/Bin'/(n+'.exe')).is_file()]
  if missing:
   if not ask(question,'sources_only','Native compilers are unavailable ('+', '.join(missing)+'). Export editable model sources only?',True):raise Cancelled('Conversion cancelled.')
   compile_native=False
  else:compile_native=True
 if output.exists() and not output.is_dir():raise ValueError('Output is a file. Choose a destination folder.')
 if output.is_dir() and any(output.iterdir()):
  child=source.stem if source.is_file() and source.stem.lower() not in ('model','mesh') else (source.parent.name if source.is_file() else source.name)
  candidate=output/child;index=2
  while candidate.exists():candidate=output/(child+'_'+str(index));index+=1
  if not ask(question,'new_output','The output folder is not empty. Save this conversion in '+str(candidate)+'?',True):raise Cancelled('Existing output preserved; conversion cancelled.')
  output=candidate
 if output==source or (source.is_dir() and source in output.parents):raise ValueError('Choose an output folder outside the source folder, so future conversions do not read generated files.')
 saved=dict(sdk=sdk,destination=output.parent)
 with ExitStack() as stack:
  original=source;preparation=None
  if source.is_file() and source.suffix.lower() in ('.zip','.pk3'):
   pass # bounded archive preparation below also handles embedded PK3 files
  elif source.is_dir():
   # Preserve JKA virtual paths; other games use their original folder layout.
   models=sorted(p for p in source.rglob('*') if p.is_file() and p.suffix.lower() in MODELS)
   if (models and all(p.suffix.lower()=='.glm' for p in models)) or (not models and any(source.rglob('*.pk3'))):pass
   else:
    requested=options.pop('archive_model',None)
    source=(source/requested).resolve() if requested else select_model(models,source,question)
    source.relative_to(original)
    if not source.is_file():raise ValueError('Selected model does not exist.')
  if source.suffix.lower() in ('.zip','.pk3','.glm') or source.is_dir():
   from .archive import prepared_jka_input
   selection=options.pop('archive_model',None)
   source,root,preparation=stack.enter_context(prepared_jka_input(source,selection,options.pop('jka_game',None),options.get('skin','default'),log,question=question,gla=options.pop('gla',None),asset_root=options.get('asset_root')))
   options['asset_root']=str(root)
   if preparation.get('gameFolder'):saved['jka_game']=preparation['gameFolder']
  # Discover sidecar texture folders for all source formats, without searching drives.
  if 'texture_root' not in options and source.suffix.lower()!='.glm':
   for parent in [source.parent,*list(source.parent.parents)[:2]]:
    found=next((parent/name for name in ('textures','Textures') if (parent/name).is_dir()),None)
    if found:options['texture_root']=str(found);log('Detected textures: '+str(found));break
  # KOTOR appearance textures have no MDL reference: only exact stem+number
  # candidates are offered, never an arbitrary texture from the directory.
  if source.suffix.lower()=='.mdl' and not options.get('diffuse_override'):
   import re
   root=Path(options.get('texture_root',source.parent))
   candidates=sorted(p for p in root.rglob('*') if p.is_file() and p.suffix.lower() in ('.tpc','.tga','.png','.dds') and re.fullmatch(re.escape(source.stem)+r'\d*',p.stem,re.I))
   options['_diffuse_candidates']=candidates
  report=convert(source,sdk,output,compile_native=compile_native,log=log,question=question,**options)
  if preparation:
   report['source']=str(original);report['sourcePreparation']=preparation
   report['directoryInput' if original.is_dir() else 'archiveInput' if original.suffix.lower() in ('.zip','.pk3') else 'fileInput']=preparation
   (output/'source_preparation.json').write_text(json.dumps(preparation,indent=2),encoding='utf-8')
   if original.suffix.lower() in ('.zip','.pk3'):(output/'archive_report.json').write_text(json.dumps(preparation,indent=2),encoding='utf-8')
  report['output']=str(output)
  from .convert import write_json
  write_json(output/'conversion_report.json',report)
 save_settings(**saved)
 return report
