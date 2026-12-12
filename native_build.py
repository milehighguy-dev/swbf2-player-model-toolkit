"""Compile resource-only native assets; never installs a map or launches the game."""
from pathlib import Path
import json,os,re,shutil,subprocess,tempfile,hashlib
from porter.ucfb import fields,unpack,resources,chunk

REQUIRED_TOOLS=('PC_ModelMunge','PC_TextureMunge','ZenAsset','binmunge')

def compile_models(settings):
 # Intermediates are private to this build and never accumulate as backups.
 with tempfile.TemporaryDirectory(prefix='swbfport_') as stage:
  _compile_models(settings,Path(stage))
 report=settings.output/'native_build.json';data=json.loads(report.read_text());data['temporaryStageRemoved']=True;report.write_text(json.dumps(data,indent=2))

def _compile_models(settings,stage):
 out=settings.output;report=json.loads((out/'source_validation.json').read_text())
 if not report['validated']:raise RuntimeError('Run convert and resolve source validation first')
 native=out/'compiled';native.mkdir(exist_ok=True);logs=out/'logs';logs.mkdir(exist_ok=True)
 src=stage/'source';src.mkdir();handoff=json.loads((out/'handoff/manifest.json').read_text())
 for name in handoff['sourceFiles']:
  if Path(name).name!=name:raise ValueError('Invalid exported source filename')
  shutil.copy2(out/'msh'/name,src/name)
 build=stage/'native';build.mkdir();env=os.environ.copy();env['PATH']=str(settings.bin)+';'+env.get('PATH','')
 def run(tool,args,label,cwd=stage):
  binary=settings.bin/(tool+'.exe')
  if not binary.is_file():raise FileNotFoundError(binary)
  try:p=subprocess.run([str(binary),*map(str,args)],cwd=cwd,env=env,capture_output=True,creationflags=0x08000000 if os.name=='nt' else 0)
  except OSError as exc:raise RuntimeError(f'{tool} could not start: {exc}. See docs/troubleshooting.md; re-extract the complete toolkit package if its bundled tools are damaged.') from exc
  log=logs/(label+'.log');log.write_bytes(p.stdout+p.stderr)
  if p.returncode:raise RuntimeError(f'{tool} failed with exit {p.returncode}: {log}')
  for path in cwd.glob('*.log'):
   text=path.read_text(errors='replace');shutil.copy2(path,logs/(label+'_'+path.name))
   if re.search(r'ERROR\[|\*\*\* ERROR|\b[1-9]\d* Errors|Missing file ',text,re.I):raise RuntimeError(f'Native compiler errors in {path}')
 run('PC_ModelMunge',['-inputfile','*.msh','-platform','PC','-sourcedir',src,'-outputdir',build],'models')
 run('PC_TextureMunge',['-inputfile','*.tga','-platform','PC','-sourcedir',src,'-outputdir',build],'textures')
 bankreport=json.loads((out/'animation_report.json').read_text())
 for bank in bankreport['banks']:
  if bank in bankreport.get('precompiledBanks',[]):
   from standalone.naming import asset_name
   if bank!=asset_name(bank,31):raise ValueError('Invalid shared skeleton bank name')
   source=out/'precompiled_skeletons'/(bank+'.zafbin')
   if not source.is_file():raise FileNotFoundError('Bundled compiled skeleton is missing: '+bank)
   rows=list(resources(unpack(source.read_bytes())))
   if len(rows)!=1 or rows[0][0]!=b'zaf_' or dict(fields(rows[0][1]))[b'NAME'].rstrip(b'\0').decode()!=bank:raise ValueError('Bundled skeleton resource identity does not match '+bank)
   shutil.copy2(source,build/source.name)
   getattr(settings,'log',print)('Copied bundled skeleton bank: '+bank)
   continue
  folder=stage/bank;shutil.copytree(out/'skeleton_banks'/bank,folder)
  run('ZenAsset',['/multimsh','/writefiles','/keepframe0','/specialquathack','/dest',bank+'.zaf'],bank+'_skeleton',folder)
  if not (folder/(bank+'.zaf')).is_file():raise RuntimeError('ZenAsset did not write '+bank+'.zaf')
  run('binmunge',['-inputfile','*.zaf','-chunkid','zaf_','-ext','zafbin','-outputdir',build],bank+'_zaf',folder)
 # No ZAA files: default infantry motions remain inherited from BF2.
 compiled=[]
 for pattern in ['*.model','*.texture','*.zafbin']:
  for path in sorted(build.glob(pattern)):
   shutil.copy2(path,native/path.name);compiled.append(path)
 if not compiled:raise RuntimeError('No native resources were produced')
 payload=b''.join(chunk(tag,b) for path in compiled for tag,b in resources(unpack(path.read_bytes())))
 bundle=chunk(b'ucfb',payload);(native/'models.lvl').write_bytes(bundle)
 # Separate FPM levels let the native FirstPerson path select one arm rig.
 for unit in handoff['units']:
  manifest=out/'firstperson_manifest.json'
  if not manifest.is_file():continue
  fp=json.loads(manifest.read_text())['characters'].get(unit['key'])
  if not fp:continue
  name=fp['model']
  if name not in unit['models']:raise ValueError('First-person manifest/model mismatch')
  # Texture names are recorded by the source exporter, not guessed by filename.
  selected=[build/(name+'.model')]+[build/(Path(t).stem+'.texture') for t in fp['textures']]
  fp_payload=b''.join(chunk(tag,b) for path in selected for tag,b in resources(unpack(path.read_bytes())))
  folder=native/'FPM';folder.mkdir(exist_ok=True);(folder/(name+'.lvl')).write_bytes(chunk(b'ucfb',fp_payload))
 (out/'native_build.json').write_text(json.dumps(dict(validatedBuild=True,stage=str(stage),nativeToolFolder=str(settings.bin),models=len(list(build.glob('*.model'))),textures=len(list(build.glob('*.texture'))),skeletonBanks=bankreport['banks'],reusedSkeletonBanks=bankreport.get('precompiledBanks',[]),customMotionClips=0,bundleSHA256=hashlib.sha256(bundle).hexdigest(),installed=False),indent=2))
 getattr(settings,'log',print)('Native resources compiled.')
