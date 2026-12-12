"""Native, bounded readers for binary GOH FBX, Raven GLM/GLA and SWBH BIN.

These readers return plain arrays. They do not load any authoring application.
GLM/BIN layout references and attributions are in THIRD_PARTY_NOTICES.md.
"""
from pathlib import Path
import struct,zlib,re,json,collections
import numpy as np
from scipy.spatial.transform import Rotation
from .model import Source,Mesh,Material,transform,normal_transform

class Binary:
 def __init__(self,path):self.path=Path(path);self.data=self.path.read_bytes()
 def read(self,fmt,at):
  size=struct.calcsize(fmt)
  if at<0 or at+size>len(self.data):raise ValueError(f'Truncated or unsupported {self.path.suffix} at {at:#x}')
  return struct.unpack_from(fmt,self.data,at)
 def u(self,at):return self.read('<I',at)[0]
 def text(self,at,size):
  if at<0 or at+size>len(self.data):raise ValueError('String outside file')
  return self.data[at:at+size].split(b'\0')[0].decode('utf-8',errors='replace')
 def arr(self,at,count,width=1,dtype='<f4'):
  dt=np.dtype(dtype);size=count*width*dt.itemsize
  if count<0 or at<0 or at+size>len(self.data):raise ValueError('Array outside source file')
  a=np.frombuffer(self.data,dtype=dt,count=count*width,offset=at).copy()
  return a.reshape(count,width) if width>1 else a

def texture(root,name):
 root=Path(root);name=name.replace('\\','/');p=Path(name)
 for candidate in [p,root/p,root/p.name]+[root/p.with_suffix(ext) for ext in ('.png','.tga','.jpg','.dds','.tpc')]:
  if candidate.is_file():return candidate
 wanted={p.name.lower(),p.stem.lower()}
 for candidate in root.rglob('*'):
  if candidate.is_file() and candidate.suffix.lower() in ('.png','.tga','.jpg','.jpeg','.dds','.bmp','.tpc') and (candidate.name.lower() in wanted or candidate.stem.lower() in wanted):return candidate
 raise FileNotFoundError(f'Texture {name!r} was not found below {root}. Choose the extracted texture folder.')

def read_bh(path,**options):
 b=Binary(path);count,table=b.u(0x10),b.u(0x28);nc=b.read('<H',36)[0];nt=b.u(28)
 if not 0<nc<2048 or not 0<count<4096:raise ValueError('Not a skinned SWBH character BIN')
 names=[b.text(nt+8+i*44,32) for i in range(nc)];parents={};world={}
 for i,name in enumerate(names):
  parent=b.read('<h',nt+48+i*44)[0];parents[name]=names[parent] if 0<=parent<nc else None
  world[name]=b.arr(0xb8+i*256,16).reshape(4,4).T
 mats={};meshes=[]
 for i in range(count):
  d=b.u(table+16+i*20);ni,nv=b.read('<HH',d+16);streams=b.u(d+28);fp,vp,np_,uvp=[b.u(streams+j) for j in (16,24,32,40)]
  if not np_ and not uvp:continue
  if ni%3 or nv<1:raise ValueError('Invalid SWBH surface size')
  tri=b.arr(fp+8,ni,dtype='<u2').reshape(-1,3).astype(int)
  if np.any(tri>=nv):raise ValueError('SWBH face index outside vertex array')
  pointer=b.u(streams+8);ng=b.u(pointer+12);weights=[None]*nv
  if not 0<ng<len(b.data)//24:raise ValueError('Invalid SWBH skin groups')
  for group in range(ng):
   nb,bp,_,nr,rp,_=b.read('<6I',pointer+24+group*24)
   if not 0<nb<=nc or nr>len(b.data)//16:raise ValueError('Invalid skin range')
   joints=[]
   for j in range(nb):
    node,rem=divmod(b.u(bp+8+j*8)-0x70,256)
    if rem or not 0<=node<nc:raise ValueError('Invalid SWBH joint reference')
    joints.append(names[node])
   for j in range(nr):
    start,n,wp,_=b.read('<4I',rp+8+j*16);w=b.arr(wp+8,nb)
    if start+n>nv or np.any(w<0) or abs(w.sum()-1)>1e-4:raise ValueError('Invalid SWBH weights')
    for v in range(start,start+n):
     if weights[v] is not None:raise ValueError('Overlapping skin ranges')
     weights[v]={joint:float(x) for joint,x in zip(joints,w) if x>0}
  if any(w is None for w in weights):raise ValueError('Incomplete SWBH skin')
  mp=b.u(table+8+i*20);name=b.text(mp+32,248);material_type=b.u(mp+8);key=Path(name).stem+'_type'+str(material_type)
  if key not in mats:
   from .source_materials import bh_effects
   root=options.get('texture_root',Path(path).parent/'textures');mats[key]=Material(key,texture(root,name),effects=bh_effects(root,name,material_type))
  uv=b.arr(uvp+8,nv,2);uv[:,1]=1-uv[:,1]
  lod={0x00804040:0,0x01004040:1,0x02004040:2}.get(b.u(d+8),0)
  meshes.append(Mesh(f'surface_{i}',b.arr(vp+8,nv,3),b.arr(np_+8,nv,3),uv,tri,weights,key,lod))
 return Source(meshes,mats,world,parents,dict(game='swbh',authoredLODs=sorted({m.lod for m in meshes})))

def read_jka(path,**options):
 b=Binary(path);h=b.read('<4si64s64s7i',0)
 if h[1]!=6:raise ValueError('Only Raven GLM version 6 is supported')
 _,_,_,animation,_,nb,nl,ol,ns,_,_=h
 if not 0<ns<4096 or not 0<nl<32:raise ValueError('Invalid GLM surface/LOD count')
 root=Path(options.get('asset_root',path))
 if root==Path(path):
  root=next((p for p in Path(path).parents if (p/'models').is_dir()),Path(path).parent)
 gla=Path(options['gla']) if options.get('gla') else root/(animation.split(b'\0')[0].decode().replace('\\','/')+'.gla')
 g=Binary(gla);gh=g.read('<4si64sf6i',0);gn=gh[6]
 if gn!=nb:raise ValueError('GLM and GLA bone counts differ')
 names=[];world={};parent_indices=[];turn=np.diag([-1.,-1.,1.,1.])
 for i in range(gn):
  at=100+g.u(100+i*4);name=g.text(at,64);parent=g.read('<i',at+68)[0];a=np.eye(4);a[:3,:]=g.arr(at+72,12).reshape(3,4);a[:3,3]*=.03
  # Model geometry and bind positions use the same original game frame.
  world[name]=turn@a;names.append(name);parent_indices.append(parent)
 parents={n:names[p] if p>=0 else None for n,p in zip(names,parent_indices)}
 skinfile=Path(options.get('skin_file',Path(path).with_name(Path(path).stem+'_'+options.get('skin','default')+'.skin')))
 skin={}
 if skinfile.exists():
  for line in skinfile.read_text(errors='replace').splitlines():
   if ',' in line:
    name,tex=line.split(',',1);skin[name.strip().lower()]=tex.strip()
 surfaces=[]
 for i in range(ns):
  at=164+b.u(164+i*4);name=b.text(at,64);flags=b.u(at+64);shader=b.text(at+68,64);surfaces.append((name,flags,skin.get(name.lower(),shader)))
 mats={};meshes=[];la=ol
 for lod in range(nl):
  size=b.u(la)
  for si in range(ns):
   at=la+4+b.u(la+4+si*4);idx,_,nv,ov,nt,ot,nr,orr,_=b.read('<9i',at+4);name,flags,shader=surfaces[idx]
   if flags or name.startswith('*') or shader.lower() in ('*off','[nomaterial]','nodraw') or name in options.get('surfOff',[]):continue
   if nv<1 or nt<1:continue
   refs=b.arr(at+orr,nr,dtype='<i4');p=[];norm=[];weights=[]
   for i in range(nv):
    *floats,packed,w0,w1,w2,w3=b.read('<6fI4B',at+ov+i*32);norm.append(floats[:3]);p.append(floats[3:]);nw=(packed>>30)+1;row={};remaining=1.
    for j in range(nw):
     weight=(((w0,w1,w2,w3)[j]|(((packed>>(20+2*j))&3)<<8))/1023) if j<nw-1 else remaining;remaining-=weight
     ref=(packed>>(5*j))&31
     if ref>=len(refs) or refs[ref]>=len(names):raise ValueError('Invalid GLM bone reference')
     joint=names[refs[ref]];row[joint]=row.get(joint,0)+weight
    weights.append(row)
   uv=b.arr(at+ov+nv*32,nv,2);uv[:,1]=1-uv[:,1];tri=b.arr(at+ot,nt,3,'<i4')
   if np.any(tri<0) or np.any(tri>=nv):raise ValueError('GLM face outside vertex array')
   # Raven GLM uses clockwise front faces. The common source frame and BF2
   # right-handed MSH path use counterclockwise faces, like FBX and SWBH.
   tri=tri[:,[0,2,1]]
   if shader not in mats:
    from .source_materials import jka_material
    diffuse,effects=jka_material(root,shader)
    if not diffuse:raise FileNotFoundError('JKA diffuse shader image not found: '+shader)
    mats[shader]=Material(shader,Path(diffuse),effects=effects)
   meshes.append(Mesh(f'{name}_lod{lod}',transform(np.array(p)*.03,turn),normal_transform(np.array(norm),turn),uv,tri,weights,shader,lod))
  la+=size
 return Source(meshes,mats,world,parents,dict(game='jka',authoredLODs=list(range(nl)),animationSkeleton=str(gla)))

def fbx_tree(path):
 """Read binary FBX elements with strict offsets and bounded zlib arrays."""
 b=Binary(path)
 if not b.data.startswith(b'Kaydara FBX Binary  \x00\x1a\x00'):raise ValueError('Use a binary FBX export; ASCII FBX is not supported')
 version=b.u(23);wide=version>=7500;header=25 if wide else 13;fmt='<QQQB' if wide else '<IIIB'
 def element(at,depth=0):
  if depth>128:raise ValueError('FBX hierarchy exceeds 128 levels')
  end,count,psize,nsize=b.read(fmt,at)
  if not end:return None,at+header
  if end>len(b.data) or end<=at+header or count>1000000:raise ValueError('Invalid FBX element bounds')
  name=b.data[at+header:at+header+nsize].decode();pos=at+header+nsize;props=[]
  for _ in range(count):
   typ=chr(b.data[pos]);pos+=1
   if typ in 'YCLFDI':
    form={'Y':'h','C':'?','L':'q','F':'f','D':'d','I':'i'}[typ];props.append(b.read('<'+form,pos)[0]);pos+=struct.calcsize('<'+form)
   elif typ in 'SR':
    n=b.u(pos);pos+=4;raw=b.data[pos:pos+n];pos+=n;props.append(raw.decode('utf-8',errors='replace') if typ=='S' else raw)
   elif typ in 'fdlibc':
    n,encoding,size=b.read('<III',pos);pos+=12;dt=np.dtype({'f':'<f4','d':'<f8','l':'<i8','i':'<i4','b':'u1','c':'u1'}[typ]);expected=n*dt.itemsize
    if expected>256*1024*1024:raise ValueError('FBX array exceeds 256 MB safety limit')
    raw=b.data[pos:pos+size];pos+=size
    if encoding==1:
     decoder=zlib.decompressobj();raw=decoder.decompress(raw,expected+1)
     if decoder.unconsumed_tail or len(raw)!=expected:raise ValueError('Invalid compressed FBX array')
    elif encoding!=0:raise ValueError('Unknown FBX array encoding')
    if len(raw)!=expected:raise ValueError('Truncated FBX array')
    props.append(np.frombuffer(raw,dtype=dt).copy())
   else:raise ValueError('Unsupported FBX property '+typ)
   if pos>end:raise ValueError('FBX property outside element')
  children=[]
  while pos+header<=end:
   child,nxt=element(pos,depth+1);pos=nxt
   if child is None:break
   children.append(child)
  return (name,props,children),end
 nodes=[];at=27
 while at+header<len(b.data):
  n,at=element(at)
  if n is None:break
  nodes.append(n)
 return nodes

def fbx_local(props):
 """FBX local pivot stack, with extrinsic Euler orders and inverse PostRotation.

 AssetStudio GOH exports bake their joint transforms; pivot fields usually
 remain zero. Honor them when present rather than silently dropping rotations.
 """
 def translation(v):m=np.eye(4);m[:3,3]=v;return m
 def rotation(key,order='xyz'):
  angles=dict(zip('xyz',props.get(key,(0,0,0))));m=np.eye(4);m[:3,:3]=Rotation.from_euler(order,[angles[a] for a in order],degrees=True).as_matrix();return m
 order=int(props.get('RotationOrder',[0])[0])
 if not 0<=order<6:raise ValueError('Unsupported FBX spherical rotation order')
 rp=np.array(props.get('RotationPivot',(0,0,0)));sp=np.array(props.get('ScalingPivot',(0,0,0)))
 scale=np.eye(4);scale[:3,:3]=np.diag(props.get('Lcl Scaling',(1,1,1)))
 return (translation(props.get('Lcl Translation',(0,0,0)))@translation(props.get('RotationOffset',(0,0,0)))@translation(rp)
         @rotation('PreRotation')@rotation('Lcl Rotation',['xyz','xzy','yzx','yxz','zxy','zyx'][order])
         @np.linalg.inv(rotation('PostRotation'))@translation(-rp)@translation(props.get('ScalingOffset',(0,0,0)))
         @translation(sp)@scale@translation(-sp))


def read_fbx(path,**options):
 tree={n[0]:n for n in fbx_tree(path)};objects={n[1][0]:n for n in tree['Objects'][2]};children={};links={}
 for _,p,_ in tree['Connections'][2]:
  if p[0]=='OO':
   links.setdefault(p[1],[]).append(p[2]);children.setdefault(p[2],[]).append(p[1])
 def val(n,key,default=None):return next((c[1][0] for c in n[2] if c[0]==key),default)
 def sub(n,key):return next((c for c in n[2] if c[0]==key),None)
 def label(n):return n[1][1].split('\x00')[0].split('::')[-1]
 models={i:n for i,n in objects.items() if n[0]=='Model'}
 def model_parent(i):
  candidates=[p for p in links.get(i,[]) if p in models]
  if len(set(candidates))>1:raise ValueError('FBX model has multiple model parents: '+label(models[i]))
  return candidates[0] if candidates else None
 parent={i:model_parent(i) for i in models}
 from porter.profiles import MAPS
 def rig_root(i):
  seen=set()
  while i in models:
   if i in seen:raise ValueError('Cyclic FBX hierarchy')
   seen.add(i)
   if label(models[i])=='Scaler':return i
   i=parent[i]
  return None
 roots={i:rig_root(i) for i in models};candidates=set(roots.values())-{None}
 coverage={r:len({label(models[i]) for i in models if roots[i]==r and label(models[i]) in MAPS['goh']}) for r in candidates}
 primary=max(coverage,key=coverage.get) if coverage else None
 if primary is not None and list(coverage.values()).count(coverage[primary])>1:raise ValueError('Multiple equally complete GOH character rigs; export one actor at a time')
 counts=collections.Counter(label(n) for i,n in models.items() if roots[i]==primary)
 names={i:label(n) if roots[i]==primary and counts[label(n)]==1 else label(n)+'#'+str(i) for i,n in models.items()}
 # Geometry/material/deformer links are NOT transform parents. A bone may be
 # connected to several skin clusters as well as to its actual Model parent.
 owners={i:next((p for p in links.get(i,[]) if p in models),None) for i,n in objects.items() if n[0]=='Geometry'}
 axis=np.array([[-1.,0,0],[0,0,1],[0,1,0]]);a4=np.eye(4);a4[:3,:3]=axis*float(options.get('scale',1))
 parents={names[i]:names.get(parent[i]) for i in models};bind={}
 # Collect authoritative bind matrices BEFORE evaluating non-weighted sockets.
 # Empty skin clusters also carry useful bind transforms for attachment bones.
 for cid,cluster in objects.items():
  if cluster[0]!='Deformer' or len(cluster[1])<3 or cluster[1][2]!='Cluster':continue
  bones=[i for i in children.get(cid,[]) if i in models]
  if len(bones)!=1:raise ValueError('FBX skin cluster must reference exactly one bone')
  matrix=a4@np.asarray(val(cluster,'TransformLink')).reshape(4,4).T;bone=bones[0]
  if bone in bind and not np.allclose(bind[bone],matrix,atol=1e-4):raise ValueError('Inconsistent FBX bone bind transforms: '+names[bone])
  bind[bone]=matrix
 world={};active=set();local_matrices={}
 def local_model(i):
  name=names[i]
  if name in world:return world[name]
  if i in active:raise ValueError('Cyclic FBX hierarchy')
  active.add(i);up=local_model(parent[i]) if parent[i] in models else a4
  props=sub(models[i],'Properties70');props={p[1][0]:p[1][4:] for p in props[2]} if props else {}
  local_matrices[i]=fbx_local(props)
  world[name]=bind[i].copy() if i in bind else up@local_matrices[i]
  active.remove(i);return world[name]
 for i in models:local_model(i)
 sockets={side:f'{word}_wpnJNT' for side,word in [('l','Left'),('r','Right')] if f'{word}_wpnJNT' in parents}
 wrist_pose={}
 for side,word in [('l','Left'),('r','Right')]:
  wrist=next((i for i in models if names[i]==f'{word}_wrstJNT'),None);socket=next((i for i in models if names[i]==sockets.get(side)),None)
  if wrist is not None:wrist_pose[side]=dict(localMatrix=local_matrices[wrist].tolist(),parent=parents[names[wrist]],heldSocketChildren=[names[i] for i in children.get(socket,[]) if i in models and parent[i]==socket])
 excluded=[];secondary=[];weapon_triangles={}
 def below_socket(i):
  seen=set()
  while i in models:
   if i in seen:raise ValueError('Cyclic FBX hierarchy')
   seen.add(i)
   if names[i] in sockets.values():return True
   i=parent[i]
  return False
 profiles=json.loads(Path(options['material_profiles']).read_text()) if options.get('material_profiles') else {};inv={}
 raw_materials=json.loads(Path(options['source_materials']).read_text()) if options.get('source_materials') else {}
 inventory=json.loads(Path(options['asset_inventory']).read_text()) if options.get('asset_inventory') else {}
 if options.get('asset_inventory'):inv={r['object']:r for r in json.loads(Path(options['asset_inventory']).read_text())['renderers']}
 from .goh_hands import select as select_hands,renderer_info,hand_key
 def hierarchy(i):
  result=[]
  while i in models:result.append(label(models[i]));i=parent[i]
  return result
 def visibility(i):
  if i not in models:return None
  props=sub(models[i],'Properties70')
  value=next((p[1][4] for p in props[2] if p[1][0]=='Visibility' and len(p[1])>4),None) if props else None
  return None if value is None else bool(value)
 candidates=[];hand_records={};socket_only=set()
 def anatomical_weight_bone(i):
  while i in models:
   target=MAPS['goh'].get(names[i])
   if target:return target
   i=parent[i]
  return None
 for gid,geo in objects.items():
  if geo[0]!='Geometry' or len(geo[1])<3 or geo[1][2]!='Mesh':continue
  owner=owners.get(gid);name=names.get(owner,label(geo));rawname=label(models[owner]) if owner in models else name;chain=hierarchy(owner)
  info=renderer_info(inventory,rawname,chain) if hand_key(rawname) else inv.get(rawname,{})
  if below_socket(owner):excluded.append(name);continue
  if 'shadow' in name.lower():continue
  skins=[i for i in children.get(gid,[]) if objects.get(i,('',[],[]))[0]=='Deformer'];clusters=[objects[c] for skin in skins for c in children.get(skin,[]) if objects[c][1][2]=='Cluster']
  if not clusters:continue # Rigid props/effects are not character skin.
  weighted=[]
  for cluster in clusters:
   if np.any(np.asarray(val(cluster,'Weights',[]))>1e-8):weighted.extend(i for i in children.get(cluster[1][0],[]) if i in models)
  arm_bones={anatomical_weight_bone(i) for i in weighted};handeligible=bool(hand_key(rawname) and arm_bones and arm_bones<={'bone_l_hand','bone_r_hand','bone_l_forearm','bone_r_forearm'})
  if weighted and all(below_socket(i) for i in weighted):
   if not handeligible:excluded.append(name);continue
   socket_only.add(owner)
  if primary is not None and weighted and any(roots[i]!=primary for i in weighted):secondary.append(name);continue
  candidates.append((gid,geo,owner,name,info,clusters))
  up=parent.get(owner);parentvisible=True
  while up in models:
   if visibility(up) is False:parentvisible=False;break
   up=parent[up]
  sides={b.split('_')[1] for b in arm_bones if b};skinsides={'l':'left','r':'right'};skinside=skinsides[next(iter(sides))] if len(sides)==1 and next(iter(sides)) in skinsides else 'both'
  hand_records[owner]=dict(id=owner,name=rawname,hierarchy=chain,info=info,visible=visibility(owner),parentVisible=parentvisible,handEligible=handeligible,skinSide=skinside)
 hand_overrides,hand_report=select_hands(list(hand_records.values()),inventory,options.get('hand_pose','source'),options.get('question'),options.get('_hand_answers'))
 root=Path(options.get('texture_root',Path(path).parent));materials={};meshes=[]
 for gid,geo,owner,name,info,clusters in candidates:
  if owner in socket_only and owner not in hand_overrides:excluded.append(name);continue
  if owner in hand_overrides:
   if not hand_overrides[owner]:continue
  elif info and not(info.get('effectiveActive',True) and info.get('enabled',True)):continue
  weapon_bones={names[i] for i in models if below_socket(i)}
  positions=np.asarray(val(geo,'Vertices')).reshape(-1,3);weights=[{} for _ in positions];geomworld=None
  for cluster in clusters:
   cid=cluster[1][0];bone=next((i for i in children.get(cid,[]) if i in models),None)
   if bone is None:raise ValueError('FBX skin cluster has no bone')
   joint=names[bone]
   # FBX cluster Transform is the geometry-to-bone bind transform.
   # Reconstruct the shared geometry frame through TransformLink.
   candidate=world[joint]@np.asarray(val(cluster,'Transform')).reshape(4,4).T
   if geomworld is not None and not np.allclose(candidate,geomworld,atol=1e-4):raise ValueError('Inconsistent FBX cluster bind frames')
   geomworld=candidate
   for vertex,w in zip(val(cluster,'Indexes',[]),val(cluster,'Weights',[])):weights[int(vertex)][joint]=float(w)
  ps=transform(positions,geomworld);indices=np.asarray(val(geo,'PolygonVertexIndex'),dtype=int);control=np.where(indices<0,-indices-1,indices);tri=[];begin=0;faceids=[]
  for i,index in enumerate(indices):
   if index<0:
    for k in range(begin+1,i):tri.append((begin,k,k+1));faceids.append(len(faceids))
    begin=i+1
  if begin!=len(indices):raise ValueError('Unterminated FBX polygon')
  def attribute(layer,values,indexkey,width,default):
   if layer is None:return np.tile(default,(len(control),1))
   values=np.asarray(val(layer,values)).reshape(-1,width);mapping=val(layer,'MappingInformationType');ref=val(layer,'ReferenceInformationType');idx=np.arange(len(control)) if mapping=='ByPolygonVertex' else control if mapping in ('ByVertice','ByVertex') else np.zeros(len(control),int)
   if ref=='IndexToDirect':idx=np.asarray(val(layer,indexkey),int)[idx]
   return values[idx]
  normal=normal_transform(attribute(sub(geo,'LayerElementNormal'),'Normals','NormalsIndex',3,(0,0,1)),geomworld)
  # FBX UVs already use the authoring convention expected by MSH. The native
  # BF2 compiler handles the Direct3D V conversion; flipping here reverses it.
  uv=attribute(sub(geo,'LayerElementUV'),'UV','UVIndex',2,(0,0))
  matids=[i for i in children.get(owner,[]) if objects[i][0]=='Material'];matnodes=[objects[i] for i in matids]
  ml=sub(geo,'LayerElementMaterial');mi=np.asarray(val(ml,'Materials',[0]),int) if ml else np.array([0]);facemat=[];face=0
  for i,index in enumerate(indices):
   if index<0:
    facemat.append(int(mi[min(face,len(mi)-1)]));face+=1
  trianglemat=[];begin=0;face=0
  for i,index in enumerate(indices):
   if index<0:trianglemat.extend([facemat[face]]*max(0,i-begin-1));begin=i+1;face+=1
  for mid in sorted(set(trianglemat)):
   mat=matnodes[mid] if mid<len(matnodes) else None;key=label(mat) if mat else name;profile=profiles.get(key,{})
   if key not in materials:
    texname=profile.get('mainTexture')
    if not texname and mat:
     diffuse_connection=next((objects[p[1]] for _,p,_ in tree['Connections'][2] if p[0]=='OP' and p[2]==mat[1][0] and p[3]=='DiffuseColor' and p[1] in objects),None)
     if diffuse_connection:texname=val(diffuse_connection,'RelativeFilename',val(diffuse_connection,'FileName'))
     tex=next((objects[i] for i in children.get(mat[1][0],[]) if objects[i][0]=='Texture'),None)
     if tex and not texname:texname=val(tex,'RelativeFilename',val(tex,'FileName'))
    if not texname:texname=key
    from .source_materials import goh_effects,resolve
    fbx_effects={}
    if mat:
     props=sub(mat,'Properties70');props={p[1][0]:p[1][4:] for p in props[2]} if props else {}
     if 'SpecularColor' in props and float(props.get('SpecularFactor',[1])[0])>0:fbx_effects.update(specular=True,specularColor=props['SpecularColor'][:3])
     if 'EmissiveColor' in props:fbx_effects['emissionColor']=[x*float(props.get('EmissiveFactor',[1])[0]) for x in props['EmissiveColor'][:3]]
     for _,connection,_ in tree['Connections'][2]:
      if connection[0]!='OP' or connection[2]!=mat[1][0] or connection[1] not in objects:continue
      node=objects[connection[1]];slot={'NormalMap':'normalMap','Bump':'heightMap','SpecularColor':'specularMap','EmissiveColor':'emissionMap','ReflectionColor':'environmentMap'}.get(connection[3])
      if slot:
       p=resolve(root,val(node,'RelativeFilename',val(node,'FileName')))
       if p:fbx_effects[slot]=p
    effects=goh_effects(key,root,profile,raw_materials.get(key),inventory,fbx_effects)
    materials[key]=Material(key,texture(root,texname),effects=effects)
   candidates=[t for t,m in zip(tri,trianglemat) if m==mid]
   # Some actual hand alternatives use wrist-descendant socket controls for
   # skinning. Retain those vertices in confirmed hand groups; ordinary weapon
   # meshes and mixed body/weapon surfaces retain the existing exclusion rule.
   kept=candidates if owner in hand_overrides else [t for t in candidates if not any(any(n in weapon_bones and w>1e-8 for n,w in weights[int(control[i])].items()) for i in t)]
   removed=len(candidates)-len(kept)
   if removed:weapon_triangles[name]=weapon_triangles.get(name,0)+removed
   if not kept:continue
   tris=np.array(kept);used=np.unique(tris);remap=np.full(len(control),-1,int);remap[used]=np.arange(len(used));lod=int(info.get('lodLevel',0) or 0)
   meshes.append(Mesh(f'{name}_{mid}',ps[control[used]],normal[used],uv[used],remap[tris],[weights[int(control[i])] for i in used],key,lod))
 if not meshes:raise ValueError('No skinned GOH character geometry found')
 return Source(meshes,materials,world,parents,dict(game='goh',authoredLODs=sorted({m.lod for m in meshes}),reader='native binary FBX',weaponSockets=sockets,excludedWeaponMeshes=sorted(excluded),bindMatrixCount=len(bind),modelHierarchyPreserved=True,primaryRig=names.get(primary),prefabWristPose=wrist_pose,excludedSecondaryRigMeshes=sorted(secondary),excludedWeaponTriangles=weapon_triangles,gohHandVariants=hand_report))

def load(path,**options):
 ext=Path(path).suffix.lower()
 from .kotor import read_kotor
 reader={'.fbx':read_fbx,'.glm':read_jka,'.bin':read_bh,'.mdl':read_kotor}.get(ext)
 if reader is None:raise ValueError('Choose a GOH .fbx, JKA .glm, Bounty Hunter .bin or KOTOR .mdl character')
 return reader(path,**options)
