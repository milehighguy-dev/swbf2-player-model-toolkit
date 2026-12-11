"""Maintainer-only refresh of the small, tracked BF2 runtime reference bundle."""
import argparse,hashlib,json,shutil
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def update(source):
 source=Path(source);destination=ROOT/'resources/bf2';files=[]
 for folder in ['human_0','human_1','human_2','human_3','human_4','humanlz']:
  files.extend(sorted((source/'assets/Animations/SoldierAnimationBank'/folder).glob('*.msh')))
 files.extend(source/p for p in ['assets/sides/IMP/msh/imp_inf_stormtrooper.msh','assets/sides/all/msh/PC/all_1st_trooper.msh'])
 files.extend(source/'ToolsFL/Bin'/name for name in ['PC_ModelMunge.exe','PC_TextureMunge.exe','ZenAsset.exe','binmunge.exe'])
 records={}
 for path in files:
  key=path.relative_to(source).as_posix();target=destination/key;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,target);raw=target.read_bytes();records[key]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
 identity=hashlib.sha256(json.dumps(records,sort_keys=True,separators=(',',':')).encode()).hexdigest()[:16]
 manifest=dict(id='bf2-pc-'+identity,source='Star Wars Battlefront II (2005) PC Mod Tools, Pandemic / LucasArts',purpose='Stable infantry skeleton, hand, motion and native-build references',files=records)
 (destination/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
 print('Bundled',len(records),'files;',sum(v['bytes'] for v in records.values()),'bytes;',manifest['id'])

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path,help='Maintainer source directory (not a user/runtime requirement)');update(p.parse_args().source)
