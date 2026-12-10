"""Custom proportions on the stock human hierarchy; no authored motion clips."""
import copy,sys,json
from pathlib import Path
from mathutils import Matrix,Vector
from anatomical_rig import CORE,BANKS,bind as anatomical_bind,fits,serial,unserial,STOCK,BY
from anatomical_rig import sample
from io_scene_swbf_msh.msh_scene_read import read_scene
from io_scene_swbf_msh.msh_model_utilities import model_transform_to_matrix as matrix
from io_scene_swbf_msh.msh_model_utilities import convert_vector_space as cv,convert_rotation_space as cq
from io_scene_swbf_msh.crc import to_crc
PARENTS={n:(m.parent if m.parent in BY and m.parent.startswith(('bone_','root_','eff_','hp_')) else None) for n,m in BY.items() if n.startswith(('bone_','root_','eff_','hp_'))}
PARENTS['hp_weapons_l']='bone_l_hand';NODES=list(PARENTS);LOWBANKS={g:n+'lz' for g,n in BANKS.items()}
from settings import current
D=current().animations
with (D/'humanlz/basepose.msh').open('rb') as f:LOWREF=read_scene(f)
LBY={m.name:m for m in LOWREF.models};LOWNODES=[n for n in LBY if n.startswith(('bone_','hp_'))];LOWPARENTS={n:(LBY[n].parent if LBY[n].parent in LOWNODES else None) for n in LOWNODES};LOWSTOCK={}
def lw(n):
 if n not in LOWSTOCK:LOWSTOCK[n]=(lw(LBY[n].parent) if LBY[n].parent else Matrix.Identity(4))@matrix(LBY[n].transform)
 return LOWSTOCK[n]
for n in LBY:lw(n)
LOWMAP={n:n for n in CORE if n in LOWNODES}
LOWMAP.update(bone_root='bone_pelvis',bone_a_spine='bone_ribcage',bone_b_spine='bone_ribcage')
for s in ['l','r']:
 LOWMAP.update({f'bone_{s}_clavicle':f'bone_{s}_upperarm',f'bone_{s}_hand':f'bone_{s}_forearm',f'bone_{s}_foot':f'bone_{s}_calf',f'bone_{s}_toe':f'bone_{s}_calf'})
assert set(LOWMAP)==set(CORE)
def local(world,n,parents=PARENTS):
 p=parents[n];return world[p].inverted()@world[n] if p else world[n]
def bind(source,inverse,game):
 high,anatomy,report=anatomical_bind(source,inverse,game)
 anchors={'root_a_spine':'bone_a_spine','eff_ribcage':'bone_neck','root_neck':'bone_neck'}
 for s in ['l','r']:
  anchors.update({f'root_{s}_clavicle':f'bone_{s}_clavicle',f'eff_{s}_clavicle':f'bone_{s}_upperarm',f'root_{s}_upperarm':f'bone_{s}_upperarm',f'eff_{s}_forearm':f'bone_{s}_hand',f'root_{s}_hand':f'bone_{s}_hand',f'root_{s}_thigh':f'bone_{s}_thigh',f'eff_{s}_calf':f'bone_{s}_foot',f'root_{s}_foot':f'bone_{s}_foot'})
 for n in NODES:
  if n in high:continue
  m=STOCK[n].copy()
  if n in anchors:m.translation=high[anchors[n]].translation
  else:
   par=next(p for p in CORE if n=='eff_'+p.removeprefix('bone_'))
   m.translation=high[par].translation+(STOCK[n].translation-STOCK[par].translation)
  high[n]=m
 high={n:high[n] for n in NODES};report['motion']='Stock infantry, inherited; no custom animations'
 return high,anatomy,report
def low_bind(high):
 out={}
 for n in LOWNODES:
  m=LOWSTOCK[n].copy()
  if n=='hp_weapons':m=high[n].copy()
  else:m.translation=high[n].translation
  out[n]=m
 return out
def stock_pose(clip,frame,rest,root_scale=None,attachment_offsets=True):
 """Match Zephyr's absolute root/hp tracks and static other translations."""
 from weapon_attachment_parent import wrap,ordered
 parents=dict(PARENTS)
 if attachment_offsets:rest,parents=wrap(rest,parents,STOCK)
 world={}
 for n in ordered(parents):
  m=local(rest,n,parents)
  rows=clip.animation.bone_frames.get(to_crc(n))
  if rows and n in BY:
   ts,qs=rows;ref=BY[n].transform
   rotation=cq(sample(qs,frame,ref.rotation,True));position=m.translation.copy()
   if n in ['bone_root','hp_weapons']:position=cv(sample(ts,frame,ref.translation))
   if n=='bone_root' and root_scale is not None:position=cv(sample(ts,frame,ref.translation))*root_scale
   m=rotation.to_matrix().to_4x4();m.translation=position
  p=parents[n];world[n]=(world[p] if p else Matrix.Identity(4))@m
 return world
