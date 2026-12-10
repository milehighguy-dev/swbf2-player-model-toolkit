"""Lossless-field edits for native MSH size and baked root contact.

Unknown geometry, cloth, tentacle and material payloads remain opaque. Scaling
cloth is deliberately rejected; an offset-only bake preserves it byte-for-byte.
"""
import struct
import numpy as np
from standalone.msh import fields,chunk,crc,C

GROUND='hp_ground_parent'

def text(data):return data.split(b'\0')[0].decode('utf-8')
def encode(rows):return b''.join(chunk(t,b) for t,b in rows)

def transform_kfr(data,factor,root,offset,add=False):
 count=struct.unpack_from('<I',data)[0];at=4;out=[]
 for _ in range(count):
  key,kind,nt,nq=struct.unpack_from('<4I',data,at);at+=16;body=struct.pack('<4I',key,kind,nt,nq)
  for _ in range(nt):
   frame,*v=struct.unpack_from('<I3f',data,at);at+=16;p=np.array(v)*factor
   if offset is not None and key==crc(root):p-=offset
   body+=struct.pack('<I3f',frame,*p)
  body+=data[at:at+nq*20];at+=nq*20;out.append(body)
 if at!=len(data):raise ValueError('Unexpected animation key framing')
 if add:
  # This constant parent has no inherited motion track. Base pose supplies it.
  q=(0.,0.,0.,1.);body=struct.pack('<4I',crc(GROUND),0,2,2)
  for i in (0,1):body+=struct.pack('<I3f',i,*offset)
  for i in (0,1):body+=struct.pack('<I4f',i,*q)
  out.append(body)
 return struct.pack('<I',len(out))+b''.join(out)

def edit(data,factor=1.,root='bone_root',ground_offset=None):
 if not np.isfinite(factor) or factor<=0:raise ValueError('Invalid native scale')
 hd=dict(fields(data));hedr=list(fields(hd[b'HEDR']));msh=next(b for t,b in hedr if t==b'MSH2');parts=list(fields(msh));nodes=[dict(fields(b)) for t,b in parts if t==b'MODL'];by={text(n[b'NAME']):n for n in nodes}
 if root not in by:raise ValueError('Missing native animation root: '+root)
 if GROUND in by:raise ValueError('Ground contact is already baked')
 offset=None if ground_offset is None else C@np.asarray(ground_offset,float)
 if offset is not None and (offset.shape!=(3,) or not np.isfinite(offset).all()):raise ValueError('Invalid ground offset')
 if factor!=1. and b'CLTH' in data:raise ValueError('Scaling opaque cloth requires its authoring source; offset-only bake is supported')
 oldparent=by[root].get(b'PRNT');maxindex=max(struct.unpack_from('<I',n[b'MNDX'])[0] for n in nodes)
 def walk(tag,body):
  if tag==b'TRAN':
   v=np.frombuffer(body,dtype='<f4').copy();v[7:10]*=factor;return v.tobytes()
  if tag==b'POSL':
   n=struct.unpack_from('<I',body)[0];v=np.frombuffer(body,dtype='<f4',offset=4,count=n*3).copy();v*=factor;return struct.pack('<I',n)+v.tobytes()+body[4+n*12:]
  if tag==b'BBOX':
   v=np.frombuffer(body,dtype='<f4').copy();v[4:]*=factor;return v.tobytes()
  if tag==b'SWCI':
   kind=body[:4];v=np.frombuffer(body[4:],dtype='<f4').copy();v*=factor;return kind+v.tobytes()
  if tag in (b'MODL',b'GEOM',b'SEGM',b'SINF'):
   return encode([(t,walk(t,b)) for t,b in fields(body)])
  return body
 newparts=[]
 for tag,body in parts:
  if factor!=1.:body=walk(tag,body)
  if tag==b'MODL' and text(dict(fields(body))[b'NAME'])==root and offset is not None:
   rows=[]
   for t,b in fields(body):
    if t==b'PRNT':b=GROUND.encode()+b'\0'
    if t==b'TRAN':v=np.frombuffer(b,dtype='<f4').copy();v[7:10]-=offset;b=v.tobytes()
    rows.append((t,b))
   if oldparent is None:rows.append((b'PRNT',GROUND.encode()+b'\0'))
   body=encode(rows)
  newparts.append((tag,body))
 if offset is not None:
  rows=[(b'MTYP',struct.pack('<I',0)),(b'MNDX',struct.pack('<I',maxindex+1)),(b'NAME',GROUND.encode()+b'\0')]
  if oldparent:rows.append((b'PRNT',oldparent))
  rows.append((b'TRAN',struct.pack('<10f',1,1,1,0,0,0,1,*offset)));newparts.append((b'MODL',encode(rows)))
 # Native ModelMunge requires parent nodes before children. Remap envelope
 # model IDs after inserting the static parent; vertex palette indices stay put.
 if offset is not None:
  bodies=[b for t,b in newparts if t==b'MODL'];info={text(dict(fields(b))[b'NAME']):dict(fields(b)) for b in bodies};bybody={text(dict(fields(b))[b'NAME']):b for b in bodies};ordered=[];active=set()
  def visit(name):
   if name in ordered:return
   if name in active:raise ValueError('Native hierarchy cycle')
   active.add(name);parent=text(info[name][b'PRNT']) if b'PRNT' in info[name] else None
   if parent:visit(parent)
   active.remove(name);ordered.append(name)
  for name in info:visit(name)
  ids={struct.unpack_from('<I',info[name][b'MNDX'])[0]:i+1 for i,name in enumerate(ordered)}
  def envelope(tag,body):
   if tag==b'ENVL':
    values=np.frombuffer(body,dtype='<u4').copy();values[1:]=[ids[int(v)] for v in values[1:]];return values.tobytes()
   if tag in (b'MODL',b'GEOM'):
    return encode([(t,struct.pack('<I',ids[struct.unpack_from('<I',b)[0]]) if t==b'MNDX' else envelope(t,b)) for t,b in fields(body)])
   return body
  ordered_bodies=iter(envelope(b'MODL',bybody[name]) for name in ordered)
  newparts=[(t,next(ordered_bodies) if t==b'MODL' else b) for t,b in newparts]
 out=[]
 for tag,body in hedr:
  if tag==b'MSH2':body=encode(newparts)
  elif tag==b'SKL2' and offset is not None:body=struct.pack('<I',struct.unpack_from('<I',body)[0]+1)+body[4:]+struct.pack('<II3f',crc(GROUND),0,1,0,0)
  elif tag==b'BLN2' and offset is not None:body=struct.pack('<I',struct.unpack_from('<I',body)[0]+1)+body[4:]+struct.pack('<II',crc(GROUND),0)
  elif tag==b'ANM2':body=encode([(t,transform_kfr(b,factor,root,offset,offset is not None) if t==b'KFR3' else b) for t,b in fields(body)])
  out.append((tag,body))
 return chunk(b'HEDR',encode(out))


def patch_local_transforms(data,matrices):
 """Patch native-local transforms and corresponding constant base keys."""
 from scipy.spatial.transform import Rotation
 root=dict(fields(data));hd=list(fields(root[b'HEDR']));poses={}
 for name,m in matrices.items():poses[crc(name)]=(Rotation.from_matrix(m[:3,:3]).as_quat(),m[:3,3])
 def keys(body):
  count=struct.unpack_from('<I',body)[0];at=4;out=body[:4]
  for _ in range(count):
   key,kind,nt,nq=struct.unpack_from('<4I',body,at);out+=body[at:at+16];at+=16
   for _ in range(nt):
    frame=struct.unpack_from('<I',body,at)[0];out+=struct.pack('<I3f',frame,*poses[key][1]) if key in poses else body[at:at+16];at+=16
   for _ in range(nq):
    frame=struct.unpack_from('<I',body,at)[0];out+=struct.pack('<I4f',frame,*poses[key][0]) if key in poses else body[at:at+20];at+=20
  return out
 result=[]
 for tag,body in hd:
  if tag==b'MSH2':
   parts=[]
   for t,b in fields(body):
    if t==b'MODL':
     name=text(dict(fields(b))[b'NAME'])
     if name in matrices:
      m=matrices[name];q=Rotation.from_matrix(m[:3,:3]).as_quat();b=encode([(k,struct.pack('<10f',1,1,1,*q,*m[:3,3]) if k==b'TRAN' else v) for k,v in fields(b)])
    parts.append((t,b))
   body=encode(parts)
  elif tag==b'ANM2':body=encode([(t,keys(b) if t==b'KFR3' else b) for t,b in fields(body)])
  result.append((tag,body))
 return chunk(b'HEDR',encode(result))
