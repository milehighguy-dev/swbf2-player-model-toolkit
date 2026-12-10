"""Restore the proximal supporting wrist's volume against native stock hands.

This is a local surface repair, independent of weapons. Distal fingers, hand
placement, skeletons, skin palettes, triangle topology and UVs are untouched.
"""
import collections,numpy as np
from mathutils import Vector,Matrix
from io_scene_swbf_msh.msh_model_utilities import convert_vector_space as cv
from fpm_native_pose_reference import poses,skeleton,to_crc
from ucfb import fields,resources,unpack

def repair(scene,stock,target,side='l'):
 bone=f'bone_{side}_wrist';pose=next(p for t,f,p in poses if t=='rifle_idle' and f==0);rs=list(resources(unpack(stock.path.read_bytes())));_,names,bind=skeleton(next(b for t,b in rs if t==b'skel'));A=Matrix(((-1,0,0,0),(0,0,1,0),(0,1,0,0),(0,0,0,1)));axis=Vector(stock.points[side].mean(0)).normalized();U=Vector((1,0,0));U-=axis*U.dot(axis);U.normalize();V=axis.cross(U).normalized();basis=Matrix((U,V,axis));vertices={};refs=collections.defaultdict(list);triangles=[]
 for m in scene.models:
  if m.hidden:continue
  for g in m.geometry or []:
   ids=[]
   for i,(p,row) in enumerate(zip(g.positions,g.weights or [])):
    sideWeight=sum(w.weight for w in row if scene.models[w.bone].name.startswith(f'bone_{side}_'));T=Matrix(((0,0,0,0),)*4)
    for w in row:
     n=scene.models[w.bone].name;T+=(pose[to_crc(n)]@bind[n].inverted())*w.weight
    L=A@pose[to_crc(bone)].inverted()@T@A;local=L@cv(p);k=tuple(round(float(x),6) for x in local);ids.append(k if sideWeight>.999 else None)
    if sideWeight>.999:vertices[k]=basis@local;refs[k].append((g,i,L))
   triangles.extend(tuple(ids[i] for i in t) for t in g.triangles if all(ids[i] is not None for i in t))
 adj=collections.defaultdict(set)
 for t in triangles:
  for j in range(3):adj[t[j]].add(t[(j+1)%3]);adj[t[(j+1)%3]].add(t[j])
 todo=set(adj);components=[]
 while todo:
  stack=[todo.pop()];seen=set(stack)
  while stack:
   for n in adj[stack.pop()]&todo:todo.remove(n);seen.add(n);stack.append(n)
  components.append(seen)
 main=max(components,key=len);source=[tuple(vertices[k] for k in t) for t in triangles if t[0] in main];reference=[]
 for points,tris in stock.parts[side]:reference.extend(tuple(basis@points[i] for i in t) for t in tris)
 fore=f'bone_{side}_forearm';foreToWrist=A@pose[to_crc(bone)].inverted()@pose[to_crc(fore)]@A
 for points,tris in stock.forearms[side]:reference.extend(tuple(basis@(foreToWrist@points[i]) for i in t) for t in tris)
 def section(tris,t):
  points=[]
  for tri in tris:
   for j in range(3):
    a,b=tri[j],tri[(j+1)%3]
    if (a.z<t)==(b.z<t) or abs(a.z-b.z)<1e-10:continue
    p=a.lerp(b,(t-a.z)/(b.z-a.z));points.append((p.x,p.y))
  if len(points)<4:return None
  X=np.unique(np.round(np.array(points),7),axis=0);center=X.mean(0);D=X-center;return center,(D.T@D)/len(X)
 samples=[]
 for t in np.arange(-.135,.056,.005):
  s=section(source,float(t));d=section(reference,float(t))
  if s is None or d is None:continue
  center,C=s;targetCenter,T=d;values,vectors=np.linalg.eigh(C);desired=np.diag(vectors.T@T@vectors);scale=np.clip(np.sqrt(np.maximum(desired,1e-8)/np.maximum(values,1e-8)),1.,3.);L=vectors@np.diag(scale)@vectors.T;samples.append((float(t),center,L,scale.tolist(),targetCenter))
 assert len(samples)>10,'Incomplete stock wrist profile'
 def smooth(a,b,x):
  v=max(0.,min(1.,(x-a)/(b-a)));return v*v*(3-2*v)
 def deform(p):
  t=float(p.z)
  if t<=-.14 or t>=.06:return p.copy()
  lo=max((s for s in samples if s[0]<=t),default=samples[0],key=lambda s:s[0]);hi=min((s for s in samples if s[0]>=t),default=samples[-1],key=lambda s:s[0]);u=(t-lo[0])/(hi[0]-lo[0]) if hi[0]>lo[0] else 0.;center=(1-u)*lo[1]+u*hi[1];L=(1-u)*lo[2]+u*hi[2];targetCenter=(1-u)*lo[4]+u*hi[4];rad=np.array((p.x,p.y))-center;strength=smooth(-.14,-.10,t)*(1-smooth(.015,.06,t));shift=targetCenter-center;length=np.linalg.norm(shift)
  if length>.03:shift*=.03/length
  delta=((L-np.eye(2))@rad+shift)*strength;distance=float(np.linalg.norm(delta))
  if distance>1e-10:delta*=.045*np.tanh(distance/.045)/distance
  return Vector((p.x+float(delta[0]),p.y+float(delta[1]),p.z))
 def jacobian(p):
  eps=1e-5;return Matrix([[(deform(p+Vector(tuple(eps if c==j else 0 for c in range(3))))-deform(p-Vector(tuple(eps if c==j else 0 for c in range(3)))))[i]/(2*eps) for j in range(3)] for i in range(3)])
 accessory={}
 for component in components:
  if component==main or min(vertices[k].z for k in component)<=-.14 or max(vertices[k].z for k in component)>=.06:continue
  center=sum((vertices[k] for k in component),Vector())/len(component);J=jacobian(center);u,s,v=np.linalg.svd(np.array(J)[:2,:2]);radial=u@np.diag(np.clip(s,.8,1.8))@v;affine=Matrix(((float(radial[0,0]),float(radial[0,1]),0),(float(radial[1,0]),float(radial[1,1]),0),(0,0,1)));newCenter=deform(center)
  for k in component:accessory[k]=(newCenter+affine@(vertices[k]-center),affine)
 changed=0;maximum=0.;distal=0;transforms={};before=[];after=[]
 for k in vertices:
  p=vertices[k];q=accessory[k][0] if k in accessory else deform(p) if k in main else p.copy();distance=(q-p).length
  if p.z>=.06:distal+=1;assert distance==0
  if distance<1e-8:continue
  changed+=1;maximum=max(maximum,distance);J=accessory[k][1] if k in accessory else jacobian(p);assert J.determinant()>.05,'Profile repair folded a local surface'
  for g,i,L in refs[k]:
   D=basis@L.to_3x3();normalMatrix=D.transposed()@J.inverted_safe().transposed()@D.inverted().transposed();world=L.inverted()@(basis.transposed()@q);g.positions[i]=cv(world);g.normals[i]=cv((normalMatrix@cv(g.normals[i])).normalized())
  before.append(list(p));after.append(list(q))
 assert changed>10 and maximum<.06,(changed,maximum)
 return {'method':'Posed-space wrist/forearm transition correction, inverse-skinned into the bind mesh','referencePose':'humanfp_rifle_idle frame 0','reference':'native all_1st_trooper complete arm','side':side,'changedWristVertices':changed,'maximumDisplacementMeters':maximum,'unchangedDistalVertices':distal,'distalCutoffMeters':.06,'distalGeometryChanged':0,'topologyAndUVsUnchanged':True,'profileSamples':[{'distance':s[0],'radialScales':s[3]} for s in samples]}
