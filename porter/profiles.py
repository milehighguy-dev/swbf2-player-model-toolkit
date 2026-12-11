"""Explicit semantic maps. Helpers/fingers inherit their mapped ancestor, never proximity."""
BANKS={'swbh':'psbh','jka':'pjka','goh':'pgoh','kotor':'pkot'}
def profile_key(item):return item.get('skeleton_profile',item['game'])
def bank_for(item):return item.get('skeleton_bank',BANKS[item['game']])
MAPS={
 'swbh':{'root_joint':'root','spine_01':'a_spine','spine_02':'b_spine','spine_03':'ribcage','neck':'neck','SOCK_head':'head','pelvis':'pelvis'},
 'jka':{'Motion':'root','pelvis':'pelvis','lower_lumbar':'a_spine','upper_lumbar':'b_spine','thoracic':'ribcage','cervical':'neck','cranium':'head'},
 'goh':{'Scaler':'root','pelvicJNT':'pelvis','spine1JNT':'a_spine','spine2JNT':'b_spine','spine3JNT':'ribcage','neckJNT':'neck','headJNT':'head'},
 'kotor':{'rootdummy':'root','pelvis_g':'pelvis','torso_g':'a_spine','torsoUpr_g':'ribcage','necklwr_g':'neck','head_g':'head'},
}
for side in ['l','r']:
 S=side.upper();word='Left' if side=='l' else 'Right'
 for source,dest in [(f'shoulder_{S}','clavicle'),(f'arm_{S}1','upperarm'),(f'arm_{S}2','forearm'),(f'SOCK_hand_{S}','hand'),(f'leg_{S}1','thigh'),(f'leg_{S}2','calf'),(f'ankle_{S}','foot'),(f'ball_{S}','toe')]:MAPS['swbh'][source]=f'{side}_{dest}'
 for source,dest in [(f'{side}clavical','clavicle'),(f'{side}humerus','upperarm'),(f'{side}radius','forearm'),(f'{side}hand','hand'),(f'{side}femurYZ','thigh'),(f'{side}tibia','calf'),(f'{side}talus','foot')]:MAPS['jka'][source]=f'{side}_{dest}'
 for source,dest in [(f'{word}_clavJNT','clavicle'),(f'{word}_shldrJNT','upperarm'),(f'{word}_elbwJNT','forearm'),(f'{word}_wrstJNT','hand'),(f'{word}_hipJNT','thigh'),(f'{word}_kneeJNT','calf'),(f'{word}_ankleJNT','foot'),(f'{word}_ballJNT','toe')]:MAPS['goh'][source]=f'{side}_{dest}'
 for source,dest in [(f'{side}collar_g','clavicle'),(f'{side}bicep_g','upperarm'),(f'{S}forearm_g','forearm'),(f'{S}hand_g','hand'),(f'{side}thigh_g','thigh'),(f'{side}shin_g','calf'),(f'{side}foot_g','foot'),(f'{side}footT_g','toe')]:MAPS['kotor'][source]=f'{side}_{dest}'
MAPS={g:{s:'bone_'+d for s,d in m.items()} for g,m in MAPS.items()}
CHILD={'bone_root':'bone_a_spine','bone_pelvis':'bone_a_spine','bone_a_spine':'bone_b_spine','bone_b_spine':'bone_ribcage','bone_ribcage':'bone_neck','bone_neck':'bone_head'}
for s in ['l','r']:
 for a,b in [('clavicle','upperarm'),('upperarm','forearm'),('forearm','hand'),('thigh','calf'),('calf','foot'),('foot','toe')]:CHILD[f'bone_{s}_{a}']=f'bone_{s}_{b}'
