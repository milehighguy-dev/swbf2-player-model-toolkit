"""Raven's clockwise triangles must become outward BF2 front faces."""
import struct,tempfile,unittest
from pathlib import Path
import numpy as np
from PIL import Image
from standalone.readers import read_jka

class GLMWindingTests(unittest.TestCase):
 def test_reader_converts_clockwise_triangle_without_changing_vertices(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);glm=bytearray(700);gla=bytearray(300)
   struct.pack_into('<4si64s64s7i',glm,0,b'2LGM',6,b'test',b'skeleton',0,1,1,400,1,164,700)
   struct.pack_into('<I',glm,164,4);glm[168:172]=b'body';glm[236:244]=b'test.tga'
   struct.pack_into('<II',glm,400,300,4)
   struct.pack_into('<9i',glm,412,0,0,3,40,1,160,1,172,176)
   vertices=[(0.,0.,0.),(0.,1.,0.),(1.,0.,0.)]
   for i,p in enumerate(vertices):struct.pack_into('<6fI4B',glm,448+i*32,0,0,1,*p,0,255,0,0,0)
   struct.pack_into('<3i',glm,568,0,1,2);struct.pack_into('<i',glm,580,0)
   struct.pack_into('<4si64sf6i',gla,0,b'2LGA',6,b'skeleton',1.,1,0,1,0,100,300)
   struct.pack_into('<I',gla,100,4);gla[104:108]=b'root';struct.pack_into('<i',gla,172,-1)
   struct.pack_into('<12f',gla,176,*np.eye(4)[:3,:].ravel())
   (root/'model.glm').write_bytes(glm);(root/'skeleton.gla').write_bytes(gla);Image.new('RGB',(4,4),'white').save(root/'test.tga')
   source=read_jka(root/'model.glm',asset_root=root);mesh=source.meshes[0]
   np.testing.assert_array_equal(mesh.triangles,[[0,2,1]])
   np.testing.assert_allclose(mesh.positions,np.array(vertices)*[-.03,-.03,.03])
   a,b,c=mesh.positions[mesh.triangles[0]];self.assertGreater(np.dot(np.cross(b-a,c-a),mesh.normals.mean(0)),0)

if __name__=='__main__':unittest.main()
