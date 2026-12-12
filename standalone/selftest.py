"""Asset-free packaged-runtime smoke check."""
import tempfile
from pathlib import Path
import numpy as np
from . import __version__
from .model import Material,Mesh,quantize
from .msh import Node,Scene,save,read,crc

def run():
 with tempfile.TemporaryDirectory(prefix='swbf_toolkit_check_') as tmp:
  m=Mesh('triangle',np.array([[0.,0,0],[1.,0,0],[0,1.,0]]),np.tile([0.,0,1.],(3,1)),np.array([[0.,0],[1.,0],[0.,1.]]),np.array([[0,1,2]]),[quantize({'bone_test':1}) for _ in range(3)],'material')
  sc=Scene('test',[Node('root',local=np.eye(4)),Node('bone_test','root',np.eye(4),3),Node('triangle','root',np.eye(4),1,[m])],{'material':Material('material',Path('texture.tga'))});path=Path(tmp)/'test.msh';save(path,sc,True);check=read(path)
  assert np.array_equal(check.nodes[2].meshes[0].triangles,m.triangles)
  assert check.nodes[2].meshes[0].weights==m.weights
  assert len(check.animation)==1
  assert crc('BONE_ROOT')==crc('bone_root')
  from .runtime import verify
  from .rig_families import verify as verify_families
  return dict(passed=True,version=__version__,runtime='standalone',blender=False,plugins=False,externalModToolsRequired=False,bundledReferences=verify(),bundledSkeletonFamilies=verify_families())
