"""Finite local contact planes. Geometry is in HU. All hull dimensions come from the caller."""
import numpy as np
from math import hypot,isfinite


class Soffit:
    def __init__(self,spec,ids):
        self.x0,self.x1=spec['x']
        self.z0,self.z1=spec['top']
        self.front,self.back=spec['y']
        self.tol=spec['margin']
        self.faces=spec['faces']
        self.exclude=spec['triangles']
        self.oblique=spec.get('oblique')
        if self.oblique is not None:
            o=self.oblique
            if not (0<o['lateral']<=1 and 0<o['vertical']<=.25 and self.z0-20<=o['min_top']<=self.z0):
                raise ValueError('invalid oblique range')
        self.patch=spec['patch']
        values=[self.x0,self.x1,self.z0,self.z1,self.front,self.back,self.tol]
        if not (all(type(v) in (float,int) and isfinite(v) for v in values)
                and 0<self.x1-self.x0<=128 and 0<self.z1-self.z0<=128 and 0<self.back-self.front<=128
                and 0<=self.tol<1 and self.patch<0 and self.exclude and np.isin(self.exclude,ids).all()
                and len(self.faces)==2 and all(len(f)==3 and all(isfinite(v) for v in f) and f[2]>0 for f in self.faces)):
            raise ValueError('invalid local contact planes')

    def contact(self,c,d,h):
        oblique=d[0]!=0 or d[2]!=0
        if not self.x0<=c[0]<=self.x1 or min(c[1],c[1]+d[1])>self.back:
            return None
        if oblique and (not self.oblique or d[1]<=0 or not self.x0<=c[0]+d[0]<=self.x1
                        or abs(d[0])>self.oblique['lateral']*d[1]+1e-9
                        or abs(d[2])>self.oblique['vertical']*d[1]+1e-9):
            return None
        if h[0]!=h[1] or not 0<h[0]<=h[2]:
            return None
        top=c[2]+h[2]
        minimum=self.oblique['min_top'] if oblique else self.z0
        if not minimum-self.tol-1e-6<=top<=self.z1+1e-6:
            return None
        radius=h[0]+2*self.tol
        cap=top-h[0]
        # The free boundary is the first of a mesh slope and a beveled clip face.
        face=min((y+(z-cap)*k-radius*hypot(1,k),k) for y,z,k in self.faces)
        edge,k=max((self.front-radius,0.),face)
        if c[1]>self.back or max(c[1],c[1]+d[1])<self.front-radius:
            return None
        if oblique:
            # The sweep must enter the front half-space AND either inclined half-space.
            face_time=min(((y+(z-cap)*m-radius*hypot(1,m)-c[1])/(d[1]+m*d[2]),m)
                          for y,z,m in self.faces)
            t,k=max(((self.front-radius-c[1])/d[1],0.),face_time)
            t=max(t,0.)
            if not minimum-self.tol-1e-6<=top+min(t,1.)*d[2]<=self.z1+1e-6:return None
            return (t if t<=1 else None),np.array([0.,-1.,-k])/hypot(1,k)
        if c[1]>=edge:
            t=0.
        elif d[1]<=0 or c[1]+d[1]<edge:
            t=None
        else:
            t=(edge-c[1])/d[1]
        return t,np.array([0.,-1.,-k])/hypot(1,k)
