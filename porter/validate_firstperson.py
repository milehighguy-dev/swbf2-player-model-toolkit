"""Validate complete-arm source geometry against its accepted third-person input."""
import sys,json,math,hashlib
from pathlib import Path
W=Path(__file__).resolve().parent;sys.path[:0]=[str(W.parent),str(W)]
from settings import current
CFG=current();CFG.add_dependencies();O=CFG.output
from scene_io import read
p=O/'firstperson_manifest.json';manifest=json.loads(p.read_text());checked=[]
for item in CFG.roster():
 if not item.get('first_person_profile'):continue
 key=item['key'];entry=manifest['characters'][key]
 source=O/'msh'/entry['sourceModel'];assert hashlib.sha256(source.read_bytes()).hexdigest()==entry['sourceSHA256'],(key,'Third-person source changed; regenerate first-person arms')
 scene=read(O/'msh'/(entry['model']+'.msh'));names=[m.name for m in scene.models]
 assert len(names)==len(set(names)) and len(names)==8,(key,names)
 assert entry['stockSkinnedCompleteArms']
 assert all(entry['arms'][s]['introducedWristBoundaryEdges']==0 and entry['arms'][s]['noWristCut'] for s in ['l','r'])
 allowed={f'bone_{s}_{p}' for s in ['l','r'] for p in ['forearm','wrist']}
 for model in scene.models:
  for g in model.geometry or []:
   assert len(g.positions)==len(g.normals)==len(g.texcoords)==len(g.weights)
   for pos,norm in zip(g.positions,g.normals):
    assert all(math.isfinite(v) for v in [*pos,*norm]) and abs(norm.length-1)<.001
   for row in g.weights:
    assert 1<=len(row)<=2 and abs(sum(w.weight for w in row)-1)<.00001
    assert all(scene.models[w.bone].name in allowed for w in row)
    assert len({scene.models[w.bone].name.split('_')[1] for w in row})==1,'Weight row crosses left/right arms'
   assert all(len(t)==3 and all(0<=i<len(g.positions) for i in t) for t in g.triangles)
   assert (O/'msh'/scene.materials[g.material_name].texture0).is_file()
 checked.append(key)
assert checked
manifest['validated']=True;manifest['validatedCharacters']=checked;p.write_text(json.dumps(manifest,indent=2))
print('COMPLETE_FIRSTPERSON_ARMS_VALIDATED',checked)
