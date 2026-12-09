"""Adapters return source meshes and a real bind skeleton, preserving source weights/UVs."""
import bpy,sys,math,json
from pathlib import Path
from mathutils import Matrix,Vector
from settings import current
from source_lods import level_from_metadata,choose,jka_high_peer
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
 candidates=[o for o in bpy.data.objects if o.type=='MESH' and any(m.type=='ARMATURE' and m.object==rig for m in o.modifiers)]
 # Weapon props can share the character armature; they are exported separately.
 weapons=[o for o in candidates if o.name.lower().startswith(('pst_','rfl_','swd_','wpn_','weapon_'))]
 records=[]
 for ob in candidates:
  parents=[];parent=ob.parent
  while parent:parents.append(parent.name);parent=parent.parent
  g2=getattr(ob,'g2_prop',None);surface=getattr(g2,'name',None)
  raw=ob.get('g2_prop',{})
  if not surface:surface=raw.get('name') if hasattr(raw,'get') else None
  level=level_from_metadata(item['game'],ob.name,ob,parent_names=parents,surface_name=surface)
  enabled=bool(ob.get('PORT_export_enabled',True)) and not ob.get('collision_candidate',False) and ob not in weapons and ob.name not in item.get('mesh_off',[])
  if g2 and (g2.off or g2.tag):enabled=False
  if hasattr(raw,'get') and (raw.get('off') or raw.get('tag')):enabled=False
  explicitly_named=any(ob.name in names for names in item.get('source_lod_meshes',{}).values())
  if item['game']=='jka':
   if (surface or ob.name).startswith('*'):enabled=False
   # Older reviewed blends can retain the native hierarchy while losing the
   # importer's RNA surface flags. Their visible LOD0 counterpart identifies
   # which skin variant was selected; do not resurrect hidden caps/variants.
   if level is not None and level>0 and 'PORT_export_enabled' not in ob and not explicitly_named:
    peer=bpy.data.objects.get(jka_high_peer(ob.name,level))
    if not peer or peer.hide_render or peer.name in item.get('mesh_off',[]):enabled=False
  if level==0 and ob.hide_render and not ob.get('PORT_export_enabled',False) and not explicitly_named:enabled=False
  # Unlabelled hidden objects are variants, not automatic source LODs.
  ob.data.calc_loop_triangles();records.append(dict(name=ob.name,level=level,enabled=enabled,visible=not ob.hide_render,triangles=len(ob.data.loop_triangles)))
 highnames,lownames,lodreport=choose(records,item);parts=[bpy.data.objects[n] for n in highnames];lowparts=[bpy.data.objects[n] for n in lownames]
 # Fresh imports can leave child matrix_world values unevaluated. Snapshot the
 # entire hierarchy before detaching anything, including parented mesh parts.
 bpy.context.view_layer.update()
 turn=Matrix.Rotation(math.pi,4,'Z') if item['game'] in ['jka','goh'] else Matrix.Identity(4)
 world={b.name:turn@rig.matrix_world@b.matrix_local for b in rig.data.bones}
 parents={b.name:b.parent.name if b.parent else None for b in rig.data.bones}
 objects=list(dict.fromkeys(parts+lowparts));transforms={o:turn@o.matrix_world.copy() for o in objects}
 for o in objects:
  mat=transforms[o]
  o.data.transform(mat);o.parent=None;o.matrix_world=Matrix.Identity(4)
  o.modifiers.clear()
 bpy.context.view_layer.update()
 return parts,lowparts,world,parents,{'blend':item.get('blend'),'source':item.get('source'),'sourceRig':rig.name,'weapons':[o.name for o in weapons],'lod':lodreport}
