"""Complete source-to-native conversion, with no authoring-app dependency."""
from pathlib import Path
from types import SimpleNamespace
import copy,hashlib,json,re,tempfile
import numpy as np
from PIL import Image
from scipy.spatial import ConvexHull,QhullError
from .readers import load
from .model import Mesh,Material,normalized
from .rig import Rig
from .msh import save,read,Node

def write_json(path,value):Path(path).write_text(json.dumps(value,indent=2,default=lambda v:v.item() if isinstance(v,np.generic) else v.tolist()),encoding='utf-8')

def split_segments(meshes,limit=30000):
 out=[]
 for mesh in meshes:
  if len(mesh.positions)<limit:out.append(mesh);continue
  # Source corners are retained, including UV and normal seams.
  for start in range(0,len(mesh.triangles),limit//3):
   tris=mesh.triangles[start:start+limit//3];used=np.unique(tris);mapping=np.full(len(mesh.positions),-1,int);mapping[used]=np.arange(len(used));m=copy.copy(mesh);m.name+=f'_{start}';m.positions=mesh.positions[used];m.normals=mesh.normals[used];m.uv=mesh.uv[used];m.triangles=mapping[tris];m.weights=[mesh.weights[i] for i in used];out.append(m)
 return out

def shadow(meshes,material):
 regions={};out=[]
 for mesh in meshes:
  for p,row in zip(mesh.positions,mesh.weights):regions.setdefault(max(row,key=row.get),[]).append(p)
 for bone,points in sorted(regions.items()):
  points=np.unique(np.round(points,5),axis=0)
  if len(points)<4:continue
  try:hull=ConvexHull(points)
  except QhullError:continue
  triangles=hull.simplices.copy()
  for i,tri in enumerate(triangles):
   a,b,c=points[tri]
   if np.dot(np.cross(b-a,c-a),hull.equations[i,:3])<0:triangles[i]=tri[::-1]
  used=np.unique(triangles);mapping=np.full(len(points),-1,int);mapping[used]=np.arange(len(used));p=points[used];normal=normalized(p-p.mean(0))
  out.append(Mesh('shadow_'+bone,p,normal,np.zeros((len(p),2)),mapping[triangles],[{bone:1.} for _ in p],material))
 return out

def check_meshes(meshes,nodes):
 count=0
 for m in meshes:
  for a in (m.positions,m.normals,m.uv):
   if not np.isfinite(a).all():raise ValueError('Non-finite vertex attribute: '+m.name)
  if len(m.positions)!=len(m.weights) or np.any(m.triangles<0) or np.any(m.triangles>=len(m.positions)):raise ValueError('Invalid geometry indices: '+m.name)
  if np.max(np.abs(np.linalg.norm(m.normals,axis=1)-1))>1e-3:raise ValueError('Invalid source normals: '+m.name)
  for row in m.weights:
   if not 0<len(row)<=3 or abs(sum(row.values())-1)>1e-6 or any(n not in nodes or w<=0 or abs(w*255-round(w*255))>1e-5 for n,w in row.items()):raise ValueError('Invalid quantized skin weight: '+m.name)
  count+=len(m.triangles)
 return count

def auto_options(path,options):
 """Adjacent extraction metadata is optional; ordinary users need no JSON."""
 options=dict(options);path=Path(path)
 if path.suffix.lower()=='.fbx':
  for parent in list(path.parents)[:5]:
   for name,key in [('material_profiles.json','material_profiles'),('asset_inventory.json','asset_inventory'),('materials.json','source_materials')]:
    if key not in options and (parent/name).is_file():options[key]=str(parent/name)
   if 'texture_root' not in options and (parent/'textures').is_dir():options['texture_root']=str(parent/'textures')
 return options

def scaled_source(source,factor):
 """Uniform physical scale: geometry and joint/socket translations together."""
 out=copy.deepcopy(source)
 for mesh in out.meshes:mesh.positions*=factor
 for matrix in out.world.values():matrix[:3,3]*=factor
 for pose in out.metadata.get('prefabWristPose',{}).values():
  matrix=np.asarray(pose['localMatrix'],float);matrix[:3,3]*=factor;pose['localMatrix']=matrix.tolist()
 return out


def fit_height(rig,source,profile=None,bone_map=None,mode='stock'):
 if mode not in ('stock','original'):raise ValueError('Height must be stock or original')
 built=rig.build(source,profile,bone_map);bind,low,meshes,lowfits,report=built
 if mode=='original':
  report['height']={'mode':'original','uniformScale':1.,'reference':None};return built
 target=rig.skeletal_height(rig.stock);original=rig.skeletal_height(bind);factor=target/original
 if abs(factor-1)>1e-10:
  bind,low,meshes,lowfits,report=rig.build(scaled_source(source,factor),profile,bone_map)
 actual=rig.skeletal_height(bind);error=actual-target
 if abs(error)>1e-5:raise ValueError('Stock height fit did not converge within native precision')
 report['height']={'mode':'stock','uniformScale':factor,'measurement':'head joint to mean ankle joint, upright bind Z span','originalSkeletalHeight':original,'stockSkeletalHeight':target,'convertedSkeletalHeight':actual,'heightError':error,'reference':'SDK human_0 infantry skeleton, upright bind; bone_head and left/right bone_foot','sourceProportionsPreserved':True}
 return bind,low,meshes,lowfits,report

def skeleton_bank_name(unit,suffix,bind,low):
 """Change the resource identity whenever the actual baked bind changes."""
 digest=hashlib.sha256(b'native-ground-offset-v1\0'+unit.encode()+b'\0'+suffix.encode())
 for rest in (bind,low):
  for n in sorted(rest):digest.update(n.encode()+b'\0'+np.asarray(rest[n],dtype='<f4').tobytes())
 return 'p'+digest.hexdigest()[:10]


def convert(source,sdk=None,output=None,key=None,prefix='port',compile_native=False,log=print,**options):
 """Convert privately, validate, then deliver assets and a single log."""
 from .naming import output_names
 from .delivery import publish,write_log
 from .workflow import NeedsInput,Cancelled
 if output is None:output=sdk;sdk=None
 if output is None:raise ValueError('Choose an output folder')
 output=Path(output)
 if output.exists() and (not output.is_dir() or any(output.iterdir())):raise ValueError('Output folder must be new or empty')
 explicit_skeleton=options.pop('skeleton_name',None)
 names=output_names(source,key,options.pop('model_name',None),options.pop('texture_name',None),explicit_skeleton)
 options['explicit_skeleton_name']=bool(explicit_skeleton)
 options.update(model_name=names['model'],skeleton_name=names['skeleton'],texture_prefix=names['texturePrefix'])
 messages=['Source: '+str(source)]
 def emit(message):
  if str(message).startswith('Finished. Output:'):return
  messages.append(str(message));log(message)
 with tempfile.TemporaryDirectory(prefix='swbf_convert_') as temporary:
  stage=Path(temporary)/'build'
  try:
   report=_convert(source,sdk,stage,key,prefix,compile_native,emit,**options)
   names['skeleton']=report['skeletonBank'];report.update(modelName=names['model'],output=str(output),names=names)
   publish(stage,output,report)
   messages.append('Conversion completed.' if compile_native else 'Editable source export completed; native compilation was disabled.')
   write_log(output,stage,messages,report)
   log('Finished. Output: '+str(output));return report
  except (NeedsInput,Cancelled):raise
  except Exception as exc:
   write_log(output,stage,messages,error=exc);raise

def _convert(source,sdk=None,output=None,key=None,prefix='port',compile_native=False,log=print,**options):
 # New callers can use convert(input, output) or output=...; retain the old
 # three-positional form only for developer comparisons of reference data.
 if output is None:output=sdk;sdk=None
 if output is None:raise ValueError('Choose an output folder')
 if sdk is None:
  from .runtime import resolve
  sdk,_=resolve()
 if Path(source).is_dir() or Path(source).suffix.lower() in ('.zip','.pk3'):
  from .archive import prepared_jka_input
  original=Path(source).resolve();selection=options.pop('archive_model',None);game=options.pop('jka_game',None)
  with prepared_jka_input(original,selection,game,options.get('skin','default'),log) as (model,root,archive_report):
   options['asset_root']=str(root)
   report=_convert(model,sdk,output,key,prefix,compile_native,log,**options)
   report.update(source=str(original));report['directoryInput' if original.is_dir() else 'archiveInput']=archive_report;write_json(Path(output)/'source_preparation.json',archive_report)
   if not original.is_dir():write_json(Path(output)/'archive_report.json',archive_report)
   write_json(Path(output)/'conversion_report.json',report);return report
 source=Path(source);sdk=Path(sdk);output=Path(output);key=key or source.parent.name if source.stem.lower() in ('model','mesh') else key or source.stem
 key=re.sub('[^a-z0-9_]+','_',key.lower()).strip('_')[:32]
 if not key or not re.fullmatch('[a-z][a-z0-9_]{0,15}',prefix):raise ValueError('Use a short name beginning with a letter')
 if output.exists() and any(output.iterdir()):raise ValueError('Output folder must be empty. Choose a new folder to preserve the previous conversion.')
 log('Reading original model, textures and LODs…')
 from .source_materials import files,shader_library
 files.cache_clear();shader_library.cache_clear()
 options=auto_options(source,options);question=options.pop('question',None);candidates=options.pop('_diffuse_candidates',[]);options['_hand_answers']={}
 # Resolve missing input before writing any output; a guided retry stays safe.
 from .workflow import ask,path_question,question_id,Cancelled
 for attempt in range(4):
  try:src=load(source,question=question,**options);break
  except ValueError as exc:
   if 'KOTOR appearance supplies the diffuse' not in str(exc):raise
   if question is None:raise
   selected=None
   for candidate in candidates:
    if ask(question,question_id('diffuse',candidate.name),'This KOTOR appearance uses an external texture. Use '+candidate.name+'?',True):selected=candidate;break
   candidates=[]
   if selected is None:selected=path_question(question,'diffuse','This KOTOR model needs an appearance texture. Browse for its diffuse texture?',False)
   options['diffuse_override']=str(selected)
  except FileNotFoundError as exc:
   if question is None:raise
   if source.suffix.lower()=='.mdl' and not source.with_suffix('.mdx').is_file() and not options.get('mdx'):
    options['mdx']=str(path_question(question,'mdx','This KOTOR model needs its matching '+source.stem+'.mdx file. Browse for it?',False))
   else:options['texture_root']=str(path_question(question,'textures_'+str(attempt),str(exc)+' Browse for the extracted texture folder?'))
   files.cache_clear();shader_library.cache_clear()
 else:raise ValueError('Required files are still missing. Keep the source model and its referenced textures together, then try again.')
 hands=src.metadata.get('gohHandVariants',{})
 for choice in hands.get('choices',[]):log('GOH '+choice['side']+' hand selection: '+choice['selected']+' — '+choice['selectedMesh']+' (original: '+str(choice['sourceDefault'] or 'not recorded')+').')
 if src.metadata['game']=='goh' and options.get('hand_pose') in ('open','closed') and not hands.get('choices'):log('No matching alternate hand meshes found; keeping the source hands.')
 output.mkdir(parents=True,exist_ok=True);folder=output/'msh';folder.mkdir(exist_ok=True);(output/'handoff').mkdir(exist_ok=True);(output/'req').mkdir(exist_ok=True)
 if not options.get('calibration_profile'):options['calibration_profile']='goh_auto' if src.metadata['game']=='goh' else src.metadata['game']
 log('Fitting original weights to the BF2 infantry hierarchy…');rig=Rig(sdk);bind,low,meshes,lowfits,report=fit_height(rig,src,options.get('calibration_profile'),options.get('bone_map'),options.get('height_mode','stock'))
 high=[m for m in meshes if m.lod==0];levels=sorted({m.lod for m in meshes});selected=max(levels);chosen=[m for m in meshes if m.lod==selected]
 if not high:raise ValueError('Source has no highest-detail geometry')
 lowmeshes=rig.low_meshes(chosen,lowfits);high=split_segments(high);lowmeshes=split_segments(lowmeshes);mats={};remap={}
 log('Converting source material effects to BF2 shaders and textures…')
 from .materials import prepare,emission_meshes
 mats,remap,overlays,material_report=prepare(src.materials,folder,prefix,options.get('texture_prefix',''))
 for mesh in high+lowmeshes:mesh.material=remap[mesh.material]
 high=emission_meshes(high,overlays);lowmeshes=emission_meshes(lowmeshes,overlays)
 write_json(output/'material_report.json',material_report)
 material_notes=[(r['sourceMaterial'],r['approximations']) for r in material_report['materials'] if r['approximations']]
 log('Material conversion: '+str(material_report['sourceMaterialCount'])+' source materials; '+str(len(overlays))+' emission passes.')
 for name,notes in material_notes:
  for note in notes:log('Material note ('+name+'): '+note)
 for rename in material_report['textureRenames']:log('Texture renamed: '+rename['source']+' -> '+rename['exported'])
 log('Baking ground contact into the full and low-detail skeletons…');bind,ground_high=rig.bake_ground(high,bind);low,ground_low=rig.bake_ground(lowmeshes,low,True)
 from .rig_families import select,copy_family,snapshot,signature,read_manifest
 family=None
 report['rigFamilyCandidate']=snapshot(None,bind,low,signature(bind))
 requested=options.get('skeleton_name') if options.get('explicit_skeleton_name') else None
 reserved=requested and requested in {f['name'] for f in read_manifest()[1]['families']}
 if options.get('reuse_rig_families',True) and (not requested or reserved):
  bind,low,high,lowmeshes,family,family_report=select(rig,src.metadata['game'],options['calibration_profile'],options.get('height_mode','stock'),bind,low,high,lowmeshes,requested=requested)
  if reserved and not family:raise ValueError('The requested shared skeleton '+requested+' is incompatible with this character. Choose a different custom skeleton name.')
 else:family_report=dict(mode='custom',reason='Explicit custom skeleton requested')
 report['skeletonFamily']=family_report
 if family:
  log('Reusing bundled skeleton family: '+family['name']+' (full and low).')
  for rest,parts,detail,lowres in ((bind,high,ground_high,False),(low,lowmeshes,ground_low,True)):
   detail.update(offsetMeters=rest['hp_ground_offset'][:3,3].tolist(),residualFootHeightMeters=rig.sole_height(parts,rest,lowres),sharedFamilyBind=True,originalBindWorldsPreserved=False,meshVerticesUnchanged=False)
 else:log('Creating a custom skeleton: '+family_report['reason']+'.')
 highcount=check_meshes(high,bind);lowcount=check_meshes(lowmeshes,low);unit=options.get('model_name') or prefix+'_inf_'+key
 for lowres,rest,parts,name in ((False,bind,high,unit),(True,low,lowmeshes,unit+'_low1')):
  scene=rig.scene(name,rest,parts,mats,lowres);scene.nodes.append(Node('sv_'+name,'DummyRoot',np.eye(4),1,shadow(parts,next(iter(mats))),True));path=folder/(name+'.msh');save(path,scene)
  (folder/(name+'.msh.option')).write_text('-lodgroup soldier -righthanded -softskin -softskinshadow -nocollision\n')
  if options.get('verify_export'):
   check=read(path);check_meshes([m for n in check.nodes for m in n.meshes],rest)
   for a,b in zip(parts,[m for n in check.nodes if n.name==name for m in n.meshes]):
    if not np.array_equal(a.triangles,b.triangles) or not np.allclose(a.uv,b.uv,atol=1e-6) or not np.allclose(a.positions,b.positions,atol=1e-6):raise ValueError('MSH round-trip geometry mismatch')
 bank=family['name'] if family else options.get('skeleton_name') or skeleton_bank_name(unit,source.suffix,bind,low)
 banks=[]
 if family:
  copy_family(family,output);banks=[bank,bank+'lz']
 else:
  for lowres,rest,name in ((False,bind,bank),(True,low,bank+'lz')):
   save(output/'skeleton_banks'/name/'basepose.msh',rig.scene(name,rest,[],{},lowres,True),animation=True);banks.append(name)
 properties=f'''// Add these to the existing infantry ODF [Properties] section.
GeometryName = "{unit}"
GeometryLowRes = "{unit}_low1"
SkeletonName = "{bank}"
SkeletonLowRes = "{bank}lz"
// Ground contact is baked into the skeletons; omit ODF scale overrides.
// Stock infantry animation inheritance: omit AnimationName.
'''
 models=[unit,unit+'_low1'];fpm_profile=options.get('first_person_profile','auto')
 if fpm_profile=='auto':fpm_profile='bone' if src.metadata['game']=='goh' else None
 if fpm_profile and fpm_profile!='none':
  from .firstperson import export
  log('Transplanting complete first-person arms using the '+fpm_profile+' calibration…');fpmname=unit+'_1st';fp,fp_report=export(sdk,high,bind,mats,fpmname,fpm_profile);check_meshes([m for n in fp.nodes for m in n.meshes],fp.worlds());save(folder/(fpmname+'.msh'),fp);(folder/(fpmname+'.msh.option')).write_text('-nocollision -nogamemodel -righthanded -softskin\n');models.append(fpmname)
  fptextures=sorted({str(t) for m in fp.materials.values() for t in [m.texture,m.texture1,m.texture2,m.texture3] if t})
  write_json(output/'firstperson_manifest.json',dict(validated=True,characters={key:dict(model=fpmname,profile=fpm_profile,textures=fptextures,arms=fp_report)}));report['firstPerson']=dict(model=fpmname,profile=fpm_profile,arms=fp_report)
  (output/'handoff'/(key+'.firstperson.properties')).write_text('// Replace YOURADDON, then add this to the unit ODF.\nFirstPerson = "..\\..\\..\\addon\\YOURADDON\\data\\_LVL_PC\\FPM\\'+fpmname+';'+fpmname+'"\n')
 else:report['firstPerson']=dict(exported=False,reason='No matching calibrated preset was selected')
 (output/'handoff'/(key+'.properties')).write_text(properties)
 (output/'req'/(key+'.req')).write_text('ucft\n{\n REQN\n {\n  "model"\n  "'+unit+'"\n  "'+unit+'_low1"\n }\n}\n')
 report.update(materials=material_report,sourceGame=src.metadata['game'],sourceMetadata=src.metadata,source=str(source),referenceRoot=str(sdk),highTriangles=highcount,lowTriangles=lowcount,sourceLODs=levels,lowrezMode='authored source LOD '+str(selected) if selected else 'full-detail geometry retained on low-detail skeleton; source has no authored LOD',groundContact=dict(high=ground_high,low=ground_low),nativeRootScale=1.,skeletonBank=bank,installed=False,blenderRequired=False)
 write_json(output/'conversion_report.json',report);write_json(output/'source_validation.json',dict(validated=True,highTriangles=highcount,lowTriangles=lowcount,maxInfluences=3,proportionsPreserved=report['maximumBoneLengthErrorMeters']<1e-5))
 write_json(output/'animation_report.json',dict(banks=banks,clips=[],customMotionClips=0,precompiledBanks=banks if family else []))
 write_json(output/'handoff/manifest.json',dict(units=[dict(key=key,models=models)],sourceFiles=sorted(p.name for p in folder.iterdir()),installed=False))
 if compile_native:
  log('Compiling native BF2 model, texture and skeleton resources…')
  from native_build import compile_models
  compile_models(SimpleNamespace(output=output,bin=sdk/'ToolsFL/Bin',prefix=prefix,log=log))
  if options.get('verify_export'):
   log('Developer check: compiled surfaces and stock motion…')
   from .validate import validate
   validate(output,sdk=sdk)
 log('Finished. Output: '+str(output));return report
