"""Audit tracked files before publication; never scans or uploads ignored assets."""
import ast,json,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ALLOWED={'.py','.json','.md','.yml','.yaml','.toml','.txt'}
SPECIAL={'LICENSE','.gitignore','.gitattributes'}

def audit(paths):
 errors=[]
 for rel in paths:
  p=ROOT/rel
  if not p.is_file():errors.append('Missing file: '+rel);continue
  if p.name not in SPECIAL and p.suffix not in ALLOWED:errors.append('Unexpected file type: '+rel)
  if rel.startswith(('inputs/','output/','dist/','build/')) or p.name=='local.json' or p.name=='local-roster.json' or p.name.endswith('.local.json'):errors.append('Local/generated data tracked: '+rel)
  text=p.read_text(encoding='utf-8')
  if re.search(r'C:[/\\]Users[/\\]',text,re.I):errors.append('Personal absolute path: '+rel)
  if re.search(r'gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|-----BEGIN (?:RSA |OPENSSH )?PRIVATE KEY-----',text):errors.append('Possible credential: '+rel)
  if p.suffix=='.py':ast.parse(text,filename=rel)
  if p.suffix=='.json':json.loads(text)
 return errors

if __name__=='__main__':
 data=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT);paths=[p for p in data.decode().split('\0') if p]
 if not paths:raise SystemExit('No tracked files; stage the intended release files first')
 errors=audit(paths)
 if errors:raise SystemExit('\n'.join(errors))
 print(f'Release audit passed: {len(paths)} tracked source/documentation files; no game assets or local configurations')
