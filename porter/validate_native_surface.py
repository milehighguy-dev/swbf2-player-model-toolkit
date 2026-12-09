"""Adapted from the project's native CPU/GPU skin and surface validators."""
import sys,json,struct,math
from pathlib import Path
from mathutils import Vector
from mathutils.kdtree import KDTree
W=Path(__file__).resolve().parent;R=W.parent;sys.path[:0]=[str(R),str(W)]
from settings import current
CFG=current();CFG.add_dependencies()
from io_scene_swbf_msh.msh_scene_read import read_scene
from ucfb import fields,resources,unpack
O=CFG.output;W=Path(__file__).parent;rs=list(resources(unpack((O/'compiled/models.lvl').read_bytes())));report={}
for name in [CFG.prefix+'_inf_'+k+suffix for k in [i['key'] for i in CFG.roster()] for suffix in ['', '_low1']]:
 with (O/'msh'/f'{name}.msh').open('rb') as f:s=read_scene(f)
 old=[(p,g.texcoords[i],g.normals[i]) for m in s.models if m.model_type.name=='SKIN' and not m.hidden for g in m.geometry for i,p in enumerate(g.positions)]
 kd=KDTree(len(old))
 for i,(p,u,n) in enumerate(old):kd.insert(p,i)
 kd.balance(); stats={k:[0,0,0] for k in ('same','one_minus_v','neg_v')}; count=0
 for tag,body in rs:
  if tag!=b'modl':continue
  fs=list(fields(body))
  if dict(fs).get(b'NAME',b'').rstrip(b'\0').decode()!=name:continue
  for tag,body in fs:
   if tag!=b'segm':continue
   vb=next(b for t,b in fields(body) if t==b'VBUF' and not struct.unpack_from('<III',b)[2]&0x1000)
   total,stride,flags=struct.unpack_from('<III',vb);assert flags in [558,686],(flags,stride)
   for i in range(total):
    at=12+i*stride;p=Vector(struct.unpack_from('<3f',vb,at));n=Vector(struct.unpack_from('<3f',vb,at+24));uv=Vector(struct.unpack_from('<2f',vb,at+36+(4 if flags&128 else 0)));choices=kd.find_range(p,.00003);assert choices
    for mode in stats:
     def target(j):
      u=old[j][1];return Vector((u.x,u.y if mode=='same' else 1-u.y if mode=='one_minus_v' else -u.y))
     _,j,d=min(choices,key=lambda x:(target(x[1])-uv).length+0.00001*old[x[1]][2].angle(n,0))
     stats[mode][0]=max(stats[mode][0],d);stats[mode][1]=max(stats[mode][1],(target(j)-uv).length);stats[mode][2]=max(stats[mode][2],math.degrees(old[j][2].angle(n,0)))
    count+=1
 report[name]={'count':count,'positionUVnormalMaxErrors':stats}
for name,result in report.items():
 assert result['count']>0
 p,u,n=result['positionUVnormalMaxErrors']['one_minus_v'];assert p<.00003 and u<.00001 and n<.1,(name,p,u,n)
 result['validated']=True;result['nativeVConvention']='1 - sourceV (Direct3D texture orientation)'
(O/'native_surface_validation.json').write_text(json.dumps(report,indent=2));print('NATIVE_SURFACE_VALIDATED',report)
