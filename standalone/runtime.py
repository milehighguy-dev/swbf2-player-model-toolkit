"""Versioned BF2 references and native utilities shipped with the toolkit."""
from pathlib import Path,PurePosixPath
import hashlib,json

def bundled_root():
 # The same relative layout works in a checkout and a PyInstaller extraction.
 return Path(__file__).resolve().parents[1]/'resources/bf2'

def verify(root=None):
 root=Path(root) if root else bundled_root();manifest=root/'manifest.json'
 if not manifest.is_file():raise FileNotFoundError('Bundled BF2 reference data is missing. Extract the complete toolkit package again.')
 data=json.loads(manifest.read_text(encoding='utf-8'))
 for name,item in data['files'].items():
  key=PurePosixPath(name)
  if key.is_absolute() or '..' in key.parts or ':' in name:raise ValueError('Invalid bundled reference path')
  p=root/name
  if not p.is_file() or p.stat().st_size!=item['bytes'] or hashlib.sha256(p.read_bytes()).hexdigest()!=item['sha256']:raise ValueError('Bundled reference is missing or damaged: '+name+'. Extract the complete toolkit package again.')
 return dict(id=data['id'],files=len(data['files']),bytes=sum(v['bytes'] for v in data['files'].values()),manifestSHA256=hashlib.sha256(manifest.read_bytes()).hexdigest())

def resolve(override=None):
 if override:
  # Compatibility for developer comparisons; never consulted automatically.
  from .workflow import sdk_folder
  root=sdk_folder(override)
  if root is None:raise ValueError('Invalid developer reference override')
  return root,dict(origin='explicit override',bundled=False)
 root=bundled_root();manifest=root/'manifest.json'
 if not manifest.is_file():raise FileNotFoundError('Bundled BF2 reference data is missing. Extract the complete toolkit package again.')
 data=json.loads(manifest.read_text(encoding='utf-8'))
 # Full binary hash/skeleton checks are explicit developer/package checks.
 return root,dict(origin='bundled',bundled=True,id=data['id'],files=len(data['files']),bytes=sum(v['bytes'] for v in data['files'].values()),manifestSHA256=hashlib.sha256(manifest.read_bytes()).hexdigest())
