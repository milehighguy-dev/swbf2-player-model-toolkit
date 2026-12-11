"""Array-based anatomical retargeting onto the native infantry hierarchy."""
from pathlib import Path
import json,copy
import numpy as np
from scipy.spatial.transform import Rotation,Slerp
from porter.profiles import MAPS,CHILD
from .model import Mesh,normalized,transform,normal_transform,quantize
from .msh import read,Node,Scene,crc

CORE=['bone_root','bone_pelvis','bone_a_spine','bone_b_spine','bone_ribcage','bone_neck','bone_head']
for side in ('l','r'):CORE.extend(f'bone_{side}_{n}' for n in ('clavicle','upperarm','forearm','hand','thigh','calf','foot','toe'))
PROFILES=Path(__file__).resolve().parents[1]/'porter'
GRIP={'goh_klatooinian':(.023349971,-.002155048,.007561209),'goh':(.0206,.04925,-.02526),'goh_large':(-.002291508,.002481547,.001025524),'jka':(.02437,.03186,.03815),'goh_hondo_gl':(.03640,.02645,.01790),'jka_gran':(-.04560832679,.06745456159,.02142428607)}
GROUND_PARENT='hp_ground_offset'
# Accessory weight semantics are separate from anatomical joint discovery:
# shoulder pads articulate with the upper arm although BH parents their
# control joints under the clavicle. Never substitute a pad for the arm joint.
WEIGHT_ALIASES={'swbh':{f'shoulder_pad_{s.upper()}':f'bone_{s}_upperarm' for s in ('l','r')}}

def weight_bone(name,parents,mapping,game):
 aliases=WEIGHT_ALIASES.get(game,{});seen=set()
 while name:
  if name in aliases:return aliases[name]
  if name in mapping:return mapping[name]
  if name in seen:raise ValueError('Cyclic source bone hierarchy')
  seen.add(name);name=parents.get(name)
 return 'bone_root'

def ground_parents(rest,parents,low=False):
 out=dict(parents)
 if GROUND_PARENT in rest:
  out[GROUND_PARENT]=None;out['bone_pelvis' if low else 'bone_root']=GROUND_PARENT
 return out

def sample_track(rows,time,fallback,quaternion=False):
 if not rows:return fallback
 if time<=rows[0][0]:return rows[0][1].copy()
 if time>=rows[-1][0]:return rows[-1][1].copy()
 i=int(np.searchsorted([r[0] for r in rows],time));a,x=rows[i-1];b,y=rows[i]
 if quaternion:return Slerp([a,b],Rotation.from_quat([x,y]))([time]).as_quat()[0]
 return x+(y-x)*((time-a)/(b-a))

def ordered(parents):
 out=[];busy=set()
 def visit(n):
  if n in busy:raise ValueError('Cyclic skeleton')
  if n in out:return
  busy.add(n)
  if parents[n] in parents:visit(parents[n])
  busy.remove(n);out.append(n)
 for n in parents:visit(n)
 return out

def frame(d):
 y=normalized(d);z=np.array((0.,1,0))-y*y[1]
 if np.linalg.norm(z)<1e-5:z=np.array((0.,0,1))-y*y[2]
 x=normalized(np.cross(y,normalized(z)));return np.column_stack((x,y,np.cross(x,y)))

def wrap(rest,parents,stock):
 out=copy.deepcopy(rest);pp=ground_parents(rest,parents,'bone_root' not in rest);hp='hp_weapons';p=pp[hp]
 native=np.linalg.inv(stock[p])@stock[hp];desired=np.linalg.inv(out[p])@out[hp]
 out['hp_grip_parent']=out[p]@desired@np.linalg.inv(native);pp['hp_grip_parent']=p;pp[hp]='hp_grip_parent'
 return out,pp

class Rig:
 def __init__(self,sdk):
  root=Path(sdk)/'assets/Animations/SoldierAnimationBank'
  self.root=root;self.reference=read(root/'human_0/basepose.msh');allworld=self.reference.worlds();by={n.name:n for n in self.reference.nodes}
  self.parents={n:(m.parent if m.parent in by and m.parent.startswith(('bone_','root_','eff_','hp_')) else None) for n,m in by.items() if n.startswith(('bone_','root_','eff_','hp_'))};self.parents['hp_weapons_l']='bone_l_hand'
  self.stock={n:allworld[n].copy() for n in self.parents if n in allworld};self.stock['hp_weapons_l']=self.stock['bone_l_hand']@np.linalg.inv(self.stock['bone_r_hand'])@self.stock['hp_weapons']
  low=read(root/'humanlz/basepose.msh');lw=low.worlds();self.lowparents={n.name:(n.parent if n.parent and n.parent.startswith(('bone_','hp_')) else None) for n in low.nodes if n.name.startswith(('bone_','hp_'))};self.lowstock={n:lw[n] for n in self.lowparents};self.lowmap={n:n for n in CORE if n in self.lowparents};self.lowmap.update(bone_root='bone_pelvis',bone_a_spine='bone_ribcage',bone_b_spine='bone_ribcage')
  for s in ('l','r'):self.lowmap.update({f'bone_{s}_clavicle':f'bone_{s}_upperarm',f'bone_{s}_hand':f'bone_{s}_forearm',f'bone_{s}_foot':f'bone_{s}_calf',f'bone_{s}_toe':f'bone_{s}_calf'})
  self.clip=read(root/'human_0/human_rifle_stand_idle_emote_full.msh');self.lowclip=read(root/'humanlz/humanlz_rifle_stand_idle_emote.msh')

 def pose(self,rest,low=False,clip=None,frame=0):
  parents=ground_parents(rest,self.lowparents if low else self.parents,low);stock=self.lowstock if low else self.stock;clip=clip or (self.lowclip if low else self.clip)
  rest,parents=wrap(rest,parents,stock)
  out={}
  for n in ordered(parents):
   p=parents[n];local=np.linalg.inv(rest[p])@rest[n] if p else rest[n].copy();rows=clip.animation.get(crc(n))
   if rows and n in stock:
    ts,qs=rows;t=local[:3,3].copy()
    # Soldier animators use absolute translation tracks only on these joints.
    # Other joints retain base translations, including all low-detail limbs.
    if n in (('bone_pelvis','hp_weapons') if low else ('bone_root','hp_weapons')):t=sample_track(ts,frame,t)
    if qs:local[:3,:3]=Rotation.from_quat(sample_track(qs,frame,Rotation.from_matrix(local[:3,:3]).as_quat(),True)).as_matrix()
    local[:3,3]=t
   out[n]=(out[p] if p else np.eye(4))@local
  return out

 def build(self,source,profile=None,bone_map=None):
  game=source.metadata['game'];profile=profile or ('goh_auto' if game=='goh' else game);mapping={**MAPS[game],**(bone_map or {})}
  if game=='kotor':case={n.lower():n for n in source.world};mapping={case[k.lower()]:v for k,v in mapping.items() if k.lower() in case}
  mp={k:v for k,v in mapping.items() if k in source.world};inverse={v:k for k,v in mp.items()}
  if 'bone_ribcage' not in inverse and 'bone_b_spine' in inverse:mp[inverse['bone_b_spine']]='bone_ribcage';inverse={v:k for k,v in mp.items()}
  required=set(CORE)-{'bone_b_spine','bone_l_toe','bone_r_toe'};missing=required-set(inverse)
  if missing:raise ValueError('This character needs a bone-map override: '+', '.join(sorted(missing)))
  def remap(n):return weight_bone(n,source.parents,mp,game)
  sourceworld=copy.deepcopy(source.world);wrists=json.loads((PROFILES/'wrist_bind_profiles.json').read_text())
  if profile in wrists:
   for s in ('l','r'):
    hand=inverse[f'bone_{s}_hand'];fore=inverse[f'bone_{s}_forearm'];points={}
    for mesh in source.meshes:
     if mesh.lod:continue
     edges=np.unique(np.sort(np.concatenate([mesh.triangles[:,[0,1]],mesh.triangles[:,[1,2]],mesh.triangles[:,[2,0]]]),axis=1),axis=0)
     for a,b in edges:
      wa=mesh.weights[a].get(hand,0);wb=mesh.weights[b].get(hand,0)
      if (wa>=.5)==(wb>=.5) or min(mesh.weights[i].get(hand,0)+mesh.weights[i].get(fore,0) for i in (a,b))<.9:continue
      p=mesh.positions[a]+(mesh.positions[b]-mesh.positions[a])*(.5-wa)/(wb-wa);points[tuple(p.round(6))]=p
    if len(points)<5:raise ValueError('No reliable source wrist boundary for '+profile)
    p=np.mean(list(points.values()),axis=0)
    if np.linalg.norm(p-sourceworld[hand][:3,3])>.16:raise ValueError('Source wrist calibration does not match this model')
    sourceworld[hand][:3,3]=p
  anatomy={n:sourceworld[s][:3,3].copy() for n,s in inverse.items()}
  if game=='goh':anatomy['bone_root']=anatomy['bone_pelvis'].copy()
  if 'bone_b_spine' not in anatomy:anatomy['bone_b_spine']=(anatomy['bone_a_spine']+anatomy['bone_ribcage'])/2
  for s in ('l','r'):
   if f'bone_{s}_toe' not in anatomy:anatomy[f'bone_{s}_toe']=anatomy[f'bone_{s}_foot']+(0,.12,-.10)
  positions=copy.deepcopy(anatomy)
  for s in ('l','r'):
   for parent,child in (('upperarm','forearm'),('forearm','hand'),('thigh','calf'),('calf','foot'),('foot','toe')):
    p=f'bone_{s}_{parent}';c=f'bone_{s}_{child}';positions[c]=positions[p]+normalized(self.stock[c][:3,3]-self.stock[p][:3,3])*np.linalg.norm(anatomy[c]-anatomy[p])
  shift=sum(anatomy[f'bone_{s}_foot'][2]-positions[f'bone_{s}_foot'][2] for s in ('l','r'))/2
  rest={n:self.stock[n].copy() for n in CORE}
  for n in CORE:rest[n][:3,3]=positions[n]+(0,0,shift)
  for hp,hand in (('hp_weapons','bone_r_hand'),('hp_weapons_l','bone_l_hand')):rest[hp]=rest[hand]@np.linalg.inv(self.stock[hand])@self.stock[hp]
  rest['hp_weapons'][:3,3]+=rest['bone_r_hand'][:3,:3]@np.array(GRIP.get(profile,(0,0,0)))
  anchors={'root_a_spine':'bone_a_spine','eff_ribcage':'bone_neck','root_neck':'bone_neck'}
  for s in ('l','r'):
   for a,b in (('root_clavicle','clavicle'),('eff_clavicle','upperarm'),('root_upperarm','upperarm'),('eff_forearm','hand'),('root_hand','hand'),('root_thigh','thigh'),('eff_calf','foot'),('root_foot','foot')):anchors[a.replace('_',f'_{s}_',1)]=f'bone_{s}_{b}'
  for n in self.parents:
   if n in rest:continue
   m=self.stock[n].copy();anchor=anchors.get(n,'bone_'+n.removeprefix('eff_'))
   if anchor not in rest:raise ValueError('Unmapped native helper '+n)
   m[:3,3]=rest[anchor][:3,3]+(0 if n in anchors else self.stock[n][:3,3]-self.stock[anchor][:3,3]);rest[n]=m
  fits={};rotations={}
  for n in CORE:
   c=CHILD.get(n)
   if c in anatomy and min(np.linalg.norm(anatomy[c]-anatomy[n]),np.linalg.norm(rest[c][:3,3]-rest[n][:3,3]))>1e-6:r=frame(rest[c][:3,3]-rest[n][:3,3])@frame(anatomy[c]-anatomy[n]).T
   else:r=rotations.get(n.replace('_hand','_forearm').replace('_toe','_foot'),np.eye(3))
   rotations[n]=r;m=np.eye(4);m[:3,:3]=r;m[:3,3]=rest[n][:3,3]-r@anatomy[n];fits[n]=m
  low={n:self.lowstock[n].copy() for n in self.lowparents}
  for n in low:low[n][:3,3]=rest[n][:3,3]
  low['hp_weapons']=rest['hp_weapons'].copy()
  # Correct inverse binds; original mesh triangles and hand shapes remain intact.
  pose=self.pose(rest);support=json.loads((PROFILES/'foot_support_profiles.json').read_text());bind=copy.deepcopy(rest)
  for s in (() if profile=='goh_auto' or game in ('kotor','swbh') else ('l','r')):
   foot=f'bone_{s}_foot';toe=f'bone_{s}_toe';forward=pose[toe][:3,3]-pose[foot][:3,3];forward[2]=0;forward=normalized(forward);axis=normalized(np.cross(forward,(0,0,1)))
   if profile in support or game=='jka':
    v=support[profile]['support'][s]['normal'] if profile in support else ((-.119739,.897229,.424953) if s=='l' else (-.117043,.896309,-.427590));normal=normalized(forward*v[0]+np.array((0,0,1))*v[1]+axis*v[2]);r=Rotation.align_vectors([[0,0,1]],[normal])[0].as_matrix()
   else:r=Rotation.from_rotvec(axis*np.deg2rad({'goh':-7.5,'swbh':5.1}[game])).as_matrix()
   for n in (foot,toe):bind[n][:3,:3]=rest[n][:3,:3]@pose[n][:3,:3].T@r.T@pose[n][:3,:3]
  if profile in wrists:
   for s in ('l','r'):
    hand=f'bone_{s}_hand';hp='hp_weapons' if s=='r' else 'hp_weapons_l';local=np.linalg.inv(bind[hand])@bind[hp];rotation=np.eye(4);rotation[:3,:3]=wrists[profile]['sides'][s]['rotation'];bind[hand]=bind[hand]@np.linalg.inv(rotation);bind[hp]=bind[hand]@local
  meshes=[]
  for mesh in source.meshes:
   out=copy.deepcopy(mesh);p=[];norm=[];weights=[]
   for position,normal,row in zip(mesh.positions,mesh.normals,mesh.weights):
    total=sum(row.values())
    if total<=0:raise ValueError('Source mesh has unweighted vertices: '+mesh.name)
    mat=sum((fits[remap(n)]*w/total for n,w in row.items()),np.zeros((4,4)));pos=transform(position,mat);p.append(pos);norm.append(normal_transform(normal,mat));mapped={}
    for n,w in row.items():joint=remap(n);mapped[joint]=mapped.get(joint,0)+w
    if profile in wrists:
     for s in ('l','r'):
      hand=f'bone_{s}_hand';fore=f'bone_{s}_forearm';w=mapped.get(hand,0);combined=w+mapped.get(fore,0);a=bind[fore][:3,3];axis=bind[hand][:3,3]-a;u=np.dot(pos-a,axis)/np.dot(axis,axis)
      if w>=.01 and combined>=.95 and u>=.9:t=np.clip((u-.9)/.1,0,1);t=t*t*(3-2*t);v=1. if w>=.5 else max(w,t);mapped={hand:v,fore:1-v}
    weights.append(quantize(mapped))
   out.positions=np.array(p);out.normals=np.array(norm);out.weights=weights;meshes.append(out)
  calibration=None
  if profile=='goh_auto':
   from .calibration import calibrate
   bind,calibration=calibrate(self,bind,meshes,source,inverse,fits)
  elif game in ('kotor','swbh'):
   from .calibration import calibrate_feet
   bind,feet=calibrate_feet(self,bind,meshes);calibration=dict(method='Geometric sole support',feet=feet,characterRules=False)
  # Low motions use different joint-local frames. Transport retained bind axes
  # before collapsing the missing spine/clavicle/hand/ankle influences.
  hp=self.pose(bind);lp=self.pose(low,True);high_skin={n:hp[n]@np.linalg.inv(bind[n]) for n in CORE}
  for n in low:
   if n in high_skin:low[n][:3,:3]=np.linalg.inv(high_skin[n][:3,:3])@lp[n][:3,:3]
  lp=self.pose(low,True);lowfits={'high':high_skin,'low':{n:lp[n]@np.linalg.inv(low[n]) for n in low}}
  maximum=max(abs(np.linalg.norm(anatomy[c]-anatomy[p])-np.linalg.norm(rest[c][:3,3]-rest[p][:3,3])) for p,c in CHILD.items() if p in anatomy and c in anatomy)
  return bind,low,meshes,lowfits,dict(game=game,calibration=profile,automaticCalibration=calibration,maximumBoneLengthErrorMeters=maximum,mapping=mp,stockMotion=True)

 def low_meshes(self,meshes,fits):
  out=[]
  for mesh in meshes:
   m=copy.deepcopy(mesh)
   for i,row in enumerate(mesh.weights):
    r={}
    for n,w in row.items():key=self.lowmap[n];r[key]=r.get(key,0)+w
    mapped=quantize(r);high=sum((fits['high'][n]*w for n,w in row.items()),np.zeros((4,4)));low=sum((fits['low'][n]*w for n,w in mapped.items()),np.zeros((4,4)))
    if np.linalg.cond(low[:3,:3])>1e8:raise ValueError('Low-detail neutral skin matrix is singular')
    mat=np.linalg.inv(low)@high;m.positions[i]=transform(mesh.positions[i],mat);m.normals[i]=normal_transform(mesh.normals[i],mat);m.weights[i]=mapped
    if np.linalg.norm(transform(m.positions[i],low)-transform(mesh.positions[i],high))>2e-6:raise ValueError('Low-detail neutral pose transfer did not converge')
   out.append(m)
  return out

 @staticmethod
 def skeletal_height(rest):
  """Head-joint to mean ankle-joint span in the upright retargeted bind.

  No mesh surface, headwear, weapon, pose animation or root lift participates.
  The common retargeting frame uses Z as up for every supported source game.
  """
  required=('bone_head','bone_l_foot','bone_r_foot')
  if any(n not in rest for n in required):raise ValueError('Height matching needs head and both ankle joints')
  head=rest['bone_head'][2,3];ankles=[rest[n][2,3] for n in required[1:]]
  height=float(head-np.mean(ankles))
  if not np.isfinite(height) or height<=0:raise ValueError('Invalid upright skeleton height')
  return height

 def sole_height(self,meshes,rest,low=False,clip=None,frame=0):
  pose=self.pose(rest,low,clip=clip,frame=frame);skin={n:pose[n]@np.linalg.inv(rest[n]) for n in rest if n in pose};points=[];suffix=('_calf',) if low else ('_foot','_toe')
  for mesh in meshes:
   if mesh.lod and not low:continue
   for p,row in zip(mesh.positions,mesh.weights):
    if sum(w for n,w in row.items() if n.endswith(suffix))<.4:continue
    points.append(sum((transform(p,skin[n])*w for n,w in row.items()),np.zeros(3))[2])
  if not points:raise ValueError('Cannot identify support feet')
  return float(min(points))

 def bake_ground(self,meshes,rest,low=False):
  """Bake a fixed actor-space offset; leave geometry and original binds intact."""
  if GROUND_PARENT in rest:raise ValueError('Ground contact has already been baked')
  before=self.sole_height(meshes,rest,low);root='bone_pelvis' if low else 'bone_root';height=self.pose(rest,low)[root][2,3]
  if not np.isfinite(before) or abs(height)<1e-6 or abs(before/height)>=.4:raise ValueError('Ground offset is outside supported bounds')
  out=copy.deepcopy(rest);offset=np.eye(4);offset[2,3]=-before;out[GROUND_PARENT]=offset
  error=self.sole_height(meshes,out,low)
  if abs(error)>1e-5:raise ValueError('Baked ground contact did not converge')
  return out,dict(method='Static parent above the animated root',parentJoint=GROUND_PARENT,animatedRoot=root,nativeRootScale=1.,offsetMeters=[0.,0.,-before],residualFootHeightMeters=error,originalBindWorldsPreserved=True,meshVerticesUnchanged=True,stockRootMotionPreserved=True)

 def scene(self,name,rest,meshes,materials,low=False,bank=False):
  parents=ground_parents(rest,self.lowparents if low else self.parents,low)
  if bank:rest,parents=wrap(rest,parents,self.lowstock if low else self.stock)
  nodes=[Node('DummyRoot',local=np.eye(4))]
  if not bank:nodes.append(Node(name,'DummyRoot',np.eye(4),1,meshes))
  for n in ordered(parents):
   p=parents[n];local=np.linalg.inv(rest[p])@rest[n] if p else rest[n];nodes.append(Node(n,p or ('DummyRoot' if bank else name),local,3 if n.startswith('bone_') else 0))
  if bank:
   from .model import Material
   materials={'dummy':Material('dummy')};nodes[0].kind=4;nodes[0].hidden=True;nodes[0].meshes=[Mesh('dummy',np.array([[0,.1,0],[.1,0,0],[0,0,.1]]),np.eye(3),np.zeros((3,2)),np.array([[0,1,2]]),[],'dummy')]
  return Scene(name,nodes,materials)
