"""Palm-relative corrections on reusable skeleton attachments, not the muzzle."""
from mathutils import Vector
# Native stock hand vs fitted source hand clouds, measured in hand-local metres.
# Source hand/limb vertices and weights remain untouched.
OFFSETS={'goh_klatooinian':(0.023349971,-0.002155048,0.007561209),'goh':(.0206,.04925,-.02526),'goh_large':(-0.002291508,0.002481547,0.001025524),'jka':(.02437,.03186,.03815),'goh_hondo_gl':(.03640,.02645,.01790)}

OFFSETS['jka_gran']=(-0.04560832679271698, 0.06745456159114838, 0.02142428606748581)

def correct(world,profile):
 offset=Vector(OFFSETS.get(profile,(0,0,0)));out={n:m.copy() for n,m in world.items()}
 out['hp_weapons'].translation+=out['bone_r_hand'].to_3x3()@offset
 return out
