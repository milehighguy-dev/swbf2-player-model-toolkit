"""Palm-relative corrections on reusable skeleton attachments, not the muzzle."""
from mathutils import Vector
# Native stock hand vs fitted source hand clouds, measured in hand-local metres.
# Source hand/limb vertices and weights remain untouched.
OFFSETS={'goh':(.0206,.04925,-.02526),'goh_large':(.04855,-.03175,.00057),'jka':(.02437,.03186,.03815),'goh_hondo_gl':(.03640,.02645,.01790)}
def correct(world,profile):
 offset=Vector(OFFSETS.get(profile,(0,0,0)));out={n:m.copy() for n,m in world.items()}
 out['hp_weapons'].translation+=out['bone_r_hand'].to_3x3()@offset
 return out
