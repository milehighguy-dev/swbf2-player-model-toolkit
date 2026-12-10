"""Export only explicitly calibrated complete first-person arms; never installs."""
import sys,json
from pathlib import Path
W=Path(__file__).resolve().parent;sys.path[:0]=[str(W.parent),str(W)]
from settings import current
CFG=current();CFG.add_dependencies()
from complete_arm_export import export_complete
items=[i for i in CFG.roster() if i.get('first_person_profile')]
if not items:raise ValueError('Set first_person_profile on at least one roster entry; see docs/firstperson.md')
CFG.fpm_reference(require_animation=any(i['first_person_profile'] in {'klatooinian','quarren'} for i in items))
for item in items:export_complete(item)
print('Exported complete arms for',len(items),'models; no game installation changed')
