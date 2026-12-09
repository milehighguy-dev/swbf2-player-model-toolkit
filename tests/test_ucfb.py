import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from porter.ucfb import fields,chunk,unpack,resources
import struct

class UcfbTests(unittest.TestCase):
 def test_preserves_duplicate_resource_tags_and_alignment(self):
  data=chunk(b'ucfb',chunk(b'test',b'a')+chunk(b'test',b'bb'))
  self.assertEqual(list(resources(unpack(data))),[(b'test',b'a'),(b'test',b'bb')])
 def test_nested_level_resources_are_read(self):
  inner=chunk(b'modl',b'payload');wrapper=struct.pack('<II',123,len(inner))+inner
  self.assertEqual(list(resources(chunk(b'lvl_',wrapper))),[(b'modl',b'payload')])
 def test_truncated_or_invalid_container_fails(self):
  with self.assertRaises(ValueError):list(fields(b'broken'))
  with self.assertRaises(ValueError):unpack(chunk(b'test',b''))
  with self.assertRaises(ValueError):list(resources(chunk(b'lvl_',b'bad')))

if __name__=='__main__':unittest.main()
