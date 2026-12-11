"""Source shader metadata translated to shared, renderer-neutral effects.

References: SWBH Art Tools material dispatch, KotorBlender TXI/MDL,
Raven shader stage syntax and Unity saved material properties. No plugins load.
"""
from pathlib import Path
from functools import lru_cache
import json,re

@lru_cache(maxsize=32)
def files(root):
 return tuple(p for p in Path(root).rglob('*') if p.is_file() and p.suffix.lower() in ('.tga','.png','.jpg','.jpeg','.dds','.tpc','.bmp'))

def resolve(root,name,warnings=None):
 if not name or str(name).lower() in ('null','none','0','****'):return None
 name=str(name).replace('\\','/');p=Path(name);root=Path(root)
 for candidate in [p,root/p,root/p.name]+[root/p.with_suffix(ext) for ext in ['.tga','.png','.jpg','.jpeg','.dds','.tpc']]:
  if candidate.is_file():return str(candidate.resolve())
 hits=[q for q in files(str(root.resolve())) if q.name.lower()==p.name.lower() or q.stem.lower()==p.stem.lower()]
 if len(hits)==1:return str(hits[0].resolve())
 if warnings is not None:warnings.append(('Missing' if not hits else 'Ambiguous')+' texture: '+name)
 return None

def txi_effects(text,root,alpha=1.,emission=(0.,0.,0.)):
 rows={};warnings=[]
 for line in text.splitlines():
  words=line.split('//',1)[0].split()
  if len(words)>1:rows[words[0].lower()]=words[1:]
 e=dict(game='kotor',opacity=float(alpha),emissionColor=list(emission),warnings=warnings,sourceTXI=text)
 env=rows.get('envmaptexture',rows.get('bumpyshinytexture',[]));bump=rows.get('bumpmaptexture',[])
 if env:
  e['environmentMap']=resolve(root,env[0],warnings);e['environmentLayout']='kotor';e['specular']=True;e['glossFromDiffuseAlpha']=True;e['invertGloss']=True
 if bump:
  p=resolve(root,bump[0],warnings);normal=False
  if p:
   if Path(p).suffix.lower()=='.tpc':
    from .kotor import tpc
    normal='isnormalmap 1' in tpc(p)[1].lower()
   elif Path(p).with_suffix('.txi').exists():normal='isnormalmap 1' in Path(p).with_suffix('.txi').read_text().lower()
  e['normalMap' if normal else 'heightMap']=p
  e['bumpScale']=float(rows.get('bumpmapscaling',['1'])[0])
 if rows.get('blending',[''])[0].lower()=='additive':e.update(alphaMode='additive',unlit=True)
 elif not env:e['alphaMode']='blend' if alpha<1 else 'auto'
 else:e['alphaMode']='opaque'
 for k in ['proceduretype','wateralpha','decal','numx','numy']:
  if k in rows:warnings.append('TXI '+k+' is not reproduced by the infantry material shader')
 return e

@lru_cache(maxsize=8)
def shader_library(root):
 result={}
 for folder in ['shaders','scripts']:
  for p in sorted((Path(root)/folder).glob('*.shader')):
   text=re.sub(r'/\*.*?\*/','',p.read_text(errors='replace'),flags=re.S);text=re.sub(r'//[^\n]*','',text)
   tokens=re.findall(r'[^\s{}]+|[{}]',text);i=0
   while i+1<len(tokens):
    name=tokens[i];i+=1
    if tokens[i]!='{':continue
    start=i;depth=1;i+=1
    while i<len(tokens) and depth:
     depth+=(tokens[i]=='{')-(tokens[i]=='}');i+=1
    if depth:break
    result[name.lower()]=(tokens[start+1:i-1],str(p))
 return result

def jka_material(root,shader):
 warnings=[];key=shader.lower();library=shader_library(str(Path(root).resolve()));entry=library.get(key) or library.get(str(Path(key).with_suffix('')).replace('\\','/'))
 if not entry:return resolve(root,shader,warnings),dict(game='jka',alphaMode='opaque',warnings=warnings)
 tokens,origin=entry;top=[];stages=[];stage=None
 for t in tokens:
  if t=='{':stage=[];stages.append(stage)
  elif t=='}':stage=None
  else:(stage if stage is not None else top).append(t)
 e=dict(game='jka',alphaMode='opaque',warnings=warnings,shaderFile=origin,shaderName=shader);diffuse=None
 lower=[t.lower() for t in top]
 if 'cull' in lower:
  at=lower.index('cull');e['twoSided']=at+1<len(lower) and lower[at+1] in ['none','disable','twosided']
 for st in stages:
  lo=[t.lower() for t in st];image=None
  if any(k in lo for k in ['animmap','tcmod','deformvertexes','wave']):warnings.append('Animated shader stage/UV deformation is not reproduced')
  if 'rgbgen' in lo:
   at=lo.index('rgbgen');kind=lo[at+1] if at+1<len(lo) else ''
   if kind=='const':
    values=[float(x) for x in lo[at+2:at+8] if re.fullmatch(r'[-+]?\d*\.?\d+(?:e[-+]?\d+)?',x)]
    if len(values)>=3:e['diffuseColor']=values[:3]+[1.]
   elif kind not in ['identity','identitylighting','lightingdiffuse']:warnings.append('Raven rgbGen '+kind+' modulation is not reproduced')
  if 'alphagen' in lo:
   at=lo.index('alphagen');kind=lo[at+1] if at+1<len(lo) else ''
   if kind=='const' and at+2<len(lo):e['opacity']=float(lo[at+2])
   elif kind not in ['identity','lightingspecular']:warnings.append('Raven alphaGen '+kind+' modulation is not reproduced')
  if 'map' in lo or 'clampmap' in lo:
   at=lo.index('map') if 'map' in lo else lo.index('clampmap');image=st[at+1] if at+1<len(st) else None
  if not image or image.startswith('$'):continue
  if 'tcgen' in lo and lo[lo.index('tcgen')+1:][:1]==['environment']:
   e['environmentMap']=resolve(root,image,warnings);e['environmentLayout']='sphere';e['specular']=True
   e['glossFromDiffuseAlpha']=True;warnings.append('Raven sphere reflection approximated with BF2 cubemap reflection');continue
  additive='blendfunc' in lo and ('add' in lo or ['gl_one','gl_one']==lo[lo.index('blendfunc')+1:lo.index('blendfunc')+3])
  spec='lightingspecular' in lo
  if spec:
   # lightingSpecular generates the stage alpha from the light/view angle;
   # the mapped RGB texture controls highlight strength, not diffuse alpha.
   e.update(specular=True,specularMap=resolve(root,image,warnings),specularChannel='luma')
  elif diffuse is None:diffuse=resolve(root,image,warnings)
  elif additive:
   e['emissionMap']=resolve(root,image,warnings);e['emissionColor']=[1.,1.,1.]
  if 'alphafunc' in lo:e['alphaMode']='cutout'
  elif 'blendfunc' in lo and not spec and not additive:
   blend=lo[lo.index('blendfunc')+1:lo.index('blendfunc')+3]
   if blend!=['gl_one','gl_zero']:e['alphaMode']='blend'
  if 'glow' in lo and not e.get('emissionMap'):e['glow']=True
 if diffuse is None:diffuse=resolve(root,shader,warnings)
 if len(stages)>1:warnings.append('Raven multi-pass shader approximated by BF2 material/optional emission pass')
 return diffuse,e

def bh_effects(root,texture_name,material_type):
 root=Path(root);warnings=[];e=dict(game='swbh',sourceMaterialType=material_type,warnings=warnings,alphaMode='opaque')
 mat=next((p for p in (root.parent/'materials').glob('*.mat') if p.stem.lower()==Path(texture_name).stem.lower()),None)
 text=mat.read_text(errors='replace') if mat else '';match=re.search(r'EnvironmentMap:\s*(\S+)',text)
 if material_type in (2,3):
  reference=texture_name if material_type==2 else match[1] if match else None
  # The traced shader uses negative Blender UV V. Image rows run the other
  # way, hence positive image Y here (also matches the game-tested BH port).
  e.update(environmentMap=resolve(root,reference,warnings),environmentLayout='sphere',environmentImageYSign=1,environmentFaceSize=256,specular=True,glossFromDiffuseAlpha=material_type==3,invertGloss=material_type==3)
  if material_type==2:e['diffuseFromEnvironment']=True
  warnings.append('SWBH sphere reflection approximated by BF2 cubemap; vertex colour modulation not reproduced')
 if material_type in (6,8,9,10,11):
  e.update(alphaMode={6:'additive',8:'blend',9:'blend',10:'cutout',11:'cutout'}[material_type],unlit=material_type in (6,8,10))
 elif material_type not in (0,1,2,3):warnings.append('Unmapped SWBH material handler '+str(material_type))
 normal=resolve(root,Path(texture_name).stem+'normalmap.dds')
 if normal:e['normalMap']=normal
 if re.search('AlphaGlow',text):warnings.append('SWBH AlphaGlow mask semantics not decoded; emission not guessed')
 return e

def goh_effects(name,root,profile,raw=None,inventory=None,fbx=None):
 warnings=[];e=dict(game='goh',alphaMode='opaque',warnings=warnings);raw=raw or {};saved=raw.get('m_SavedProperties',{});floats={**dict(saved.get('m_Floats',[])),**profile.get('sourceFloats',{})};colors=dict(saved.get('m_Colors',[]));keywords=raw.get('m_ValidKeywords',[]);envs=dict(saved.get('m_TexEnvs',[]));assets=(inventory or {}).get('assets',[])
 def tex(slot):
  if profile.get(slot):return resolve(root,profile[slot],warnings)
  pointer=envs.get(slot,{}).get('m_Texture',{}).get('m_PathID',0)
  if not pointer:return None
  hits=[a for a in assets if a.get('id')==pointer and a.get('type') in ['Texture2D','Cubemap']]
  if len(hits)==1:return resolve(root,hits[0].get('name'),warnings)
  warnings.append('Unresolved Unity texture '+slot+' (path ID '+str(pointer)+')');return None
 def color(slot,default):
  v=colors.get(slot);return [float(v.get(k,default[i])) for i,k in enumerate('rgba'[:len(default)])] if isinstance(v,dict) else default
 mode=float(profile.get('mode',floats.get('_Mode',0)));e['alphaMode']={0:'opaque',1:'cutout',2:'blend',3:'blend'}.get(mode,'opaque');e['opacity']=float(profile.get('transparency',floats.get('_TransparencyAmt',1)));e['diffuseColor']=color('_Color',[1.,1.,1.,1.]);e['twoSided']=floats.get('_Cull',2)==0
 for src,dest in [('_BumpMap','normalMap'),('_ParallaxMap','heightMap'),('_Cube','environmentMap'),('_SpecGlossMap','specularMap'),('_EmissionMap','emissionMap')]:
  t=tex(src)
  if t:e[dest]=t
 metallic=tex('_MetallicGlossMap')
 if metallic:e.update(specularMap=metallic,specularChannel='a',specular=True);warnings.append('Unity metallic/smoothness approximated as BF2 gloss/specular')
 if e.get('specularMap'):e.setdefault('specularChannel','a');e['specular']=True
 if float(floats.get('_Metallic',0))>0:e['specular']=True;warnings.append('Unity metallic scalar approximated by BF2 specular')
 e['specularColor']=color('_SpecColor',[1.,1.,1.]);e['gloss']=float(floats.get('_Glossiness',1));e['normalScale']=float(floats.get('_BumpScale',1));e['emissionColor']=color('_EmissionColor',[0.,0.,0.]);e['environmentLayout']='auto'
 mask=tex('_Mask')
 if mask and '_BLUECHANNEL_EMISSIVE' in keywords and float(floats.get('_IllumAmt',0))>0:e.update(emissionMask=mask,emissionChannel='b',emissionFromDiffuse=True,emissionColor=[float(floats['_IllumAmt'])]*3)
 if any(k.startswith('_MATCAPMODE_') for k in keywords):warnings.append('Unity MatCap/rim lighting has no direct BF2 equivalent; retained diffuse plus supported masks')
 if any(k in keywords for k in ['_GREENCHANNEL_TINT','_GREENCHANNEL2_TINT']):warnings.append('Custom Unity green-channel tint mask semantics are not decoded')
 for slot,v in envs.items():
  if v.get('m_Scale',{'x':1.,'y':1.})!={'x':1.,'y':1.} or v.get('m_Offset',{'x':0.,'y':0.})!={'x':0.,'y':0.}:warnings.append('Unity texture transform on '+slot+' is not reproduced')
 for slot,dest in [('normalMap','normalMap'),('heightMap','heightMap'),('environmentMap','environmentMap'),('specularMap','specularMap'),('emissionMap','emissionMap')]:
  if profile.get(slot):e[dest]=resolve(root,profile[slot],warnings)
 for k in ['normalEncoding','normalFlipY','environmentLayout','alphaMode','specularChannel','emissionChannel']:
  if k in profile:e[k]=profile[k]
 # Exported FBX defaults are not authoritative over original Unity metadata.
 if fbx and not raw and not profile:e.update(fbx)
 return e
