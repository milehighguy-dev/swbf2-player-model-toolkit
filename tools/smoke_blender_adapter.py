"""Asset-free Blender integration smoke test. Run in a fresh background Blender.

blender -b --factory-startup --python-exit-code 1 --python tools/smoke_blender_adapter.py
"""
import sys,types,tempfile
from pathlib import Path
import bpy
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'porter')]
from adapters import load

def build(item):
 bpy.ops.wm.read_factory_settings(use_empty=True)
 scene=bpy.context.scene;root=bpy.data.objects.new('scene_root',None);scene.collection.objects.link(root);root.scale=(.03,)*3
 arm=bpy.data.armatures.new('Source');rig=bpy.data.objects.new('Source',arm);scene.collection.objects.link(rig);rig.parent=root
 bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT');bone=arm.edit_bones.new('pelvis');bone.head=(0,0,0);bone.tail=(0,0,10);bpy.ops.object.mode_set(mode='OBJECT')
 for level in [0,1]:
  group=bpy.data.objects.new('model_root_'+str(level),None);scene.collection.objects.link(group);group.parent=root
  for label in ['body','hidden_variant','*tag']:
   mesh=bpy.data.meshes.new(label);mesh.from_pydata([(0,0,0),(10,0,0),(10,0,20),(0,0,20)],[],[(0,1,2,3)] if level==0 else [(0,1,2)])
   ob=bpy.data.objects.new(label+'_'+str(level),mesh);scene.collection.objects.link(ob);ob.parent=group
   ob.vertex_groups.new(name='pelvis').add(list(range(4)),1,'REPLACE');modifier=ob.modifiers.new('Source','ARMATURE');modifier.object=rig
   ob.hide_render=level>0 or label=='hidden_variant'
 # Leave child world matrices pending, as with a fresh GLM import.

def check(item):
 high,low,world,parents,report=load(item)
 assert [o.name for o in high]==['body_0'],[o.name for o in high]
 assert [o.name for o in low]==['body_1'],[o.name for o in low]
 assert report['lod']['sourceTriangles']==1 and report['lod']['highTriangles']==2
 for ob in high+low:
  assert abs(max(v.co.z for v in ob.data.vertices)-.6)<1e-6,'Source hierarchy scale was not applied'
  assert abs(max(abs(v.co.x) for v in ob.data.vertices)-.3)<1e-6
 assert abs((world['pelvis'].to_scale()).x-.03)<1e-6

sys.modules['raw_sources']=types.SimpleNamespace(prepare=build)
check(dict(game='jka',source='synthetic'))
with tempfile.TemporaryDirectory() as directory:
 build({});path=Path(directory)/'source.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path));check(dict(game='jka',blend=str(path)))
print('BLENDER_ADAPTER_LODS_VALIDATED: raw hierarchy evaluation, prepared variants, tag exclusion, high/low scale')
