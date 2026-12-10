"""Blender stage invoked through toolkit.py and its portable configuration.
Maps original weights onto source-proportioned game rigs; no automatic weights.
"""
import bpy,bmesh,sys,json,math,copy,hashlib
from pathlib import Path
from array import array
from mathutils import Matrix,Vector,Quaternion
W=Path(__file__).resolve().parent;R=W.parent;sys.path[:0]=[str(R),str(W)]
from settings import current
CFG=current();CFG.add_dependencies()
from profiles import MAPS,CHILD,profile_key,bank_for
from stock_compat import CORE,NODES,PARENTS,BANKS,LOWBANKS,LOWNODES,LOWPARENTS,LOWMAP,low_bind,bind as anatomical_bind,fits as anatomical_fits,local as rig_local,serial
from adapters import load
from io_scene_swbf_msh.msh_scene import Scene
from io_scene_swbf_msh.msh_model import Model,ModelType,ModelTransform,GeometrySegment,VertexWeight
from io_scene_swbf_msh.msh_material import Material,MaterialFlags
from io_scene_swbf_msh.msh_scene_read import read_scene
from io_scene_swbf_msh.msh_scene_save import save_scene
from io_scene_swbf_msh.msh_model_gather import create_mesh_geometry
from io_scene_swbf_msh.msh_model_utilities import model_transform_to_matrix,convert_vector_space as cv,convert_rotation_space as cq
REF=CFG.animations/'human_0/basepose.msh'
with REF.open('rb') as f:template=read_scene(f)
models={m.name:m for m in template.models};tw={}
def world(n):
 if n not in tw:tw[n]=(world(models[n].parent) if models[n].parent else Matrix.Identity(4))@model_transform_to_matrix(models[n].transform)
 return tw[n]
for n in models:world(n)
core=CORE.copy();assert len(core)==23
OUT=CFG.output;G=OUT/'msh';G.mkdir(parents=True,exist_ok=True);(OUT/'rigs').mkdir(exist_ok=True)
roster=CFG.roster()
reports=json.loads((OUT/'conversion_report.json').read_text()) if (OUT/'conversion_report.json').exists() else {}
registered={};(OUT/'skeletons').mkdir(exist_ok=True)

def frame(direction):
 y=direction.normalized();z=Vector((0,1,0))-y*y.y
 if z.length<1e-5:z=Vector((0,0,1))-y*y.z
 z.normalize();x=y.cross(z).normalized();return Matrix((x,y,x.cross(y))).transposed().to_quaternion()

def save(path,scene):
 with path.open('wb') as f:save_scene(f,copy.deepcopy(scene))
 with path.open('rb') as f:check=read_scene(f)
 assert len(check.models)==len({m.name for m in check.models})
 # Reader resolves ENVL indices into the scene-wide node list.
 for m in check.models:
  for s in m.geometry or []:
   for row in s.weights or []:
    assert row and abs(sum(w.weight for w in row)-1)<1e-5
    assert all(check.models[w.bone].name in core for w in row)
 return check

def textures(parts,prefix):
 mats={};remap={};cache={}
 for ob in parts:
  for slot in ob.material_slots:
   old=slot.material
   if old.name in remap:continue
   node=next((n for n in old.node_tree.nodes if n.type=='TEX_IMAGE' and n.image and n.image.size[0]>0),None);assert node,(ob.name,old.name)
   im=node.image;key=im.name
   if key not in cache:
    data=array('f',[0])*len(im.pixels);im.pixels.foreach_get(data);digest=hashlib.sha256(data.tobytes()).hexdigest()[:12];filename='prt_tex_'+digest+'.tga'
    if not (G/filename).exists():
     temp=bpy.data.images.new(filename,width=im.size[0],height=im.size[1],alpha=True);temp.pixels.foreach_set(data);temp.file_format='TARGA_RAW';temp.filepath_raw=str(G/filename);temp.save()
    (G/(filename+'.option')).write_text('-maps 6 -format a8r8g8b8\n' if min(im.size)<4 else '-maps 6\n');cache[key]=filename
   flags=MaterialFlags.NONE
   bs=old.node_tree.nodes.get('Principled BSDF')
   alpha=bs and bs.inputs['Alpha'].is_linked
   if alpha and 'envmaptexture' not in old.get('source_txi','').lower():flags|=MaterialFlags.HARDEDGED_TRANSPARENCY|MaterialFlags.DOUBLESIDED
   if any(s in old.name.lower() for s in ['hair','cape','feather']):flags|=MaterialFlags.DOUBLESIDED
   name=prefix+'_mat_'+str(len(mats));mats[name]=Material(name=name,texture0=cache[key],flags=flags);remap[old.name]=name
 return mats,remap

def segments(parts,remap,flipuv=False,bones=None,omit_colors=False):
 bones=core if bones is None else bones
 result=[]
 for ob in parts:
  for s in create_mesh_geometry(ob.data,[g.index for g in ob.vertex_groups]):
   if not s.positions or not s.triangles:continue
   # GOH's black vertex channels are shader masks, not BF2 diffuse lighting.
   if omit_colors:s.colors=None
   s.material_name=remap[s.material_name];s.triangle_strips=s.triangles
   if flipuv:
    for uv in s.texcoords:uv.y=1-uv.y
   for row in s.weights:
    row.sort(key=lambda w:-w.weight);del row[3:];total=sum(w.weight for w in row);assert total>0
    quotas=[w.weight/total*255 for w in row];ints=[math.floor(x) for x in quotas]
    for i in sorted(range(len(row)),key=lambda i:(-(quotas[i]-ints[i]),ob.vertex_groups[row[i].bone].name))[:255-sum(ints)]:ints[i]+=1
    for w,v in zip(row,ints):w.weight=v/255
    row[:]=[w for w in row if w.weight>0]
    for w in row:w.bone=bones.index(ob.vertex_groups[w.bone].name)
   result.append(s)
 return result

def shadows(parts,material,bones=None):
 bones=core if bones is None else bones
 regions={n:[] for n in bones}
 for ob in parts:
  for v in ob.data.vertices:
   n=ob.vertex_groups[max(v.groups,key=lambda g:g.weight).group].name;regions[n].append(v.co.copy())
 result=[]
 for name,pts in regions.items():
  if len(pts)<4:continue
  bm=bmesh.new()
  for p in pts:bm.verts.new(p)
  bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.0001)
  if len(bm.verts)<4:bm.free();continue
  bmesh.ops.convex_hull(bm,input=list(bm.verts),use_existing_faces=False);unused=[v for v in bm.verts if not v.link_faces]
  if unused:bmesh.ops.delete(bm,geom=unused,context='VERTS')
  bmesh.ops.triangulate(bm,faces=list(bm.faces));bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
  if not bm.faces or any(not e.is_manifold for e in bm.edges):bm.free();continue
  bm.verts.ensure_lookup_table();bm.verts.index_update();s=GeometrySegment(material_name=material)
  s.positions=[cv(v.co) for v in bm.verts];s.normals=[cv(v.normal) for v in bm.verts];s.texcoords=[Vector((0,0)) for v in bm.verts];s.weights=[[VertexWeight(1,bones.index(name))] for v in bm.verts];s.triangles=[[v.index for v in f.verts] for f in bm.faces];s.polygons=s.triangles;s.triangle_strips=s.triangles;result.append(s);bm.free()
 return result

for item in roster:
 key=item['key'];unit=CFG.prefix+'_inf_'+key;parts,source_low,sw,parents,source=load(item)
 profile={**MAPS[item['game']],**item.get('bone_map',{})};mp={s:t for s,t in profile.items() if s in sw};inverse={v:k for k,v in mp.items()}
 # Some source games have two chest joints instead of BF2's three.
 if 'bone_ribcage' not in inverse:
  s=inverse['bone_b_spine'];mp[s]='bone_ribcage';inverse={v:k for k,v in mp.items()}
 assert all(n in inverse for n in ['bone_head','bone_neck','bone_l_hand','bone_r_hand','bone_l_foot','bone_r_foot']),key
 def remap(n):
  while n and n not in mp:n=parents.get(n)
  return mp[n] if n else 'bone_root'
 fallback={n:remap(n) for n in sw if n not in mp}
 calibration=item.get('calibration_profile',profile_key(item))
 from wrist_bind import source_pivots
 sw,source['wristPivotRepair']=source_pivots(parts,sw,inverse,calibration)
 scale=1.0;tw,anatomy,anatomy_report=anatomical_bind(sw,inverse,item['game'])
 rigprofile=profile_key(item);rigbank=bank_for(item)
 from grip_bind import correct as correct_grip,OFFSETS as GRIP_OFFSETS
 calibration=item.get('calibration_profile',rigprofile)
 tw=correct_grip(tw,calibration);anatomy_report['weaponAttachmentHandLocalOffsetMeters']=GRIP_OFFSETS.get(calibration,(0,0,0))
 if rigprofile in registered:
  other=registered[rigprofile];error=max(abs(a-b) for n in NODES for x,y in zip(tw[n],other[n]) for a,b in zip(x,y));assert error<.00005,(rigprofile,'Needs a separate bind variant',error);tw={n:m.copy() for n,m in other.items()}
 else:registered[rigprofile]={n:m.copy() for n,m in tw.items()}
 targetfits=anatomical_fits(tw,anatomy);fits={s:targetfits[remap(s)] for s in sw}
 lowworld=low_bind(tw)
 # Geometry fitting uses the original common pose. Correct only the high
 # skeleton's inverse bind; do not counter-rotate any mesh vertices.
 from foot_bind import correct as correct_foot_bind,CORRECTIONS,PROFILE_SUPPORT
 tw=correct_foot_bind(tw,item['game'],calibration)
 from wrist_bind import correct as correct_wrist_bind,PROFILES as WRIST_PROFILES
 tw=correct_wrist_bind(tw,calibration)
 if calibration in WRIST_PROFILES:anatomy_report['wristBindCorrection']=WRIST_PROFILES[calibration]
 anatomy_report['footBindCorrectionDegrees']=None if calibration in PROFILE_SUPPORT else CORRECTIONS[item['game']]
 anatomy_report['footSupportPlanes']=PROFILE_SUPPORT.get(calibration,{}).get('support')
 anatomy_report['footBindCorrectionMode']='Measured full support plane (pitch and roll) for this skeleton profile'
 anatomy_report['bank']=rigbank
 skeleton=dict(profileVersion=4,game=item['game'],profile=rigprofile,bank=rigbank,lowBank=rigbank+'lz',core=CORE,parents=PARENTS,world=serial(tw),lowWorld=serial(lowworld),lowParents=LOWPARENTS,sourceAnatomy={n:list(v) for n,v in anatomy.items()},proportions=anatomy_report,motion='Default infantry; AnimationName omitted as in stock Wookiee')
 (OUT/'skeletons'/(rigprofile+'.json')).write_text(json.dumps(skeleton,indent=2))
 stats=[];dropped=0;orphans=0
 for ob in dict.fromkeys(parts+source_low):
  names=[g.name for g in ob.vertex_groups];rows=[]
  source_faces=[tuple(p.vertices) for p in ob.data.polygons]
  source_normals=[n.vector.copy() for n in ob.data.corner_normals];normal_transforms=[]
  for v in ob.data.vertices:
   weights={};point=Vector();total=0;normal_matrix=Matrix(((0,0,0),(0,0,0),(0,0,0)))
   for g in v.groups:
    if g.weight<=0:continue
    s=names[g.group];assert s in sw,(key,s)
    n=remap(s);weights[n]=weights.get(n,0)+g.weight;point+=(fits[s]@v.co)*g.weight;normal_matrix+=fits[s].to_3x3()*g.weight;total+=g.weight
   if not total:orphans+=1;raise ValueError((key,ob.name,v.index,'unweighted vertex'))
   v.co=point/total;normal_transforms.append(normal_matrix.inverted_safe().transposed());row=sorted(weights.items(),key=lambda p:(-p[1],p[0]));dropped+=sum(w for _,w in row[3:]);row=row[:3];den=sum(w for _,w in row)
   quotas=[w/den*255 for _,w in row];ints=[math.floor(x) for x in quotas]
   for i in sorted(range(len(row)),key=lambda i:(-(quotas[i]-ints[i]),row[i][0]))[:255-sum(ints)]:ints[i]+=1
   rows.append([(n,v/255) for (n,w),v in zip(row,ints) if v])
  ob.vertex_groups.clear();vg={n:ob.vertex_groups.new(name=n) for n in core}
  for i,row in enumerate(rows):
   for n,w in row:vg[n].add([i],w,'REPLACE')
  # Keep original winding. Recalculate-outside reverses open eyes, lips and cuffs.
  ob.data.update()
  for p in ob.data.polygons:p.use_smooth=True
  ob.data.normals_split_custom_set([(normal_transforms[lp.vertex_index]@source_normals[lp.index]).normalized() for lp in ob.data.loops])
  assert [tuple(p.vertices) for p in ob.data.polygons]==source_faces,(key,ob.name,'Source winding changed')
  stats.append({'mesh':ob.name,'detail':'high' if ob in parts else 'source_lod','vertices':len(ob.data.vertices),'triangles':sum(len(p.vertices)-2 for p in ob.data.polygons)})
 from wrist_bind import clean_parts
 source['palmWeightRepair']=clean_parts(list(dict.fromkeys(parts+source_low)),tw,calibration)
 mats,matmap=textures(list(dict.fromkeys(parts+source_low)),unit);segs=[]
 for ob in parts:segs+=segments([ob],matmap,ob.get('UV_flip',item['game']=='swbh'),omit_colors=item['game']=='goh')
 nodes=[Model(name='DummyRoot'),Model(name=unit,parent='DummyRoot',model_type=ModelType.SKIN,bone_map=core.copy(),geometry=segs)]
 for n in NODES:
  m=rig_local(tw,n);t,q,s=m.decompose();nodes.append(Model(name=n,parent=PARENTS[n] or unit,model_type=ModelType.BONE if n in core else ModelType.NULL,transform=ModelTransform(cv(t),cq(q))))
 sg=shadows(parts,next(iter(mats)));nodes.append(Model(name='sv_'+unit,parent='DummyRoot',model_type=ModelType.SKIN,hidden=True,bone_map=core.copy(),geometry=sg));sc=Scene(name=unit,models=nodes,materials=mats)
 save(G/(unit+'.msh'),sc);(G/(unit+'.msh.option')).write_text('-lodgroup soldier -righthanded -softskin -softskinshadow -nocollision\n')
 low=[]
 from foot_bind import low_fit
 lowfootfit=low_fit(tw,lowworld,item['game'],calibration)
 for ob in source_low or parts:
  cp=ob.copy();cp.data=ob.data.copy();bpy.context.scene.collection.objects.link(cp);bpy.context.view_layer.objects.active=cp
  # Retain small facial/eye surfaces and monolithic GOH faces intact.
  if not source_low and item['game']!='goh' and not any(s in ob.name.lower() for s in ['head','eye','face','teeth']):
   mod=cp.modifiers.new('Game LOD','DECIMATE');mod.ratio=.42;bpy.ops.object.modifier_apply(modifier=mod.name)
  if lowfootfit:
   originalnormals=[n.vector.copy() for n in cp.data.corner_normals];normalfit=[]
   for v in cp.data.vertices:
    transform=Matrix(((0,0,0,0),(0,0,0,0),(0,0,0,0),(0,0,0,0)));total=0
    for g in v.groups:
     n=cp.vertex_groups[g.group].name;transform+=lowfootfit.get(n,Matrix.Identity(4))*g.weight;total+=g.weight
    assert total>0;transform*=1/total;v.co=transform@v.co;normalfit.append(transform.to_3x3().inverted_safe().transposed())
   cp.data.update();cp.data.normals_split_custom_set([(normalfit[lp.vertex_index]@originalnormals[lp.index]).normalized() for lp in cp.data.loops])
  lowrows=[]
  for v in cp.data.vertices:
   row={}
   for g in v.groups:
    n=LOWMAP[cp.vertex_groups[g.group].name];row[n]=row.get(n,0)+g.weight
   lowrows.append(row)
  cp.vertex_groups.clear();groups={n:cp.vertex_groups.new(name=n) for n in LOWNODES if n.startswith('bone_')}
  for i,row in enumerate(lowrows):
   for n,w in row.items():groups[n].add([i],w,'REPLACE')
  low.append(cp)
 lowsegs=[]
 lowbones=[n for n in LOWNODES if n.startswith('bone_')]
 for ob in low:lowsegs+=segments([ob],matmap,ob.get('UV_flip',item['game']=='swbh'),lowbones,omit_colors=item['game']=='goh')
 if source_low:assert sum(len(s.triangles) for s in lowsegs)==source['lod']['sourceTriangles'],'Authored source LOD topology changed'
 lownodes=[Model(name='DummyRoot'),Model(name=unit+'_low1',parent='DummyRoot',model_type=ModelType.SKIN,bone_map=lowbones.copy(),geometry=lowsegs)]
 for n in LOWNODES:
  m=rig_local(lowworld,n,LOWPARENTS);lownodes.append(Model(name=n,parent=LOWPARENTS[n] or unit+'_low1',model_type=ModelType.BONE if n in lowbones else ModelType.NULL,transform=ModelTransform(cv(m.translation),cq(m.to_quaternion()))))
 lownodes.append(Model(name='sv_'+unit+'_low1',parent='DummyRoot',model_type=ModelType.SKIN,hidden=True,bone_map=lowbones.copy(),geometry=shadows(low,next(iter(mats)),lowbones)))
 lowscene=Scene(name=unit+'_low1',models=lownodes,materials=mats);save(G/(unit+'_low1.msh'),lowscene);(G/(unit+'_low1.msh.option')).write_text('-lodgroup soldier -righthanded -softskin -softskinshadow -nocollision\n')
 for o in list(bpy.data.objects):
  if o not in parts:bpy.data.objects.remove(o,do_unlink=True)
 arm=bpy.data.armatures.new('Port_'+item['game']+'_Humanoid');rig=bpy.data.objects.new('SWBF_Human',arm);bpy.context.scene.collection.objects.link(rig);bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
 rig_nodes=NODES
 for n in rig_nodes:
  b=arm.edit_bones.new(n);b.length=.07;b.matrix=tw[n];b.align_roll(tw[n].to_3x3().col[2])
  b.use_deform=n in core
  p=PARENTS[n]
  if p in rig_nodes:b.parent=arm.edit_bones[p]
 bpy.ops.object.mode_set(mode='OBJECT');rig.show_in_front=True
 for ob in parts:mod=ob.modifiers.new('Native Human','ARMATURE');mod.object=rig
 rig['source_game']=item['game'];rig['mapping']=json.dumps(mp);rig['conversion']='Source proportions, stock hierarchy and default animations; original winding/normals';rig['PORT_bind']=json.dumps(serial(tw));rig['PORT_bank']=rigbank;rig['PORT_profile']=rigprofile
 bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'rigs'/(key+'.blend')))
 report=dict(name=item['name'],source=source,game=item['game'],scale=scale,mapping=mp,ancestorFallbacks=fallback,parts=stats,highTriangles=sum(len(s.triangles) for s in segs),lowTriangles=sum(len(s.triangles) for s in lowsegs),shadowTriangles=sum(len(s.triangles) for s in sg),unweightedVertices=orphans,droppedWeightMass=dropped,maxInfluences=3,skeleton=rigbank,proportions=anatomy_report,referenceSHA256=hashlib.sha256(REF.read_bytes()).hexdigest())
 reports[key]=report;(OUT/'conversion_report.json').write_text(json.dumps(reports,indent=2));print('PORT_READY',key,report['highTriangles'],report['lowTriangles'],flush=True)
print('ALL_REQUESTED_PORTS_EXPORTED',flush=True)
