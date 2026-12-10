"""Check native rigid attachments, packed vertices and actual FP animation poses."""
import sys,json,struct,hashlib,math,collections
from pathlib import Path
from mathutils import Matrix,Vector,Quaternion
from mathutils.kdtree import KDTree
from settings import current
from ucfb import fields, resources, unpack
from io_scene_swbf_msh.zaa_to_blend import decompress_curves
from io_scene_swbf_msh.crc import to_crc
CFG=current();REF=CFG.fpm_reference(require_animation=True);game=REF['game_data']

def matrix12(x):return Matrix(((x[0],x[3],x[6],x[9]),(x[1],x[4],x[7],x[10]),(x[2],x[5],x[8],x[11]),(0,0,0,1)))
def skeleton(body):
 f=dict(fields(body));names=f[b'NAME'].rstrip(b'\0').decode().split('\0');parents=f[b'PRNT'].decode().split('\0')[:len(names)];local={n:matrix12(struct.unpack_from('<12f',f[b'XFRM'],i*48)) for i,n in enumerate(names)};world={}
 def visit(n):
  if n not in world:world[n]=(visit(parents[names.index(n)]) if parents[names.index(n)] else Matrix.Identity(4))@local[n]
  return world[n]
 for n in names:visit(n)
 return f,names,world
stock=next(b for t,b in resources(unpack((game/'data/_LVL_PC/FPM/all/alltroop.lvl').read_bytes())) if t==b'skel');stockfields,stocknames,stockbind=skeleton(stock)
with REF['animation_zaa'].open('rb') as f:curves=decompress_curves(f)
zaf=next(b for t,b in resources(unpack(REF['animation_zaf'].read_bytes())) if t==b'zaf_');data=dict(fields(zaf))[b'BIN_'];at=data.index(b'LEKS');size=struct.unpack_from('<I',data,at+4)[0];joints={}
for t,row in fields(data[at+8:at+8+size]):
 crc,*v=struct.unpack('<I7f3I',row);mat=Quaternion((v[3],v[0],v[1],v[2])).normalized().to_matrix().to_4x4();mat.translation=Vector(v[4:7]);joints[crc]=mat,v[7]
def sample(c,i,fallback):return c[max(k for k in c if k<=i)] if c else fallback
poses=[]
for token in ['rifle_idle','rifle_shoot','rifle_reload','rifle_run','bazooka_idle','bazooka_shoot','bazooka_reload','bazooka_run','tool_idle','tool_shoot','tool_reload','tool_run','grenade_idle','grenade_shoot']:
 alias='humanfp_'+token
 if to_crc(alias) not in curves:continue
 rows=curves[to_crc(alias)];end=max((max(c) for cc in rows.values() for c in cc if c),default=0)
 for frame in range(end+1):
  pose={}
  def visit(k):
   if k not in pose:
    rest,parent=joints[k];local=rest.copy();c=rows.get(k)
    if c:
     q=rest.to_quaternion();local=Quaternion((sample(c[3],frame,q.w),sample(c[0],frame,q.x),sample(c[1],frame,q.y),sample(c[2],frame,q.z))).normalized().to_matrix().to_4x4();local.translation=Vector([sample(c[4+i],frame,rest.translation[i]) for i in range(3)])
    pose[k]=(visit(parent) if parent else Matrix.Identity(4))@local
   return pose[k]
  for k in joints:visit(k)
  poses.append((token,frame,pose))
