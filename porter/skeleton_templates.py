"""Save standalone, reusable Blender skeleton templates for the four game families."""
import bpy,sys,json
from pathlib import Path
W=Path(__file__).resolve().parent;R=W.parent;sys.path[:0]=[str(R),str(W)]
from settings import current
CFG=current();CFG.add_dependencies()
from stock_compat import NODES,CORE,PARENTS,unserial,STOCK
from weapon_attachment_parent import wrap,ordered
from profiles import profile_key
O=CFG.output/'skeletons'
for key in sorted({profile_key(i) for i in CFG.roster()}):
 p=O/(key+'.json')
 profile=json.loads(p.read_text());rest=unserial(profile['world']);rest,parents=wrap(rest,PARENTS,STOCK);nodes=ordered(parents);bpy.ops.wm.read_factory_settings(use_empty=True)
 arm=bpy.data.armatures.new(profile['bank']+'_AnatomicalSkeleton');rig=bpy.data.objects.new(profile['game'].upper()+'_PortSkeleton',arm);bpy.context.scene.collection.objects.link(rig);bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
 for n in nodes:
  b=arm.edit_bones.new(n);b.length=.07;b.matrix=rest[n];b.align_roll(rest[n].to_3x3().col[2]);b.use_deform=n in CORE
  if parents[n]:b.parent=arm.edit_bones[parents[n]]
 bpy.ops.object.mode_set(mode='OBJECT');rig.show_in_front=True;arm.display_type='OCTAHEDRAL';rig['PORT_bank']=profile['bank'];rig['PORT_bind']=json.dumps(profile['world']);rig['SourceProportions']=True;bpy.context.scene['Instructions']='Source proportions on the stock human root/effector hierarchy. Default infantry animations are inherited; no custom motion clips.'
 for screen in bpy.data.screens:
  for area in screen.areas:
   if area.type=='VIEW_3D':area.spaces.active.region_3d.view_distance=3;area.spaces.active.region_3d.view_location=(0,0,1)
 bpy.ops.wm.save_as_mainfile(filepath=str(O/(key+'_PortSkeleton.blend')))
 print('SKELETON_TEMPLATE',profile['game'],flush=True)
