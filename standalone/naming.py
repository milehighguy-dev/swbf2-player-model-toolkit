"""Readable native asset names, independent of character-specific rules."""
from pathlib import Path
import re

def asset_name(value,limit=48):
 name=re.sub(r'[^a-z0-9_]+','_',str(value).lower()).strip('_')[:limit].rstrip('_')
 if not name:raise ValueError('Use a name containing letters or numbers')
 if name in {'con','prn','aux','nul'} or re.fullmatch(r'(com|lpt)[1-9]',name):name='asset_'+name
 return name

def bank_name(value,limit=29):
 # SoldierAnimationBank splits bank/mode at the first underscore.
 return asset_name(value,limit).replace('_','-')

def inferred_name(source):
 source=Path(source)
 name=source.parent.name if source.stem.lower() in ('model','mesh') else source.stem
 if name.lower().startswith('unit.char_'):
  name=name[len('unit.char_'):]
  if name.lower().endswith('_pre'):name=name[:-4]
 return asset_name(name)

def output_names(source,name=None,model_name=None,texture_name=None,skeleton_name=None):
 model=asset_name(model_name or name) if model_name or name else inferred_name(source)
 # Leave room for BF2's conventional low-resolution "lz" suffix.
 if skeleton_name:skeleton=bank_name(skeleton_name)
 else:skeleton=bank_name(model+'-skeleton' if len(model)<=20 else asset_name(model,24)+'-skel')
 texture=asset_name(texture_name or name) if texture_name or name else ''
 return dict(model=model,skeleton=skeleton,texturePrefix=texture)
