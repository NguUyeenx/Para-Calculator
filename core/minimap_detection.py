"""Experimental circular radar measurements; no ballistics or world-position inference."""
from dataclasses import dataclass
import math
import statistics

import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates, sobel, zoom


@dataclass(frozen=True)
class Circle:
    x: float
    y: float
    radius: float


def consensus(observations, client_height):
    if len(observations) != 3 or any(c is None for c in observations):
        raise ValueError('Cần ba ảnh minimap rõ')
    if any(not all(math.isfinite(v) for v in (c.x,c.y,c.radius)) or c.radius <= 0 for c in observations):
        raise ValueError('Vùng minimap không hợp lệ')
    center=Circle(*(statistics.median(getattr(c,key) for c in observations) for key in ('x','y','radius')))
    tolerance=client_height/540
    if any(math.hypot(c.x-center.x,c.y-center.y)>tolerance or
           abs(c.radius-center.radius)>max(tolerance,.01*center.radius) for c in observations):
        raise ValueError('Vùng minimap chưa ổn định')
    return center


def detect_minimap(rgb, client_height):
    if (type(client_height) is not int or not 600 <= client_height <= 2160
            or not isinstance(rgb,np.ndarray) or rgb.dtype != np.uint8
            or rgb.ndim != 3 or rgb.shape[2] != 3 or max(rgb.shape[:2])>4096
            or rgb.shape[0]<round(.6*client_height) or rgb.shape[1]<round(.55*client_height)):
        raise ValueError('Ảnh minimap không hợp lệ')
    roi=rgb[:round(.6*client_height),:round(.55*client_height)]
    scale=max(1,client_height/1080)
    if scale>1:
        roi=zoom(roi,(1/scale,1/scale,1),order=1)
    height=client_height/scale
    grey=gaussian_filter(roi.mean(axis=2),.65)
    gx=sobel(grey,axis=1)/8;gy=sobel(grey,axis=0)/8
    magnitude=np.hypot(gx,gy)
    y,x=np.nonzero((magnitude>2)&(magnitude<45))
    if len(x)<200:return None
    stride=max(1,math.ceil(len(x)/45000))
    x=x[::stride];y=y[::stride]
    nx=gx[y,x]/magnitude[y,x];ny=gy[y,x]/magnitude[y,x]
    bins=2;bh=(roi.shape[0]+1)//bins;bw=(roi.shape[1]+1)//bins
    candidates=[]
    for radius in range(round(.08*height),round(.32*height),3):
        votes=np.zeros(bh*bw,np.int32)
        for sign in (-1,1):
            cx=np.rint((x+sign*radius*nx)/bins).astype(int)
            cy=np.rint((y+sign*radius*ny)/bins).astype(int)
            valid=(cx>=0)&(cx<bw)&(cy>=0)&(cy<bh)
            votes+=np.bincount(cy[valid]*bw+cx[valid],minlength=bh*bw)
        grid=votes.reshape(bh,bw)
        for _ in range(3):
            index=int(np.argmax(votes))
            strength=int(votes[index])
            if not strength:break
            cy,cx=divmod(int(index),bw)
            candidates.append((strength,cx*bins,cy*bins,radius))
            separation=max(4,round(.006*height))
            grid[max(0,cy-separation):cy+separation+1,max(0,cx-separation):cx+separation+1]=0
    candidates.sort(reverse=True)
    # Raw neighbouring peaks must not crowd a separate weaker valid circle out.
    diverse=[]
    for row in candidates:
        _,cx,cy,radius=row
        if any(math.hypot(cx-px,cy-py)<max(8,.012*height) and abs(radius-pr)<3
               for _,px,py,pr in diverse):continue
        diverse.append(row)
        if len(diverse)==30:break
    r,g,b=roi.astype(np.int16).transpose(2,0,1)
    map_pixels=((np.abs(r-g)<=2)&(np.abs(r-b)<=2)&(r>=105)&(r<=220))|(
        (np.abs(r-g)<=2)&(r-b>=20)&(r-b<=45)&(r>=140)&(r<=220))
    yy,xx=np.mgrid[:roi.shape[0],:roi.shape[1]]
    angle=np.linspace(0,2*np.pi,720,endpoint=False)
    found=[]
    for votes,cx,cy,radius in diverse:
        initial=(cx,cy)
        for _ in range(3):
            dx=x-cx;dy=y-cy;distance=np.hypot(dx,dy)
            keep=(np.abs(distance-radius)<3)&(np.abs((dx*nx+dy*ny)/np.maximum(distance,1))>.82)
            if keep.sum()<80:break
            px=x[keep].astype(float);py=y[keep].astype(float)
            fit=np.linalg.lstsq(np.column_stack((2*px,2*py,np.ones(len(px)))),px*px+py*py,rcond=None)[0]
            cx,cy=fit[:2];radius=float(np.sqrt(max(0,fit[2]+cx*cx+cy*cy)))
        if (not all(math.isfinite(v) for v in (cx,cy,radius)) or not .08*height<=radius<=.32*height
                or math.hypot(cx-initial[0],cy-initial[1])>10
                or cx-radius<0 or cy-radius<0 or cx+radius>=roi.shape[1] or cy+radius>=roi.shape[0]):
            continue
        samples=[map_coordinates(grey,[cy+(radius+dr)*np.sin(angle),cx+(radius+dr)*np.cos(angle)],
                                 order=1,mode='constant',cval=np.nan) for dr in (0,-3,3)]
        contrast=samples[0]-(samples[1]+samples[2])/2
        if np.mean(contrast>1.5)<.72 or np.nanmedian(contrast)<2:
            continue
        count=int((map_pixels&((xx-cx)**2+(yy-cy)**2<(radius-5)**2)).sum())
        if count<max(750,.015*np.pi*radius**2):continue
        circle=Circle(float(cx),float(cy),radius)
        if found and any(math.hypot(circle.x-c.x,circle.y-c.y)>max(3,.005*height)
                         or abs(circle.radius-c.radius)>max(3,.02*c.radius) for c in found):
            return None
        found.append(circle)
    if not found:return None
    c=found[0]
    return Circle(c.x*scale,c.y*scale,c.radius*scale)
