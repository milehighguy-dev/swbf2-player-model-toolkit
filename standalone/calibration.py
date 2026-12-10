"""Measure unknown GOH hands and boot soles without reshaping source geometry."""
import copy,json
import numpy as np
from scipy.spatial.transform import Rotation
from .model import normalized,transform,quantize

def support_normal(positions,triangles,ankle):
 """Dominant downward-facing support surface below the ankle, by face area."""
 faces=[]
 for tri in triangles:
  a,b,c=positions[tri];cross=np.cross(b-a,c-a);area=np.linalg.norm(cross)/2
  if area<1e-8:continue
  normal=normalized(cross);center=(a+b+c)/3
  if normal[2]<-.7 and center[2]<ankle[2]-.015 and np.linalg.norm(center[:2]-ankle[:2])<.4:faces.append((normal,area))
 if len(faces)<2:raise ValueError('No reliable downward-facing boot sole')
 seed=max(faces,key=lambda f:f[1])[0];chosen=[(n,a) for n,a in faces if np.dot(n,seed)>.98]
 normal=normalized(sum((n*a for n,a in chosen),np.zeros(3)))
 return normal,dict(faces=len(chosen),areaSquareMeters=float(sum(a for n,a in chosen)))

def palm_center(meshes,rest,hand):
 points=[]
 for mesh in meshes:
  for p,row in zip(mesh.positions,mesh.weights):
   if row.get(hand,0)>=.7:
    local=transform(p,np.linalg.inv(rest[hand]))
    if np.linalg.norm(local)<.24:points.append(local)
 if len(points)<10:raise ValueError('Not enough hand vertices for a reliable weapon attachment')
 points=np.asarray(points);_,ids=np.unique(np.round(points/.002),axis=0,return_index=True);points=points[np.sort(ids)]
 return np.median(points,axis=0),len(points)

def clean_palms(meshes,rest):
 changed=0
 for mesh in meshes:
  for i,(p,row) in enumerate(zip(mesh.positions,mesh.weights)):
   for side in ('l','r'):
    hand=f'bone_{side}_hand';fore=f'bone_{side}_forearm';w=row.get(hand,0);combined=w+row.get(fore,0)
    if w<.01 or combined<.95:continue
    a=rest[fore][:3,3];axis=rest[hand][:3,3]-a;u=np.dot(p-a,axis)/np.dot(axis,axis)
    if u<.9:continue
    t=np.clip((u-.9)/.1,0,1);t=t*t*(3-2*t);w=1. if w>=.5 else max(w,t);new=quantize({hand:w,fore:1-w})
    if new!=row:mesh.weights[i]=new;changed+=1
 return changed

def calibrate(rig,rest,meshes,source,inverse,fits,profile_path):
 out=copy.deepcopy(rest);report={'method':'Source joint frames, native palm reference and measured sole faces','hands':{},'feet':{}}
 high=[m for m in meshes if m.lod==0]
 basis=json.loads(profile_path.read_text())['goh']
 for side in ('l','r'):
  hand=f'bone_{side}_hand';hp='hp_weapons' if side=='r' else 'hp_weapons_l';original=out[hand][:3,:3].copy();semantic=fits[hand][:3,:3]@Rotation.from_matrix(source.world[inverse[hand]][:3,:3]).as_matrix();out[hand][:3,:3]=semantic@np.array(basis[side]).T
  local=np.linalg.inv(rig.stock[hand])@rig.stock[hp];out[hp]=out[hand]@local
  angle=np.rad2deg(Rotation.from_matrix(original.T@out[hand][:3,:3]).magnitude());report['hands'][side]={'bindCorrectionDegrees':float(angle)}
 report['palmWeightVerticesAdjusted']=clean_palms(meshes,out)
 from .msh import read
 reference=rig.root.parents[1]/'sides/IMP/msh/imp_inf_stormtrooper.msh'
 stock=read(reference) if reference.exists() else rig.reference;sw=stock.worlds();sm=[m for n in stock.nodes if n.kind==1 and not n.hidden for m in n.meshes]
 for side in ('l','r'):
  hand=f'bone_{side}_hand';hp='hp_weapons' if side=='r' else 'hp_weapons_l';center,count=palm_center(high,out,hand);native,native_count=palm_center(sm,sw,hand);offset=center-native
  if np.linalg.norm(offset)>.12:raise ValueError('Measured palm offset exceeds supported bounds')
  out[hp][:3,3]+=out[hand][:3,:3]@offset;report['hands'][side].update(handLocalAttachmentOffsetMeters=offset.tolist(),sourcePalmSamples=count,stockPalmSamples=native_count)
 pose=rig.pose(out)
 for side in ('l','r'):
  foot=f'bone_{side}_foot';toe=f'bone_{side}_toe';points=[];triangles=[]
  for mesh in high:
   posed=np.array([sum((transform(p,pose[n]@np.linalg.inv(out[n]))*w for n,w in row.items()),np.zeros(3)) for p,row in zip(mesh.positions,mesh.weights)]);base=len(points);points.extend(posed)
   triangles.extend(tri+base for tri in mesh.triangles if min(sum(mesh.weights[i].get(n,0) for n in (foot,toe)) for i in tri)>=.8)
  normal,detail=support_normal(np.asarray(points),np.asarray(triangles),pose[foot][:3,3]);rotation=Rotation.align_vectors([[0,0,-1]],[normal])[0].as_matrix()
  for n in (foot,toe):out[n][:3,:3]=rest[n][:3,:3]@pose[n][:3,:3].T@rotation.T@pose[n][:3,:3]
  report['feet'][side]=dict(detail,originalSoleNormal=normal.tolist(),correctionDegrees=float(np.rad2deg(Rotation.from_matrix(rotation).magnitude())))
 # Re-evaluate the actual stock pose after changing the inverse binds.
 pose=rig.pose(out)
 for side in ('l','r'):
  foot=f'bone_{side}_foot';toe=f'bone_{side}_toe';points=[];triangles=[]
  for mesh in high:
   posed=np.array([sum((transform(p,pose[n]@np.linalg.inv(out[n]))*w for n,w in row.items()),np.zeros(3)) for p,row in zip(mesh.positions,mesh.weights)]);base=len(points);points.extend(posed)
   triangles.extend(tri+base for tri in mesh.triangles if min(sum(mesh.weights[i].get(n,0) for n in (foot,toe)) for i in tri)>=.8)
  normal,_=support_normal(np.asarray(points),np.asarray(triangles),pose[foot][:3,3]);error=float(np.rad2deg(np.arccos(np.clip(-normal[2],-1,1))));report['feet'][side]['finalSoleTiltDegrees']=error
  if error>1.:raise ValueError('Automatic sole calibration did not produce a level support face')
 return out,report
