"""Package only the executable, public documentation and runtime licences."""
from pathlib import Path
import hashlib,importlib.metadata,json,shutil,sys,zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from standalone import __version__

def package():
 exe=ROOT/'dist/SWBF2PlayerToolkit.exe'
 if not exe.is_file():raise SystemExit('Build the executable first.')
 destination=ROOT/f'dist/SWBF2PlayerToolkit-{__version__}-Windows-x64.zip'
 notices={}
 for package in ('numpy','scipy','Pillow','pyinstaller'):
  distribution=importlib.metadata.distribution(package)
  for file in distribution.files or []:
   if '..' not in file.parts and any(word in file.name.lower() for word in ('license','copying','notice')) and Path(distribution.locate_file(file)).is_file():notices['third_party_licenses/'+package+'/'+str(file).replace('\\','/')]=Path(distribution.locate_file(file))
 runtime=Path(sys.base_prefix)
 for file in [runtime/'LICENSE.txt',runtime/'tcl/tcl8.6/license.terms',runtime/'tcl/tk8.6/license.terms']:
  if file.is_file():notices['third_party_licenses/python/'+file.parent.name+'_'+file.name]=file
 entries={'SWBF2PlayerToolkit.exe':exe,'README.md':ROOT/'README.md','LICENSE':ROOT/'LICENSE','THIRD_PARTY_NOTICES.md':ROOT/'THIRD_PARTY_NOTICES.md','BF2_REFERENCE_NOTICES.md':ROOT/'resources/bf2/NOTICES.md','bf2_reference_manifest.json':ROOT/'resources/bf2/manifest.json',**notices}
 entries.update({'docs/'+p.name:p for p in (ROOT/'docs').glob('*.md')})
 entries['SKELETON_FAMILY_NOTICES.md']=ROOT/'resources/rig_families/NOTICES.md'
 with zipfile.ZipFile(destination,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
  for name,path in sorted(entries.items()):archive.write(path,name)
 digest=hashlib.sha256(destination.read_bytes()).hexdigest();destination.with_suffix('.zip.sha256').write_text(digest+'  '+destination.name+'\n',encoding='utf-8',newline='\n')
 (ROOT/'dist/package_manifest.json').write_text(json.dumps(dict(version=__version__,files=sorted(entries),zipSHA256=digest,bf2ReferenceBundleIncluded=True,nativeBuildUtilitiesIncluded=True,sourceGameAssetsIncluded=False,blenderIncluded=False),indent=2))
 print(destination);print('Bytes:',destination.stat().st_size);print('SHA256:',digest)
 return destination

if __name__=='__main__':package()
