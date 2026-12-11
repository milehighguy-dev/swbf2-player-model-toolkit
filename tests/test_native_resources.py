import unittest
from porter.ucfb import chunk
from porter.native_resources import resource_identity,audit_model_skeleton_pairs


def skel(name):return b'skel',chunk(b'INFO',name.encode()+b'\0')+chunk(b'NAME',b'DummyRoot\0bone_root\0')
def model(name):return b'modl',chunk(b'NAME',name.encode()+b'\0')


class NativeResourceTests(unittest.TestCase):
 def test_skeleton_identity_uses_model_name_not_first_bone(self):
  self.assertEqual(resource_identity(*skel('nikto')),(b'skel',b'nikto'))
  self.assertNotEqual(resource_identity(*skel('nikto')),resource_identity(*skel('rodian')))
  self.assertEqual(audit_model_skeleton_pairs([model('nikto'),skel('nikto'),model('rodian'),skel('rodian')])['models'],2)

 def test_actual_packing_collision_is_rejected(self):
  rows=[model('nikto'),model('rodian'),skel('trando_low'),skel('trando_low')]
  with self.assertRaisesRegex(ValueError,'Duplicate skeleton'):audit_model_skeleton_pairs(rows)

 def test_missing_skeleton_and_missing_expected_model_fail(self):
  with self.assertRaisesRegex(ValueError,'no matching skeleton'):audit_model_skeleton_pairs([model('nikto')])
  with self.assertRaisesRegex(ValueError,'Required model'):audit_model_skeleton_pairs([model('nikto'),skel('nikto')],['rodian'])
