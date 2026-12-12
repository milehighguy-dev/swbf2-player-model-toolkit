"""Bundled, reusable native rigs; select by anatomy, never character names."""
from pathlib import Path, PurePosixPath
import copy, hashlib, json, shutil
import numpy as np
from .rig import CORE, GROUND_PARENT
from .model import normalized
from .msh import read

ANATOMY_TOLERANCE = .00002
MOTION_TOLERANCE = .002

def library_root():
 return Path(__file__).resolve().parents[1]/'resources/rig_families'

def read_manifest(root=None):
 root=Path(root) if root else library_root()
 path=root/'manifest.json'
 data=json.loads(path.read_text(encoding='utf-8')) if path.is_file() else dict(families=[],files={})
 from .naming import asset_name
 names=set()
 for entry in data['families']:
  name=entry['name']
  if name!=asset_name(name,29) or not name.startswith('bf2_') or name in names or entry['descriptor']!=name+'.json':raise ValueError('Invalid skeleton family descriptor or name')
  names.add(name)
 return root,data

def verify(root=None):
 root,data=read_manifest(root)
 if not data['families']:raise ValueError('Bundled skeleton families are missing')
 for name,item in data['files'].items():
  key=PurePosixPath(name)
  if key.is_absolute() or '..' in key.parts or ':' in name or '\\' in name:raise ValueError('Invalid skeleton family path')
  p=root/name
  if not p.is_file() or p.stat().st_size!=item['bytes'] or hashlib.sha256(p.read_bytes()).hexdigest()!=item['sha256']:raise ValueError('Bundled skeleton family is missing or damaged: '+name)
 return dict(families=len(data['families']),files=len(data['files']))

def signature(rest):
 origin=rest['bone_pelvis'][:3,3]
 return {n:(rest[n][:3,3]-origin).tolist() for n in CORE}

def signature_error(a,b):
 if set(a)!=set(b):return float('inf')
 return max(float(np.linalg.norm(np.asarray(a[n])-b[n])) for n in a)

def skin_matrices(rig,rest,low=False,clip=None,frame=0):
 pose=rig.pose(rest,low,clip,frame)
 return {n:pose[n]@np.linalg.inv(rest[n]) for n in rest if n in pose},pose

def blended(rows,matrices):
 result=np.zeros((len(rows),4,4))
 for n in {n for row in rows for n in row}:
  ids=np.array([i for i,row in enumerate(rows) if n in row])
  weights=np.array([rows[i][n] for i in ids])
  result[ids]+=weights[:,None,None]*matrices[n]
 return result

def posed(points,matrices):
 return np.einsum('nij,nj->ni',matrices[:,:3,:3],points)+matrices[:,:3,3]

def rebase(rig,meshes,old,new,low=False):
 """Transport complete weighted surfaces, preserving their neutral appearance."""
 oldskin,_=skin_matrices(rig,old,low);newskin,_=skin_matrices(rig,new,low)
 result=[]
 for mesh in meshes:
  out=copy.deepcopy(mesh);a=blended(mesh.weights,oldskin);b=blended(mesh.weights,newskin)
  if np.any(np.linalg.cond(b[:,:3,:3])>1e8):raise ValueError('Shared rig has a singular skin transform')
  correction=np.linalg.solve(b,a)
  out.positions=posed(mesh.positions,correction)
  out.normals=normalized(np.einsum('nji,nj->ni',np.linalg.inv(correction[:,:3,:3]),mesh.normals))
  result.append(out)
 return result

def motion_cases(rig,low):
 yield None,0
 folders=[rig.root/'humanlz'] if low else [rig.root/f'human_{i}' for i in range(5)]
 for tokens in [('rifle','stand','runforward'),('rifle','crouch','idle'),('pistol','standalert','idle'),('bazooka','stand','idle')]:
  paths=sorted((p for d in folders for p in d.glob('*.msh') if all(t in p.stem for t in tokens)),key=lambda p:(not p.stem.endswith('_full'),p.name))
  if not paths:continue
  clip=read(paths[0]);last=max((f for ts,qs in clip.animation.values() for f,_ in ts+qs),default=0)
  yield clip,last//2

def compatibility_error(rig,before,after,old,new,low=False):
 maximum=0.
 for clip,frame in motion_cases(rig,low):
  a,ap=skin_matrices(rig,old,low,clip,frame);b,bp=skin_matrices(rig,new,low,clip,frame)
  for hp in ('hp_weapons','hp_weapons_l'):
   if hp in ap and hp in bp:
    if np.max(np.abs(ap[hp][:3,:3]-bp[hp][:3,:3]))>1e-4:return float('inf')
    maximum=max(maximum,float(np.linalg.norm(ap[hp][:3,3]-bp[hp][:3,3])))
  for source,target in zip(before,after):
   pa=posed(source.positions,blended(source.weights,a));pb=posed(target.positions,blended(target.weights,b))
   maximum=max(maximum,float(np.linalg.norm(pa-pb,axis=1).max(initial=0)))
  if maximum>MOTION_TOLERANCE:return maximum
 return maximum

def select(rig,game,profile,height,high,low,meshes,lowmeshes,root=None,requested=None):
 root,manifest=read_manifest(root);sig=signature(high);rejected=[]
 for entry in manifest['families']:
  if requested and entry['name']!=requested:continue
  if entry['game']!=game or entry['profile']!=profile or entry['height']!=height:continue
  data=json.loads((root/entry['descriptor']).read_text(encoding='utf-8'))
  distance=signature_error(sig,data['signature'])
  if distance>ANATOMY_TOLERANCE:continue
  target={n:np.asarray(m,float) for n,m in data['high'].items()};targetlow={n:np.asarray(m,float) for n,m in data['low'].items()}
  if set(target)!=set(high) or set(targetlow)!=set(low):continue
  hm=rebase(rig,meshes,high,target);lm=rebase(rig,lowmeshes,low,targetlow,True)
  error=max(compatibility_error(rig,meshes,hm,high,target),compatibility_error(rig,lowmeshes,lm,low,targetlow,True))
  if error>MOTION_TOLERANCE:
   rejected.append(entry['name']);continue
  report=dict(mode='bundled',family=entry['name'],anatomyErrorMeters=distance,maximumMotionDifferenceMeters=error,sourceProportionsPreserved=True)
  return target,targetlow,hm,lm,entry,report
 return high,low,meshes,lowmeshes,None,dict(mode='custom',reason='No compatible bundled family for this rig, height and attachment calibration',incompatibleCalibrations=rejected)

def copy_family(entry,output,root=None):
 root=Path(root) if root else library_root();output=Path(output)
 for bank in (entry['name'],entry['name']+'lz'):
  folder=output/'skeleton_banks'/bank;folder.mkdir(parents=True,exist_ok=True)
  shutil.copy2(root/bank/'basepose.msh',folder/'basepose.msh')
  compiled=output/'precompiled_skeletons';compiled.mkdir(exist_ok=True)
  shutil.copy2(root/(bank+'.zafbin'),compiled/(bank+'.zafbin'))

def snapshot(entry,high,low,signature_data):
 return dict(signature=signature_data,high={n:m.tolist() for n,m in high.items()},low={n:m.tolist() for n,m in low.items()})
