"""Fit source hands to native stock hand geometry, without weapon landmarks."""
import sys,struct,json,math
from pathlib import Path
import numpy as np
from mathutils import Matrix,Vector,Quaternion
from settings import current
from ucfb import fields,resources,unpack
from io_scene_swbf_msh.msh_model_utilities import convert_vector_space as cv

def unique(points,spacing=.002):
 arr=np.asarray(points,dtype=float);_,ids=np.unique(np.round(arr/spacing),axis=0,return_index=True);return arr[np.sort(ids)]

class StockHands:
 def fit_bound(self,key,side,sourcePoints,sourceWrist,targetWrist,sourceHandFrame,sourceArmAxis,targetArmAxis):
  """Apply a fixed source-bind to FPM-bind basis conversion, without fitting."""
  frames=json.loads(Path(__file__).with_name('fpm_anatomical_reference.json').read_text())
  profile=frames['characters'][key];basis=profile.get('sides',frames['default'])[side]['rotation'];reference=Matrix(basis).to_quaternion()
  # This TP inverse-bind correction was applied after its rest mesh was posed.
  # Recover that mesh's bind frame before transferring it to the FPM basis.
  correctionProfile=profile.get('meshBindCorrectionProfile')
  if correctionProfile:
   sourceCorrections=json.loads(Path(__file__).with_name('wrist_bind_profiles.json').read_text());sourceHandFrame=sourceHandFrame@Matrix(sourceCorrections[correctionProfile]['sides'][side]['rotation']).to_4x4()
  prior=targetWrist.to_quaternion()@reference@sourceHandFrame.to_quaternion().inverted()
  X=unique([p-sourceWrist for p in sourcePoints]);Y=np.array([targetWrist.to_3x3()@Vector(p) for p in self.points[side]])
  mx=Vector(X.mean(0));my=Vector(Y.mean(0))
  baseScale=profile['uniformScale'][side]
  rot=prior.to_matrix();H=(rot*baseScale).to_4x4();H.translation=targetWrist.translation-H.to_3x3()@sourceWrist
  align=(rot@sourceArmAxis).dot(targetArmAxis);posed=baseScale*(X@np.array(rot).T);dist=np.sum((posed[:,None,:]-Y[None,:,:])**2,axis=2)
  # A GOH wrist may be bent in its source bind; the forearm direction is not
  # the hand's forward axis. Validate its basis and palm separately.
  reconstructed=targetWrist.to_3x3().inverted()@rot@sourceHandFrame.to_3x3();error=max(abs(reconstructed[i][j]-basis[i][j]) for i in range(3) for j in range(3));assert error<.00001
  return H,rot,dict(method='Deterministic source hand inverse bind, fixed TP-to-FPM basis, target wrist bind',semanticOrientationConstraint=True,sourceSide=side,targetSide=side,armsSwapped=False,geometryChoosesRotation=False,sourceMeshBindCorrection=correctionProfile,referenceRotationDeviationDegrees=0,bindBasisError=error,uniformScale=baseScale,surfaceRMSEMeters=float(np.sqrt(np.mean(np.min(dist,axis=1)))),armAxisDot=float(align),weaponLandmarksUsed=False)

 def __init__(self):
  game=current().fpm_reference()['game_data']
  self.path=game/'data/_LVL_PC/FPM/all/alltroop.lvl';self.parts={};self.points={};self.normals={}
  model=next(b for t,b in resources(unpack(self.path.read_bytes())) if t==b'modl' and dict(fields(b))[b'NAME']==b'all_1st_trooper\0')
  for side in ['l','r']:
   parts=[];points=[];normalParts=[]
   for t,b in fields(model):
    if t!=b'segm':continue
    ff=list(fields(b));fs=dict(ff)
    if fs.get(b'BNAM')!=('bone_'+side+'_wrist\0').encode():continue
    buf=next(z for t,z in ff if t==b'VBUF' and not struct.unpack_from('<3I',z)[2]&0xf000);count,stride,flags=struct.unpack_from('<3I',buf);assert stride==32
    verts=[cv(Vector(struct.unpack_from('<3f',buf,12+i*stride))) for i in range(count)]
    normals=[cv(Vector(struct.unpack_from('<3f',buf,24+i*stride))) for i in range(count)]
    n=struct.unpack_from('<I',fs[b'IBUF'])[0];indices=struct.unpack_from('<'+'H'*n,fs[b'IBUF'],4);tris=[]
    for i in range(n-2):
     tri=list(indices[i:i+3])
     if i%2:tri[0],tri[1]=tri[1],tri[0]
     if len(set(tri))<3:continue
     tris.append(tri);points.append(sum((verts[k] for k in tri),Vector())/3)
    points.extend(verts);parts.append((verts,tris));normalParts.append(normals)
   assert parts;self.parts[side]=parts;self.points[side]=unique(points);self.normals[side]=normalParts
  # Forearms are also available as an authoritative reference. Their native
  # wrist boundary is compatible with the hand pieces, including animations.
  self.forearms={};self.forearmNormals={}
  for side in ['l','r']:
   parts=[];normalParts=[]
   for tag,body in fields(model):
    if tag!=b'segm':continue
    ff=list(fields(body));fs=dict(ff)
    if fs.get(b'BNAM')!=('bone_'+side+'_forearm\0').encode():continue
    buf=next(z for tag,z in ff if tag==b'VBUF' and not struct.unpack_from('<3I',z)[2]&0xf000);count,stride,flags=struct.unpack_from('<3I',buf);assert stride==32
    verts=[cv(Vector(struct.unpack_from('<3f',buf,12+i*stride))) for i in range(count)]
    normals=[cv(Vector(struct.unpack_from('<3f',buf,24+i*stride))) for i in range(count)]
    n=struct.unpack_from('<I',fs[b'IBUF'])[0];indices=struct.unpack_from('<'+'H'*n,fs[b'IBUF'],4);tris=[]
    for i in range(n-2):
     tri=list(indices[i:i+3])
     if i%2:tri[0],tri[1]=tri[1],tri[0]
     if len(set(tri))==3:tris.append(tri)
    parts.append((verts,tris));normalParts.append(normals)
   assert parts;self.forearms[side]=parts;self.forearmNormals[side]=normalParts
