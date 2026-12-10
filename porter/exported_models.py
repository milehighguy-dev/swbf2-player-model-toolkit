"""Names covered by native geometry checks, including optional first-person arms."""
def names(settings):
 result=[]
 for item in settings.roster():
  result.extend(settings.prefix+'_inf_'+item['key']+s for s in ['', '_low1'])
  fp=settings.prefix+'_1st_'+item['key']
  if item.get('first_person_profile') and (settings.output/'msh'/(fp+'.msh')).is_file():result.append(fp)
 return result
