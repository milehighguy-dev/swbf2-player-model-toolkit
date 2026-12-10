"""Export skeleton-only banks using the stock Wookiee custom-skeleton method."""
import sys,json,copy
from pathlib import Path
from mathutils import Matrix
W=Path(__file__).resolve().parent;R=W.parent;sys.path[:0]=[str(R),str(W)]
from settings import current
CFG=current();CFG.add_dependencies()
from stock_compat import NODES,CORE,PARENTS,LOWNODES,LOWPARENTS,unserial,local,STOCK,LOWSTOCK
from weapon_attachment_parent import wrap,ordered
from io_scene_swbf_msh.msh_model import *
from io_scene_swbf_msh.msh_scene import Scene
from io_scene_swbf_msh.msh_scene_save import save_scene
from io_scene_swbf_msh.msh_model_utilities import convert_vector_space as cv,convert_rotation_space as cq,inject_dummy_data
from io_scene_swbf_msh.crc import to_crc
from profiles import profile_key
O=CFG.output;banks=[]
active=sorted({profile_key(i) for i in CFG.roster()})
for key in active:
 p=O/'skeletons'/(key+'.json')
 profile=json.loads(p.read_text())
 for low in [False,True]:
  bank=profile['lowBank' if low else 'bank'];rest=unserial(profile['lowWorld' if low else 'world']);parents=LOWPARENTS if low else PARENTS;rest,parents=wrap(rest,parents,LOWSTOCK if low else STOCK);nodes=ordered(parents);folder=O/'skeleton_banks'/bank;folder.mkdir(parents=True,exist_ok=True)
  models=[Model(name='DummyRoot')];inject_dummy_data(models[0]);animation=Animation(framerate=30,end_index=1)
  animation.bone_frames[to_crc('DummyRoot')]=([TranslationFrame(i,cv(Matrix.Identity(4).translation)) for i in range(2)],[RotationFrame(i,cq(Matrix.Identity(4).to_quaternion())) for i in range(2)])
  for n in nodes:
   m=local(rest,n,parents);models.append(Model(name=n,parent=parents[n] or 'DummyRoot',model_type=ModelType.BONE if n.startswith('bone_') else ModelType.NULL,transform=ModelTransform(cv(m.translation),cq(m.to_quaternion()))))
   if n.startswith(('bone_','hp_')):animation.bone_frames[to_crc(n)]=([TranslationFrame(i,cv(m.translation)) for i in range(2)],[RotationFrame(i,cq(m.to_quaternion())) for i in range(2)])
  sc=Scene(name=bank,models=models,animation=animation)
  with (folder/'basepose.msh').open('wb') as f:save_scene(f,copy.deepcopy(sc))
  banks.append(bank);print('SKELETON_ONLY',bank,len(animation.bone_frames),flush=True)
(O/'animation_report.json').write_text(json.dumps(dict(banks=banks,clips=[],customMotionClips=0,mode='Skeleton-only; default infantry motion inherited',specialquathack=True,reference='Stock wookie/munge.bat'),indent=2))
