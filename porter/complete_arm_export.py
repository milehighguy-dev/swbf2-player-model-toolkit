"""Transplant complete character arms onto the stock skinned first-person rig."""
import sys,json,copy,hashlib,collections,math
from pathlib import Path
from mathutils import Matrix,Vector
W=Path(__file__).resolve().parent;sys.path[:0]=[str(W.parent),str(W)]
from settings import current
CFG=current();CFG.add_dependencies();O=CFG.output
from scene_io import read,save
from io_scene_swbf_msh.msh_model import Model,ModelType,ModelTransform,GeometrySegment,VertexWeight,Animation,TranslationFrame,RotationFrame
from io_scene_swbf_msh.crc import to_crc
from io_scene_swbf_msh.msh_scene import Scene
from io_scene_swbf_msh.msh_model_utilities import model_transform_to_matrix as mt,convert_vector_space as cv
from stock_fpm_hand_fit import StockHands
A=Matrix(((-1,0,0,0),(0,0,1,0),(0,1,0,0),(0,0,0,1)))
def worlds(sc):
 by={m.name:m for m in sc.models};out={}
 def w(n):
  if n not in out:out[n]=(w(by[n].parent) if by[n].parent else Matrix.Identity(4))@mt(by[n].transform)
  return out[n]
 for n in by:w(n)
 return out
def export_complete(item):
 key=item['key'];profile_key=item['first_person_profile'];C=O/'firstperson_reports'/key;C.mkdir(parents=True,exist_ok=True)
 src=read(O/'msh'/(CFG.prefix+'_inf_'+key+'.msh'));accepted=read(CFG.sdk/'assets/sides/all/msh/PC/all_1st_trooper.msh');sw=worlds(src);tw=worlds(accepted);stock=StockHands();nodeNames=['dummyroot','bone_shoulders','bone_l_forearm','bone_l_wrist','bone_r_forearm','bone_r_wrist','hp_weapons'];nodes=[copy.deepcopy(next(m for m in accepted.models if m.name==n)) for n in nodeNames];bones=[f'bone_{s}_{p}' for s in ['l','r'] for p in ['forearm','wrist']]
 for m in nodes:
  m.geometry=None;m.model_type=ModelType.NULL;m.hidden=False
  if m.name in bones:m.model_type=ModelType.BONE
 rootInverse=tw['dummyroot'].inverted();nodes[0].transform=ModelTransform()
 out=Scene(name=(CFG.prefix+'_1st_'+key),models=nodes,materials=copy.deepcopy(src.materials),animation=Animation(framerate=30,end_index=1));segments=[];reports={};used=set();sourcePairs=[]
 for node in nodes:
  tr=node.transform;out.animation.bone_frames[to_crc(node.name)]=([TranslationFrame(i,tr.translation.copy()) for i in range(2)],[RotationFrame(i,tr.rotation.copy()) for i in range(2)])
 for side in ['l','r']:
  upper,fore,hand=[f'bone_{side}_{n}' for n in ['upperarm','forearm','hand']];wrist=f'bone_{side}_wrist';a=sw[fore].translation;b=sw[hand].translation;sourceAxis=(b-a).normalized();sourceLength=(b-a).length;targetA=tw[fore].translation;targetB=tw[wrist].translation;targetAxis=(targetB-targetA).normalized();points=[]
  for m in src.models:
   if m.hidden:continue
   for seg in m.geometry or []:
    if not seg.weights:continue
    for p,row in zip(seg.positions,seg.weights or []):
     weights={src.models[w.bone].name:w.weight for w in row};p=cv(p)
     if sum(weights.get(n,0) for n in [upper,fore,hand])>=.65 and (p-a).dot(sourceAxis)/sourceLength>=.94:points.append(p)
  H,rotation,fit=stock.fit_bound(profile_key,side,points,b,tw[wrist],sw[hand],sourceAxis,targetAxis)
  scale=H.to_3x3().col[0].length;handRotation=(H.to_3x3()*(1/scale)).to_quaternion();turn=(handRotation@sourceAxis).rotation_difference(targetAxis);foreRotation=turn@handRotation;foreScale=(targetB-targetA).length/sourceLength;F=(foreRotation.to_matrix()*foreScale).to_4x4();F.translation=targetA-F.to_3x3()@a
  assert (H@b-targetB).length<.00001 and (F@b-targetB).length<.00001
  blendStart,blendEnd=(.65,.98) if profile_key=='klatooinian' else (.82,.98)
  count=0;cross=0;uv=[];sourceTris=[];weld={};adj=collections.defaultdict(set);boundary=collections.Counter()
  for model in src.models:
   if model.hidden:continue
   for g in model.geometry or []:
    if not g.weights:continue
    rows=[{src.models[w.bone].name:w.weight for w in row} for row in g.weights];valid=[sum(row.get(n,0) for n in [upper,fore,hand])>=.65 and row.get(fore,0)+row.get(hand,0)>=.25 for row in rows];tris=[t for t in g.triangles if all(valid[i] for i in t)]
    if not tris:continue
    ids=sorted({i for tri in tris for i in tri});remap={i:j for j,i in enumerate(ids)};seg=GeometrySegment(material_name=g.material_name);seg.positions=[];seg.normals=[];seg.texcoords=[];seg.weights=[]
    for i in ids:
     p=cv(g.positions[i]);u=(p-a).dot(sourceAxis)/sourceLength;t=max(0,min(1,(u-blendStart)/(blendEnd-blendStart)));w=t*t*(3-2*t);w=round(w*255)/255;M=F*(1-w)+H*w;q=rootInverse@(M@p)
     if profile_key=='klatooinian':
      fittedU=(q-(rootInverse@targetA)).dot(targetAxis)/(targetB-targetA).length;paint=max(0,min(1,(fittedU-.70)/.28));w=round(paint*paint*(3-2*paint)*255)/255
     seg.positions.append(cv(q));seg.normals.append(cv((M.to_3x3().inverted().transposed()@cv(g.normals[i])).normalized()));seg.texcoords.append(g.texcoords[i].copy());row=[]
     if w<1:row.append(VertexWeight(1-w,next(j for j,m in enumerate(nodes) if m.name==fore)))
     if w>0:row.append(VertexWeight(w,next(j for j,m in enumerate(nodes) if m.name==wrist)))
     seg.weights.append(row);positionKey=tuple(round(x,5) for x in p);weld[positionKey]=(q,u,w);sourcePairs.append(dict(side=side,source=list(p),target=list(q),wristWeight=w,axial=u))
    seg.triangles=[[remap[i] for i in tri] for tri in tris];seg.polygons=seg.triangles;seg.triangle_strips=seg.triangles;segments.append(seg);used.add(seg.material_name);count+=len(tris)
    for tri in tris:
     keys=[tuple(round(x,5) for x in cv(g.positions[i])) for i in tri];ws=[weld[k][2] for k in keys]
     if min(ws)<1 and max(ws)>0:cross+=1
     for j in range(3):k,l=keys[j],keys[(j+1)%3];adj[k].add(l);adj[l].add(k);boundary[tuple(sorted((k,l)))]+=1
  todo=set(adj);sizes=[]
  while todo:
   stack=[todo.pop()];seen=set(stack)
   while stack:
    for n in adj[stack.pop()]&todo:todo.remove(n);seen.add(n);stack.append(n)
   sizes.append(len(seen))
  wristBoundary=[e for e,n in boundary.items() if n==1 and any(.88<weld[k][1]<1.12 for k in e)]
  fullEdges=collections.Counter()
  for m in src.models:
   if m.hidden:continue
   for g in m.geometry or []:
    for tri in g.triangles:
     ks=[tuple(round(x,5) for x in cv(g.positions[i])) for i in tri]
     for j in range(3):fullEdges[tuple(sorted((ks[j],ks[(j+1)%3])))]+=1
  introduced=[e for e in wristBoundary if fullEdges[e]>1];assert not introduced,(key,side,'Arm extraction introduced a wrist boundary')
  reports[side]=dict(triangles=count,weightBindingSpace='FPM bind-space axis' if profile_key=='klatooinian' else 'Source arm axis',wristBlendRange=[blendStart,blendEnd],introducedWristBoundaryEdges=len(introduced),sourceWristBoundaryEdges=len(wristBoundary),sourceConnectedComponents=sorted(sizes,reverse=True),wristCrossingTriangles=cross,wristBoundaryEdges=len(wristBoundary),sourceToHand=[list(r) for r in H],forearmTransform=[list(r) for r in F],originalArmFacesRetained=True,noWristCut=True,handOrientationPreserved=True,sourceHandScale=scale,forearmScale=foreScale,orientationFit=fit)
  print('COMPLETE_ARM',side,reports[side],flush=True)
 model=Model(name=(CFG.prefix+'_1st_'+key+'_arms'),parent='dummyroot',model_type=ModelType.SKIN,bone_map=bones,geometry=segments);out.models.append(model);out.materials={n:out.materials[n] for n in sorted(used)}
 if profile_key in {'klatooinian','quarren'}:
  from fpm_wrist_profile import repair as repair_wrist
  reports['l']['wristProfileRepair']=repair_wrist(out,stock,tw,'l')
  for row,p in zip(sourcePairs,(p for segment in segments for p in segment.positions)):
   row['preWristCorrectionTarget']=row['target'];row['target']=list(cv(p))
 save(O/'msh'/(CFG.prefix+'_1st_'+key+'.msh'),out);(O/'msh'/(CFG.prefix+'_1st_'+key+'.msh.option')).write_text('-nocollision -nogamemodel -righthanded -softskin\n')
 p=O/'firstperson_manifest.json';manifest=json.loads(p.read_text()) if p.exists() else {'characters':{}};manifest['validated']=False;entry=manifest['characters'].setdefault(key,{});entry.update(model=(CFG.prefix+'_1st_'+key),sourceModel=(CFG.prefix+'_inf_'+key+'.msh'),sourceSHA256=hashlib.sha256((O/'msh'/(CFG.prefix+'_inf_'+key+'.msh')).read_bytes()).hexdigest(),firstPersonModel=CFG.prefix+'_1st_'+key,sourceMaterialsPreserved=True,sourceHandShapePreserved=True,stockFirstPersonSkeleton=True,skeletonJoints=7,arms=reports);manifest['source']='Accepted third-person models; native rigid or complete skinned first-person arms';entry.pop('sourceSnapshot',None);entry.pop('thirdPersonRigUpdatedSeparately',None);entry['textures']=sorted({out.materials[n].texture0 for n in out.materials});entry.update(stockRigidAnimatedConstruction=False,stockSkinnedCompleteArms=True,stockSkinReference='all_1st_deathstarleia',skinBones=bones,completeArmReport=reports,nativeStockHandShape=False,nativeStockForearmShape=False);p.write_text(json.dumps(manifest,indent=2));(C/'authoring.json').write_text(json.dumps(dict(reference='Stock Rebel sniper allleia/all_1st_deathstarleia',arms=reports,completeArmFaces=True,skinBones=bones,sourceHandPosePreserved=True,sourceSHA256=hashlib.sha256((O/'msh'/(CFG.prefix+'_inf_'+key+'.msh')).read_bytes()).hexdigest()),indent=2));(C/'source_vertex_mapping.json').write_text(json.dumps(sourcePairs))
 print('COMPLETE_SKINNED_ARMS_AUTHORED',key,flush=True)
 if profile_key in {'klatooinian','quarren'}:
  manifest['characters'][key].update(sourceHandShapePreserved=False,distalHandGeometryPreserved=True,wristShapeAdjusted=True);p.write_text(json.dumps(manifest,indent=2))
 return reports
