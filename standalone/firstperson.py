"""Complete-arm transplantation using fixed stock-compatible bind frames."""
from pathlib import Path
import copy,json,collections
import numpy as np
from scipy.spatial.transform import Rotation
from .model import Mesh,normalized,transform,normal_transform,quantize
from .msh import read,Scene,Node
from .rig import PROFILES

def arm_vertex_mask(positions, weights, bind, side):
 """Extend extraction to mid upper arm without dropping existing distal faces."""
 upper,fore,hand=[f'bone_{side}_{name}' for name in ('upperarm','forearm','hand')]
 shoulder=bind[upper][:3,3];axis=bind[fore][:3,3]-shoulder;length2=float(np.dot(axis,axis))
 if length2<=1e-12:raise ValueError('Cannot locate upper-arm cutoff: shoulder and elbow joints overlap')
 return np.array([sum(row.get(n,0) for n in (upper,fore,hand))>=.65 and
                  (row.get(fore,0)+row.get(hand,0)>=.25 or np.dot(point-shoulder,axis)/length2>=.5)
                  for point,row in zip(positions,weights)],dtype=bool)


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
   valid=arm_vertex_mask(mesh.positions,mesh.weights,bind,side);tris=np.array([tri for tri in mesh.triangles if all(valid[i] for i in tri)],int)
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
  report[side]=dict(triangles=count,wristCrossingTriangles=crossing,noWristCut=True,introducedWristBoundaryEdges=0,sourceSide=side,targetSide=side,cutoff="Mid upper arm",cutoffFractionShoulderToElbow=.5)
 scene=Scene(name,nodes,{n:copy.deepcopy(m) for n,m in materials.items() if n in {mesh.material for mesh in segments}});scene.nodes.append(Node(name+'_arms','dummyroot',np.eye(4),1,segments))
 # Retain the source mesh. The former automatic wrist-volume pass is
 # withdrawn; Quarren/Klatooinian stock-proportion fitting is still unresolved.
 for row in report.values():row.update(sourceGeometryRetained=True,stockGeometrySubstituted=False,wristVolumeCorrectionApplied=False)
 return scene,report
