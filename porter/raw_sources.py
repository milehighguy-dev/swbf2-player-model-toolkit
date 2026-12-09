"""Optional uncached imports. A roster row may use source instead of a reviewed blend.
SWBH: source=BIN, optional aset. JKA: source=GLM, asset_root, skin.
GOH: source=exported FBX, material_profiles=JSON, optional asset_inventory=JSON.
External import libraries are configured in the toolkit config.
"""
import bpy,sys,json,re,struct,inspect,textwrap
from pathlib import Path
from settings import current
def prepare(item):
 bpy.ops.wm.read_factory_settings(use_empty=True);game=item['game'];source=Path(item['source']);assert source.exists(),source
 if game=='swbh':
  cfg=current();cfg.add_dependencies();data=cfg.swbh_data
  if not data:raise ValueError('Set swbh_data to the extracted Bounty Hunter data root')
  from swbh_character_rig import build
  from swbh_animation_refs import discover
  if item.get('aset'):
   from swbh_animation_refs import resolve_path
   aset=Path(item['aset']);entries={}
   def read_aset(p,seen=()):
    assert p not in seen
    for line in p.read_text(errors='replace').splitlines():
     inc=re.match(r'\s*#include\s+"([^"]+)"',line)
     if inc:read_aset(p.parent/inc[1].lower(),seen+(p,))
     m=re.match(r'\s*(\w+)\s*:\s*(\S+\.abin)',line,re.I)
     if m:entries[m[1].lower()]=resolve_path(data,m[2])
   read_aset(aset);assert 'base' in entries;refs=dict(aset=aset,base=entries['base'],entries=entries,clips=[])
  else:refs=discover(source)
  result=build(source,animation_refs=refs);raw=source.read_bytes()
  for ob in bpy.data.objects:
   if ob.type!='MESH':continue
   at=ob.get('descriptor_offset')
   if at:
    at=int(at,16) if isinstance(at,str) else int(at);flag=struct.unpack_from('<I',raw,at+8)[0]
    if flag in [0x01004040,0x02004040]:ob.hide_render=True;ob.hide_set(True)
 elif game=='jka':
  current().add_dependencies();import jediacademy
  jediacademy.register()
  from jediacademy import JAG2Scene,JAG2GLA,JAG2Constants,JAG2GLM
  # Blender 5.2: validate source polygons before assigning loop UVs; hidden caps
  # can crash the API that sets custom vertex normals on lower-detail surfaces.
  method=textwrap.dedent(inspect.getsource(JAG2GLM.MdxmSurface.saveToBlender))
  method=method.replace('mesh.normals_split_custom_set_from_vertices([v.normal for v in self.vertices])','if lodLevel==0 and not surfaceData.flags and mesh.polygons: mesh.normals_split_custom_set_from_vertices([v.normal for v in self.vertices])')
  method=method.replace('material = data.materialManager.getMaterial(name, surfaceData.shader)','mesh.validate()\n    material = data.materialManager.getMaterial(name, surfaceData.shader)')
  a=method.index('    flat_uvs = []');b=method.index('    uv_layer = ',a);method=method[:a]+'    flat_uvs = [c for lp in mesh.loops for c in (self.vertices[lp.vertex_index].uv[0],1-self.vertices[lp.vertex_index].uv[1])]\n\n'+method[b:];scope=dict(vars(JAG2GLM));exec(method,scope);JAG2GLM.MdxmSurface.saveToBlender=scope['saveToBlender']
  root=Path(item['asset_root']);rel=source.relative_to(root).with_suffix('').as_posix();skin=item.get('skin','default');skinrel=rel+'_'+skin;scene=JAG2Scene.Scene(str(root));ok,msg=scene.loadFromGLM(rel);assert ok,msg;gla=scene.getRequestedGLA();ok,msg=scene.loadFromGLA(gla,JAG2GLA.AnimationLoadMode.RANGE,0,1);assert ok,msg;ok,msg=scene.saveToBlender(.03,skinrel,False,True,JAG2Constants.SkeletonFixes.NONE);assert ok,msg
  skinmap={}
  for line in (root/(skinrel+'.skin')).read_text().splitlines():
   if ',' in line:
    a,b=line.split(',',1);skinmap[a.strip().lower()]=b.strip()
  for ob in bpy.data.objects:
   if ob.type!='MESH':continue
   name=ob.g2_prop.name.lower();shader=skinmap.get(name,ob.g2_prop.shader);off=ob.g2_prop.off or ob.g2_prop.tag or name.startswith('*') or not ob.name.endswith('_0') or shader.lower() in ['*off','[nomaterial]','nodraw'] or name in item.get('surfOff',[])
   ob.hide_render=off;ob.hide_set(off)
   if off:continue
   stem=Path(shader).with_suffix('');choices=[root/shader]+[root/(stem.as_posix()+ext) for ext in ['.png','.jpg','.tga']];path=next((p for p in choices if p.is_file()),None)
   if not path:raise ValueError(('Shader needs an explicit diffuse texture override',shader,ob.name))
   mat=bpy.data.materials.new(shader);mat.use_nodes=True;tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(path),check_existing=True);mat.node_tree.links.new(tex.outputs['Color'],mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color']);ob.data.materials.clear();ob.data.materials.append(mat)
 elif game=='goh':
  bpy.ops.import_scene.fbx(filepath=str(source),global_scale=float(item.get('fbx_scale',100)),use_anim=False,ignore_leaf_bones=False,automatic_bone_orientation=False)
  profiles=json.loads(Path(item['material_profiles']).read_text());active=None
  if item.get('asset_inventory'):
   inv=json.loads(Path(item['asset_inventory']).read_text());active={r['object'] for r in inv['renderers'] if r['effectiveActive'] and r['enabled']}
  for ob in bpy.data.objects:
   if ob.type!='MESH':continue
   off='shadow' in ob.name.lower() or ob.name.lower().startswith('pilf') or (active is not None and ob.name not in active);ob.hide_render=off;ob.hide_set(off)
   if off:continue
   for slot in ob.material_slots:
    name=re.sub(r'\.\d{3}$','',slot.material.name);profile=profiles[name];path=Path(item.get('texture_root',source.parent))/(profile['mainTexture']+'.png');assert path.exists(),path
    mat=bpy.data.materials.new('Source_'+name);mat.use_nodes=True;tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(path),check_existing=True);mat.node_tree.links.new(tex.outputs['Color'],mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color']);slot.material=mat
 else:raise ValueError(('Unsupported source game',game))
