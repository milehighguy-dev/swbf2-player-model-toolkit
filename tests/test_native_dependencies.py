import unittest,struct,collections
from porter.ucfb import chunk
from porter.native_dependencies import property_hash,order_skeleton_dependencies,audit_skeleton_dependencies


def bank(name):return b'zaf_',chunk(b'NAME',name.encode()+b'\0')+chunk(b'BIN_',b'opaque')
def unit(name,prop='SkeletonName'):return b'entc',chunk(b'TYPE',b'unit\0')+chunk(b'PROP',struct.pack('<I',property_hash(prop))+name.encode()+b'\0')


class SkeletonDependencyTests(unittest.TestCase):
 def test_forward_bank_is_rejected_and_moved_before_unit(self):
  rows=[(b'unknown',b'data'),unit('custom'),(b'modl',b'opaque'),bank('custom')]
  with self.assertRaisesRegex(ValueError,'before its unit'):audit_skeleton_dependencies(rows)
  fixed=order_skeleton_dependencies(rows)
  self.assertEqual(fixed,[rows[0],rows[3],rows[1],rows[2]])
  self.assertEqual(collections.Counter(rows),collections.Counter(fixed))
  self.assertEqual(audit_skeleton_dependencies(fixed)['localReferences'],1)

 def test_already_ordered_is_byte_exact(self):
  rows=[bank('custom'),unit('custom'),unit('custom','SkeletonLowRes')]
  self.assertEqual(order_skeleton_dependencies(rows),rows)

 def test_external_reference_is_reported_and_required_missing_fails(self):
  rows=[unit('human')]
  self.assertEqual(order_skeleton_dependencies(rows),rows)
  self.assertEqual(audit_skeleton_dependencies(rows)['externalBanks'],['human'])
  with self.assertRaisesRegex(ValueError,'Missing local'):audit_skeleton_dependencies(rows,['custom'])

 def test_parent_bank_suffix_and_animation_name_are_parsed(self):
  rows=[unit('custom human','AnimationName'),bank('custom')]
  self.assertEqual(audit_skeleton_dependencies(order_skeleton_dependencies(rows))['localBanks'],['custom'])

 def test_duplicate_payloads_and_unrelated_resource_order_survive(self):
  rows=[unit('custom'),bank('other'),bank('custom'),(b'modl',b'data'),bank('custom'),unit('custom')]
  fixed=order_skeleton_dependencies(rows)
  self.assertEqual(collections.Counter(rows),collections.Counter(fixed))
  self.assertEqual([r for r in fixed if r[0]!=b'zaf_'],[r for r in rows if r[0]!=b'zaf_'])
  self.assertEqual(audit_skeleton_dependencies(fixed)['localReferences'],2)
