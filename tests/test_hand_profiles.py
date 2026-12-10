"""Calibration must preserve handedness and never swap anatomical sides."""
import json,unittest
from pathlib import Path
P=Path(__file__).resolve().parents[1]/'porter'
def determinant(m):
 a,b,c=m
 return a[0]*(b[1]*c[2]-b[2]*c[1])-a[1]*(b[0]*c[2]-b[2]*c[0])+a[2]*(b[0]*c[1]-b[1]*c[0])
class HandProfiles(unittest.TestCase):
 def test_wrist_and_firstperson_bases_are_rotations_not_reflections(self):
  wrist=json.loads((P/'wrist_bind_profiles.json').read_text());fp=json.loads((P/'fpm_anatomical_reference.json').read_text())
  bases=[p['sides'] for p in wrist.values()]+[fp['default']]+[p['sides'] for p in fp['characters'].values() if 'sides' in p]
  for sides in bases:
   self.assertEqual(set(sides),{'l','r'})
   for row in sides.values():
    matrix=row['rotation'];self.assertAlmostEqual(determinant(matrix),1,places=5)
    for i in range(3):
     for j in range(3):self.assertAlmostEqual(sum(matrix[k][i]*matrix[k][j] for k in range(3)),float(i==j),places=5)
 def test_explicit_firstperson_profiles_have_positive_scale_on_both_sides(self):
  data=json.loads((P/'fpm_anatomical_reference.json').read_text())
  for profile in data['characters'].values():
   self.assertEqual(set(profile['uniformScale']),{'l','r'})
   self.assertTrue(all(v>0 for v in profile['uniformScale'].values()))
if __name__=='__main__':unittest.main()
