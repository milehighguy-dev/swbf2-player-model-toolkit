"""Transport GOH bind frames and authored sockets; measure geometric boot contact."""
import copy
import numpy as np
from scipy.spatial.transform import Rotation
from .model import normalized,transform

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

def socket_attachment(rig,source,inverse,fits,rest,side,native_contact):
 """Source socket -> target native grip convention, independent of actor/weapon.

 GOH's two wrist coordinate conventions differ by a half turn about local Y.
 This signed axis conversion is shared by every GOH actor. The native contact
 point is measured ONCE from the SDK hand, not fitted to a source mesh or gun.
 Weapon-prefab child transforms are intentionally not inherited by the actor.
 """
 hand=f'bone_{side}_hand';hp='hp_weapons' if side=='r' else 'hp_weapons_l';wrist=inverse[hand]
 socket=source.metadata.get('weaponSockets',{}).get(side)
 if socket not in source.world:raise ValueError('GOH source is missing its '+side+' weapon socket; no character-specific grip is guessed')
 ancestor=socket;chain=[]
 while ancestor!=wrist:
  if ancestor is None or ancestor in chain:raise ValueError('GOH weapon socket is not a descendant of its wrist')
  chain.append(ancestor);ancestor=source.parents.get(ancestor)
 axes=np.eye(4);axes[:3,:3]=np.diag([-1.,1.,-1.]) if side=='l' else np.eye(3)
 wrist_frame=fits[hand]@source.world[wrist]@axes
 contact=fits[hand]@source.world[socket]@axes
 # Strip exporter scale from joint axes; anatomical lengths remain in positions.
 wrist_frame[:3,:3]=Rotation.from_matrix(wrist_frame[:3,:3]).as_matrix()
 contact[:3,:3]=Rotation.from_matrix(contact[:3,:3]).as_matrix()
 wrist_frame[:3,3]=rest[hand][:3,3]
 native=np.linalg.inv(rig.stock[hand])@rig.stock[hp];contact_to_hp=native.copy();contact_to_hp[:3,3]-=native_contact
 attachment=contact@contact_to_hp
 relative=np.linalg.inv(wrist_frame)@attachment
 if np.linalg.norm(relative[:3,3])>.4:raise ValueError('GOH weapon socket lies outside the supported hand region')
 return wrist_frame,attachment,dict(sourceWrist=wrist,sourceSocket=socket,sourceChain=[wrist]+list(reversed(chain)),
  sourceWristToSocket=(np.linalg.inv(source.world[wrist])@source.world[socket]).tolist(),
  nativeContactToAttachment=contact_to_hp.tolist(),targetWristToAttachment=relative.tolist())


def calibrate(rig,rest,meshes,source,inverse,fits):
 out=copy.deepcopy(rest);report={'method':'Source bind frames and authored weapon sockets; geometric sole support','hands':{},'feet':{},'characterRules':False,'sourcePalmFitting':False,'sourceWeightEdits':0}
 high=[m for m in meshes if m.lod==0]
 from .msh import read
 reference=rig.root.parents[1]/'sides/IMP/msh/imp_inf_stormtrooper.msh'
 if not reference.exists():raise FileNotFoundError('SDK stormtrooper hand reference is required for native attachment conventions')
 stock=read(reference);sw=stock.worlds();sm=[m for n in stock.nodes if n.kind==1 and not n.hidden for m in n.meshes]
 for side in ('l','r'):
  hand=f'bone_{side}_hand';hp='hp_weapons' if side=='r' else 'hp_weapons_l';native,count=palm_center(sm,sw,hand)
  out[hand],out[hp],detail=socket_attachment(rig,source,inverse,fits,out,side,native)
  detail['stockContactSamples']=count;report['hands'][side]=detail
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
