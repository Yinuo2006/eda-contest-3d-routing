"""Checked standard-library C ABI for joint-cohort pair geometry."""
import ctypes as t
from pathlib import Path
class Site(t.Structure):_fields_=[('x',t.c_int64),('y',t.c_int64),('cx',t.c_double),('cy',t.c_double)]
class Load(t.Structure):_fields_=[('x',t.c_double),('y',t.c_double),('direct',t.c_double),('unused',t.c_double)]
def load(path):
    lib=t.CDLL(str(Path(path).resolve(strict=True)));f=lib.rank_pair226
    f.argtypes=[t.c_uint64,t.POINTER(Site),t.c_uint64,t.POINTER(Site),t.c_uint64,t.POINTER(Load),t.c_uint64,t.POINTER(t.c_uint64),t.POINTER(t.c_uint64),t.POINTER(t.c_double),*[t.c_double]*7,t.c_uint64,t.POINTER(t.c_uint64),t.POINTER(t.c_uint64),t.POINTER(t.c_double),t.POINTER(t.c_double),t.POINTER(t.c_uint8)];f.restype=t.c_int
    f._library=lib;return f
def native(f,sources,returns,loads,cohorts,driver,units,radius,extra,cap=50000000):
    offsets=[0];indices=[];weights=[]
    for members,weight in cohorts:
        members=sorted(members)
        if len(set(members))!=len(members):raise ValueError('Duplicate cohort index')
        indices.extend(members);offsets.append(len(indices));weights.append(weight)
    a=(Site*len(sources))(*(Site(*v) for v in sources));b=(Site*len(returns))(*(Site(*v) for v in returns));p=(Load*len(loads))(*(Load(*v) for v in loads))
    off=(t.c_uint64*len(offsets))(*offsets);ix=(t.c_uint64*len(indices))(*indices);wt=(t.c_double*len(weights))(*weights)
    s=t.c_uint64();r=t.c_uint64();score=t.c_double();maximum=t.c_double();mask=(t.c_uint8*len(loads))()
    status=f(len(a),a,len(b),b,len(p),p,len(weights),off,ix,wt,*driver,units,radius,extra,1.05,80*units,cap,t.byref(s),t.byref(r),t.byref(score),t.byref(maximum),mask)
    if status<0:raise ValueError('Joint geometry native failure: '+str(status))
    if status!=1:return dict(status='censored' if status==2 else 'no_candidate',mask=[],score=0.)
    return dict(status='selected',source=s.value,ret=r.value,score=score.value,extra=maximum.value,mask=list(mask))
