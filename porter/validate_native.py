"""Run the established CPU/GPU, seam, bind, triangle, winding and surface audits."""
import sys,runpy,json
from pathlib import Path
W=Path(__file__).resolve().parent;sys.path[:0]=[str(W.parent),str(W)]
from settings import current
CFG=current();CFG.add_dependencies()
from ucfb import resources,unpack,fields
for tag,body in resources(unpack((CFG.output/'compiled/models.lvl').read_bytes())):
 if tag==b'skel':assert len(dict(fields(body))[b'NAME'].rstrip(b'\0').decode().split('\0'))<=32
for name in ['validate_skin','validate_native_surface','validate_triangles','validate_native_bind']:
 runpy.run_path(str(W/(name+'.py')),run_name='__main__')
(CFG.output/'native_validation.json').write_text(json.dumps(dict(validated=True,checks=['CPU/GPU named skin weights','duplicate seam weights','positions and UV orientation','corner normals','triangle identities and winding','native bind matrices'],runtimeVerified=False),indent=2))
print('NATIVE_ASSETS_VALIDATED; runtime playtesting remains separate')
