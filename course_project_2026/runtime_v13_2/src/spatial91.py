import common as c
def sites(point,units,die,pitch,origin,size,occupied,pitches):
 c.require(pitches in (2,4,8),'Unsupported access radius')
 anchor=[round((point[d]-size[d]/2-origin[d])/pitch) for d in (0,1)];result=[]
 for i in range(anchor[0]-pitches,anchor[0]+pitches+1):
  for j in range(anchor[1]-pitches,anchor[1]+pitches+1):
   xy=(origin[0]+pitch*i,origin[1]+pitch*j);center=tuple(xy[d]+size[d]/2 for d in (0,1));distance=sum(abs(center[d]-point[d]) for d in (0,1))
   if xy in occupied or distance>pitches*pitch:continue
   if not all(die[d]<=xy[d] and xy[d]+size[d]<=die[d+2] for d in (0,1)):continue
   result.append((distance,xy,center))
 return sorted(result)
