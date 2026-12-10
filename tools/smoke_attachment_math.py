"""Asset-free Blender check of animated weapon offsets and palm weight cleanup."""
import sys,math
from pathlib import Path
from mathutils import Matrix,Vector
P=Path(__file__).resolve().parents[1]/'porter';sys.path.insert(0,str(P))
from weapon_attachment_parent import wrap,ordered,NAME
from wrist_bind import clean_row
def near(a,b):assert max(abs(x-y) for aa,bb in zip(a,b) for x,y in zip(aa,bb))<1e-5
native=Matrix.Translation(Vector((.04,.08,-.02)))@Matrix.Rotation(.3,4,'Z')
hand=Matrix.Translation(Vector((.4,-.3,1.2)))@Matrix.Rotation(.8,4,'Y')
delta=Matrix.Translation(Vector((-.03,.05,.01)))@Matrix.Rotation(-.25,4,'X')
reference={'hand':Matrix.Identity(4),'hp_weapons':native}
rest={'hand':hand,'hp_weapons':hand@delta@native};parents={'hp_weapons':'hand','hand':None}
out,pp=wrap(rest,parents,reference)
near(out['hp_weapons'],rest['hp_weapons']);near(out['hand'],rest['hand'])
near(out[NAME].inverted()@out['hp_weapons'],native)
assert ordered(pp).index(NAME)<ordered(pp).index('hp_weapons')
again,par=wrap(out,pp,reference);assert par==pp
for angle in [-.9,0,.6]:
 animatedHand=Matrix.Rotation(angle,4,'Z')@hand
 clip=Matrix.Translation(Vector((.2+angle,.1,-.08)))@Matrix.Rotation(angle,4,'X')
 actual=animatedHand@(out['hand'].inverted()@out[NAME])@clip
 near(actual,animatedHand@delta@clip)
assert (rest['hp_weapons']-(hand@native)).translation.length>.01
rig={}
for s in ['l','r']:
 rig['bone_'+s+'_forearm']=Matrix.Identity(4);rig['bone_'+s+'_hand']=Matrix.Translation(Vector((0,1,0)))
row={'bone_l_hand':.6,'bone_l_forearm':.4}
assert clean_row(row,Vector((0,1.2,0)),rig)=={'bone_l_hand':1.}
assert clean_row(row,Vector((0,.7,0)),rig)==row
mixed={'bone_l_hand':.6,'bone_l_forearm':.2,'bone_l_upperarm':.2}
assert clean_row(mixed,Vector((0,1.2,0)),rig)==mixed
print('ATTACHMENT_AND_PALM_MATH_VALIDATED: static offsets survive absolute clip tracks; side weights remain local')
