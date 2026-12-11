"""Surgical ground bake must retain prepared dynamics and semantic skin binds."""
import tempfile,unittest
from pathlib import Path
import numpy as np
from standalone.msh import Scene,Node,save,read,fields,chunk,crc
from standalone.model import Mesh,Material
from porter.prepared_ground import bake,GROUND

class PreparedGroundTests(unittest.TestCase):
 def test_original_bind_worlds_skin_and_opaque_cloth_survive_insertion(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'source.msh';m=np.eye(4);m[2,3]=1.;h=np.eye(4);h[2,3]=.4
   mesh=Mesh('body',np.array([[0.,0,0],[.2,0,0],[0,.2,0]]),np.tile([0.,0,1.],(3,1)),np.zeros((3,2)),np.array([[0,1,2]]),[{'bone_root':.5,'bone_head':.5}]*3,'mat')
   sc=Scene('test',[Node('DummyRoot'),Node('body','DummyRoot',meshes=[mesh],kind=1),Node('bone_root','body',m,3),Node('bone_head','bone_root',h,3)],{'mat':Material('mat')});save(p,sc,True)
   raw=p.read_bytes();hd=list(fields(dict(fields(raw))[b'HEDR']));parts=list(fields(dict(hd)[b'MSH2']));opaque=chunk('CTEX',b'coat.tga\0')+chunk('CPOS',b'opaque positions')+chunk('COLL',b'opaque collisions')
   for i,(tag,body) in enumerate(parts):
    if tag==b'MODL' and dict(fields(body))[b'NAME'].startswith(b'body\0'):
     rows=list(fields(body));j=next(j for j,(t,b) in enumerate(rows) if t==b'GEOM');rows[j]=(b'GEOM',rows[j][1]+chunk('CLTH',opaque));parts[i]=(tag,b''.join(chunk(t,b) for t,b in rows))
   raw=chunk('HEDR',b''.join(chunk(t,b''.join(chunk(a,v) for a,v in parts) if t==b'MSH2' else b) for t,b in hd));p.write_bytes(raw);old=read(p);p.write_bytes(bake(raw,[0,0,.07]));new=read(p)
   for n,m in old.worlds().items():np.testing.assert_allclose(new.worlds()[n],m,atol=2e-7)
   a=old.nodes[1].meshes[0];b=next(n.meshes[0] for n in new.nodes if n.name=='body');np.testing.assert_array_equal(a.positions,b.positions);np.testing.assert_array_equal(a.triangles,b.triangles);self.assertEqual(a.weights,b.weights);self.assertIn(opaque,p.read_bytes());self.assertEqual(next(n.parent for n in new.nodes if n.name=='bone_root'),GROUND);self.assertIn(crc(GROUND),new.animation)
   with self.assertRaisesRegex(ValueError,'already'):bake(p.read_bytes(),[0,0,.07])

if __name__=='__main__':unittest.main()
