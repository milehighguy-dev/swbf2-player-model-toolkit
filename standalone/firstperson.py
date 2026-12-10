"""Complete-arm transplantation using fixed stock-compatible bind frames."""
from pathlib import Path
import copy,json,collections
import numpy as np
from scipy.spatial.transform import Rotation
from .model import Mesh,normalized,transform,normal_transform,quantize
from .msh import read,Scene,Node,crc
from .rig import PROFILES,ordered

def wrist_volume(scene,reference,target,pose,side='l'):
 """Port the reviewed proximal-wrist correction; distal fingers stay intact."""
 wrist=f'bone_{side}_wrist';fore=f'bone_{side}_forearm';rw=reference.worlds();stockpoints=[];stockfore=[]
 by={n.name:n for n in reference.nodes}
 for node in reference.nodes:
  parent=node.parent
  while parent and parent not in (wrist,fore):parent=by[parent].parent
  if parent not in (wrist,fore) or not node.meshes or node.hidden:continue
  relative=np.linalg.inv(rw[parent])@rw[node.name]
  for mesh in node.meshes:
   points=transform(mesh.positions,relative);group=stockpoints if parent==wrist else stockfore;group.append((points,mesh.triangles))
 if not stockpoints or not stockfore:raise ValueError('Stock first-person wrist reference is incomplete')
 samples=np.concatenate([np.concatenate((p[t].mean(1),p)) for p,t in stockpoints]);_,ids=np.unique(np.round(samples/.002),axis=0,return_index=True);samples=samples[np.sort(ids)]
 axis=normalized(samples.mean(0));u=np.array([1.,0,0]);u=normalized(u-axis*np.dot(u,axis));basis=np.vstack((u,normalized(np.cross(axis,u)),axis));vertices={};refs=collections.defaultdict(list);triangles=[]
 for node in scene.nodes:
  for mesh in node.meshes:
   ids=[]
   for i,(point,row) in enumerate(zip(mesh.positions,mesh.weights)):
    sideweight=sum(w for n,w in row.items() if n.startswith(f'bone_{side}_'));mat=sum((pose[n]@np.linalg.inv(target[n])*w for n,w in row.items()),np.zeros((4,4)));local=np.linalg.inv(pose[wrist])@mat;p=transform(point,local);key=tuple(p.round(6));ids.append(key if sideweight>.999 else None)
    if sideweight>.999:vertices[key]=basis@p;refs[key].append((mesh,i,local))
   triangles.extend(tuple(ids[i] for i in tri) for tri in mesh.triangles if all(ids[i] is not None for i in tri))
 adjacency=collections.defaultdict(set)
 for tri in triangles:
  for j in range(3):adjacency[tri[j]].add(tri[(j+1)%3]);adjacency[tri[(j+1)%3]].add(tri[j])
 todo=set(adjacency);components=[]
 while todo:
  stack=[todo.pop()];seen=set(stack)
  while stack:
   for n in adjacency[stack.pop()]&todo:todo.remove(n);seen.add(n);stack.append(n)
  components.append(seen)
 if not components:raise ValueError('No complete first-person supporting arm')
 main=max(components,key=len);source=[tuple(vertices[k] for k in tri) for tri in triangles if tri[0] in main];ref=[]
 for points,tris in stockpoints:ref.extend(tuple(basis@points[i] for i in tri) for tri in tris)
 fore_to_wrist=np.linalg.inv(pose[wrist])@pose[fore]
 for points,tris in stockfore:ref.extend(tuple(basis@transform(points[i],fore_to_wrist) for i in tri) for tri in tris)
 def section(tris,t):
  points=[]
  for tri in tris:
   for j in range(3):
    a,b=tri[j],tri[(j+1)%3]
    if (a[2]<t)==(b[2]<t) or abs(a[2]-b[2])<1e-10:continue
    p=a+(b-a)*(t-a[2])/(b[2]-a[2]);points.append(p[:2])
  if len(points)<4:return None
  x=np.unique(np.round(points,7),axis=0);center=x.mean(0);d=x-center;return center,d.T@d/len(x)
 samples=[]
 for t in np.arange(-.135,.056,.005):
  a=section(source,float(t));b=section(ref,float(t))
  if a is None or b is None:continue
  center,c=a;target_center,tc=b;values,vectors=np.linalg.eigh(c);desired=np.diag(vectors.T@tc@vectors);scale=np.clip(np.sqrt(np.maximum(desired,1e-8)/np.maximum(values,1e-8)),1,3);m=vectors@np.diag(scale)@vectors.T;samples.append((float(t),center,m,target_center))
 if len(samples)<=10:raise ValueError('Incomplete stock wrist profile')
 def smooth(a,b,x):t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
 def deform(p):
  t=float(p[2])
  if t<=-.14 or t>=.06:return p.copy()
  lo=max((s for s in samples if s[0]<=t),default=samples[0],key=lambda s:s[0]);hi=min((s for s in samples if s[0]>=t),default=samples[-1],key=lambda s:s[0]);w=(t-lo[0])/(hi[0]-lo[0]) if hi[0]>lo[0] else 0;center=(1-w)*lo[1]+w*hi[1];m=(1-w)*lo[2]+w*hi[2];tc=(1-w)*lo[3]+w*hi[3];shift=tc-center;length=np.linalg.norm(shift)
  if length>.03:shift*=.03/length
  delta=((m-np.eye(2))@(p[:2]-center)+shift)*smooth(-.14,-.10,t)*(1-smooth(.015,.06,t));distance=np.linalg.norm(delta)
  if distance>1e-10:delta*=.045*np.tanh(distance/.045)/distance
  q=p.copy();q[:2]+=delta;return q
 def jacobian(p):
  eps=1e-5;return np.column_stack([(deform(p+np.eye(3)[j]*eps)-deform(p-np.eye(3)[j]*eps))/(2*eps) for j in range(3)])
 accessory={}
 for component in components:
  if component==main or min(vertices[k][2] for k in component)<=-.14 or max(vertices[k][2] for k in component)>=.06:continue
  center=np.mean([vertices[k] for k in component],axis=0);j=jacobian(center);u,s,v=np.linalg.svd(j[:2,:2]);affine=np.eye(3);affine[:2,:2]=u@np.diag(np.clip(s,.8,1.8))@v;new=deform(center)
  for k in component:accessory[k]=(new+affine@(vertices[k]-center),affine)
 changed=0;maximum=0.
 for k,p in vertices.items():
  q=accessory[k][0] if k in accessory else deform(p) if k in main else p.copy();distance=np.linalg.norm(q-p)
  if distance<1e-8:continue
  changed+=1;maximum=max(maximum,distance);j=accessory[k][1] if k in accessory else jacobian(p)
  if np.linalg.det(j)<=.05:raise ValueError('Wrist profile would fold a surface')
  for mesh,i,local in refs[k]:
   d=basis@local[:3,:3];normal=d.T@np.linalg.inv(j).T@np.linalg.inv(d).T;mesh.positions[i]=transform(basis.T@q,np.linalg.inv(local));mesh.normals[i]=normalized(normal@mesh.normals[i])
 if changed<=10 or maximum>=.06:raise ValueError('Unsupported first-person wrist profile')
 return dict(changedVertices=changed,maximumDisplacementMeters=float(maximum),distalFingersPreserved=True)

def export(sdk,meshes,bind,materials,name,profile):
 profiles=json.loads((PROFILES/'fpm_anatomical_reference.json').read_text());spec={} if profile=='bone' else profiles['characters'][profile];reference=read(Path(sdk)/'assets/sides/all/msh/PC/all_1st_trooper.msh');tw=reference.worlds();by={n.name:n for n in reference.nodes};rootinv=np.linalg.inv(tw['dummyroot']);names=['dummyroot','bone_shoulders','bone_l_forearm','bone_l_wrist','bone_r_forearm','bone_r_wrist','hp_weapons'];nodes=[]
 for n in names:node=copy.deepcopy(by[n]);node.meshes=[];node.hidden=False;node.kind=3 if n.endswith(('_forearm','_wrist')) else 0;nodes.append(node)
 nodes[0].local=np.eye(4);segments=[];report={}
 for side in ('l','r'):
  upper,fore,hand=[f'bone_{side}_{n}' for n in ('upperarm','forearm','hand')];wrist=f'bone_{side}_wrist';a=bind[fore][:3,3];b=bind[hand][:3,3];source_axis=normalized(b-a);length=np.linalg.norm(b-a);target_a=tw[fore][:3,3];target_b=tw[wrist][:3,3];target_axis=normalized(target_b-target_a);basis=spec.get('sides',profiles['default'])[side]['rotation'];sourcehand=bind[hand].copy()
  correction=spec.get('meshBindCorrectionProfile')
  if correction:sourcehand[:3,:3]=sourcehand[:3,:3]@np.array(json.loads((PROFILES/'wrist_bind_profiles.json').read_text())[correction]['sides'][side]['rotation'])
  rotation=tw[wrist][:3,:3]@Rotation.from_matrix(basis).as_matrix()@sourcehand[:3,:3].T;scale=np.linalg.norm(target_b-target_a)/length if profile=='bone' else spec['uniformScale'][side];h=np.eye(4);h[:3,:3]=rotation*scale;h[:3,3]=target_b-h[:3,:3]@b;turn=Rotation.align_vectors([target_axis],[rotation@source_axis])[0].as_matrix();f=np.eye(4);f[:3,:3]=turn@rotation*(np.linalg.norm(target_b-target_a)/length);f[:3,3]=target_a-f[:3,:3]@a;start,end=(.65,.98) if profile=='klatooinian' else (.82,.98);count=0;crossing=0;full_edges=collections.Counter();arm_edges=collections.Counter();axial={}
  if np.linalg.det(rotation)<.999:raise ValueError('First-person hand basis is mirrored or scaled')
  for mesh in meshes:
   keys=[tuple(p.round(5)) for p in mesh.positions]
   for tri in mesh.triangles:
    for j in range(3):full_edges[tuple(sorted((keys[tri[j]],keys[tri[(j+1)%3]])))]+=1
   valid=[sum(row.get(n,0) for n in (upper,fore,hand))>=.65 and row.get(fore,0)+row.get(hand,0)>=.25 for row in mesh.weights];tris=np.array([tri for tri in mesh.triangles if all(valid[i] for i in tri)],int)
   if len(tris)==0:continue
   for tri in tris:
    for i in tri:axial[keys[i]]=np.dot(mesh.positions[i]-a,source_axis)/length
    for j in range(3):arm_edges[tuple(sorted((keys[tri[j]],keys[tri[(j+1)%3]])))]+=1
   used=np.unique(tris);remap=np.full(len(mesh.positions),-1,int);remap[used]=np.arange(len(used));p=[];normal=[];weights=[]
   for i in used:
    point=mesh.positions[i];u=np.dot(point-a,source_axis)/length;t=np.clip((u-start)/(end-start),0,1);w=round(t*t*(3-2*t)*255)/255;mat=f*(1-w)+h*w;q=transform(transform(point,mat),rootinv)
    if profile=='klatooinian':fitted=np.dot(q-transform(target_a,rootinv),target_axis)/np.linalg.norm(target_b-target_a);t=np.clip((fitted-.70)/.28,0,1);w=round(t*t*(3-2*t)*255)/255
    p.append(q);normal.append(normal_transform(mesh.normals[i],rootinv@mat));weights.append(quantize({fore:1-w,wrist:w}))
   segments.append(Mesh(mesh.name,np.array(p),np.array(normal),mesh.uv[used].copy(),remap[tris],weights,mesh.material));count+=len(tris)
   crossing+=sum(any(0<weights[remap[i]].get(wrist,0)<1 for i in tri) for tri in tris)
  if not count:raise ValueError('No complete source arm for '+side)
  introduced=[edge for edge,n in arm_edges.items() if n==1 and full_edges[edge]>1 and any(.88<axial[k]<1.12 for k in edge)]
  if introduced:raise ValueError('Arm extraction would introduce a wrist cut')
  report[side]=dict(triangles=count,wristCrossingTriangles=crossing,noWristCut=True,introducedWristBoundaryEdges=0,sourceSide=side,targetSide=side)
 scene=Scene(name,nodes,{n:copy.deepcopy(m) for n,m in materials.items() if n in {mesh.material for mesh in segments}});scene.nodes.append(Node(name+'_arms','dummyroot',np.eye(4),1,segments))
 if profile in ('quarren','klatooinian'):
  clip=read(Path(sdk)/'assets/Animations/FirstPerson/humanfp/humanfp_rifle_idle.msh');parents={n.name:n.parent for n in clip.nodes};pose={}
  for n in ordered(parents):
   local=next(node.local.copy() for node in clip.nodes if node.name==n);ts,qs=clip.animation[crc(n)];local[:3,:3]=Rotation.from_quat(qs[0][1]).as_matrix();local[:3,3]=ts[0][1];p=parents[n];pose[n]=(pose[p] if p else np.eye(4))@local
  target=scene.worlds();report['l']['wristVolume']=wrist_volume(scene,reference,target,pose)
 return scene,report
