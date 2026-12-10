"""Surface-area body landmarks that are independent of mesh tessellation."""
import numpy as np


def surface_quantile(triangles,quantile=.9):
    triangles=np.asarray(triangles,float)
    if not 0<quantile<1 or triangles.ndim!=3 or triangles.shape[1:]!=(3,3) or not np.isfinite(triangles).all():raise ValueError('Invalid head-surface measurement')
    area=np.linalg.norm(np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0]),axis=1)/2
    valid=area>1e-12
    if not np.any(valid):raise ValueError('Head surface has no measurable area')
    area=area[valid];a,b,c=np.sort(triangles[valid,:,2],axis=1).T;lo=float(a.min());hi=float(c.max())
    for _ in range(55):
        z=(lo+hi)/2
        lower=(z-a)**2/np.maximum((b-a)*(c-a),1e-30)
        upper=1-(c-z)**2/np.maximum((c-a)*(c-b),1e-30)
        cdf=np.where(z<a,0,np.where(z>=c,1,np.where(z<b,lower,upper)))
        if np.dot(area,cdf)/area.sum()<quantile:lo=z
        else:hi=z
    return (lo+hi)/2
