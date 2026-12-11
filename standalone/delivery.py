"""Publish usable assets and one log; keep all build reports private."""
from pathlib import Path
import json,re,shutil,tempfile,traceback

def publish(stage,output,report):
 stage=Path(stage);output=Path(output);output.mkdir(parents=True,exist_ok=True)
 for path in (stage/'msh').iterdir():
  if path.is_file() and path.suffix.lower() in {'.msh','.tga','.option'}:shutil.copy2(path,output/path.name)
 shutil.copytree(stage/'skeleton_banks',output/'skeleton_source')
 compiled=stage/'compiled'
 if compiled.is_dir():
  target=output/'munged';target.mkdir()
  texture_names={p.stem.casefold():p.stem for p in (stage/'msh').glob('*.tga')}
  for path in compiled.rglob('*'):
   if not path.is_file():continue
   name=report['modelName']+'.lvl' if path.name=='models.lvl' else path.name
   if path.suffix.lower()=='.texture':name=texture_names.get(path.stem.casefold(),path.stem)+'.texture'
   shutil.copy2(path,target/name)

def write_log(output,stage,messages,report=None,error=None):
 output=Path(output);output.mkdir(parents=True,exist_ok=True);lines=['SWBF2 Player Model Toolkit','',*messages]
 if report:
  lines+=['','Assets',f'GeometryName = "{report["modelName"]}"',f'GeometryLowRes = "{report["modelName"]}_low1"',f'SkeletonName = "{report["skeletonBank"]}"',f'SkeletonLowRes = "{report["skeletonBank"]}lz"']
  if report.get('firstPerson',{}).get('model'):lines.append('FirstPerson model = "'+report['firstPerson']['model']+'"')
  lines+=['',f'Triangles: {report["highTriangles"]} full / {report["lowTriangles"]} low',report['lowrezMode']]
 if error:lines+=['','ERROR: '+str(error),traceback.format_exc()]
 logs=Path(stage)/'logs'
 if logs.is_dir():
  for p in sorted(logs.glob('*.log')):
   text=p.read_text(errors='replace').strip()
   if text:lines+=['','--- '+p.name+' ---',text]
 (output/'conversion.log').write_text('\n'.join(lines)+'\n',encoding='utf-8')

def validate_clean(output,sdk=None):
 """Reconstruct private validation inputs from the assets, without JSON sidecars."""
 from .msh import read
 from .rig import GROUND_PARENT
 from .validate import validate
 output=Path(output);log=(output/'conversion.log').read_text(encoding='utf-8')
 def setting(name):
  m=re.search(r'^'+name+r' = "([^"]+)"$',log,re.M)
  if not m:raise ValueError('Missing asset name in conversion.log: '+name)
  value=m[1]
  if Path(value).name!=value or value in ('.','..') or ':' in value or '/' in value or '\\' in value:raise ValueError('Invalid exported asset name')
  return value
 model=setting('GeometryName');bank=setting('SkeletonName')
 with tempfile.TemporaryDirectory(prefix='swbf_validate_') as temporary:
  stage=Path(temporary);(stage/'msh').mkdir();(stage/'compiled').mkdir();(stage/'handoff').mkdir()
  for p in output.iterdir():
   if p.is_file() and p.suffix.lower() in {'.msh','.tga','.option'}:shutil.copy2(p,stage/'msh'/p.name)
  for p in (output/'munged').iterdir():
   if p.is_file():shutil.copy2(p,stage/'compiled'/p.name)
  shutil.copy2(output/'munged'/(model+'.lvl'),stage/'compiled/models.lvl')
  offsets={label:dict(offsetMeters=read(output/(model+suffix+'.msh')).worlds()[GROUND_PARENT][:3,3].tolist()) for label,suffix in [('high',''),('low','_low1')]}
  (stage/'conversion_report.json').write_text(json.dumps(dict(skeletonBank=bank,groundContact=offsets)))
  (stage/'handoff/manifest.json').write_text(json.dumps(dict(units=[dict(models=[model,model+'_low1'])])))
  result=validate(stage,sdk=sdk)
 with (output/'conversion.log').open('a',encoding='utf-8') as f:f.write('\nRevalidation: passed.\n')
 return result
