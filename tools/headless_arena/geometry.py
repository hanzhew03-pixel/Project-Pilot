"""Read-only HU triangle scene. Parametric sweeps use t in [0,1]."""
from pathlib import Path
from soffit import Soffit
import json
import numpy as np

ROOT = Path.cwd() / 'extracted'
I = np.eye(3)
EPS = 1e-8


def obb(p):
    # Only rotation (dimensionless) comes from the OBB record.
    return np.array(p['center_hu']), np.array(p['size_hu'])/2, np.array(p['obb_m']['axes_columns'])


class Grid:
    """XY hash grid with exact XYZ broadphase. Each triangle visits all touched cells."""
    def __init__(self, tri, cell=128):
        self.cell = cell
        self.lo, self.hi = tri.min(1), tri.max(1)
        self.bound_min,self.bound_max = self.lo.min(0),self.hi.max(0)
        a,b = [np.floor(v[:,:2]/cell).astype('i') for v in (self.lo,self.hi)]
        size = b-a+1
        count = size.prod(1)
        ids = np.repeat(np.arange(len(tri),dtype='i'),count)
        offset = np.arange(len(ids))-(count.cumsum()-count)[ids]
        x = a[ids,0]+offset%size[ids,0]
        y = a[ids,1]+offset//size[ids,0]
        key = x+65536*y
        order = key.argsort(kind='stable')
        keys,starts = np.unique(key[order],return_index=True)
        self.cells = dict(zip(map(int,keys),np.split(ids[order],starts[1:])))

    def query(self, lo, hi):
        lo,hi = np.maximum(lo,self.bound_min),np.minimum(hi,self.bound_max)
        if (lo>hi).any():
            return np.empty(0,'i')
        (x,y),(X,Y) = np.floor(np.array([lo[:2],hi[:2]])/self.cell).astype(int)
        parts = [self.cells[k] for j in range(y,Y+1) for i in range(x,X+1)
                 if (k:=i+65536*j) in self.cells]
        if not parts:
            return np.empty(0,'i')
        idx = parts[0] if len(parts)==1 else np.unique(np.concatenate(parts))
        return idx[((self.lo[idx]<=hi)&(self.hi[idx]>=lo)).all(1)]


def sat(center, delta, half, axes, low, high,rounded=False):
    """Continuous separating-axis test, including edge cross axes and initial overlap."""
    norm = np.linalg.norm(axes,axis=2)
    valid = norm>1e-10
    scale = np.where(valid,norm,1)
    axes = axes/scale[:,:,None]
    radius = abs(axes)@half
    if rounded=='cylinder':
        radius=np.linalg.norm(axes[:,:,:2],axis=2)*half[0]+abs(axes[:,:,2])*half[2]
    elif rounded:
        radius = np.where((abs(axes[:,:,0])>0)&(abs(axes[:,:,1])>0),half[0],radius)
    proj = axes@center
    l,h = low/scale-radius-proj, high/scale+radius-proj
    speed = axes@delta
    moving = (abs(speed)>1e-12)&valid
    denom = np.where(moving,speed,1)
    a,b = l/denom,h/denom
    enter = np.where(moving,np.minimum(a,b),-np.inf)
    exit = np.where(moving,np.maximum(a,b),np.inf)
    start,end = enter.max(1),exit.min(1)
    ok = (~valid|moving|((l<=EPS)&(h>=-EPS))).all(1)
    ok &= (start<=end+EPS)&(start<=1+EPS)&(end>=-EPS)
    row = np.arange(len(start))
    col = enter.argmax(1)
    normal = axes[row,col]*(-np.sign(speed[row,col]))[:,None]
    return np.where(ok,start.clip(0,1),np.inf),normal


def triangles(tri, center, delta, half):
    edges = np.roll(tri,-1,axis=1)-tri
    face = np.cross(edges[:,0],edges[:,1])
    cross = np.cross(edges[:,:,None,:],I).reshape(len(tri),9,3)
    axes = np.concatenate((np.broadcast_to(I,tri.shape),face[:,None,:],cross),axis=1)
    proj = tri@axes.transpose(0,2,1)
    t,n = sat(center,delta,half,axes,proj.min(1),proj.max(1))
    t[np.linalg.norm(face,axis=1)<1e-9] = np.inf
    return t,n


def cylinder_sweep(tri,c,d,h):
    """Flat-ended round hull against the existing triangles in surveyed regions."""
    angles=np.deg2rad(np.arange(180))
    lines=np.column_stack((np.cos(angles),np.sin(angles),np.zeros_like(angles)))
    lines=np.vstack([lines,[0,0,1]])
    edges=np.roll(tri,-1,axis=1)-tri
    face=np.cross(edges[:,0],edges[:,1])
    cross=np.cross(edges[:,:,None,:],lines).reshape(len(tri),-1,3)
    axes=np.concatenate([np.broadcast_to(lines,(len(tri),*lines.shape)),face[:,None,:],cross],axis=1)
    proj=tri@axes.transpose(0,2,1)
    t,n=sat(c,d,h,axes,proj.min(1),proj.max(1),rounded='cylinder')
    t[np.linalg.norm(face,axis=1)<1e-9]=np.inf
    return t,n


def boxes(c,h,r, center,delta,half):
    extra = np.cross(r[:,:,None,:],I).reshape(len(r),9,3)
    axes = np.concatenate((np.broadcast_to(I,r.shape),r,extra),axis=1)
    mid = (axes@c[:,:,None])[:,:,0]
    rad = (abs(axes@r.transpose(0,2,1))@h[:,:,None])[:,:,0]
    return sat(center,delta,half,axes,mid-rad,mid+rad)


def bevel_sweep(p,e,c,d,h):
    # The local probes match a hull with horizontal diagonal support planes.
    axes=np.broadcast_to(np.vstack((I,[[1.,1.,0.],[1.,-1.,0.]])),(len(p),5,3))
    mid=(axes@p[:,:,None])[:,:,0]
    extent=(abs(axes)@e[:,:,None])[:,:,0]
    return sat(c,d,h,axes,mid-extent,mid+extent,rounded=True)


class Geometry:
    def __init__(self, root=ROOT):
        root = Path(root)
        u,m = [json.loads((root/(k+'.json')).read_bytes()) for k in ('urban_blocks','arena_segments_meta')]
        self.props = {p['sprp_index']:p for p in u['static_props']}
        for p in self.props.values():
            c,h,r = obb(p)
            extent = h@abs(r)
            if max(abs(np.array(p['aabb_hu']['maxs'])-c-extent).max(),
                   abs(np.array(p['aabb_hu']['mins'])-c+extent).max())>1e-4:
                raise ValueError('OBB axes mismatch')
        self.unknown = {p['sprp_index'] for p in u['warnings']['unknown_solid_props']}
        self.spawns = u['metadata']['spawns']['spawnpoints']
        self.frontline = u['metadata']['spawns']['info_frontline']
        self.segments = {s['id']:s for s in m['spatial_segments'] if s['is_active']}
        self.grid_meta = m['grid']
        self.clips = u['player_clips']
        exclusive = set(m['exclusive_player_clips_audit']['primitive_indices'])
        if exclusive != {r['primitive_index'] for r in self.clips if not r['also_titan_clip']}:
            raise ValueError('exclusive mask mismatch')
        with np.load(root/'angel_city_collision.npz') as a, np.load(root/'angel_city_collision_core_index.npz') as b:
            if not all(np.isclose(z['hu_to_m'].item(),.01905) for z in (a,b)):
                raise ValueError('invalid units')
            mask = b['core_intersect_mask']
            self.source_ids = np.flatnonzero(mask)
            self.bounds = np.array([b['core_min_hu'],b['core_max_hu']],float)
            self.tri = a['tricoll_vertices_hu'][a['tricoll_triangles'][mask]]
            self.tri.flags.writeable = False
            self.headers = a['tricoll_triangle_header_index'][mask]
            present = set(map(int,np.unique(self.headers)))
            low,high = a['cm_brushes_aabb_min_hu'],a['cm_brushes_aabb_max_hu']
            for name,key in [('primitive_indices','primitive_index'),('target_indices','target_index'),('type_codes','type_code')]:
                if not np.array_equal(a['player_clip_'+name],[r[key] for r in self.clips]):
                    raise ValueError('clip index mismatch')
            if not np.array_equal(a['player_clip_content_mask'],[int(r['content_mask'],16) for r in self.clips]):
                raise ValueError('content mismatch')
        counts = (len(self.tri),len(self.props),len(self.unknown),len(self.spawns),len(self.frontline),
                  len(self.clips),len(exclusive),len(self.segments))
        if counts!=(748310,11270,30,478,18,17831,675,162):
            raise ValueError(counts)
        self.grid = Grid(self.tri)
        self.layers = {'off':None}
        self.audit = {}
        for mode in ('exclusive','all'):
            data,ids,missing,shared = [],[],[],[]
            for r in self.clips:
                i,k = r['primitive_index'],r['target_index']
                if mode=='exclusive' and i not in exclusive:
                    continue
                if r['type']=='TRICOLL':
                    (shared if k in present else missing).append(i)
                    continue
                if r['type']=='BRUSH':
                    l,h = low[k].astype(float),high[k].astype(float)
                    shape = ((l+h)/2,(h-l)/2,I)
                elif k in self.props and k not in self.unknown:
                    shape = obb(self.props[k])
                else:
                    missing.append(i)
                    continue
                data.append(shape)
                ids.append(i)
            c,h,rot = map(np.array,zip(*data))
            ext = np.einsum('nij,ni->nj',abs(rot),h)
            self.layers[mode]=(np.array(ids),c,h,rot,c-ext,c+ext)
            self.audit[mode]=dict(proxies=len(ids),shared_tricoll=len(shared),unresolved=missing,
                                  total=len(ids)+len(shared)+len(missing))


        self.reload_clips()

    def reload_clips(self,path=Path(__file__).with_name('clip_patch.json')):
        """Add experimental layers from exclusive proxies; no changes to base or raw modes."""
        spec=json.loads(Path(path).read_bytes())
        ids,c,h,r,lo,hi=self.layers['exclusive']
        chosen=set(spec['ids'])
        if not chosen or not chosen<=set(ids) or not set(map(int,spec['replace']))<=chosen:
            raise ValueError('unknown proxy')
        replace=set(map(int,spec['replace']))
        extra=[]
        for i in replace:
            row=spec['replace'][str(i)]
            j,=np.flatnonzero(ids==i)
            if not (np.allclose(lo[j],row['original_min'],atol=.001,rtol=0) and
                    np.allclose(hi[j],row['original_max'],atol=.001,rtol=0)):
                raise ValueError('wrong map revision')
            for a,b in row['boxes']:
                a,b=np.array(a,float),np.array(b,float)
                if a.shape!=(3,) or b.shape!=(3,) or not ((a<b)&(a>=lo[j]-128)&(b<=hi[j]+128)).all():
                    raise ValueError('invalid replacement')
                extra.append((i,(a+b)/2,(b-a)/2,I,a,b))
        if not extra:
            raise ValueError('no measured volumes')
        # Negative handles are local probes, never original primitive identifiers.
        solids=spec.get('surfaces',{})
        measured=spec.get('measured',{})
        if set(solids)&set(measured):
            raise ValueError('duplicate probe id')
        for key,(a,b) in {**measured,**solids}.items():
            a,b=np.array(a,float),np.array(b,float)
            if (int(key)>=0 or a.shape!=(3,) or b.shape!=(3,) or
                    not ((self.bounds[0]<=a)&(a<b)&(b<=self.bounds[1])&(b-a<=128)).all()):
                raise ValueError('invalid measured region')
            extra.append((int(key),(a+b)/2,(b-a)/2,I,a,b))
        patch={}
        for name,selected in [('calibrated',chosen),('exclusive_adjusted',set(ids))]:
            keep=np.isin(ids,list(selected-replace))
            # Full-mask surfaces are excluded from the PLAYER_CLIP-only variant.
            use=[row for row in extra if name=='calibrated' or str(row[0]) not in solids]
            patch[name]=tuple(np.concatenate((old[keep],np.array(new))) for old,new in
                              zip(self.layers['exclusive'],zip(*use)))
        profile=Soffit(spec['soffit'],self.source_ids) if 'soffit' in spec else None
        if profile and str(profile.patch) not in solids:
            raise ValueError('missing measured contact region')
        sections=spec.get('ramp_sections',[])
        for q in sections:
            for key in ('x','y','at'):
                if len(q[key])!=2 or not np.isfinite(q[key]).all():raise ValueError('ramp bounds')
            if not (0<q['x'][1]-q['x'][0]<=32 and 0<q['y'][1]-q['y'][0]<=512 and 0<abs(q['grade'])<1):
                raise ValueError('ramp extent')
        bevel=spec.get('bevel',[])
        if not isinstance(bevel,list) or not all(type(i) is int and str(i) in solids for i in bevel):
            raise ValueError('unknown bevel')
        sections3d=spec.get('cylinder_sections',[])
        for region in sections3d:
            coords=np.asarray(region['bounds'],dtype=float)
            if not (type(region.get('padding')) in (int,float) and 0<=region['padding']<.25):
                raise ValueError('invalid capsule margin')
            if coords.shape!=(2,3) or not np.isfinite(coords).all() or not (np.all(coords[1]>coords[0]) and np.all(coords[1]-coords[0]<=256)):
                raise ValueError('invalid capsule scope')
        flat=spec.get('vertical_probes')
        if flat is not None:
            ids6=flat.get('triangles',[])
            if (not ids6 or any(type(x) is not int or x<0 for x in ids6)
                    or len(set(ids6))!=len(ids6) or not set(ids6)<=set(self.source_ids)
                    or any(type(flat.get(k)) not in (int,float) or not np.isfinite(flat[k])
                           for k in ('z','padding','max_half'))
                    or not 0<flat['padding']<.25 or not 0<flat['max_half']<=2):
                raise ValueError('invalid support probe')
            if not np.all(self.tri[np.isin(self.source_ids,ids6),:,2]==flat['z']):
                raise ValueError('nonplanar support')
        self.vertical_probes=flat
        self.cylinder_sections=sections3d
        self.bevel=tuple(bevel)
        self.ramp_sections=sections
        self.layers.update(patch)
        self.soffit=profile

    def trace(self, origin, delta, half=(0,0,0), mode='off', layer_only=False):
        """Return (fraction, contact normal, layer, original id) or None."""
        c,d,h = [np.asarray(x,float) for x in (origin,delta,half)]
        if any(x.shape!=(3,) or not np.isfinite(x).all() for x in (c,d,h)) or (h<0).any():
            raise ValueError('invalid sweep')
        # Match capsule bottom support in the two surveyed strips only.
        if mode=='calibrated' and not layer_only and 0<h[0]==h[1]<=h[2]:
            for q in getattr(self,'ramp_sections',()):
                if not (q['x'][0]<=c[0]<=q['x'][1] and q['y'][0]<=c[1]<=q['y'][1]):continue
                grade=q['grade']
                level=q['at'][1]+grade*(c[1]-q['at'][0])
                if abs(c[2]-h[2]-level)>12:continue
                lift=h[0]*(1+abs(grade)-np.hypot(1,grade))
                z=np.array([0.,0.,lift/2])
                c,h=c+z,h-z
                break
        lo,hi = np.minimum(c,c+d)-h-EPS,np.maximum(c,c+d)+h+EPS
        hit = None
        profile=getattr(self,'soffit',None) if mode=='calibrated' and not layer_only else None
        local=profile.contact(c,d,h) if profile else None
        if local and local[0] is not None:
            hit=(float(local[0]),local[1],'soffit',profile.patch)
        if not layer_only:
            regions=()
            if mode=='calibrated' and 0<h[0]==h[1]<=h[2]:
                regions=[q for q in getattr(self,'cylinder_sections',())
                         if (hi>=q['bounds'][0]).all() and (lo<=q['bounds'][1]).all()]
            padding=max((q['padding'] for q in regions),default=0.)
            pad=getattr(self,'vertical_probes',None) if mode=='calibrated' else None
            if not (pad and d[2]<0 and not d[:2].any() and 0<h[0]==h[1]==h[2]<=pad['max_half']
                    and c[2]-h[2]>pad['z']+pad['padding'] and lo[2]<=pad['z']+pad['padding']):
                pad=None
            lower=lo-[0,0,pad['padding']] if pad else lo
            idx = self.grid.query(lower-padding,hi+padding) if padding else self.grid.query(lower,hi)
            if local:
                idx=idx[~np.isin(self.source_ids[idx],profile.exclude)]
            if len(idx):
                t,n = triangles(self.tri[idx].astype(float),c,d,h)
                if pad:
                    small=np.flatnonzero(np.isin(self.source_ids[idx],pad['triangles']))
                    if len(small):
                        # TraceHull expands the floor contact. An exact endpoint still reports fraction 1.
                        t[small],n[small]=triangles(self.tri[idx[small]].astype(float),c,d,h+[0,0,pad['padding']])
                        t[small[t[small]>=1.-1e-12]]=np.inf
                if regions:
                    for region in regions:
                        left,right=region['bounds']
                        if np.any(hi<left) or np.any(lo>right):continue
                        shape=h+region['padding']
                        broad,_=triangles(self.tri[idx].astype(float),c,d,shape)
                        contacts=np.flatnonzero(np.isfinite(broad))
                        if not len(contacts):continue
                        at=c+broad[contacts,None]*d
                        sub=contacts[((at>=left)&(at<=right)).all(1)]
                        if len(sub):t[sub],n[sub]=cylinder_sweep(self.tri[idx[sub]].astype(float),c,d,shape)
                j = t.argmin()
                if np.isfinite(t[j]) and (not hit or t[j]<hit[0]-EPS):
                    hit = float(t[j]),n[j],'tri',int(self.source_ids[idx[j]])
        if self.layers[mode] is not None:
            ids,p,e,r,l,b = self.layers[mode]
            use = ((l<=hi)&(b>=lo)).all(1)
            if local:use &= ids!=profile.patch
            if use.any():
                t,n = boxes(p[use],e[use],r[use],c,d,h)
                if mode=='calibrated' and getattr(self,'bevel',()) and h[0]==h[1]:
                    mask=np.isin(ids[use],self.bevel)
                    if mask.any():
                        t[mask],n[mask]=bevel_sweep(p[use][mask],e[use][mask],c,d,h)
                j = t.argmin()
                if np.isfinite(t[j]) and (not hit or t[j]<hit[0]-EPS):
                    hit = float(t[j]),n[j],'clip',int(ids[use][j])
        return hit


def capsule_overlap(g,feet,radius,height):
    """Vertical capsule vs TRICOLL only. Closest features: faces, edges, vertices."""
    p=np.asarray(feet,float)
    if not (p.shape==(3,) and np.isfinite(p).all() and 0<2*radius<=height<np.inf):
        raise ValueError('capsule dimensions')
    ids=g.grid.query(p-[radius,radius,0],p+[radius,radius,height])
    if not len(ids):
        return False
    tri=g.tri[ids].astype(float)
    edge=np.roll(tri,-1,axis=1)-tri
    n=np.cross(edge[:,0],edge[:,1])
    good=np.linalg.norm(n,axis=1)>1e-9
    if not good.any():
        return False
    n,tri,edge=n[good],tri[good],edge[good]
    n/=np.linalg.norm(n,axis=1)[:,None]
    a,b=p+[0,0,radius],p+[0,0,height-radius]
    # Face interiors at endpoints or a spine-plane crossing.
    dist=np.einsum('ij,ij->i',a-tri[:,0],n)
    dz=n[:,2]*(b[2]-a[2])
    t=np.divide(-dist,dz,out=np.zeros_like(dz),where=abs(dz)>1e-14).clip(0,1)
    for q in (a,b,a+t[:,None]*(b-a)):
        v=np.broadcast_to(q,n.shape)[:,None,:]-tri
        inside=(np.einsum('ijk,ik->ij',np.cross(edge,v),n)>=-EPS).all(1)
        if (inside & (abs(np.einsum('ij,ij->i',v[:,0],n))<=radius+EPS)).any():
            return True
    # Closest edge to either cap or the interior of the vertical spine.
    u=tri.reshape(-1,3)
    e=edge.reshape(-1,3)
    for q,k in [(a,3),(b,3),(a,2)]:
        part=e[:,:k]
        denom=(part*part).sum(1)
        proj=((q-u)[:,:k]*part).sum(1)
        t=np.divide(proj,denom,out=np.zeros_like(proj),where=denom>0).clip(0,1)
        point=u+t[:,None]*e
        diff=point-q
        if k==2:
            diff[:,2]=point[:,2]-point[:,2].clip(a[2],b[2])
        if ((diff*diff).sum(1)<=(radius+EPS)**2).any():
            return True
    return False
