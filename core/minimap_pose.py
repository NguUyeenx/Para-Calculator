"""Sunset image registration. Observed XY/yaw, not game-memory or terrain Z."""
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter,map_coordinates,rotate
from scipy.optimize import least_squares
from scipy.signal import fftconvolve

ASSET=Path(__file__).resolve().parent.parent/'assets/maps/sunset_fog.png'

@dataclass(frozen=True)
class PoseEstimate:
    x: float
    y: float
    yaw_deg: float
    score: float

def map_mask(rgb):
    values=np.asarray(rgb)
    if values.ndim!=3 or values.shape[2]!=3 or values.dtype!=np.uint8:
        raise ValueError('Minimap frame must be uint8 RGB')
    r,g,b=values.astype(np.int16).transpose(2,0,1)
    grey=(np.abs(r-g)<=2)&(np.abs(r-b)<=2)&(r>=105)&(r<=220)
    site=(np.abs(r-g)<=2)&(r-b>=20)&(r-b<=45)&(r>=140)&(r<=220)
    return grey|site

class MinimapLocalizer:
    """Rotate + centered-player mode. Rejects weak or ambiguous image matches.

    Thresholds constrain image observations; they are not physical tuning or
    percentages of world-coordinate accuracy. Raw rotation is only a hint.
    """
    def __init__(self):
        metadata=json.loads(ASSET.with_suffix('.json').read_text())
        if hashlib.sha256(ASSET.read_bytes()).hexdigest()!=metadata['png_sha256']:
            raise ValueError('Minimap source texture checksum mismatch')
        self.alpha=np.asarray(Image.open(ASSET).convert('RGBA'))[:,:,3]>200
        self.smooth=gaussian_filter(self.alpha.astype(float),1.5)
        self.previous=None
        self.last_search=None

    def reset(self):
        self.previous=None

    def locate(self,rgb,center,radius,zoom,*,raw_rotation=0.):
        if not all(math.isfinite(float(v)) for v in (*center,radius,zoom,raw_rotation)):
            raise ValueError('Nonfinite minimap geometry')
        if radius<30 or not .1<=zoom<=5 or min(rgb.shape[:2])<32:
            raise ValueError('Unsupported minimap ROI')
        yy,xx=np.mgrid[:rgb.shape[0],:rgb.shape[1]]
        valid=(xx-center[0])**2+(yy-center[1])**2<=(radius-3)**2
        observation=map_mask(rgb)&valid
        if observation.sum()<500:
            self.reset();return None
        smooth_observation=gaussian_filter(observation.astype(float),.7)
        grid_y,grid_x=np.mgrid[:rgb.shape[0]:6,:rgb.shape[1]:6]
        keep=valid[::6,::6]
        x,y=grid_x[keep].astype(float),grid_y[keep].astype(float)
        target=smooth_observation[::6,::6][keep]

        def prediction(params):
            angle,cx,cy,scale=params
            theta=math.radians(angle);c,s=math.cos(theta),math.sin(theta)
            dx,dy=x-cx,y-cy
            return map_coordinates(self.smooth,
                [511.5+(s*dx+c*dy)/scale,511.5+(c*dx-s*dy)/scale],
                order=1,mode='constant',cval=0,prefilter=False)

        def refine(initial):
            fit=least_squares(lambda p:prediction(p)-target,initial,
                bounds=([initial[0]-5,initial[1]-20,initial[2]-20,initial[3]*.94],
                        [initial[0]+5,initial[1]+20,initial[2]+20,initial[3]*1.06]),
                loss='soft_l1',f_scale=.2,max_nfev=20,diff_step=1e-3)
            predicted=prediction(fit.x)
            score=float(2*np.dot(predicted,target)/max(predicted.sum()+target.sum(),1))
            mse=float(np.mean((predicted-target)**2))
            return fit.x,score,mse

        fit=None
        if self.previous is not None:
            p,old_raw=self.previous
            delta=raw_rotation-old_raw
            theta=math.radians(delta);c,s=math.cos(theta),math.sin(theta)
            dx,dy=p[1]-center[0],p[2]-center[1]
            initial=[p[0]+delta,center[0]+c*dx+s*dy,center[1]-s*dx+c*dy,p[3]]
            fit=refine(initial)
            self.last_search='tracking'
            if fit[1]<.86 or fit[2]>.025:
                fit=None
        if fit is None:
            self.last_search='acquisition'
            down=2
            width=round(2*radius*zoom/down)
            if not 16<=width<=768:
                self.reset();return None
            base=np.asarray(Image.fromarray(self.alpha.astype(np.uint8)*255).resize(
                (width,width),Image.Resampling.BILINEAR),dtype=np.float32)/255
            obs=observation[::down,::down].astype(np.float32)
            validity=valid[::down,::down].astype(np.float32)
            candidates=[]
            for angle in range(0,360,5):
                template=rotate(base,angle,reshape=True,order=1,prefilter=False)
                overlap=fftconvolve(obs,template[::-1,::-1],mode='full')
                count=fftconvolve(validity,template[::-1,::-1],mode='full')
                scores=2*overlap/np.maximum(obs.sum()+count,1)
                iy,ix=np.unravel_index(np.argmax(scores),scores.shape)
                left=(ix-template.shape[1]+1)*down
                top=(iy-template.shape[0]+1)*down
                initial=[angle,left+(template.shape[1]-1)*down/2,
                         top+(template.shape[0]-1)*down/2,width*down/1024]
                candidates.append((float(scores[iy,ix]),initial))
            candidates.sort(key=lambda row:-row[0])
            best_score,initial=candidates[0]
            alternate=max((score for score,p in candidates
                if abs((p[0]-initial[0]+180)%360-180)>=25),default=0.)
            if best_score<.84 or best_score-alternate<.08:
                self.reset();return None
            fit=refine(initial)
        parameters,score,mse=fit
        if score<.86 or mse>.025:
            self.reset();return None
        angle,cx,cy,scale=parameters
        theta=math.radians(angle);c,s=math.cos(theta),math.sin(theta)
        dx,dy=center[0]-cx,center[1]-cy
        u=(512+(c*dx-s*dy)/scale)/1024
        v=(512+(s*dx+c*dy)/scale)/1024
        if not 0<=u<=1 or not 0<=v<=1:
            self.reset();return None
        self.previous=(parameters.copy(),float(raw_rotation))
        return PoseEstimate(float(200+(0.5-v)*12800),float((u-.5)*12800),
                            float((angle+180)%360-180),score)
