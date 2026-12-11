"""Bounded KOTOR I/II PC MDL/MDX and TPC readers, without authoring plugins.

Binary layout reference: KotorBlender by seedhartha and contributors,
GPL-2.0-or-later source headers / GPL-3.0-or-later project manifest.
See THIRD_PARTY_NOTICES.md. Animations and console formats are not imported.
"""
from pathlib import Path
import struct,hashlib
import numpy as np
from scipy.spatial.transform import Rotation
from PIL import Image
from .model import Source,Mesh,Material,transform,normal_transform

def missing_normals(normals,points,triangles):
 """Fill only zero normals; opposing double-sided faces need a stable fallback."""
 result=np.array(normals,dtype=float,copy=True);bad=np.linalg.norm(result,axis=1)<1e-12
 if not bad.any():return result,0
 face=np.cross(points[triangles[:,1]]-points[triangles[:,0]],points[triangles[:,2]]-points[triangles[:,0]])
 for i in np.flatnonzero(bad):
  connected=face[np.any(triangles==i,axis=1)];normal=connected.sum(axis=0)
  if np.linalg.norm(normal)<1e-12 and len(connected):normal=connected[np.argmax(np.linalg.norm(connected,axis=1))]
  length=np.linalg.norm(normal);result[i]=normal/length if length>=1e-12 else (0.,0.,1.)
 return result,int(bad.sum())

def tpc(path,cubemap=False):
 """Decode the top diffuse mip and retain TXI metadata; source stays read-only."""
 from .readers import Binary
 b=Binary(path);size,alpha,w,h,encoding,mips=b.read('<IfHHBB',0)
 if not 0<w<=8192 or not 0<h<=8192 or w*h>16777216 or not 1<=mips<=16:raise ValueError('Invalid TPC dimensions/mips')
 cube=h==6*w
 if cube and not cubemap:raise ValueError('Cubemap TPC is not a character diffuse texture')
 if encoding not in (1,2,4) or (size and encoding==1):raise ValueError('Unsupported TPC encoding')
 total=0;faces=[];height=w if cube else h
 for face in range(6 if cube else 1):
  for level in range(mips):
   x,y=max(1,w>>level),max(1,height>>level);n=(max(1,(x+3)//4)*max(1,(y+3)//4)*(8 if encoding==2 else 16)) if size else x*y*{1:1,2:3,4:4}[encoding]
   if level==0 and size and size!=n:raise ValueError('TPC compressed mip size mismatch')
   payload=b.arr(128+total,n,dtype='u1').tobytes();total+=n
   if level==0:top=payload
  if size:im=Image.frombytes('RGBA',(w,height),top,'bcn',(1 if encoding==2 else 3,'DXT1' if encoding==2 else 'DXT5'))
  else:im=Image.frombytes({1:'L',2:'RGB',4:'RGBA'}[encoding],(w,height),top).convert('RGBA')
  faces.append(im.transpose(Image.Transpose.FLIP_TOP_BOTTOM))
 if cube:
  from .materials import cross
  image=cross(faces)
 else:image=faces[0]
 txi=b.data[128+total:].decode('utf-8',errors='replace')
 return image,txi

def read_kotor(path,**options):
 from .readers import Binary,texture
 path=Path(path);b=Binary(path);signature,mdl_size,mdx_size=b.read('<3I',0)
 if signature:raise ValueError('Use a binary KOTOR PC MDL, not an ASCII model')
 if mdl_size!=len(b.data)-12:raise ValueError('KOTOR MDL size mismatch')
 mdx_path=Path(options.get('mdx',path.with_suffix('.mdx')))
 if not mdx_path.is_file():raise FileNotFoundError('Keep the matching .mdx beside the KOTOR .mdl')
 mdx=Binary(mdx_path)
 if mdx_size!=len(mdx.data):raise ValueError('KOTOR MDX size mismatch')
 pointer=b.u(12)
 if pointer not in (4273776,4285200):raise ValueError('Only KOTOR I/II PC binary humanoid models are supported')
 k2=pointer==4285200
 if b.data[88]!=2:raise ValueError('KOTOR MDL is not a model geometry resource')
 root=b.u(52);node_count=b.u(56)
 if not 0<node_count<=2048:raise ValueError('Invalid KOTOR node count')
 if b.u(188)!=mdx_size:raise ValueError('KOTOR model-header MDX size mismatch')
 def array(at,width=1,dtype='<u4'):
  offset,count,allocated=b.read('<3I',at)
  if count>1000000 or allocated<count:raise ValueError('Invalid KOTOR array definition')
  return b.arr(12+offset,count,width,dtype)
 name_offsets=array(196);names=[]
 for offset in name_offsets:
  at=12+int(offset);end=b.data.find(b'\0',at,min(at+256,len(b.data)))
  if at<12 or end<0:raise ValueError('Invalid KOTOR node name')
  names.append(b.data[at:end].decode('utf-8'))
 nodes=[];seen=set();world={};parents={};source_names={}
 def visit(offset,parent=None,depth=0):
  if depth>128 or offset in seen:raise ValueError('Cyclic/reused KOTOR node or hierarchy too deep')
  seen.add(offset);at=12+offset;flags,number,name_idx=b.read('<3H',at)
  if name_idx>=len(names):raise ValueError('KOTOR node name index outside table')
  original=names[name_idx];name=original
  if name in world:name=f'{original}__node_{number}_{offset}'
  source_names[name]=original
  p=np.array(b.read('<3f',at+16));q=b.read('<4f',at+28)
  if not np.all(np.isfinite(p)) or not np.all(np.isfinite(q)) or np.linalg.norm(q)<1e-8:raise ValueError('Invalid KOTOR node transform')
  local=np.eye(4);local[:3,:3]=Rotation.from_quat([q[1],q[2],q[3],q[0]]).as_matrix();local[:3,3]=p;world[name]=(world[parent] if parent else np.eye(4))@local;parents[name]=parent
  nodes.append((name,at,flags))
  for child in array(at+44):visit(int(child),name,depth+1)
 visit(root)
 # The header total can also include animation nodes; geometry is one tree.
 if len(nodes)>node_count:raise ValueError('KOTOR hierarchy exceeds declared node total')
 root_folder=Path(options.get('texture_root',path.parent));meshes=[];materials={};txis={};ignored=[];missing_diffuse=[];repaired_normals={};override=Path(options['diffuse_override']) if options.get('diffuse_override') else None
 if override is not None and not override.is_file():raise FileNotFoundError('Diffuse override texture does not exist')
 def channel(offset,stride,count,width):
  if offset==0xffffffff or offset+width*4>stride:raise ValueError('KOTOR MDX channel outside vertex stride')
  return np.array([mdx.read('<'+'f'*width,base+i*stride+offset) for i in range(count)])
 for name,at,flags in nodes:
  if not flags&0x20:continue
  if flags&(0x2|0x4|0x10|0x800):raise ValueError('Unsupported mixed/saber KOTOR mesh node: '+name)
  mesh=at+80;render=b.read('<B',mesh+313)[0];bitmap=b.text(mesh+88,32)
  alpha=1.;emission=[0.,0.,0.]
  for row in array(at+56,16,'u1'):
   kind,unused,rows,timekey,value,columns,padding=struct.unpack('<I4HB3s',row.tobytes())
   if kind in (100,132) and rows:
    data_offset,data_count,_=b.read('<3I',at+68)
    if value+(3 if kind==100 else 1)>data_count:raise ValueError('KOTOR material controller outside data')
    if kind==100:emission=list(b.read('<3f',12+data_offset+4*value))
    else:alpha=b.read('<f',12+data_offset+4*value)[0]
  if not render or alpha<.01:ignored.append(name);continue
  if bitmap.lower() in ('','null','none') and override is None:missing_diffuse.append(name);continue
  if override is not None:bitmap=override.stem
  stride,bits=b.read('<2I',mesh+252);pos,norm,colors,uv=b.read('<4I',mesh+260);count=b.read('<H',mesh+304)[0];base=b.u(mesh+324+(8 if k2 else 0))
  if not 0<stride<=4096 or not 0<count<=65535 or bits&0x23!=0x23:raise ValueError('KOTOR mesh needs MDX positions, normals and UVs')
  points=channel(pos,stride,count,3);normals=channel(norm,stride,count,3);uvs=channel(uv,stride,count,2)
  faces=array(mesh+8,32,'u1');triangles=np.array([struct.unpack_from('<3H',row,26) for row in faces],dtype=int).reshape(-1,3)
  if not len(triangles):continue
  if np.any(triangles>=count):raise ValueError('KOTOR triangle outside vertex array')
  normals,repaired=missing_normals(normals,points,triangles)
  if repaired:repaired_normals[name]=repaired
  weights=[]
  if flags&0x40:
   skin=mesh+332+(8 if k2 else 0);wo,io,bo,nbonemap=b.read('<4I',skin+12)
   if not 0<nbonemap<=len(nodes):raise ValueError('Invalid KOTOR skin bone map size')
   bonemap=b.arr(12+bo,nbonemap);lookup={}
   for i,index in enumerate(bonemap):
    if not np.isfinite(index) or index!=int(index) or index< -1:raise ValueError('Invalid KOTOR bone-map index')
    if index>=0:
     if int(index) in lookup:raise ValueError('Duplicate KOTOR skin bone-map slot')
     lookup[int(index)]=nodes[i][0]
   ws=channel(wo,stride,count,4);indices=channel(io,stride,count,4)
   for indices_row,values in zip(indices,ws):
    if not np.all(np.isfinite(values)) or np.any(values<0):raise ValueError('Invalid KOTOR skin weights')
    row={}
    for index,w in zip(indices_row,values):
     if not np.isfinite(index) or index!=int(index):raise ValueError('Invalid KOTOR skin index')
     if w<=1e-8:continue
     if int(index) not in lookup:raise ValueError('KOTOR skin index outside bone map')
     joint=lookup[int(index)];row[joint]=row.get(joint,0)+float(w)
    total=sum(row.values())
    if total<=1e-8:row={name:1.}
    elif abs(total-1)>.01:raise ValueError('KOTOR skin weights do not sum to one')
    else:row={n:w/total for n,w in row.items()}
    weights.append(row)
  else:weights=[{name:1.} for _ in range(count)]
  diffuse=list(b.read('<3f',mesh+60));material_key=bitmap
  if bitmap in materials:
   prior=materials[bitmap].effects
   if prior.get('opacity')!=alpha or prior.get('emissionColor')!=emission or prior.get('diffuseColor')!=diffuse+[1.]:material_key+='_'+hashlib.sha256(repr((alpha,emission,diffuse)).encode()).hexdigest()[:8]
  if material_key not in materials:
   try:tex=override or texture(root_folder,bitmap)
   except FileNotFoundError:
    tex=next((p for p in root_folder.rglob('*') if p.suffix.lower()=='.tpc' and p.stem.lower()==bitmap.lower()),None)
    if tex is None:raise FileNotFoundError('KOTOR diffuse texture not found: '+bitmap)
   txi=tpc(tex)[1] if tex.suffix.lower()=='.tpc' else (tex.with_suffix('.txi').read_text(errors='replace') if tex.with_suffix('.txi').exists() else '')
   if tex.suffix.lower()=='.tpc' and tex.with_suffix('.txi').exists():txi+='\n'+tex.with_suffix('.txi').read_text(errors='replace')
   txis[bitmap]=txi;material_flags=0
   if 'envmaptexture' not in txi.lower() and alpha<1:material_flags=8|16
   from .source_materials import txi_effects
   effects=txi_effects(txi,root_folder,alpha,emission);effects['diffuseColor']=diffuse+[1.]
   materials[material_key]=Material(material_key,tex,material_flags,effects=effects)
  meshes.append(Mesh(name,transform(points,world[name]),normal_transform(normals,world[name]),uvs,triangles,weights,material_key))
 if missing_diffuse:raise ValueError('KOTOR appearance supplies the diffuse texture externally; select a Diffuse override for: '+', '.join(missing_diffuse))
 if not meshes:raise ValueError('No visible KOTOR humanoid meshes')
 return Source(meshes,materials,world,parents,dict(game='kotor',sourceVersion='KOTOR II' if k2 else 'KOTOR I',reader='native PC binary MDL/MDX',authoredLODs=[0],modelName=b.text(20,32),supermodel=b.text(148,32),ignoredHiddenMeshes=ignored,repairedZeroNormals=repaired_normals,sourceTXI=txis,sourceNodeNames=source_names,sourceMDX=str(mdx_path)))
