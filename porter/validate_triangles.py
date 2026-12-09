import sys,struct,collections,json
from pathlib import Path
W=Path(__file__).resolve().parent;R=W.parent;sys.path[:0]=[str(R),str(W)]
from settings import current
CFG=current();CFG.add_dependencies()
O=CFG.output
from io_scene_swbf_msh.msh_scene_read import read_scene
from mathutils import Vector
from mathutils.kdtree import KDTree
from ucfb import fields,resources,unpack
from native_geometry import bone_frames,surface_at
rs=list(resources(unpack((O/'compiled/models.lvl').read_bytes())));report={}
def point(p,u):return tuple(round(x,5) for x in (*p,*u))
for name in [CFG.prefix+'_inf_'+i['key']+suffix for i in CFG.roster() for suffix in ['', '_low1']]:
 with (O/'msh'/(name+'.msh')).open('rb') as f:s=read_scene(f)
 expected=collections.Counter();actual=collections.Counter(); oriented=collections.Counter(); orientations=collections.Counter(); refs=collections.defaultdict(set)
 for m in s.models:
  if m.hidden or m.model_type.name!='SKIN':continue
  for g in m.geometry:
   tx=s.materials[g.material_name].texture0.removesuffix('.tga')
   for t in g.triangles:
    pts=tuple(point(g.positions[i],(g.texcoords[i].x,1-g.texcoords[i].y)) for i in t);key=(tx,tuple(sorted(pts)));expected[key]+=1;oriented[(tx,min(pts[i:]+pts[:i] for i in range(3)))]+=1;refs[tx].update(pts)
 trees={}
 for tx,points in refs.items():
  points=list(points);kd=KDTree(len(points))
  for j,p in enumerate(points):kd.insert(Vector(p[:3]),j)
  kd.balance();trees[tx]=(points,kd)
 native=next(b for t,b in rs if t==b'modl' and dict(fields(b)).get(b'NAME')==name.encode()+b'\0');frames=bone_frames(rs,name)
 for t,b in fields(native):
  if t!=b'segm':continue
  fs=list(fields(b));d=dict(fs);vs=[v for t,v in fs if t==b'VBUF'];vb=next(v for v in vs if not struct.unpack_from('<III',v)[2]&0x1000);n,st,fl=struct.unpack_from('<III',vb)
  palette=list(d[b'BMAP'][4:]);samples=[surface_at(vb,i,palette,frames) for i in range(n)];verts=[point(p,uv) for p,normal,uv in samples]
  ib=d[b'IBUF'];count=struct.unpack_from('<I',ib)[0];indices=struct.unpack_from('<'+'H'*count,ib,4)
  tx=next(v[4:].rstrip(b'\0').decode() for t,v in fs if t==b'TNAM' and v[:4]==bytes(4))
  points,kd=trees[tx];canonical=[]
  for v in verts:
   choices=kd.find_range(Vector(v[:3]),.00003);assert choices
   _,j,_=min(choices,key=lambda x:sum((points[x[1]][k]-v[k])**2 for k in range(5)))
   assert max(abs(points[j][k]-v[k]) for k in range(5))<.00003
   canonical.append(points[j])
  for i in range(count-2):
   tri=[canonical[j] for j in indices[i:i+3]]
   if len(set(tri))<3:continue
   key=(tx,tuple(sorted(tri)));actual[key]+=1
   if i%2:tri[0],tri[1]=tri[1],tri[0]
   orientedkey=(tx,min(tuple(tri[j:]+tri[:j]) for j in range(3)))
   assert oriented[orientedkey]>0,(name,'Unexpected native winding',orientedkey)
   oriented[orientedkey]-=1;orientations['same']+=1
 extras=actual.keys()-expected.keys();missing=expected.keys()-actual.keys()
 report[name]={'orientations':dict(orientations),'sourceTriangles':sum(expected.values()),'nativeTriangles':sum(actual.values()),'extraTriangleIdentities':len(extras),'missingTriangleIdentities':len(missing),'examples':[str(k) for k in list(extras)[:2]]}
 print(name,report[name],flush=True)
(O/'native_triangle_validation.json').write_text(json.dumps(report,indent=2))

assert all(x["missingTriangleIdentities"]==0 and x["extraTriangleIdentities"]==0 and x["sourceTriangles"]==x["nativeTriangles"] for x in report.values()),report
