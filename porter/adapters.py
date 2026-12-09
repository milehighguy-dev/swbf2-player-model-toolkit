"""Adapters return source meshes and a real bind skeleton, preserving source weights/UVs."""
import bpy,sys,math,json
from pathlib import Path
from mathutils import Matrix,Vector
from settings import current
def load(item):
 if item.get('blend'):bpy.ops.wm.open_mainfile(filepath=str(item['blend']))
 else:
  from raw_sources import prepare
  prepare(item)
 rig=max((o for o in bpy.data.objects if o.type=='ARMATURE'),key=lambda o:len(o.data.bones))
 for o in bpy.data.objects:
  if o.animation_data:o.animation_data_clear()
 for b in rig.pose.bones:b.matrix_basis.identity()
 for name in item.get('mesh_on',[]):bpy.data.objects[name].hide_render=False
 for name in item.get('mesh_off',[]):bpy.data.objects[name].hide_render=True
 parts=[o for o in bpy.data.objects if o.type=='MESH' and not o.hide_render and any(m.type=='ARMATURE' and m.object==rig for m in o.modifiers)]
 # Weapon props can share the character armature; they are exported separately.
 weapons=[o for o in parts if o.name.lower().startswith(('pst_','rfl_','swd_','wpn_','weapon_'))]
 parts=[o for o in parts if o not in weapons]
 assert parts,(item['key'],'No active highest-detail body surfaces')
 turn=Matrix.Rotation(math.pi,4,'Z') if item['game'] in ['jka','goh'] else Matrix.Identity(4)
 world={b.name:turn@rig.matrix_world@b.matrix_local for b in rig.data.bones}
 parents={b.name:b.parent.name if b.parent else None for b in rig.data.bones}
 for o in parts:
  mat=turn@o.matrix_world
  o.data.transform(mat);o.parent=None;o.matrix_world=Matrix.Identity(4)
  o.modifiers.clear()
 bpy.context.view_layer.update()
 return parts,world,parents,{'blend':item.get('blend'),'source':item.get('source'),'sourceRig':rig.name,'weapons':[o.name for o in weapons]}
