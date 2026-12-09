"""Check the exported source assets and original-weight remapping invariants."""
import sys,json,math
from pathlib import Path
W=Path(__file__).resolve().parent;sys.path[:0]=[str(W.parent),str(W)]
from settings import current
CFG=current();CFG.add_dependencies();O=CFG.output
from io_scene_swbf_msh.msh_scene_read import read_scene
from stock_compat import CORE,LOWNODES
report={};conversions=json.loads((O/'conversion_report.json').read_text())
for item in CFG.roster():
 for low in [False,True]:
  name=CFG.prefix+'_inf_'+item['key']+('_low1' if low else '')
  with (O/'msh'/(name+'.msh')).open('rb') as f:sc=read_scene(f)
  names=[m.name for m in sc.models];assert len(names)==len(set(names))
  required={n for n in LOWNODES if n.startswith('bone_')} if low else set(CORE)
  assert required<=set(names) and len(required)<=23
  count=0;triangles=0
  for m in sc.models:
   for g in m.geometry or []:
    assert len(g.positions)==len(g.normals)==len(g.texcoords)==len(g.weights)
    for p in g.positions:assert all(math.isfinite(x) for x in p)
    for row in g.weights:
     row=[w for w in row if w.weight>1e-6];assert 1<=len(row)<=3
     assert abs(sum(w.weight for w in row)-1)<.00001
     assert all(sc.models[w.bone].name in required for w in row)
    for tri in g.triangles:assert len(tri)==3 and all(0<=i<len(g.positions) for i in tri)
    material=sc.materials[g.material_name];assert (O/'msh'/material.texture0).is_file()
    if not m.hidden:count+=len(g.positions);triangles+=len(g.triangles)
  assert count and triangles
  report[name]=dict(vertices=count,triangles=triangles,maximumInfluences=3,allBonesAndTexturesResolved=True)
  conversion=conversions[item['key']];assert triangles==conversion['lowTriangles' if low else 'highTriangles']
  if low:
   lod=conversion['source']['lod'];report[name]['lod']=lod
   if lod['mode']=='source':assert triangles==lod['sourceTriangles']<lod['highTriangles'],'Authored LOD triangle count changed'
banks=json.loads((O/'animation_report.json').read_text());assert banks['customMotionClips']==0
for bank in banks['banks']:
 folder=O/'skeleton_banks'/bank;assert [p.name for p in folder.glob('*.msh')]==['basepose.msh']
 with (folder/'basepose.msh').open('rb') as f:sc=read_scene(f)
 for ts,qs in sc.animation.bone_frames.values():
  assert {x.index for x in ts+qs}=={0,1}
  assert (ts[0].translation-ts[-1].translation).length<1e-8 and abs(qs[0].rotation.dot(qs[-1].rotation))>.999999
(O/'source_validation.json').write_text(json.dumps(dict(validated=True,models=report,skeletonOnlyBanks=True,customMotionClips=0),indent=2));print('SOURCE_ASSETS_VALIDATED',len(report),'models')
