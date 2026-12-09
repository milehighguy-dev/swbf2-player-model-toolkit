"""Source LOD classification and deterministic selection, independent of Blender.

Only source metadata, a validated naming hierarchy, or explicit roster mesh lists
identify an LOD. Visibility alone never makes a hidden mesh a low-detail model.
"""
import re

BH_FLAGS={0x00804040:0,0x01004040:1,0x02004040:2}

def jka_high_peer(name,level):
 """Recover the corresponding LOD0 name in a retained GLM hierarchy."""
 return re.sub(r'_'+str(level)+r'(\.\d{3})?$',lambda m:'_0'+(m[1] or ''),name)

def level_from_metadata(game,name,properties=None,parent_names=(),surface_name=None):
 properties=properties or {}
 for field in ['PORT_source_lod','SWBH_LOD','source_lod','lod_level']:
  value=properties.get(field)
  if isinstance(value,int) and not isinstance(value,bool) and value>=0:return value
 if game=='jka':
  # The GLM importer creates one model_root_<level> hierarchy per native LOD.
  for parent in parent_names:
   match=re.fullmatch(r'model_root_(\d+)(?:\.\d{3})?',parent)
   if match:return int(match.group(1))
  if surface_name:
   match=re.fullmatch(re.escape(surface_name)+r'_(\d+)(?:\.\d{3})?',name)
   if match:return int(match.group(1))
 # Explicit LOD labels are also accepted in reviewed GOH/BH/Blender scenes.
 match=re.search(r'(?:^|[_. -])lod[_ -]?(\d+)(?:$|\.\d{3}$)',name,re.I)
 return int(match.group(1)) if match else None

def choose(records,item):
 """Return high/low object names and a serialisable selection report.

 Records carry {name, level, enabled, visible, triangles}. Unlabelled visible
 accessories are shared by both levels; disabled/tag/collision meshes are absent.
 """
 mode=item.get('lod_mode','auto');wanted=item.get('source_lod','coarsest')
 explicit=item.get('source_lod_meshes',{})
 assigned={}
 byname={r['name']:r for r in records}
 for level,names in explicit.items():
  for name in names:
   if name not in byname:raise ValueError('Source LOD mesh is missing or not bound to the selected rig: '+name)
   if name in assigned:raise ValueError('Mesh assigned to more than one source LOD: '+name)
   assigned[name]=int(level)
 common=[];groups={}
 for original in records:
  r=dict(original);name=r['name'];level=assigned.get(name,r['level'])
  if not r['enabled'] or not r['triangles']:continue
  if level is None:
   if r['visible']:common.append(name)
  elif level==0 or level>0:groups.setdefault(level,[]).append(name)
 high=common+groups.get(0,[])
 if not high:raise ValueError('No active highest-detail body surfaces')
 count=lambda names:sum(byname[n]['triangles'] for n in names)
 highcount=count(high);available={level:dict(meshes=common+names,triangles=count(common+names)) for level,names in sorted(groups.items()) if level>0}
 report=dict(requestedMode=mode,requestedLevel=wanted,availableSourceLODs={str(k):v['triangles'] for k,v in available.items()},highTriangles=highcount,sharedMeshes=common)
 if mode=='generate':return high,[],dict(report,mode='generated',reason='Generated lowrez explicitly requested')
 valid={k:v for k,v in available.items() if 0<v['triangles']<highcount}
 if wanted!='coarsest':
  level=int(wanted)
  if level not in valid:raise ValueError(f'Requested source LOD {level} is absent, empty, or not lower-detail than the high model')
 elif valid:level=max(valid)
 else:level=None
 if level is None:
  if mode=='source':raise ValueError('Source LOD required but no usable authored lower-detail level was found')
  return high,[],dict(report,mode='generated',reason='No usable authored lower-detail level was found')
 low=valid[level]['meshes']
 return high,low,dict(report,mode='source',selectedLevel=level,selectedMeshes=low,sourceTriangles=valid[level]['triangles'])
