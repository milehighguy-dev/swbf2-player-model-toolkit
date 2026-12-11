"""Validate compiled PC surfaces and skin buffers against exported MSH arrays."""
from pathlib import Path
import struct,json,collections
import numpy as np
from scipy.spatial import cKDTree
from porter.ucfb import resources,unpack,fields
from porter.native_vertex import skin_at,surface_offsets
from porter.native_resources import audit_model_skeleton_pairs
from .msh import read,C,C4
from .model import transform,normalized

def native_frames(data):
 names=data[b'NAME'].rstrip(b'\0').decode().split('\0');parents=data[b'PRNT'].rstrip(b'\0').decode().split('\0');local={};world={};pp=dict(zip(names,parents))
 for i,n in enumerate(names):
  m=np.eye(4);m[:3,:]=np.frombuffer(data[b'XFRM'],dtype='<f4',count=12,offset=i*48).reshape(4,3).T;local[n]=m
 def visit(n):
  if n not in world:world[n]=(visit(pp[n]) if pp[n] else np.eye(4))@local[n]
  return world[n]
 return names,[visit(n) for n in names]

def validate(output,sdk=None):
 if (Path(output)/'munged').is_dir():
  from .delivery import validate_clean
  try:return validate_clean(output,sdk)
  except Exception as exc:
   with (Path(output)/'conversion.log').open('a',encoding='utf-8') as f:f.write('\nERROR during revalidation: '+str(exc)+'\n')
   raise
 output=Path(output);rs=list(resources(unpack((output/'compiled/models.lvl').read_bytes())));audit_model_skeleton_pairs(rs);report={}
 for tag,body in rs:
  if tag!=b'skel':continue
  d=dict(fields(body));n=d[b'INFO'].split(b'\0')[0].decode();names,frames=native_frames(d)
  if len(names)>32:raise ValueError('Native skeleton exceeds BF2 32-bone limit: '+n)
  source=output/'msh'/(n+'.msh')
  if not source.exists():continue
  sc=read(source);sw=sc.worlds();positions=[];normals=[];uvs=[];rows=[]
  for node in sc.nodes:
   if node.hidden or node.kind!=1:continue
   for mesh in node.meshes:positions.extend(mesh.positions@C);normals.extend(mesh.normals@C);uvs.extend(mesh.uv);rows.extend(mesh.weights)
  if not positions:continue
  positions=np.array(positions);normals=np.array(normals);uvs=np.array(uvs);uvs[:,1]=1-uvs[:,1];tree=cKDTree(positions);count=0;worst=np.zeros(5)
  binderror=max(np.max(np.abs(m-C4@sw[name]@C4)) for name,m in zip(names,frames) if name in sw)
  if binderror>2e-5:raise ValueError(f'Native bind mismatch for {n}: {binderror}')
  body=next(body for tag,body in rs if tag==b'modl' and dict(fields(body))[b'NAME'].rstrip(b'\0').decode()==n)
  for tag,seg in fields(body):
   if tag!=b'segm':continue
   sf=list(fields(seg));sd=dict(sf);palette=list(sd[b'BMAP'][4:]);vb=next(v for t,v in sf if t==b'VBUF' and not struct.unpack_from('<3I',v)[2]&0x1000);gpu=next(v for t,v in sf if t==b'VBUF' and struct.unpack_from('<3I',v)[2]&0x1000);total,stride,flags=struct.unpack_from('<3I',vb);no,uo=surface_offsets(flags)
   for i in range(total):
    at=12+i*stride;p=np.array(struct.unpack_from('<3f',vb,at));normal=np.array(struct.unpack_from('<3f',vb,at+no));uv=np.array(struct.unpack_from('<2f',vb,at+uo));idx,weight=skin_at(vb,i);gi,gw=skin_at(gpu,i)
    if not flags&8:frame=frames[palette[idx[0]]];p=transform(p,frame);normal=frame[:3,:3]@normal
    candidates=tree.query_ball_point(p,3e-5)
    if not candidates:raise ValueError('Native position does not match exported geometry: '+n)
    def named(indices,weights):
     row=collections.defaultdict(float)
     for j,w in zip(indices,weights):row[names[palette[j]]]+=w
     return row
    cpu=named(idx,weight);packed=named(gi,gw)
    def error(a,b):return sum(abs(a.get(k,0)-b.get(k,0)) for k in a.keys()|b.keys())
    j=min(candidates,key=lambda j:error(cpu,rows[j])+np.linalg.norm(uv-uvs[j])+np.linalg.norm(normal-normals[j]));want=rows[j];errs=[np.linalg.norm(p-positions[j]),np.linalg.norm(uv-uvs[j]),np.linalg.norm(normal-normals[j]),error(cpu,want),error(packed,want)];worst=np.maximum(worst,errs)
    if np.any(np.array(errs)>np.array([3e-5,1e-5,.002,5e-5,4/255+1e-5])):raise ValueError(f'Native surface/weight mismatch for {n}: {errs}')
    count+=1
  if not count:raise ValueError('Empty compiled model: '+n)
  report[n]=dict(vertices=count,maximumPositionErrorMeters=worst[0],maximumUVError=worst[1],maximumNormalError=worst[2],maximumCPUWeightError=worst[3],maximumGPUWeightError=worst[4],maximumBindError=binderror)
 from .native_ground import audit as audit_ground
 from .material_validate import audit as audit_materials
 result=dict(validated=True,models=report,groundContact=audit_ground(output,rs,sdk),materials=audit_materials(output,rs),runtimeVerified=False)
 (output/'native_validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8');return result
