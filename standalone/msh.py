"""Direct Battlefront MSH reader/writer; binary structure, no authoring runtime.

Format reference: SWBF-msh-Blender-IO (Will Snyder, PrismaticFlower,
Landon Hull) and the BF2 PC Mod Tools. See THIRD_PARTY_NOTICES.md.
"""
from pathlib import Path
from dataclasses import dataclass,field
import struct
import numpy as np
from scipy.spatial.transform import Rotation
from .model import Mesh,Material,matrix,transform

C=np.array([[-1.,0,0],[0,0,1],[0,1,0]])
C4=np.eye(4);C4[:3,:3]=C
def chunk(tag,body=b''):
 body+=b'\0'*(-len(body)%4)
 return (tag.encode() if isinstance(tag,str) else tag)+struct.pack('<I',len(body))+body
def fields(data):
 at=0
 while at<len(data):
  if at+8>len(data):raise ValueError('Truncated MSH chunk')
  tag,size=struct.unpack_from('<4sI',data,at);end=at+8+size
  if end>len(data):raise ValueError('MSH chunk exceeds file')
  yield tag,data[at+8:end];at=(end+3)&~3
def s(text):return text.encode('utf-8')+b'\0'
def u(*v):return struct.pack('<'+'I'*len(v),*v)
def f(*v):return np.asarray(v,dtype='<f4').tobytes()
def string(b):return b.split(b'\0')[0].decode('utf-8')
def array(b,width,dtype='<f4'):
 n=struct.unpack_from('<I',b)[0];a=np.frombuffer(b,dtype=dtype,count=n*width,offset=4).reshape(n,width).copy();return a
def crc(name):
 value=0xffffffff
 for byte in name.lower().encode():
  value^=byte<<24
  for _ in range(8):value=((value<<1)^0x04c11db7 if value&0x80000000 else value<<1)&0xffffffff
 return value^0xffffffff
@dataclass
class Node:
 name:str
 parent:str|None=None
 local:np.ndarray=field(default_factory=lambda:np.eye(4))
 kind:int=0
 meshes:list=field(default_factory=list)
 hidden:bool=False
@dataclass
class Scene:
 name:str
 nodes:list
 materials:dict=field(default_factory=dict)
 animation:dict=field(default_factory=dict)
 def worlds(self):
  by={n.name:n for n in self.nodes};out={};active=set()
  def visit(name):
   if name in active:raise ValueError('Skeleton hierarchy cycle')
   if name not in out:
    active.add(name);n=by[name];out[name]=(visit(n.parent) if n.parent else np.eye(4))@n.local;active.remove(name)
   return out[name]
  for name in by:visit(name)
  return out
def read(path):
 root=dict(fields(Path(path).read_bytes()))
 if b'HEDR' not in root:raise ValueError('Expected native MSH HEDR')
 hd=list(fields(root[b'HEDR']));body=next(b for t,b in hd if t==b'MSH2');parts=list(fields(body));materials={};material_names=[];nodes=[];rawmesh=[]
 for tag,b in parts:
  if tag==b'MATL':
   for tt,bb in fields(b[4:]):
    if tt!=b'MATD':continue
    d=dict(fields(bb));name=string(d[b'NAME']);a=d.get(b'ATRB',bytes(4));values=np.frombuffer(d[b'DATA'],dtype='<f4',count=13) if b'DATA' in d else np.array([1.]*13)
    tex=lambda k:Path(string(d[k])) if k in d and string(d[k]) else None
    materials[name]=Material(name,tex(b'TX0D'),a[0],a[1],tuple(a[2:4]),tuple(values[4:7]),float(values[12]),tex(b'TX1D'),tex(b'TX2D'),tex(b'TX3D'));material_names.append(name)
 for tag,b in parts:
  if tag!=b'MODL':continue
  d=dict(fields(b));tr=np.frombuffer(d[b'TRAN'],dtype='<f4',count=10);local=C4@matrix(tr[3:7],tr[7:10])@C4;name=string(d[b'NAME']);kind=struct.unpack('<I',d[b'MTYP'])[0]
  n=Node(name,string(d[b'PRNT']) if b'PRNT' in d else None,local,kind,hidden=bool(d.get(b'FLGS',b'\0')[0]));nodes.append(n)
  if b'GEOM' not in d:continue
  geom=dict(fields(d[b'GEOM']));palette=list(np.frombuffer(geom[b'ENVL'],dtype='<u4')[1:]) if b'ENVL' in geom else []
  for tt,bb in fields(d[b'GEOM']):
   if tt!=b'SEGM':continue
   q=dict(fields(bb))
   if b'POSL' not in q:continue
   p=array(q[b'POSL'],3)@C.T;norm=array(q[b'NRML'],3)@C.T if b'NRML' in q else np.zeros_like(p);uv=array(q[b'UV0L'],2) if b'UV0L' in q else np.zeros((len(p),2));tri=array(q[b'NDXT'],3,'<u2').astype(int) if b'NDXT' in q else np.empty((0,3),int);wi=[]
   if b'WGHT' in q:
    count=struct.unpack_from('<I',q[b'WGHT'])[0]
    for i in range(count):wi.append([struct.unpack_from('<If',q[b'WGHT'],4+i*32+j*8) for j in range(4)])
   mat=material_names[struct.unpack('<I',q[b'MATI'])[0]] if material_names and b'MATI' in q else '';m=Mesh(name,p,norm,uv,tri,[],mat,hidden=n.hidden);n.meshes.append(m);rawmesh.append((m,wi,palette))
 for m,wi,palette in rawmesh:
  m.weights=[{nodes[int(palette[i])-1].name:float(w) for i,w in row if w>1e-7} for row in wi]
 anim={}
 for tag,b in hd:
  if tag!=b'ANM2':continue
  q=dict(fields(b));data=q.get(b'KFR3')
  if not data:continue
  at=4;count=struct.unpack_from('<I',data)[0]
  for _ in range(count):
   key,typ,nt,nr=struct.unpack_from('<4I',data,at);at+=16;ts=[];qs=[]
   for _ in range(nt):
    i,*v=struct.unpack_from('<I3f',data,at);at+=16;ts.append((i,C@v))
   for _ in range(nr):
    i,*v=struct.unpack_from('<I4f',data,at);at+=20;rot=C@Rotation.from_quat(v).as_matrix()@C;qs.append((i,Rotation.from_matrix(rot).as_quat()))
   anim[key]=(ts,qs)
 return Scene(Path(path).stem,nodes,materials,anim)
def bbox(points):
 p=np.asarray(points);lo=p.min(0) if len(p) else np.zeros(3);hi=p.max(0) if len(p) else np.zeros(3);center=(lo+hi)/2;size=(hi-lo)/2
 return f(0,0,0,1,*center,*size,np.linalg.norm(size))
def save(path,scene,animation=False):
 names={n.name:i+1 for i,n in enumerate(scene.nodes)};mats=list(scene.materials);world=scene.worlds();points=[transform(m.positions,world[n.name])@C.T for n in scene.nodes for m in n.meshes if not n.hidden];allpts=np.concatenate(points) if points else np.zeros((1,3))
 sinf=chunk('SINF',chunk('NAME',s(scene.name))+chunk('FRAM',u(0,1)+f(29.97003))+chunk('BBOX',bbox(allpts)))
 matb=u(len(mats))
 for name,mat in scene.materials.items():
  body=chunk('NAME',s(name))+chunk('DATA',f(1,1,1,1,*mat.specular_color,1,1,1,1,1,mat.specular_power))+chunk('ATRB',bytes((mat.flags,mat.rendertype,*mat.data)))
  textures=[mat.texture or Path('white.tga'),mat.texture1,mat.texture2,mat.texture3];last=max(i for i,t in enumerate(textures) if t)
  for i,tex in enumerate(textures[:last+1]):body+=chunk('TX'+str(i)+'D',s(str(tex) if tex else ''))
  matb+=chunk('MATD',body)
 modelb=b''
 for index,n in enumerate(scene.nodes):
  native=C4@n.local@C4;q=Rotation.from_matrix(native[:3,:3]).as_quat();body=chunk('MTYP',u(n.kind))+chunk('MNDX',u(index+1))+chunk('NAME',s(n.name))
  if n.parent:body+=chunk('PRNT',s(n.parent))
  if n.hidden:body+=chunk('FLGS',u(1))
  body+=chunk('TRAN',f(1,1,1,*q,*native[:3,3]))
  if n.meshes:
   palette=sorted({bone for mesh in n.meshes for row in mesh.weights for bone,w in row.items() if w>0},key=lambda key:names[key]);segments=b''
   for mesh in n.meshes:
    if len(mesh.positions)>=32768:raise ValueError('A mesh segment exceeds the BF2 32767-vertex strip limit')
    data=chunk('MATI',u(mats.index(mesh.material)))+chunk('POSL',u(len(mesh.positions))+np.asarray(mesh.positions@C.T,dtype='<f4').tobytes())
    if mesh.weights:
     wb=u(len(mesh.weights))
     for row in mesh.weights:
      weights=sorted(row.items(),key=lambda item:-item[1]);weights+=[(palette[0],0)]*(4-len(weights))
      for bone,w in weights[:4]:wb+=struct.pack('<If',palette.index(bone),w)
     data+=chunk('WGHT',wb)
    data+=chunk('NRML',u(len(mesh.normals))+np.asarray(mesh.normals@C.T,dtype='<f4').tobytes())+chunk('UV0L',u(len(mesh.uv))+np.asarray(mesh.uv,dtype='<f4').tobytes())
    tri=np.asarray(mesh.triangles,dtype='<u2');poly=np.column_stack((np.full(len(tri),3,dtype='<u2'),tri));strip=tri.copy();strip[:,:2]|=0x8000
    data+=chunk('NDXL',u(len(tri))+poly.astype('<u2').tobytes())+chunk('NDXT',u(len(tri))+tri.tobytes())+chunk('STRP',u(len(tri)*3)+strip.tobytes());segments+=chunk('SEGM',data)
   geom=chunk('BBOX',bbox(np.concatenate([m.positions@C.T for m in n.meshes])))+segments
   if palette:geom+=chunk('ENVL',u(len(palette),*(names[k] for k in palette)))
   body+=chunk('GEOM',geom)
  modelb+=chunk('MODL',body)
 hd=chunk('MSH2',sinf+chunk('MATL',matb)+modelb)
 if animation:
  keys=[n for n in scene.nodes if n.name=='DummyRoot' or n.name.startswith(('bone_','hp_'))];sk=u(len(keys));bl=u(len(keys));kf=u(len(keys))
  for n in keys:
   key=crc(n.name);native=C4@n.local@C4;q=Rotation.from_matrix(native[:3,:3]).as_quat();tr=native[:3,3];sk+=u(key,0)+f(1,0,0);bl+=u(key,0);kf+=u(key,0,2,2)+u(0)+f(*tr)+u(1)+f(*tr)+u(0)+f(*q)+u(1)+f(*q)
  cycl=u(1)+b'fullanimation'.ljust(64,b'\0')+f(30)+u(0,0,1);hd+=chunk('SKL2',sk)+chunk('BLN2',bl)+chunk('ANM2',chunk('CYCL',cycl)+chunk('KFR3',kf))
 Path(path).parent.mkdir(parents=True,exist_ok=True);Path(path).write_bytes(chunk('HEDR',hd+chunk('CL1L')))
