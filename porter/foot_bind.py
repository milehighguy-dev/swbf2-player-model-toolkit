"""Shared ankle bind correction; meshes and stock motion clips stay unchanged."""
import math,json
from settings import current
from pathlib import Path
from mathutils import Vector,Quaternion,Matrix
from stock_compat import stock_pose,LOWNODES,LOWPARENTS,LBY,local,sample
from io_scene_swbf_msh.msh_scene_read import read_scene
from io_scene_swbf_msh.crc import to_crc
from io_scene_swbf_msh.msh_model_utilities import convert_vector_space as cv,convert_rotation_space as cq
# Measured from the long support faces, viewed in each foot's own side plane.
# JKA additionally needs a measured full-plane correction: a side projection
# hid its 25-degree roll and falsely suggested that its soles were level.
CORRECTIONS={'goh':-7.5,'swbh':5.1,'jka':0.0}
JKA_SUPPORT_NORMALS={
 'l':(-0.1197394461,0.8972287509,0.4249529094),
 'r':(-0.1170432740,0.8963086279,-0.4275901094),
}
PROFILE_SUPPORT=json.loads((Path(__file__).parent/'foot_support_profiles.json').read_text()) if (Path(__file__).parent/'foot_support_profiles.json').exists() else {}
def correct(rest,game,profile=None):
 if CORRECTIONS[game]==0 and game!='jka':return {n:m.copy() for n,m in rest.items()}
 path=current().animations/'human_0/human_rifle_stand_idle_emote_full.msh'
 with path.open('rb') as f:clip=read_scene(f)
 pose=stock_pose(clip,0,rest);out={n:m.copy() for n,m in rest.items()}
 for side in ['l','r']:
  foot=f'bone_{side}_foot';forward=pose[f'bone_{side}_toe'].translation-pose[foot].translation;forward.z=0;forward.normalize();axis=forward.cross(Vector((0,0,1))).normalized();rotation=Quaternion(axis,math.radians(CORRECTIONS[game])).to_matrix().to_4x4()
  if game=='jka' or profile in PROFILE_SUPPORT:
   normal=Vector(PROFILE_SUPPORT[profile]['support'][side]['normal'] if profile in PROFILE_SUPPORT else JKA_SUPPORT_NORMALS[side]).normalized();worldnormal=forward*normal.x+Vector((0,0,1))*normal.y+axis*normal.z
   rotation=worldnormal.rotation_difference(Vector((0,0,1))).to_matrix().to_4x4()
  for n in [foot,f'bone_{side}_toe']:
   # Stock clip rotations override these bind rotations. Adjust the inverse
   # bind around the ankle rather than rotating or reshaping the boot mesh.
   q=rest[n].to_quaternion().to_matrix().to_4x4()@pose[n].to_quaternion().to_matrix().to_4x4().inverted()@rotation.inverted()@pose[n].to_quaternion().to_matrix().to_4x4();q.translation=rest[n].translation;out[n]=q
 return out

def low_fit(high,low,game,profile=None):
 """Align the generated calf-bound LOD boots with the full-detail foot pose.

 humanlz has no ankle tracks. This adjusts only its generated boot bind pose,
 retaining source topology, UVs and the original high-detail meshes.
 """
 out={}
 root=current().animations
 with (root/'human_0/human_rifle_stand_idle_emote_full.msh').open('rb') as f:hc=read_scene(f)
 with (root/'humanlz/humanlz_rifle_stand_idle_emote.msh').open('rb') as f:lc=read_scene(f)
 hp=stock_pose(hc,0,high,1.0);lp={}
 for n in LOWNODES:
  m=local(low,n,LOWPARENTS);rows=lc.animation.bone_frames.get(to_crc(n))
  if rows:
   ts,qs=rows;ref=LBY[n].transform;q=cq(sample(qs,0,ref.rotation,True));t=cv(sample(ts,0,ref.translation));t=(m.translation+t-cv(ref.translation)) if LOWPARENTS[n] else t;m=q.to_matrix().to_4x4();m.translation=t
  p=LOWPARENTS[n];lp[n]=(lp[p] if p else Matrix.Identity(4))@m
 for side in ['l','r']:
  calf=f'bone_{side}_calf';inv=(lp[calf]@low[calf].inverted()).inverted()
  for part in ['foot','toe']:
   n=f'bone_{side}_{part}';out[n]=inv@hp[n]@high[n].inverted()
 from wrist_bind import PROFILES as WRIST_PROFILES
 if profile in WRIST_PROFILES:
  for side in ['l','r']:
   fore=f'bone_{side}_forearm';hand=f'bone_{side}_hand'
   out[hand]=(lp[fore]@low[fore].inverted()).inverted()@hp[hand]@high[hand].inverted()
 return out
