"""Check baked contact using packed ZAF joints and the soldier animator's rules."""
from pathlib import Path
import struct,json
import numpy as np
from scipy.spatial.transform import Rotation
from porter.ucfb import fields
from porter.native_vertex import skin_at
from .msh import read,crc,C,C4
from .rig import GROUND_PARENT,sample_track

def bank_joints(body):
 data=dict(fields(body))[b'BIN_'];at=data.index(b'LEKS');size=struct.unpack_from('<I',data,at+4)[0];out={}
 for tag,row in fields(data[at+8:at+8+size]):
  if tag!=b'TNOJ':continue
  key,*values=struct.unpack('<I7f3I',row);matrix=np.eye(4);matrix[:3,:3]=Rotation.from_quat(values[:4]).as_matrix();matrix[:3,3]=values[4:7]
  if key in out:raise ValueError('Duplicate native bank joint')
  out[key]=(int(values[7]),C4@matrix@C4)
 return out

def bank_pose(joints,clip,frame,low=False,remove_ground=False):
 root=crc('bone_pelvis' if low else 'bone_root');ground=crc(GROUND_PARENT);dummy=crc('DummyRoot');animated={root,crc('hp_weapons')};world={};active=set();channels={}
 # ZenAsset folds SDK IK/helper transforms into the retained bone channels.
 # A raw MSH bone quaternion is not yet a native ZAA bone quaternion.
 source={n.name:n for n in clip.nodes};source_world={}
 def source_pose(name):
  if name not in source_world:
   node=source[name];matrix=node.local.copy();rows=clip.animation.get(crc(name))
   if rows:
    ts,qs=rows;matrix[:3,3]=sample_track(ts,frame,matrix[:3,3])
    if qs:matrix[:3,:3]=Rotation.from_quat(sample_track(qs,frame,Rotation.from_matrix(matrix[:3,:3]).as_quat(),True)).as_matrix()
   source_world[name]=(source_pose(node.parent) if node.parent else np.eye(4))@matrix
  return source_world[name]
 for name,node in source.items():
  if not (name=='DummyRoot' or name.startswith(('bone_','hp_'))):continue
  parent=node.parent
  while parent and not (parent=='DummyRoot' or parent.startswith(('bone_','hp_'))):parent=source[parent].parent
  channels[crc(name)]=(np.linalg.inv(source_pose(parent)) if parent else np.eye(4))@source_pose(name)
 def visit(key):
  if key in active:raise ValueError('Cyclic native bank')
  if key not in world:
   active.add(key);parent,base=joints[key];local=base.copy();rows=clip.animation.get(key)
   if remove_ground and key==root:parent=joints[ground][0]
   if key in channels:
    local[:3,:3]=channels[key][:3,:3]
    if key in animated:local[:3,3]=channels[key][:3,3]
   elif rows:
    ts,qs=rows
    if key in animated:local[:3,3]=sample_track(ts,frame,local[:3,3])
    if qs:local[:3,:3]=Rotation.from_quat(sample_track(qs,frame,Rotation.from_matrix(base[:3,:3]).as_quat(),True)).as_matrix()
   if key==dummy:
    local=np.eye(4) if parent else local;local[:3,3]=0
   world[key]=(visit(parent) if parent else np.eye(4))@local;active.remove(key)
  return world[key]
 for key in joints:visit(key)
 return world

def model_vertices(body,names,bind):
 data=dict(fields(body));lo=np.array(struct.unpack_from('<3f',data[b'INFO'],16));hi=np.array(struct.unpack_from('<3f',data[b'INFO'],28));cpu=[];gpu=[];weights=[];packed_weights=[]
 for tag,segment in fields(body):
  if tag!=b'segm':continue
  parts=list(fields(segment));palette=list(dict(parts)[b'BMAP'][4:]);unpacked=next(b for t,b in parts if t==b'VBUF' and not struct.unpack_from('<3I',b)[2]&0x1000);packed=next(b for t,b in parts if t==b'VBUF' and struct.unpack_from('<3I',b)[2]&0x1000);count,stride,flags=struct.unpack_from('<3I',unpacked);pn,ps,pf=struct.unpack_from('<3I',packed)
  if pn!=count:raise ValueError('GPU vertex count differs')
  for i in range(count):
   p=np.array(struct.unpack_from('<3f',unpacked,12+i*stride));q=lo+(np.array(struct.unpack_from('<3h',packed,12+i*ps))+32768)/65535*(hi-lo)
   ids,ws=skin_at(unpacked,i);gi,gw=skin_at(packed,i);row={names[palette[j]]:w for j,w in zip(ids,ws) if w>1e-7};gr={names[palette[j]]:w for j,w in zip(gi,gw) if w>1e-7}
   if not flags&8:
    matrix=bind[names[palette[ids[0]]]];p=matrix[:3,:3]@p+matrix[:3,3];q=matrix[:3,:3]@q+matrix[:3,3]
   cpu.append(p@C);gpu.append(q@C);weights.append(row);packed_weights.append(gr)
 return np.array(cpu),np.array(gpu),weights,packed_weights

def skin(points,rows,pose,bind):
 out=np.zeros_like(points)
 for name in {n for row in rows for n in row}:
  indices=np.array([i for i,row in enumerate(rows) if row.get(name,0)>0]);weights=np.array([rows[i][name] for i in indices]);matrix=pose[crc(name)]@np.linalg.inv(C4@bind[name]@C4)
  out[indices]+=(points[indices]@matrix[:3,:3].T+matrix[:3,3])*weights[:,None]
 return out

def audit(output,rows,sdk=None):
 from .validate import native_frames
 output=Path(output);metadata=json.loads((output/'conversion_report.json').read_text())
 if 'groundContact' not in metadata:return dict(legacyOutput=True,poseChecked=False)
 banks={dict(fields(b))[b'NAME'].rstrip(b'\0').decode():b for t,b in rows if t==b'zaf_'};models={dict(fields(b))[b'NAME'].rstrip(b'\0').decode():b for t,b in rows if t==b'modl'};skels={dict(fields(b))[b'INFO'].split(b'\0')[0].decode():dict(fields(b)) for t,b in rows if t==b'skel'}
 from .runtime import resolve
 source=json.loads((output/'handoff/manifest.json').read_text())['units'][0]['models'][0];report={};sdk=Path(sdk) if sdk else resolve()[0]
 for low,label in [(False,'high'),(True,'low')]:
  model=source+('_low1' if low else '');bank=metadata['skeletonBank']+('lz' if low else '');joints=bank_joints(banks[bank]);root=crc('bone_pelvis' if low else 'bone_root');ground=crc(GROUND_PARENT);names,frames=native_frames(skels[model]);bind=dict(zip(names,frames));parents=dict(zip(names,skels[model][b'PRNT'].decode().split('\0')))
  if ground not in joints or joints[root][0]!=ground or parents.get('bone_pelvis' if low else 'bone_root')!=GROUND_PARENT:raise ValueError('Packed model/bank ground parent mismatch: '+model)
  default=bank_pose(joints,read_empty(),0,low)
  for name,matrix in bind.items():
   if crc(name) in default and np.max(np.abs(default[crc(name)]-C4@matrix@C4))>3e-5:raise ValueError('Packed model/bank bind mismatch: '+model+'/'+name)
  offset=np.array(metadata['groundContact'][label]['offsetMeters']);np.testing.assert_allclose(default[ground][:3,3],offset,atol=2e-6)
  details=dict(nativeRootScale=1.,parentValidated=True,modelAndBankBindMatch=True,poseChecked=False)
  animation_root=sdk/'assets/Animations/SoldierAnimationBank';folders=[animation_root/'humanlz'] if low else [animation_root/f'human_{i}' for i in range(5)]
  if folders[0].is_dir():
   cpu,gpu,weights,gw=model_vertices(models[model],names,bind);support=np.array([sum(w for n,w in row.items() if n.endswith(('_calf',) if low else ('_foot','_toe')))>=.4 for row in weights]);maximum=0.;quantization=0.;cases=0;clips=[];contact=None
   for tokens in [('rifle','stand','idle','emote'),('rifle','crouch','idle'),('rifle','stand','runforward'),('tool','stand','idle'),('bazooka','stand','idle'),('pistol','standalert','idle')]:
    found=sorted((p for folder in folders for p in folder.glob('*.msh') if all(word in p.stem for word in tokens)),key=lambda p:(not p.stem.endswith('_full'),p.name))
    if not found:continue
    path=found[0];clip=read(path);last=max((f for ts,qs in clip.animation.values() for f,v in ts+qs),default=0)
    for frame in sorted({0,last//2,last}):
     pose=bank_pose(joints,clip,frame,low);control=bank_pose(joints,clip,frame,low,True)
     for name in names:
      if crc(name) in pose and name not in (GROUND_PARENT,'DummyRoot',model):maximum=max(maximum,float(np.max(np.abs(pose[crc(name)][:3,3]-control[crc(name)][:3,3]-offset))))
     actual=skin(cpu,weights,pose,bind);packed=skin(gpu,gw,pose,bind);expected=skin(cpu,weights,control,bind)+offset;maximum=max(maximum,float(np.max(np.abs(actual-expected))));quantization=max(quantization,float(np.linalg.norm(actual-packed,axis=1).max()));cases+=1
     if tokens==('rifle','stand','idle','emote') and frame==0:contact=float(packed[support,2].min())
    clips.append(path.name)
   if maximum>3e-5 or quantization>.002 or contact is None or abs(contact)>.0001:raise ValueError(f'Packed ground/motion audit failed for {model}: {maximum}, {quantization}, {contact}')
   details.update(poseChecked=True,poseCases=cases,stockClips=clips,maximumOffsetErrorMeters=maximum,maximumCPUGPUErrorMeters=quantization,nativeIdleSoleHeightMeters=contact)
  report[label]=details
 return dict(validated=True,detailLevels=report,runtimeVerified=False)

def read_empty():
 from .msh import Scene
 return Scene('bind',[])
