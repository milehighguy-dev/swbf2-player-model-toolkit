"""Write native rig property fragments and resource lists, without editing a map."""
import sys,json,hashlib
from pathlib import Path
W=Path(__file__).resolve().parent;sys.path[:0]=[str(W.parent),str(W)]
from settings import current
CFG=current();O=CFG.output;ground=json.loads((O/'ground_contact_calibration.json').read_text());profiles=json.loads((O/'conversion_report.json').read_text())
CFG.add_dependencies()
from io_scene_swbf_msh.msh_scene_read import read_scene
for d in ['handoff','req']:(O/d).mkdir(exist_ok=True)
items=[];source_files=set()
for item in CFG.roster():
 key=item['key'];name=CFG.prefix+'_inf_'+key;bank=item['skeleton_bank'];g=ground[key]
 text=f'''// Copy into an existing infantry ODF [Properties] section.
// Retain its own class, weapons, sounds, collision and gameplay settings.
GeometryName = "{name}"
GeometryLowRes = "{name}_low1"
SkeletonName = "{bank}"
SkeletonLowRes = "{bank}lz"
SkeletonRootScale = {g['skeletonRootScale']:.8f}
SkeletonRootScaleLowRes = {g['skeletonRootScaleLowRes']:.8f}
// Inherit default infantry animations: do not add AnimationName.
'''
 (O/'handoff'/(key+'.properties')).write_text(text)
 req='ucft\n{\n REQN\n {\n  "model"\n  "'+name+'"\n  "'+name+'_low1"\n }\n}\n'
 (O/'req'/(key+'.req')).write_text(req)
 models=[name,name+'_low1'];fpm=CFG.prefix+'_1st_'+key
 if item.get('first_person_profile') and (O/'msh'/(fpm+'.msh')).exists():
  validation=json.loads((O/'firstperson_manifest.json').read_text())
  entry=validation.get('characters',{}).get(key,{})
  current=hashlib.sha256((O/'msh'/(name+'.msh')).read_bytes()).hexdigest()
  if validation.get('validated') and entry.get('sourceSHA256')==current:models.append(fpm)
  else:print('First-person arms need regeneration:',key)
 for model in models:
  source_files.update([model+'.msh',model+'.msh.option'])
  with (O/'msh'/(model+'.msh')).open('rb') as f:scene=read_scene(f)
  for material in scene.materials.values():
   if material.texture0:source_files.update([material.texture0,material.texture0+'.option'])
 items.append(dict(key=key,models=models,skeleton=bank,skeletonLowRes=bank+'lz',properties=str(O/'handoff'/(key+'.properties'))))
(O/'handoff/manifest.json').write_text(json.dumps(dict(units=items,sourceFiles=sorted(source_files),customMotionClips=0,installed=False),indent=2))
print('Wrote',len(items),'rig property fragments; no map or installed game files changed')
