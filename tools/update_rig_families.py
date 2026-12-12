"""Maintainer: build skeleton-only families from locally owned reference inputs.

Usage: python tools/update_rig_families.py LOCAL_CONFIG.json
The local list contains name, game, source and optional conversion options.
Only skeleton data and native basepose banks are copied into the bundle.
"""
from pathlib import Path
import argparse,hashlib,json,shutil,sys,tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def build(config):
 from standalone.convert import _convert
 from standalone.runtime import resolve
 from standalone.rig_families import library_root,verify
 from standalone.naming import bank_name
 sdk,_=resolve();target=library_root();target.mkdir(parents=True,exist_ok=True)
 items=json.loads(Path(config).read_text(encoding='utf-8'));families=[];files={}
 for item in items:
  name=item['name']
  if bank_name(name)!=name or not name.startswith('bf2-'):raise ValueError('Use a generic bf2- family name of at most 29 characters, without underscores')
  options=dict(item.get('options',{}));profile=options.get('calibration_profile','goh_auto' if item['game']=='goh' else item['game']);height=options.get('height_mode','stock')
  with tempfile.TemporaryDirectory(prefix='rig_family_') as temporary:
   stage=Path(temporary)/'output'
   report=_convert(item['source'],sdk,stage,key='reference',model_name='reference',skeleton_name=name,compile_native=True,first_person_profile='none',reuse_rig_families=False,**options)
   if report['sourceGame']!=item['game']:raise ValueError('Configured family game does not match the source format')
   for bank in (name,name+'lz'):
    folder=target/bank;folder.mkdir(exist_ok=True)
    shutil.copy2(stage/'skeleton_banks'/bank/'basepose.msh',folder/'basepose.msh')
    shutil.copy2(stage/'compiled'/(bank+'.zafbin'),target/(bank+'.zafbin'))
   descriptor=name+'.json';data=report['rigFamilyCandidate']
   (target/descriptor).write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8',newline='\n')
   families.append(dict(name=name,game=item['game'],profile=profile,height=height,descriptor=descriptor))
   for path in [target/descriptor,*(target/bank/'basepose.msh' for bank in (name,name+'lz')),*(target/(bank+'.zafbin') for bank in (name,name+'lz'))]:
    files[path.relative_to(target).as_posix()]=dict(bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
   print('Bundled skeleton family:',name,flush=True)
 manifest=dict(version=1,referenceBundle=json.loads((sdk/'manifest.json').read_text()).get('id'),families=families,files=files)
 (target/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8',newline='\n')
 print(verify())

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('config');build(parser.parse_args().config)
