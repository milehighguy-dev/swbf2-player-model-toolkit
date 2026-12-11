"""Check final native shader flags/texture slots, not merely source MSH metadata."""
from pathlib import Path
import struct,json
from porter.ucfb import fields
from .msh import read

def audit(output,resources):
 output=Path(output);resources=list(resources);textures={dict(fields(b))[b'NAME'].rstrip(b'\0').decode().casefold() for t,b in resources if t==b'tex_'};models={};count=0
 for tag,body in resources:
  if tag!=b'modl':continue
  name=dict(fields(body))[b'NAME'].rstrip(b'\0').decode();p=output/'msh'/(name+'.msh')
  if not p.is_file():continue
  scene=read(p);expected={}
  for m in scene.materials.values():
   slots=tuple(Path(t).stem.casefold() if t else '' for t in [m.texture,m.texture1,m.texture2,m.texture3]);expected.setdefault(slots,[]).append(m)
  rows=[]
  for t,b in fields(body):
   if t!=b'segm':continue
   ff=list(fields(b));d=dict(ff);native=struct.unpack_from('<I',d[b'MTRL'])[0];slots={struct.unpack_from('<I',v)[0]:v[4:].rstrip(b'\0').decode() for q,v in ff if q==b'TNAM'};key=tuple(slots.get(i,'').casefold() for i in range(4))
   if key not in expected:raise ValueError('Native shader texture slots differ from exported MSH: '+name)
   for texture in key:
    if texture and texture not in textures:raise ValueError('Compiled material texture missing: '+texture)
   def matches(m):
    checks=[(128,bool(m.flags&128)),(2,bool(m.flags&16)),(4,bool(m.flags&4)),(16,bool(m.flags&2)),(256,m.rendertype in [6,26,29]),(32,m.rendertype in [24,26,27,28,29]),(1,not bool(m.flags&1))]
    return all(bool(native&bit)==wanted for bit,wanted in checks)
   m=next((m for m in expected[key] if matches(m)),None)
   if m is None:raise ValueError('Native compiler dropped or changed shader features: '+name)
   rows.append(dict(material=m.name,renderType=d[b'RTYP'].rstrip(b'\0').decode(),nativeFlags=native,textures=slots));count+=1
  models[name]=rows
 report=dict(validated=True,segments=count,models=models,allTextureDependenciesPacked=True,runtimeVerified=False)
 (output/'native_material_validation.json').write_text(json.dumps(report,indent=2));return report
