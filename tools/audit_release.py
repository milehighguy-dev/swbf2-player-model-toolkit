"""Audit tracked files before publication; never scans or uploads ignored assets."""
import ast,hashlib,json,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ALLOWED={'.py','.json','.md','.yml','.yaml','.toml','.txt'}
SPECIAL={'LICENSE','.gitignore','.gitattributes'}

def audit(paths):
 errors=[]
 manifest=ROOT/'resources/bf2/manifest.json';data=json.loads(manifest.read_text(encoding='utf-8')) if manifest.is_file() else {'files':{}}
 bundled={'resources/bf2/'+name:item for name,item in data['files'].items()}
 family_manifest=ROOT/'resources/rig_families/manifest.json'
 if family_manifest.is_file():
  family_data=json.loads(family_manifest.read_text(encoding='utf-8'))
  bundled.update({'resources/rig_families/'+name:item for name,item in family_data['files'].items()})
 for rel in paths:
  p=ROOT/rel
  if not p.is_file():errors.append('Missing file: '+rel);continue
  if rel in bundled:
   if not rel.startswith(('resources/bf2/','resources/rig_families/')) or '..' in Path(rel).parts or p.suffix.lower() not in {'.msh','.exe','.zafbin','.json'}:errors.append('Invalid bundled reference path: '+rel);continue
   item=bundled[rel]
   if p.stat().st_size!=item['bytes'] or hashlib.sha256(p.read_bytes()).hexdigest()!=item['sha256']:errors.append('Bundled binary hash mismatch: '+rel)
   continue
  if p.name not in SPECIAL and p.suffix not in ALLOWED:errors.append('Unexpected file type: '+rel);continue
  if rel.startswith(('inputs/','output/','dist/','build/')) or p.name=='local.json' or p.name=='local-roster.json' or p.name.endswith('.local.json'):errors.append('Local/generated data tracked: '+rel)
  text=p.read_text(encoding='utf-8')
  if re.search(r'C:[/\\]Users[/\\]',text,re.I):errors.append('Personal absolute path: '+rel)
  if re.search(r'gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|-----BEGIN (?:RSA |OPENSSH )?PRIVATE KEY-----',text):errors.append('Possible credential: '+rel)
  if p.suffix=='.py':ast.parse(text,filename=rel)
  if p.suffix=='.json':json.loads(text)
 missing=set(bundled)-set(paths)
 if missing:errors.append('Bundled binaries not tracked: '+', '.join(sorted(missing)))
 return errors

if __name__=='__main__':
 data=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT);paths=[p for p in data.decode().split('\0') if p]
 if not paths:raise SystemExit('No tracked files; stage the intended release files first')
 errors=audit(paths)
 if errors:raise SystemExit('\n'.join(errors))
 print(f'Release audit passed: {len(paths)} tracked files, including only hash-manifested BF2 reference binaries; no local configurations or source-game character assets')
