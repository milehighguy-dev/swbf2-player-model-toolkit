"""Portable configuration shared by the normal Python and Blender entry points."""
from pathlib import Path
import json,os,re,sys

CONFIG_ENV='SWBF_PLAYER_TOOLKIT_CONFIG'
ROOT=Path(__file__).resolve().parent
GAMES={'goh','jka','swbh'}

def resolve_path(value,base):
 p=Path(os.path.expandvars(os.path.expanduser(str(value))))
 return (base/p).resolve() if not p.is_absolute() else p.resolve()

class Settings:
 def __init__(self,path):
  self.path=Path(path).resolve();self.base=self.path.parent
  self.data=json.loads(self.path.read_text(encoding='utf-8'))
  for key in ['blender','sdk','output','roster']:
   if not self.data.get(key):raise ValueError('Missing configuration key: '+key)
  self.blender=resolve_path(self.data['blender'],self.base)
  self.sdk=resolve_path(self.data['sdk'],self.base)
  self.output=resolve_path(self.data['output'],self.base)
  if self.output==ROOT or ROOT.is_relative_to(self.output):raise ValueError('Output must not contain the toolkit source directory')
  self.roster_path=resolve_path(self.data['roster'],self.base)
  self.animations=self.sdk/'assets/Animations/SoldierAnimationBank'
  self.bin=self.sdk/'ToolsFL/Bin'
  self.prefix=self.data.get('prefix','port')
  if not re.fullmatch(r'[a-z][a-z0-9_]{0,15}',self.prefix):raise ValueError('prefix must be a short lowercase identifier')
  self.dependencies={k:resolve_path(v,self.base) for k,v in self.data.get('dependencies',{}).items() if v}
  self.swbh_data=resolve_path(self.data['swbh_data'],self.base) if self.data.get('swbh_data') else None

 def fpm_reference(self,require_animation=False):
  spec=self.data.get('fpm_reference',{})
  required=['game_data']+(['animation_zaf','animation_zaa'] if require_animation else [])
  for key in required:
   if not spec.get(key):raise ValueError('First-person export requires fpm_reference.'+key+'; see docs/firstperson.md')
  paths={k:resolve_path(v,self.base) for k,v in spec.items() if k in ['game_data','animation_zaf','animation_zaa'] and v}
  if not (paths['game_data']/'data/_LVL_PC/FPM/all/alltroop.lvl').is_file():raise ValueError('fpm_reference.game_data must contain the stock FPM/all/alltroop.lvl')
  if require_animation:
   for key in ['animation_zaf','animation_zaa']:
    if not paths[key].is_file():raise ValueError('Missing first-person reference '+key)
  return paths

 def add_dependencies(self):
  for key,path in self.dependencies.items():
   # Each setting identifies the actual package directory or the SWBH repo.
   if key in ['msh','jka']:path=path.parent
   if str(path) not in sys.path:sys.path.insert(0,str(path))

 def roster(self):
  raw=json.loads(self.roster_path.read_text(encoding='utf-8'))
  if not isinstance(raw,list) or not raw:raise ValueError('Roster must be a nonempty JSON list')
  seen=set();banks={};out=[]
  for row in raw:
   item=dict(row)
   for field in ['key','name','game']:
    if not item.get(field):raise ValueError('Roster row missing '+field)
   if item['game'] not in GAMES:raise ValueError('Supported games: goh, jka, swbh')
   if item.get('first_person_profile'):
    presets=json.loads((ROOT/'porter/fpm_anatomical_reference.json').read_text())['characters']
    if item['first_person_profile'] not in presets:raise ValueError('Unknown first_person_profile; calibrate it in porter/fpm_anatomical_reference.json')
   if not re.fullmatch(r'[a-z][a-z0-9_]{0,39}',item['key']):raise ValueError('Invalid model key: '+str(item['key']))
   if re.search(r'_(?:lod|low)\d+$',item['key']):raise ValueError('Model key ends with a reserved native LOD suffix: '+item['key'])
   if item['key'] in seen:raise ValueError('Duplicate model key: '+item['key'])
   seen.add(item['key'])
   if bool(item.get('blend'))==bool(item.get('source')):raise ValueError('Specify exactly one of blend or source for '+item['key'])
   if item.get('lod_mode','auto') not in ['auto','source','generate']:raise ValueError('lod_mode must be auto, source, or generate')
   level=item.get('source_lod','coarsest')
   if level!='coarsest' and (not isinstance(level,int) or isinstance(level,bool) or level<1):raise ValueError('source_lod must be a positive integer or coarsest')
   explicit=item.get('source_lod_meshes',{})
   if not isinstance(explicit,dict):raise ValueError('source_lod_meshes must map levels to mesh-name lists')
   meshes=set()
   for lod,names in explicit.items():
    if not re.fullmatch(r'0|[1-9]\d*',str(lod)) or not isinstance(names,list) or not names or any(not isinstance(n,str) or not n for n in names):raise ValueError('Invalid source_lod_meshes group')
    for name in names:
     if name in meshes:raise ValueError('Mesh assigned to more than one source LOD: '+name)
     meshes.add(name)
   for field in ['blend','source','asset_root','material_profiles','asset_inventory','aset','texture_root']:
    if item.get(field):item[field]=str(resolve_path(item[field],self.roster_path.parent))
   profile=item.get('skeleton_profile',item['game']);bank=item.get('skeleton_bank',{'goh':'pgoh','jka':'pjka','swbh':'psbh'}[item['game']])
   if not re.fullmatch(r'[a-z][a-z0-9_]{0,31}',profile):raise ValueError('Invalid skeleton profile')
   if not re.fullmatch(r'[a-z][a-z0-9]{0,6}',bank):raise ValueError('Skeleton bank must be a short lowercase alphanumeric identifier')
   if bank in banks and banks[bank]!=profile:raise ValueError('Two profiles share skeleton bank '+bank)
   banks[bank]=profile;item.update(skeleton_profile=profile,skeleton_bank=bank)
   out.append(item)
  return out

def current():
 path=os.environ.get(CONFIG_ENV)
 if not path:raise RuntimeError('Run toolkit.py with --config; the Blender stages need '+CONFIG_ENV)
 return Settings(path)
