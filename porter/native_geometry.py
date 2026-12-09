"""Read PC compiler surfaces in model space, including rigid bone-local VBUFs."""
import struct
from mathutils import Matrix,Vector
from ucfb import fields
from native_vertex import skin_at,surface_offsets

def bone_frames(resources,modelname):
 data=next(dict(fields(body)) for tag,body in resources if tag==b'skel' and dict(fields(body))[b'INFO'].split(b'\0')[0]==modelname.encode())
 names=data[b'NAME'].rstrip(b'\0').decode().split('\0');parents=data[b'PRNT'].rstrip(b'\0').decode().split('\0');local={};world={};par=dict(zip(names,parents))
 for i,name in enumerate(names):
  x=struct.unpack_from('<12f',data[b'XFRM'],i*48);local[name]=Matrix(((x[0],x[3],x[6],x[9]),(x[1],x[4],x[7],x[10]),(x[2],x[5],x[8],x[11]),(0,0,0,1)))
 def visit(name):
  if name not in world:world[name]=(visit(par[name]) if par[name] else Matrix.Identity(4))@local[name]
  return world[name]
 return [visit(name) for name in names]

def surface_at(buffer,index,palette,frames):
 count,stride,flags=struct.unpack_from('<III',buffer);assert 0<=index<count
 normal_offset,uv_offset=surface_offsets(flags);at=12+index*stride
 point=Vector(struct.unpack_from('<3f',buffer,at));normal=Vector(struct.unpack_from('<3f',buffer,at+normal_offset));uv=Vector(struct.unpack_from('<2f',buffer,at+uv_offset))
 if not flags&8:
  indices,_=skin_at(buffer,index);frame=frames[palette[indices[0]]]
  point=frame@point;normal=frame.to_3x3()@normal
 return point,normal,uv
