import struct,unittest
from porter.native_vertex import skin_at,surface_offsets

class NativeVertexTests(unittest.TestCase):
 def buffer(self,stride,flags):return bytearray(struct.pack('<III',1,stride,flags)+bytes(stride))
 def test_rigid_cpu_and_gpu_match_skin_palette_index(self):
  for stride,flags,offset in [(36,550,12),(20,61990,8)]:
   b=self.buffer(stride,flags);struct.pack_into('<I',b,12+offset,0x02020202)
   self.assertEqual(skin_at(b,0),([2],[1.0]))
 def test_blended_cpu_and_gpu_d3dcolor_order(self):
  cpu=self.buffer(44,558);struct.pack_into('<2fI',cpu,24,128/255,64/255,0x00020304)
  gpu=self.buffer(24,61998);struct.pack_into('<II',gpu,20,0x00804000,0x00020304)
  for buffer in [cpu,gpu]:
   indices,weights=skin_at(buffer,0);self.assertEqual(indices,[2,3,4])
   for actual,want in zip(weights,[128/255,64/255,63/255]):self.assertAlmostEqual(actual,want,places=6)
 def test_surface_offsets_follow_blend_and_colour_flags(self):
  self.assertEqual(surface_offsets(550),(16,28));self.assertEqual(surface_offsets(558),(24,36))
  self.assertEqual(surface_offsets(678),(16,32));self.assertEqual(surface_offsets(686),(24,40))

if __name__=='__main__':unittest.main()
