"""Source-proportioned native humanoid rigs and stock-motion retargeting.
Only rigid articulation changes the source rest pose. No stock-length fitting.
"""
import sys,math,json,bisect
from pathlib import Path
from mathutils import Matrix,Vector,Quaternion
W=Path(__file__).resolve().parent;R=W.parent;sys.path[:0]=[str(R),str(W)]
from settings import current
CFG=current();CFG.add_dependencies()
from io_scene_swbf_msh.msh_scene_read import read_scene
from io_scene_swbf_msh.msh_model_utilities import model_transform_to_matrix as matrix
from io_scene_swbf_msh.crc import to_crc
from profiles import CHILD,BANKS
REF=CFG.animations/'human_0/basepose.msh'
with REF.open('rb') as f:REFERENCE=read_scene(f)
BY={m.name:m for m in REFERENCE.models};STOCK={}
def stockworld(n):
 if n not in STOCK:STOCK[n]=(stockworld(BY[n].parent) if BY[n].parent else Matrix.Identity(4))@matrix(BY[n].transform)
 return STOCK[n]
for n in BY:stockworld(n)
CORE=['bone_root','bone_pelvis','bone_a_spine','bone_b_spine','bone_ribcage','bone_neck','bone_head']
PARENTS={'bone_root':None,'bone_pelvis':'bone_root','bone_a_spine':'bone_root','bone_b_spine':'bone_a_spine','bone_ribcage':'bone_b_spine','bone_neck':'bone_ribcage','bone_head':'bone_neck'}
for side in ['l','r']:
 for n,p in [('clavicle','bone_ribcage'),('upperarm',f'bone_{side}_clavicle'),('forearm',f'bone_{side}_upperarm'),('hand',f'bone_{side}_forearm'),('thigh','bone_pelvis'),('calf',f'bone_{side}_thigh'),('foot',f'bone_{side}_calf'),('toe',f'bone_{side}_foot')]:
  name=f'bone_{side}_{n}';CORE.append(name);PARENTS[name]=p
PARENTS['hp_weapons']='bone_r_hand';PARENTS['hp_weapons_l']='bone_l_hand'
NODES=CORE+['hp_weapons','hp_weapons_l']
assert len(CORE)==23
def frame(d):
 y=d.normalized();z=Vector((0,1,0))-y*y.y
 if z.length<1e-5:z=Vector((0,0,1))-y*y.z
 z.normalize();x=y.cross(z).normalized();return Matrix((x,y,x.cross(y))).transposed().to_quaternion()
def bind(source,inverse,game):
 anatomy={n:source[s].translation.copy() for n,s in inverse.items()}
 if game=='goh':anatomy['bone_root']=anatomy['bone_pelvis'].copy()
 for n,a,b in [('bone_b_spine','bone_a_spine','bone_ribcage')]:
  if n not in anatomy:anatomy[n]=anatomy[a].lerp(anatomy[b],.5)
 for s in ['l','r']:
  toe=f'bone_{s}_toe';foot=f'bone_{s}_foot'
  if toe not in anatomy:anatomy[toe]=anatomy[foot]+Vector((0,.12,-.10))
 assert set(CORE)<=anatomy.keys()
 positions={n:p.copy() for n,p in anatomy.items()}
 # Normalize the A-pose by rotating limbs, retaining every source segment length.
 for s in ['l','r']:
  for parent,child in [('upperarm','forearm'),('forearm','hand'),('thigh','calf'),('calf','foot'),('foot','toe')]:
   p=f'bone_{s}_{parent}';c=f'bone_{s}_{child}';direction=(STOCK[c].translation-STOCK[p].translation).normalized();positions[c]=positions[p]+direction*(anatomy[c]-anatomy[p]).length
 # Preserve the original ankle/ground relationship, independent of mesh/boots.
 shift=sum(anatomy[f'bone_{s}_foot'].z-positions[f'bone_{s}_foot'].z for s in ['l','r'])/2
 result={}
 for n in CORE:
  result[n]=STOCK[n].to_quaternion().to_matrix().to_4x4();result[n].translation=positions[n]+Vector((0,0,shift))
 for hp,hand in [('hp_weapons','bone_r_hand'),('hp_weapons_l','bone_l_hand')]:
  reference=STOCK.get(hp,STOCK['hp_weapons']);rhand=STOCK[hand]
  if hp not in STOCK:
   reference=STOCK['bone_l_hand']@(STOCK['bone_r_hand'].inverted()@STOCK['hp_weapons'])
  result[hp]=result[hand]@rhand.inverted()@reference
 lengths=[]
 for p,c in CHILD.items():
  if p in anatomy and c in anatomy:
   a=(anatomy[c]-anatomy[p]).length;b=(result[c].translation-result[p].translation).length
   lengths.append(dict(parent=p,child=c,source=a,target=b,error=abs(a-b)))
 maximum=max(x['error'] for x in lengths);assert maximum<1e-5,maximum
 return result,anatomy,dict(game=game,bank=BANKS[game],uniformScale=1.0,groundAdjustment=shift,maximumBoneLengthErrorMeters=maximum,segments=lengths)
def fits(world,anatomy):
 rotations={}
 for n in CORE:
  c=CHILD.get(n)
  if c in anatomy:
   a=anatomy[c]-anatomy[n];b=world[c].translation-world[n].translation
   rotations[n]=frame(b)@frame(a).inverted() if min(a.length,b.length)>1e-6 else Quaternion()
  else:rotations[n]=rotations.get(n.replace('_hand','_forearm').replace('_toe','_foot'),Quaternion())
 return {n:Matrix.Translation(world[n].translation)@rotations[n].to_matrix().to_4x4()@Matrix.Translation(-anatomy[n]) for n in CORE}
def local(world,n):
 p=PARENTS[n];return world[p].inverted()@world[n] if p else world[n]
def serial(world):return {n:[list(row) for row in m] for n,m in world.items()}
def unserial(data):return {n:Matrix(rows) for n,rows in data.items()}

def sample(rows,i,default,rotation=False):
 if not rows:return default.copy()
 indices=[r.index for r in rows];j=max(0,bisect.bisect_right(indices,i)-1);a=rows[j];b=rows[min(j+1,len(rows)-1)];v=a.rotation if rotation else a.translation;w=b.rotation if rotation else b.translation
 u=max(0,min(1,(i-a.index)/(b.index-a.index))) if b.index>a.index else 0
 return v.slerp(w,u).normalized() if rotation else v.lerp(w,u)