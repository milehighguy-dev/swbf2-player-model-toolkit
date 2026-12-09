"""Compare packed native bind matrices with the corrected source skeletons."""
import sys,json,struct
from pathlib import Path
from mathutils import Matrix,Vector,Quaternion
W=Path(__file__).resolve().parent;R=W.parent;sys.path[:0]=[str(R),str(W)]
from settings import current
CFG=current();CFG.add_dependencies()
O=CFG.output
from ucfb import fields,unpack,resources
from stock_compat import unserial
from profiles import profile_key
from io_scene_swbf_msh.msh_model_utilities import convert_vector_space as cv,convert_rotation_space as cq
rs=list(resources(unpack((O/'compiled/models.lvl').read_bytes())));report={}
def m12(x):return Matrix(((x[0],x[3],x[6],x[9]),(x[1],x[4],x[7],x[10]),(x[2],x[5],x[8],x[11]),(0,0,0,1)))
for item in CFG.roster():
 profile=json.loads((O/'skeletons'/(profile_key(item)+'.json')).read_text())
 for low in [False,True]:
  unit=CFG.prefix+'_inf_'+item['key']+('_low1' if low else '');expected=unserial(profile['lowWorld' if low else 'world']);f=next(dict(fields(b)) for t,b in rs if t==b'skel' and dict(fields(b))[b'INFO'].split(b'\0')[0]==unit.encode());names=f[b'NAME'].rstrip(b'\0').decode().split('\0');parents=f[b'PRNT'].rstrip(b'\0').decode().split('\0');par=dict(zip(names,parents));local={n:m12(struct.unpack_from('<12f',f[b'XFRM'],i*48)) for i,n in enumerate(names)};world={}
  def visit(n):
   if n not in world:world[n]=(visit(par[n]) if par[n] else Matrix.Identity(4))@local[n]
   return world[n]
  maximum=0
  for n in names:
   if n not in expected:continue
   actual=visit(n);wanted=expected[n];converted=cq(actual.to_quaternion()).to_matrix().to_4x4();converted.translation=cv(actual.translation);error=max(abs(a-b) for x,y in zip(converted,wanted) for a,b in zip(x,y));maximum=max(maximum,error)
  assert maximum<.00002,(unit,maximum)
  report[unit]=dict(maximumBindMatrixError=maximum,nativeBindMatchesCorrectedSkeleton=True)
(O/'native_bind_validation.json').write_text(json.dumps(report,indent=2));print('NATIVE_BINDS_VALID',len(report),flush=True)
