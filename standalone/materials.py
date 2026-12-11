"""Shared PC BF2 material/texture conversion, independent of authoring plugins."""
from pathlib import Path
import copy,hashlib,json,struct,io,re
import numpy as np
from PIL import Image
from .model import Material

def image(path,cube=False):
 if Path(path).suffix.lower()=='.tpc':
  from .kotor import tpc
  return tpc(path,cubemap=cube)[0]
 if cube and Path(path).suffix.lower()=='.dds':
  raw=Path(path).read_bytes()
  if len(raw)>=128 and raw[:4]==b'DDS ' and struct.unpack_from('<I',raw,112)[0]&0x200:
   w=struct.unpack_from('<I',raw,16)[0];h=struct.unpack_from('<I',raw,12)[0];mips=max(1,struct.unpack_from('<I',raw,28)[0]);fourcc=raw[84:88];bits=struct.unpack_from('<I',raw,88)[0]
   if w!=h or not 0<w<=8192 or mips>16:raise ValueError('Invalid DDS cubemap dimensions')
   if fourcc not in [b'DXT1',b'DXT3',b'DXT5',bytes(4)]:raise ValueError('DDS cubemap encoding not supported: '+repr(fourcc))
   length=sum(max(1,(w>>i)+3>>2)*max(1,(h>>i)+3>>2)*(8 if fourcc==b'DXT1' else 16) if fourcc!=bytes(4) else max(1,w>>i)*max(1,h>>i)*bits//8 for i in range(mips));header=bytearray(raw[:128]);struct.pack_into('<I',header,112,0);faces=[]
   if len(raw)<128+length*6:raise ValueError('Truncated DDS cubemap faces')
   for i in range(6):faces.append(Image.open(io.BytesIO(header+raw[128+i*length:128+(i+1)*length])).convert('RGBA'))
   return cross(faces)
 return Image.open(path).convert('RGBA')

def cross(faces):
 """Direct3D +X,-X,+Y,-Y,+Z,-Z faces into the SDK's 4x3 cross."""
 n=faces[0].width;out=Image.new('RGBA',(4*n,3*n),(0,0,0,255))
 for im,(x,y) in zip(faces,[(2,1),(0,1),(1,0),(1,2),(1,1),(3,1)]):out.paste(im,(x*n,y*n))
 return out

def environment(path,layout='auto',image_y_sign=-1,face_size=None):
 im=image(path,True);w,h=im.size
 if w*3==h*4:return im,'horizontal cross'
 if h==6*w:return cross([im.crop((0,i*w,w,(i+1)*w)) for i in range(6)]),'six-face strip'
 if layout not in ['sphere','latlong']:raise ValueError('Unknown environment layout; supply a 4x3 cross or explicit sphere/latlong metadata')
 n=int(face_size) if face_size is not None else min(256,max(16,2**int(np.log2(max(16,min(w,h)//2)))))
 if not 16<=n<=1024 or n&(n-1):raise ValueError('Environment face size must be a power of two from 16 to 1024')
 a=np.asarray(im);faces=[];t=(np.arange(n)+.5)*2/n-1;u,v=np.meshgrid(t,t)
 vectors=[(np.ones_like(u),-v,-u),(-np.ones_like(u),-v,u),(u,np.ones_like(u),v),(u,-np.ones_like(u),-v),(u,-v,np.ones_like(u)),(-u,-v,-np.ones_like(u))]
 for x,y,z in vectors:
  length=np.sqrt(x*x+y*y+z*z);x,y,z=x/length,y/length,z/length
  if layout=='latlong':s=np.arctan2(x,z)/(2*np.pi)+.5;t=np.arccos(np.clip(y,-1,1))/np.pi
  else:
   d=np.sqrt(np.maximum(2*(z+1),1e-12));s=.5+x/(2*d);t=.5+image_y_sign*y/(2*d)
  # Texture coordinates name texel centres. Bilinear reconstruction avoids
  # faceted reflection bands when a small source sphere map is reprojected.
  px=np.clip(s*w-.5,0,w-1);py=np.clip(t*h-.5,0,h-1);ix=px.astype(int);iy=py.astype(int);jx=np.minimum(ix+1,w-1);jy=np.minimum(iy+1,h-1);fx=(px-ix)[...,None];fy=(py-iy)[...,None]
  pixels=(a[iy,ix]*(1-fx)+a[iy,jx]*fx)*(1-fy)+(a[jy,ix]*(1-fx)+a[jy,jx]*fx)*fy
  faces.append(Image.fromarray(np.rint(pixels).astype(np.uint8)))
 return cross(faces),layout+' resampled to cubemap'

def channel(path,size,which='r'):
 a=np.asarray(image(path).resize(size,Image.Resampling.BILINEAR),dtype=float)/255
 if which=='luma':return a[...,:3]@np.array([.2126,.7152,.0722])
 return a[...,{'r':0,'g':1,'b':2,'a':3}[which]]

def normal_image(path,effect,size,height=False):
 a=np.asarray(image(path).resize(size,Image.Resampling.BILINEAR),dtype=float)/255
 if height:
  grey=a[...,:3].mean(2);dx=(np.roll(grey,-1,1)-np.roll(grey,1,1))*float(effect.get('bumpScale',1));dy=(np.roll(grey,-1,0)-np.roll(grey,1,0))*float(effect.get('bumpScale',1));normal=np.stack((-dx,dy,np.ones_like(dx)),axis=2)
 else:
  encoding=effect.get('normalEncoding','rgb')
  if encoding in ['unity_ag','dxt5nm']:x=a[...,3]*2-1;y=a[...,1]*2-1;normal=np.stack((x,y,np.sqrt(np.maximum(0,1-x*x-y*y))),axis=2)
  elif encoding=='rgb':normal=a[...,:3]*2-1
  else:raise ValueError('Unsupported normal encoding '+encoding)
  normal[...,:2]*=float(effect.get('normalScale',1))
  if effect.get('normalFlipY'):normal[...,1]*=-1
 normal/=np.maximum(np.linalg.norm(normal,axis=2,keepdims=True),1e-12);rgba=np.ones((*normal.shape[:2],4));rgba[...,:3]=normal*.5+.5
 return rgba

def prepare(materials,folder,prefix,texture_prefix=''):
 """Return BF2 materials, name map, optional emission passes and explicit reports."""
 folder=Path(folder);out={};mapping={};overlays={};reports=[];allocated={};renames=[]
 def save(im,role,options='-maps 6',source_path=None):
  im=im.convert('RGBA');digest=hashlib.sha256(struct.pack('<2I',*im.size)+im.tobytes()+options.encode()).hexdigest()
  original=Path(source_path).stem if source_path else role
  stem=re.sub(r'[^A-Za-z0-9_-]+','_',original).strip('_') or role
  if stem.lower() in {'con','prn','aux','nul'} or re.fullmatch(r'(com|lpt)[1-9]',stem,re.I):stem='texture_'+stem
  if texture_prefix:stem=texture_prefix+'_'+stem
  if role=='emit':stem+='_emission'
  stem=stem[:100];candidate=stem;number=2
  while True:
   name=candidate+'.tga';key=name.casefold()
   if key in allocated:
    if allocated[key][0]==digest:return allocated[key][1]
   elif not (folder/name).exists():break
   candidate=stem+'_'+str(number);number+=1
  path=Path(name);im.save(folder/path);(folder/(name+'.option')).write_text(options+'\n');allocated[key]=(digest,path)
  if name!=original+'.tga':renames.append(dict(source=original,exported=name))
  return path
 for i,(old,source) in enumerate(materials.items()):
  e=copy.deepcopy(source.effects);warnings=e.setdefault('warnings',[]);diff=np.asarray(image(source.texture),dtype=float)/255;size=(diff.shape[1],diff.shape[0]);name=prefix+'_mat_'+str(i);mode=e.get('alphaMode','opaque');flags=source.flags;normal=None;env=None;gloss=None;used=[]
  color=np.array(e.get('diffuseColor',[1.,1.,1.,1.]));diff[...,:3]*=color[:3]
  if len(color)>3:diff[...,3]*=color[3]
  if mode=='auto':mode='cutout' if np.min(diff[...,3])<.99 else 'opaque'
  flags&=~(4|16|64)
  if mode=='cutout':flags|=16
  elif mode=='blend':flags|=4
  elif mode=='additive':flags|=4|64
  if e.get('twoSided'):flags|=8
  if e.get('unlit'):flags|=1
  if e.get('glow'):flags|=2
  diff[...,3]*=float(e.get('opacity',1))
  if e.get('specularMap'):gloss=channel(e['specularMap'],size,e.get('specularChannel','r'));used.append('specular/gloss map')
  elif e.get('glossFromDiffuseAlpha'):gloss=diff[...,3].copy();used.append('source alpha reflection mask')
  if gloss is not None:
   if e.get('invertGloss'):gloss=1-gloss
   gloss=np.clip(gloss*float(e.get('gloss',1)),0,1)
  if e.get('normalMap') or e.get('heightMap'):
   p=e.get('normalMap') or e['heightMap'];normal=normal_image(p,e,size,not e.get('normalMap'));used.append('normal map' if e.get('normalMap') else 'height-to-normal map')
  if e.get('environmentMap'):
   try:
    envim,method=environment(e['environmentMap'],e.get('environmentLayout','auto'),e.get('environmentImageYSign',-1),e.get('environmentFaceSize'));env=save(envim,'env','-cubemap -format a8r8g8b8',e['environmentMap']);used.append('environment reflection ('+method+')')
   except ValueError as exc:warnings.append('Environment map not exported: '+str(exc))
  spec=bool(e.get('specular') or gloss is not None or env)
  if spec:flags|=128
  if normal is not None:flags|=32
  # Diffuse alpha is opacity OR gloss. With normal mapping, bump alpha can
  # carry gloss independently. Never overwrite a cutout with a reflection mask.
  if gloss is not None:
   if normal is not None:normal[...,3]=gloss
   elif mode in ['opaque','auto']:diff[...,3]=gloss
   else:warnings.append('Separate gloss mask cannot share diffuse alpha with opacity; using uniform specular')
  elif mode=='opaque':diff[...,3]=1
  if e.get('diffuseFromEnvironment'):diff[...,:3]=0;diff[...,3]=1
  texture0=save(Image.fromarray(np.uint8(np.clip(diff,0,1)*255)),'tex','-maps 6 -format a8r8g8b8',source.texture)
  texture1=save(Image.fromarray(np.uint8(np.clip(normal,0,1)*255)),'nrm','-maps 6 -format bump_alpha',e.get('normalMap') or e.get('heightMap')) if normal is not None else None
  rt=(26 if env else 28 if spec else 27) if normal is not None else 6 if env else 4 if spec else 0
  spec_color=tuple(float(x) for x in e.get('specularColor',[1.,1.,1.] if spec else [0.,0.,0.]))
  out[name]=Material(name,texture0,flags,rt,(0,0),spec_color,float(e.get('specularPower',50)),texture1,None,env);mapping[old]=name
  # A separate additive unlit pass preserves a spatial emission mask without
  # replacing the body's diffuse lighting or reusing its opacity/gloss alpha.
  emission=np.array(e.get('emissionColor',[1.,1.,1.] if e.get('emissionMap') else [0.,0.,0.]));emit=None
  if e.get('emissionMap'):emit=np.asarray(image(e['emissionMap']).resize(size,Image.Resampling.BILINEAR),dtype=float)[...,:3]/255
  elif np.any(emission>0):emit=diff[...,:3].copy()
  if emit is not None:
   emit*=emission
   if e.get('emissionMask'):emit*=channel(e['emissionMask'],size,e.get('emissionChannel','r'))[...,None]
   if np.max(emit)>.004:
    if np.max(emit)>1:warnings.append('HDR emission clamped to BF2 texture range')
    rgba=np.ones_like(diff);rgba[...,:3]=np.clip(emit,0,1);rgba[...,:3]*=np.clip(diff[...,3:4],0,1) if mode in ['blend','cutout','additive'] else 1
    ename=name+'_emission';out[ename]=Material(ename,save(Image.fromarray(np.uint8(rgba*255)),'emit',source_path=e.get('emissionMap') or source.texture),(flags&8)|1|2|4|64);overlays[name]=ename;used.append('masked additive unlit emission pass')
  reports.append(dict(sourceMaterial=old,sourceGame=e.get('game','unknown'),convertedMaterial=name,renderType=rt,flags=flags,textureSlots=[str(p) if p else None for p in [texture0,texture1,None,env]],convertedEffects=used,approximations=sorted(set(warnings)),sourceEffects=e))
 return out,mapping,overlays,dict(materials=reports,sourceMaterialCount=len(materials),exportedMaterialCount=len(out),textureRenames=renames,blenderRequired=False)

def emission_meshes(meshes,overlays):
 out=list(meshes)
 for mesh in meshes:
  if mesh.material in overlays:
   m=copy.deepcopy(mesh);m.name+='_emission';m.material=overlays[mesh.material];out.append(m)
 return out
