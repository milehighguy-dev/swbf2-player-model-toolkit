"""Prepare downloaded JKA ZIP/PK3 models without modifying the download/game."""
from contextlib import contextmanager
from pathlib import Path,PurePosixPath
import hashlib,io,json,os,re,stat,struct,tempfile,zipfile

ASSETS={'.glm','.gla','.skin','.shader','.jpg','.jpeg','.png','.tga','.dds','.bmp'}
IMAGES=('.tga','.png','.jpg','.jpeg','.dds','.bmp')

def asset_name(name):
 name=str(name).replace('\\','/');p=PurePosixPath(name)
 if p.is_absolute() or '..' in p.parts or ':' in name:raise ValueError('Unsafe archive asset path: '+name)
 parts=list(p.parts)
 for i,part in enumerate(parts):
  if part.lower() in ('models','shaders','scripts'):parts=parts[i:];break
 return '/'.join(parts).lower()

def extract_archive(data,root,budget=None,depth=0):
 if depth>3:raise ValueError('Archive nesting exceeds three levels')
 budget=budget if budget is not None else [0,0]
 with zipfile.ZipFile(data) as archive:
  for entry in archive.infolist():
   name=asset_name(entry.filename)
   if entry.is_dir():continue
   if stat.S_ISLNK(entry.external_attr>>16):raise ValueError('Archive symlinks are not supported')
   ext=PurePosixPath(name).suffix
   if ext not in ASSETS|{'.zip','.pk3'}:continue
   budget[0]+=entry.file_size;budget[1]+=1
   if entry.file_size>128*1024*1024 or budget[0]>512*1024*1024 or budget[1]>20000:raise ValueError('Downloaded asset archive exceeds extraction limits')
   raw=archive.read(entry)
   if ext in ('.zip','.pk3'):extract_archive(io.BytesIO(raw),root,budget,depth+1)
   else:
    target=(root/name).resolve();target.relative_to(root.resolve());target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)

def copy_directory(source,root):
 budget=[0,0];digest=hashlib.sha256()
 for path in sorted(source.rglob('*')):
  if not path.is_file() or path.suffix.lower() not in ASSETS|{'.zip','.pk3'}:continue
  path.resolve().relative_to(source.resolve());name=asset_name(path.relative_to(source).as_posix());size=path.stat().st_size;budget[0]+=size;budget[1]+=1
  if size>128*1024*1024 or budget[0]>512*1024*1024 or budget[1]>20000:raise ValueError('JKA source folder exceeds preparation limits')
  raw=path.read_bytes();digest.update(name.encode()+b'\0'+hashlib.sha256(raw).digest())
  if path.suffix.lower() in ('.zip','.pk3'):extract_archive(io.BytesIO(raw),root,budget)
  else:
   target=(root/name).resolve();target.relative_to(root.resolve());target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
 return digest.hexdigest()

def game_base(path):
 p=Path(path)
 for candidate in (p,p/'GameData/base',p/'base'):
  if (candidate/'assets0.pk3').is_file():return candidate.resolve()
 return None

def discover_jka(steam_roots=None):
 roots=[]
 if steam_roots is None:
  if os.name=='nt':
   try:
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as key:roots.append(Path(winreg.QueryValueEx(key,'SteamPath')[0]))
   except OSError:pass
  roots.extend(Path(os.environ[k])/'Steam' for k in ('ProgramFiles(x86)','ProgramFiles') if os.environ.get(k))
  roots.extend([Path.home()/'.steam/steam',Path.home()/'.local/share/Steam'])
 else:roots.extend(map(Path,steam_roots))
 libraries=[]
 for root in roots:
  libraries.append(root)
  vdf=root/'steamapps/libraryfolders.vdf'
  if vdf.is_file():libraries.extend(Path(p.replace('\\\\','\\')) for p in re.findall(r'"path"\s*"([^"]+)"',vdf.read_text(errors='replace')))
 for library in dict.fromkeys(libraries):
  manifest=library/'steamapps/appmanifest_6020.acf'
  if manifest.is_file():
   match=re.search(r'"installdir"\s*"([^"]+)"',manifest.read_text(errors='replace'))
   if match:
    found=game_base(library/'steamapps/common'/match[1])
    if found:return found
  found=game_base(library/'steamapps/common/Jedi Academy')
  if found:return found
 if steam_roots is None:
  for var in ('ProgramFiles(x86)','ProgramFiles'):
   if os.environ.get(var):
    found=game_base(Path(os.environ[var])/'LucasArts/Star Wars Jedi Knight Jedi Academy')
    if found:return found
 return None

def model_references(path,skin='default'):
 raw=path.read_bytes();fmt='<4si64s64s7i';size=struct.calcsize(fmt)
 if len(raw)<size:raise ValueError('Truncated JKA GLM header')
 h=struct.unpack_from(fmt,raw)
 if h[0]!=b'2LGM' or h[1]!=6:raise ValueError('Archive model is not a supported Raven GLM')
 count=h[8]
 if not 0<count<4096 or len(raw)<164+count*4:raise ValueError('Invalid GLM surface table')
 surfaces={}
 for i in range(count):
  at=164+struct.unpack_from('<I',raw,164+i*4)[0]
  if at<0 or at+132>len(raw):raise ValueError('Invalid GLM surface reference')
  name=raw[at:at+64].split(b'\0')[0].decode();flags=struct.unpack_from('<I',raw,at+64)[0];shader=raw[at+68:at+132].split(b'\0')[0].decode()
  if not flags and not name.startswith('*'):surfaces[name.lower()]=shader
 skinfile=path.with_name(path.stem+'_'+skin+'.skin')
 if skinfile.is_file():
  for line in skinfile.read_text(errors='replace').splitlines():
   if ',' in line:
    name,shader=line.split(',',1)
    if name.strip().lower() in surfaces:surfaces[name.strip().lower()]=shader.strip()
 shaders=[s for s in surfaces.values() if s.lower() not in ('*off','[nomaterial]','nodraw')]
 gla=h[3].split(b'\0')[0].decode().replace('\\','/')
 return gla if gla.lower().endswith('.gla') else gla+'.gla',shaders

def dependencies(root,model,skin,base=None):
 from .source_materials import shader_library
 index={};copied=[]
 if base:
  for archive in sorted(base.glob('assets*.pk3')):
   with zipfile.ZipFile(archive) as z:
    for entry in z.infolist():
     if not entry.is_dir() and PurePosixPath(entry.filename.lower()).suffix in ASSETS:index[asset_name(entry.filename)]=(archive,entry.filename)
 def copy(name):
  name=asset_name(name);target=root/name
  if target.is_file():return target
  item=index.get(name)
  if item:
   archive,key=item
   with zipfile.ZipFile(archive) as z:raw=z.read(key)
   target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw);copied.append(dict(file=name,archive=archive.name,sha256=hashlib.sha256(raw).hexdigest()));return target
  return None
 def texture(name):
  if name.startswith('$') or name.lower() in ('*off','[nomaterial]','nodraw'):return
  key=asset_name(name);stem=str(PurePosixPath(key).with_suffix(''));choices=list(dict.fromkeys([key]+[stem+ext for ext in IMAGES]))
  if any((root/n).is_file() for n in choices):return
  if not any(copy(n) for n in choices):raise FileNotFoundError('JKA dependency missing: '+name+'. Install Jedi Academy or pass --jka-game pointing to its game folder.')
 # Stock shaders are small; the original package always takes precedence.
 for name in index:
  if name.startswith(('shaders/','scripts/')) and name.endswith('.shader'):copy(name)
 gla,shaders=model_references(model,skin)
 if not copy(gla):raise FileNotFoundError('JKA skeleton missing: '+gla+'. Install Jedi Academy or pass --jka-game pointing to its game folder.')
 shader_library.cache_clear();library=shader_library(str(root.resolve()))
 for shader in shaders:
  key=shader.lower();entry=library.get(key) or library.get(str(PurePosixPath(key).with_suffix('')))
  if entry:
   tokens=entry[0]
   for i,word in enumerate(tokens[:-1]):
    if word.lower() in ('map','clampmap'):texture(tokens[i+1])
  else:texture(shader)
 return copied

@contextmanager
def prepared_jka_input(path,model=None,jka_game=None,skin='default',log=print,question=None,gla=None,asset_root=None):
 path=Path(path).resolve()
 with tempfile.TemporaryDirectory(prefix='swbf_jka_archive_') as temporary:
  root=Path(temporary).resolve();root.relative_to(Path(tempfile.gettempdir()).resolve());directory=path.is_dir();direct=path.suffix.lower()=='.glm'
  source_root=path if directory else None
  if direct:
   source_root=Path(asset_root).resolve() if asset_root else next((p for p in path.parents if p.name.lower()=='models'),path.parent)
   if source_root.name.lower()=='models':source_root=source_root.parent
   directory_hash=copy_directory(source_root,root)
   selected_key=asset_name(path.relative_to(source_root).as_posix())
   model=selected_key
  else:directory_hash=copy_directory(path,root) if directory else None
  if not directory and not direct:extract_archive(path,root)
  models=sorted(root.rglob('*.glm'))
  if model:
   key=asset_name(model);chosen=next((p for p in models if p.relative_to(root).as_posix()==key),None)
   if chosen is None:raise ValueError('Requested archive model not found: '+key)
  elif len(models)==1:chosen=models[0]
  elif not models:raise ValueError('Archive contains no JKA .glm player model')
  else:
   if question is None:raise ValueError('Archive contains multiple models; choose --model: '+', '.join(p.relative_to(root).as_posix() for p in models))
   from .workflow import select_model
   chosen=select_model(models,root,question)
  from .workflow import read_settings
  nearby=[path.parent,*list(path.parent.parents)[:3]]
  base=game_base(jka_game) if jka_game else next((b for p in nearby if (b:=game_base(p))),None)
  if not base and not jka_game:
   base=game_base(os.environ.get('JKA_GAME') or read_settings().get('jka_game') or '') or discover_jka()
  if jka_game and base is None:raise ValueError('--jka-game must point to Jedi Academy, GameData, or base containing assets0.pk3')
  if gla:
   expected=model_references(chosen,skin)[0];target=root/asset_name(expected);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(Path(gla).read_bytes())
  log('Character model: '+chosen.relative_to(root).as_posix())
  try:copied=dependencies(root,chosen,skin,base)
  except FileNotFoundError as exc:
   if question is None:raise
   from .workflow import path_question
   selected=path_question(question,'jka_game',str(exc)+' Browse for a Jedi Academy game folder containing the missing stock files?')
   base=game_base(selected)
   if base is None:raise ValueError('That folder does not contain Jedi Academy assets0.pk3.')
   copied=dependencies(root,chosen,skin,base)
  log('JKA stock dependencies: '+str(len(copied))+' files'+(' from '+str(base) if copied else ' required; package is self-contained'))
  report=dict(inputType='file' if direct else 'directory' if directory else 'archive',source=str(path),archive=None if directory or direct else str(path),archiveSHA256=None if directory or direct else hashlib.sha256(path.read_bytes()).hexdigest(),directorySHA256=directory_hash,model=chosen.relative_to(root).as_posix(),modelSHA256=hashlib.sha256(chosen.read_bytes()).hexdigest(),gameFolder=str(base) if copied else None,stockDependencies=copied,sourceModelUnmodified=True)
  yield chosen,root,report

prepared_archive=prepared_jka_input
