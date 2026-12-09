"""Measure sole contact under untouched stock idle motion and native root translation."""
import bpy,sys,json
from pathlib import Path
from mathutils import Vector,Matrix
W=Path(__file__).resolve().parent;R=W.parent;sys.path[:0]=[str(R),str(W)]
from settings import current
CFG=current();CFG.add_dependencies()
O=CFG.output
from stock_compat import stock_pose,unserial,LOWNODES,LOWPARENTS,LBY,local as rig_local
from anatomical_rig import sample,BY
from io_scene_swbf_msh.msh_scene_read import read_scene
from io_scene_swbf_msh.msh_model_utilities import convert_vector_space as cv,convert_rotation_space as cq,model_transform_to_matrix as matrix
from io_scene_swbf_msh.crc import to_crc
from profiles import profile_key
D=CFG.animations;report={}
for item in CFG.roster():
 key=item['key'];bpy.ops.wm.open_mainfile(filepath=str(O/'rigs'/(key+'.blend')));rig=bpy.data.objects['SWBF_Human'];rest=unserial(json.loads(rig['PORT_bind']));parts=[o for o in bpy.data.objects if o.type=='MESH'];path=D/'human_0/human_rifle_stand_idle_emote_full.msh'
 with path.open('rb') as f:clip=read_scene(f)
 last=max(x.index for ts,qs in clip.animation.bone_frames.values() for x in ts+qs);frames=sorted({0,last//4,last//2,3*last//4,last});cases=[];soles={}
 for ob in parts:
  indices=[]
  for v in ob.data.vertices:
   if sum(g.weight for g in v.groups if ob.vertex_groups[g.group].name.endswith(('_foot','_toe')))>.4:indices.append(v.index)
  if indices:soles[ob.name]=indices
 assert soles,key
 for frame in frames:
  pose=stock_pose(clip,frame,rest);ts,qs=clip.animation.bone_frames[to_crc('bone_root')];nativeRoot=cv(sample(ts,frame,BY['bone_root'].transform.translation));delta=nativeRoot-pose['bone_root'].translation
  for m in pose.values():m.translation+=delta
  for pb in rig.pose.bones:
   parent=pb.parent;local=pose[parent.name].inverted()@pose[pb.name] if parent else pose[pb.name];bind=pb.bone.parent.matrix_local.inverted()@pb.bone.matrix_local if parent else pb.bone.matrix_local;pb.matrix_basis=bind.inverted()@local
  bpy.context.view_layer.update();deps=bpy.context.evaluated_depsgraph_get();z=[]
  for ob in parts:
   if ob.name not in soles:continue
   mesh=ob.evaluated_get(deps).data;z.extend(mesh.vertices[i].co.z for i in soles[ob.name])
  floor=min(z);cases.append(dict(frame=frame,nativeRootHeight=nativeRoot.z,soleZWithoutRootScale=floor))
 # Neutral idle's support foot is the ground reference; other frames are reported.
 reference=cases[0];scale=(reference['nativeRootHeight']-reference['soleZWithoutRootScale'])/reference['nativeRootHeight'];assert .6<scale<1.4,(key,scale)
 for row in cases:row['soleZWithRootScale']=row['soleZWithoutRootScale']+row['nativeRootHeight']*(scale-1)
 report[key]=dict(skeletonRootScale=scale,sourceAnimation=str(path),groundReference='Lowest support sole in stock standing idle frame 0',cases=cases)
 lowrest=unserial(json.loads((O/'skeletons'/(profile_key(item)+'.json')).read_text())['lowWorld'])
 with (O/'msh'/(CFG.prefix+'_inf_'+key+'_low1.msh')).open('rb') as f:lowmodel=read_scene(f)
 with (D/'humanlz/humanlz_rifle_stand_idle_emote.msh').open('rb') as f:lowclip=read_scene(f)
 last=max(x.index for ts,qs in lowclip.animation.bone_frames.values() for x in ts+qs);lowcases=[]
 for frame in sorted({0,last//4,last//2,3*last//4,last}):
  pose={}
  for n in LOWNODES:
   m=rig_local(lowrest,n,LOWPARENTS);rows=lowclip.animation.bone_frames.get(to_crc(n))
   if rows:
    ts,qs=rows;ref=LBY[n].transform;q=cq(sample(qs,frame,ref.rotation,True));t=cv(sample(ts,frame,ref.translation))
    if LOWPARENTS[n]:t=m.translation+t-cv(ref.translation)
    m=q.to_matrix().to_4x4();m.translation=t
   p=LOWPARENTS[n];pose[n]=(pose[p] if p else Matrix.Identity(4))@m
  rootheight=pose['bone_pelvis'].translation.z;matrices={n:pose[n]@lowrest[n].inverted() for n in LOWNODES};z=[]
  for model in lowmodel.models:
   if model.hidden:continue
   for seg in model.geometry or []:
    for v,row in zip(seg.positions,seg.weights):
     p=sum(((matrices[lowmodel.models[w.bone].name]@cv(v))*w.weight for w in row),Vector());z.append(p.z)
  lowcases.append(dict(frame=frame,nativeRootHeight=rootheight,soleZWithoutRootScale=min(z)))
 ref=lowcases[0];lowscale=(ref['nativeRootHeight']-ref['soleZWithoutRootScale'])/ref['nativeRootHeight'];assert .6<lowscale<1.4,(key,lowscale)
 for row in lowcases:row['soleZWithRootScale']=row['soleZWithoutRootScale']+row['nativeRootHeight']*(lowscale-1)
 report[key].update(skeletonRootScaleLowRes=lowscale,lowCases=lowcases)
 print('GROUND_CALIBRATION',key,round(reference['soleZWithoutRootScale'],4),round(scale,6),flush=True)
(O/'ground_contact_calibration.json').write_text(json.dumps(report,indent=2))
