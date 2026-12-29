"""Read-only HU triangle scene. Parametric sweeps use t in [0,1]."""
from collections import OrderedDict
import json
import math
from pathlib import Path
from soffit import Soffit
import numpy as np

ROOT = Path.cwd() / 'extracted'
I = np.eye(3)
EPS = 1e-8
_EMPTY_I = np.empty(0, 'i')
_CROSS_E_X = np.array([1.0, 0.0, 0.0])


def _precompute_tri_sat(tri):
    """Precompute unit SAT axes, scaled triangle bounds, valid & degenerate masks."""
    n = len(tri)
    tri64 = np.asarray(tri, dtype=np.float64)
    v0 = tri64[:, 0]
    v1 = tri64[:, 1]
    v2 = tri64[:, 2]
    e0 = v1 - v0
    e1 = v2 - v1
    e2 = v0 - v2

    # Explicit cross product e0 x e1 (avoids np.cross / np.moveaxis overhead).
    fx = e0[:, 1] * e1[:, 2] - e0[:, 2] * e1[:, 1]
    fy = e0[:, 2] * e1[:, 0] - e0[:, 0] * e1[:, 2]
    fz = e0[:, 0] * e1[:, 1] - e0[:, 1] * e1[:, 0]
    face_norm = np.sqrt(fx * fx + fy * fy + fz * fz)
    deg = face_norm < 1e-9

    axes = np.zeros((n, 13, 3), dtype=np.float64)
    axes[:, 0, 0] = 1.0
    axes[:, 1, 1] = 1.0
    axes[:, 2, 2] = 1.0
    axes[:, 3, 0] = fx
    axes[:, 3, 1] = fy
    axes[:, 3, 2] = fz
    # e x (1,0,0) = (0, ez, -ey); e x (0,1,0) = (-ez, 0, ex); e x (0,0,1) = (ey, -ex, 0)
    for k, e in enumerate((e0, e1, e2)):
        base = 4 + 3 * k
        axes[:, base, 1] = e[:, 2]
        axes[:, base, 2] = -e[:, 1]
        axes[:, base + 1, 0] = -e[:, 2]
        axes[:, base + 1, 2] = e[:, 0]
        axes[:, base + 2, 0] = e[:, 1]
        axes[:, base + 2, 1] = -e[:, 0]

    norm = np.sqrt(np.einsum('ijk,ijk->ij', axes, axes))
    valid = norm > 1e-10
    scale = np.where(valid, norm, 1.0)
    axes /= scale[:, :, None]
    # Project all 3 vertices onto already-normalized axes.
    p0 = np.einsum('ij,ikj->ik', v0, axes)
    p1 = np.einsum('ij,ikj->ik', v1, axes)
    p2 = np.einsum('ij,ikj->ik', v2, axes)
    low = np.minimum(np.minimum(p0, p1), p2)
    high = np.maximum(np.maximum(p0, p1), p2)
    abs_axes = np.abs(axes)
    face_n = np.ascontiguousarray(axes[:, 3])
    face_cross = np.ascontiguousarray(np.column_stack((fx, fy, fz)))
    v0_c = np.ascontiguousarray(v0)
    e0_c = np.ascontiguousarray(e0)
    e2_neg = np.ascontiguousarray(v2 - v0)
    return (
        axes, abs_axes, low, high, valid, deg,
        face_n, face_cross, v0_c, e0_c, e2_neg,
    )


def _sat_precomputed(center, delta, half, axes, abs_axes, low, high, valid, deg):
    """Continuous SAT against precomputed normalized triangle axes."""
    if half[0] == 0.0 and half[1] == 0.0 and half[2] == 0.0:
        proj = axes @ center
        l = low - proj
        h = high - proj
    else:
        radius = abs_axes @ half
        proj = axes @ center
        l = low - radius - proj
        h = high + radius - proj
    speed = axes @ delta
    moving = (np.abs(speed) > 1e-12) & valid
    denom = np.where(moving, speed, 1.0)
    a = l / denom
    b = h / denom
    enter = np.where(moving, np.minimum(a, b), -np.inf)
    exit_ = np.where(moving, np.maximum(a, b), np.inf)
    start = enter.max(1)
    end = exit_.min(1)
    ok = (~valid | moving | ((l <= EPS) & (h >= -EPS))).all(1)
    ok &= (start <= end + EPS) & (start <= 1.0 + EPS) & (end >= -EPS) & (~deg)
    t = np.where(ok, np.minimum(np.maximum(start, 0.0), 1.0), np.inf)
    row = np.arange(len(start))
    col = enter.argmax(1)
    normal = axes[row, col] * (-np.sign(speed[row, col]))[:, None]
    return t, normal


def _sat_precomputed_min(center, delta, half, axes, abs_axes, low, high, valid, deg):
    """Return (best_t, best_normal, best_j) without computing normals for losing triangles."""
    if half[0] == 0.0 and half[1] == 0.0 and half[2] == 0.0:
        proj = axes @ center
        l = low - proj
        h = high - proj
    else:
        radius = abs_axes @ half
        proj = axes @ center
        l = low - radius - proj
        h = high + radius - proj
    speed = axes @ delta
    moving = (np.abs(speed) > 1e-12) & valid
    denom = np.where(moving, speed, 1.0)
    a = l / denom
    b = h / denom
    enter = np.where(moving, np.minimum(a, b), -np.inf)
    exit_ = np.where(moving, np.maximum(a, b), np.inf)
    start = enter.max(1)
    end = exit_.min(1)
    ok = (~valid | moving | ((l <= EPS) & (h >= -EPS))).all(1)
    ok &= (start <= end + EPS) & (start <= 1.0 + EPS) & (end >= -EPS) & (~deg)
    if not ok.any():
        return math.inf, None, -1
    t = np.where(ok, np.minimum(np.maximum(start, 0.0), 1.0), np.inf)
    j = int(t.argmin())
    tj = float(t[j])
    if not math.isfinite(tj):
        return math.inf, None, -1
    col = int(enter[j].argmax())
    s_val = float(speed[j, col])
    sign = -1.0 if s_val > 0.0 else (1.0 if s_val < 0.0 else 0.0)
    return tj, axes[j, col] * sign, j


def _ray_batch_triangles_min(center, deltas, deg, face_n, face_cross, v0, e0, e2_neg,
                             axes, abs_axes, low, high, valid, sat_parent_idx=None):
    """Exact multi-ray fan from a shared origin via 3 BLAS matmuls + SAT boundary fallback.

    Uses scalar triple product identities so tv, q = tv x e0, e2_neg x tv, and
    t_num = e2_neg . q are computed ONCE per triangle and shared across all M rays:
      det   = d . (e2_neg x e0) = d . (-face_cross)
      u_num = d . (e2_neg x tv)
      v_num = d . q
      t_val = t_num / det
    Any coplanar, grazing-edge, or endpoint-boundary pair falls back to exact 13-axis SAT.
    """
    m = len(deltas)
    # Per-triangle terms shared across all M rays (shape (K, 3) and (K,)):
    tv = center - v0
    qx = tv[:, 1] * e0[:, 2] - tv[:, 2] * e0[:, 1]
    qy = tv[:, 2] * e0[:, 0] - tv[:, 0] * e0[:, 2]
    qz = tv[:, 0] * e0[:, 1] - tv[:, 1] * e0[:, 0]
    q = np.column_stack((qx, qy, qz))
    t_num = e2_neg[:, 0] * qx + e2_neg[:, 1] * qy + e2_neg[:, 2] * qz
    # e2_neg x tv
    ux = e2_neg[:, 1] * tv[:, 2] - e2_neg[:, 2] * tv[:, 1]
    uy = e2_neg[:, 2] * tv[:, 0] - e2_neg[:, 0] * tv[:, 2]
    uz = e2_neg[:, 0] * tv[:, 1] - e2_neg[:, 1] * tv[:, 0]
    u_vec = np.column_stack((ux, uy, uz))

    # Three (M, 3) @ (3, K) -> (M, K) BLAS matmuls for all M rays at once!
    det = -(deltas @ face_cross.T)
    u_num = deltas @ u_vec.T
    v_num = deltas @ q.T

    d_len = np.sqrt((deltas * deltas).sum(1))[:, None]
    det_eps = 1e-6 * d_len + 1e-12
    not_deg = ~deg[None, :]
    good_det = not_deg & (np.abs(det) > det_eps)
    safe_det = np.where(good_det, det, 1.0)
    inv_det = np.where(good_det, 1.0 / safe_det, 0.0)
    u = u_num * inv_det
    v = v_num * inv_det
    t_val = t_num[None, :] * inv_det
    w = 1.0 - u - v

    margin = 1e-4
    interior = (
        good_det
        & (u > margin) & (v > margin) & (w > margin)
        & (t_val > margin) & (t_val < 1.0 - margin)
    )
    t_int = np.where(interior, t_val, np.inf)
    best_js = t_int.argmin(1)
    best_ts = t_int[np.arange(m), best_js]

    t_cap = np.where(np.isfinite(best_ts), best_ts + margin, 1.0 + margin)[:, None]
    band = (
        good_det
        & (~interior)
        & (u >= -margin) & (v >= -margin) & (w >= -margin)
        & (t_val >= -margin) & (t_val <= t_cap)
    )
    # A near-coplanar ray (~good_det) can ONLY reach a triangle plane within t in [0,1]
    # if |tv . face_n| <= |d . face_n| + EPS. Reject parallel planes far from origin!
    coplanar_cand = not_deg & (~good_det)
    if coplanar_cand.any():
        plane_dist = np.abs((tv * face_n).sum(1))[None, :]
        d_dot_n = np.abs(deltas @ face_n.T)
        coplanar_cand &= (plane_dist <= d_dot_n + 1e-6)
    need_sat = coplanar_cand | band
    any_sat = need_sat.any(1)

    zero_h = None
    out = []
    for r in range(m):
        bt = float(best_ts[r])
        if math.isfinite(bt):
            bj = int(best_js[r])
            fn = face_n[bj]
            s_val = float(fn @ deltas[r])
            sign = -1.0 if s_val > 0.0 else (1.0 if s_val < 0.0 else 0.0)
            bn = fn * sign
        else:
            bj = -1
            bn = None
        if any_sat[r]:
            sat_local = np.flatnonzero(need_sat[r])
            sat_sel = sat_local if sat_parent_idx is None else sat_parent_idx[sat_local]
            if zero_h is None:
                zero_h = np.zeros(3, dtype=np.float64)
            tj, nj, j_sub = _sat_precomputed_min(
                center, deltas[r], zero_h,
                axes[sat_sel], abs_axes[sat_sel], low[sat_sel], high[sat_sel], valid[sat_sel], deg[sat_local],
            )
            if j_sub >= 0:
                j_orig = int(sat_local[j_sub])
                if tj < bt - 1e-15 or (abs(tj - bt) <= 1e-15 and (bj < 0 or j_orig < bj)):
                    bt = tj
                    bn = nj
                    bj = j_orig
        out.append((bt, bn, bj))
    return out


def obb(p):
    # Only rotation (dimensionless) comes from the OBB record.
    return np.array(p['center_hu']), np.array(p['size_hu'])/2, np.array(p['obb_m']['axes_columns'])


class Grid:
    """XY hash grid with exact XYZ broadphase. Each triangle visits all touched cells."""
    def __init__(self, tri, cell=128):
        self.cell = cell
        self._inv_cell = 1.0 / float(cell)
        self.lo, self.hi = tri.min(1), tri.max(1)
        self._lo0 = np.ascontiguousarray(self.lo[:, 0])
        self._lo1 = np.ascontiguousarray(self.lo[:, 1])
        self._lo2 = np.ascontiguousarray(self.lo[:, 2])
        self._hi0 = np.ascontiguousarray(self.hi[:, 0])
        self._hi1 = np.ascontiguousarray(self.hi[:, 1])
        self._hi2 = np.ascontiguousarray(self.hi[:, 2])
        self.bound_min,self.bound_max = self.lo.min(0),self.hi.max(0)
        self._bmin = (float(self.bound_min[0]), float(self.bound_min[1]), float(self.bound_min[2]))
        self._bmax = (float(self.bound_max[0]), float(self.bound_max[1]), float(self.bound_max[2]))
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
        # Precompute full triangle SAT table for small/medium scenes; for huge
        # (e.g. 748k-triangle) scenes, use an O(1) per-triangle lazy slot pool capped
        # at 32,768 hot triangles (~31.5 MB max RAM, >99% hit rate as pilot moves).
        self._sat_full = _precompute_tri_sat(tri) if len(tri) <= 32768 else None
        if self._sat_full is None:
            self._slot_cap = 32768
            self._slot_count = 0
            self._slot_resets = 0
            self._tri_to_slot = np.full(len(tri), -1, dtype=np.int32)
            self._pool = None
        else:
            self._slot_cap = 0
            self._slot_count = 0
            self._slot_resets = 0
            self._tri_to_slot = None
            self._pool = None
        self._span_cache = OrderedDict()
        self._span_cache_limit = 4096
        # Pre-pack contiguous AABB arrays per cell for small/medium scenes, or lazily
        # cache hot cells for 748k-triangle scenes to eliminate repeated fancy-indexing.
        if len(tri) <= 32768:
            self._cells_packed = {
                k: (idx, self._lo0[idx], self._hi0[idx], self._lo1[idx], self._hi1[idx], self._lo2[idx], self._hi2[idx])
                for k, idx in self.cells.items()
            }
            self._cell_pack_lru = None
        else:
            self._cells_packed = None
            self._cell_pack_lru = OrderedDict()
            self._cell_pack_limit = 4096

    def _pack_ids(self, idx):
        return (idx, self._lo0[idx], self._hi0[idx], self._lo1[idx], self._hi1[idx], self._lo2[idx], self._hi2[idx])

    def _get_cell_packed(self, key):
        if self._cells_packed is not None:
            return self._cells_packed.get(key)
        packed = self._cell_pack_lru.get(key)
        if packed is not None:
            self._cell_pack_lru.move_to_end(key)
            return packed
        idx = self.cells.get(key)
        if idx is None:
            return None
        packed = self._pack_ids(idx)
        self._cell_pack_lru[key] = packed
        if len(self._cell_pack_lru) > self._cell_pack_limit:
            self._cell_pack_lru.popitem(last=False)
        return packed

    def _filter_packed(self, packed, lx, ly, lz, hx, hy, hz):
        idx, lo0, hi0, lo1, hi1, lo2, hi2 = packed
        # Filter Z first (tightest for horizontal rays and multi-story scenes), then X/Y.
        mask = (lo2 <= hz) & (hi2 >= lz) & (lo0 <= hx) & (hi0 >= lx) & (lo1 <= hy) & (hi1 >= ly)
        return idx[mask] if mask.any() else _EMPTY_I

    def query(self, lo, hi):
        bmin, bmax = self._bmin, self._bmax
        lx = lo[0] if lo[0] > bmin[0] else bmin[0]
        ly = lo[1] if lo[1] > bmin[1] else bmin[1]
        lz = lo[2] if lo[2] > bmin[2] else bmin[2]
        hx = hi[0] if hi[0] < bmax[0] else bmax[0]
        hy = hi[1] if hi[1] < bmax[1] else bmax[1]
        hz = hi[2] if hi[2] < bmax[2] else bmax[2]
        if lx > hx or ly > hy or lz > hz:
            return _EMPTY_I
        inv = self._inv_cell
        x = math.floor(lx * inv)
        y = math.floor(ly * inv)
        X = math.floor(hx * inv)
        Y = math.floor(hy * inv)
        if x == X and y == Y:
            packed = self._get_cell_packed(x + 65536 * y)
            if packed is None:
                return _EMPTY_I
            return self._filter_packed(packed, lx, ly, lz, hx, hy, hz)
        span_key = (x, y, X, Y)
        packed = self._span_cache.get(span_key)
        if packed is not None:
            self._span_cache.move_to_end(span_key)
            if packed is _EMPTY_I:
                return _EMPTY_I
            return self._filter_packed(packed, lx, ly, lz, hx, hy, hz)
        cells = self.cells
        parts = []
        for j in range(y, Y + 1):
            row_off = 65536 * j
            for i in range(x, X + 1):
                bucket = cells.get(i + row_off)
                if bucket is not None:
                    parts.append(bucket)
        if not parts:
            self._span_cache[span_key] = _EMPTY_I
            if len(self._span_cache) > self._span_cache_limit:
                self._span_cache.popitem(last=False)
            return _EMPTY_I
        idx = parts[0] if len(parts) == 1 else np.unique(np.concatenate(parts))
        packed = self._pack_ids(idx)
        self._span_cache[span_key] = packed
        if len(self._span_cache) > self._span_cache_limit:
            self._span_cache.popitem(last=False)
        return self._filter_packed(packed, lx, ly, lz, hx, hy, hz)

    def _alloc_pool(self):
        cap = self._slot_cap
        self._pool = (
            np.empty((cap, 13, 3), dtype=np.float64),
            np.empty((cap, 13, 3), dtype=np.float64),
            np.empty((cap, 13), dtype=np.float64),
            np.empty((cap, 13), dtype=np.float64),
            np.empty((cap, 13), dtype=bool),
            np.empty(cap, dtype=bool),
            np.empty((cap, 3), dtype=np.float64),
            np.empty((cap, 3), dtype=np.float64),
            np.empty((cap, 3), dtype=np.float64),
            np.empty((cap, 3), dtype=np.float64),
            np.empty((cap, 3), dtype=np.float64),
        )
        return self._pool

    def _ensure_slots(self, tri, idx):
        """Map triangle IDs in `idx` to contiguous pool slots, computing SAT only for unseen IDs."""
        if len(idx) > self._slot_cap:
            return None
        slots = self._tri_to_slot[idx]
        miss = slots < 0
        if not miss.any():
            return slots
        miss_ids = idx[miss]
        # Handle potential duplicate IDs in miss_ids safely (Grid.query always returns unique IDs).
        if len(miss_ids) > 1:
            miss_ids = np.unique(miss_ids)
        need = len(miss_ids)
        if self._slot_count + need > self._slot_cap:
            self._tri_to_slot.fill(-1)
            self._slot_count = 0
            self._slot_resets += 1
            miss_ids = np.unique(idx) if len(idx) > 1 else idx
            need = len(miss_ids)
            if need > self._slot_cap:
                return None
        pool = self._pool if self._pool is not None else self._alloc_pool()
        start = self._slot_count
        end = start + need
        computed = _precompute_tri_sat(tri[miss_ids])
        for dst, src in zip(pool, computed):
            dst[start:end] = src
        self._tri_to_slot[miss_ids] = np.arange(start, end, dtype=np.int32)
        self._slot_count = end
        return self._tri_to_slot[idx]

    def _get_sat(self, tri, idx):
        if self._sat_full is not None:
            axes, abs_axes, low, high, valid, deg = self._sat_full[:6]
            return axes[idx], abs_axes[idx], low[idx], high[idx], valid[idx], deg[idx]
        slots = self._ensure_slots(tri, idx)
        if slots is None:
            return _precompute_tri_sat(tri[idx])[:6]
        axes, abs_axes, low, high, valid, deg = self._pool[:6]
        return axes[slots], abs_axes[slots], low[slots], high[slots], valid[slots], deg[slots]

    def trace_triangles(self, tri, idx, center, delta, half):
        """Run exact SAT against queried triangle indices using precomputed/pooled axes."""
        return _sat_precomputed(center, delta, half, *self._get_sat(tri, idx))

    def trace_triangles_min(self, tri, idx, center, delta, half):
        """Run exact SAT and compute the contact normal only for the earliest hit."""
        return _sat_precomputed_min(center, delta, half, *self._get_sat(tri, idx))

    def trace_ray_batch_min(self, tri, idx, center, deltas):
        """Trace M rays sharing origin `center` against candidate triangles `idx`."""
        if self._sat_full is not None:
            axes, abs_axes, low, high, valid, deg, face_n, face_cross, v0, e0, e2_neg = self._sat_full
            sel = idx
        else:
            slots = self._ensure_slots(tri, idx)
            if slots is None:
                sat_data = _precompute_tri_sat(tri[idx])
                axes, abs_axes, low, high, valid, deg, face_n, face_cross, v0, e0, e2_neg = sat_data
                return _ray_batch_triangles_min(
                    center, deltas,
                    deg, face_n, face_cross, v0, e0, e2_neg,
                    axes, abs_axes, low, high, valid,
                )
            axes, abs_axes, low, high, valid, deg, face_n, face_cross, v0, e0, e2_neg = self._pool
            sel = slots
        return _ray_batch_triangles_min(
            center, deltas,
            deg[sel], face_n[sel], face_cross[sel], v0[sel], e0[sel], e2_neg[sel],
            axes, abs_axes, low, high, valid, sat_parent_idx=sel,
        )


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
    axes, abs_axes, low, high, valid, deg = _precompute_tri_sat(tri)[:6]
    return _sat_precomputed(center, delta, half, axes, abs_axes, low, high, valid, deg)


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
    n = len(r)
    axes = np.zeros((n, 15, 3), dtype=np.float64)
    axes[:, 0, 0] = 1.0
    axes[:, 1, 1] = 1.0
    axes[:, 2, 2] = 1.0
    axes[:, 3:6, :] = r
    for k in range(3):
        rk = r[:, k, :]
        base = 6 + 3 * k
        axes[:, base, 1] = rk[:, 2]
        axes[:, base, 2] = -rk[:, 1]
        axes[:, base + 1, 0] = -rk[:, 2]
        axes[:, base + 1, 2] = rk[:, 0]
        axes[:, base + 2, 0] = rk[:, 1]
        axes[:, base + 2, 1] = -rk[:, 0]
    mid = np.einsum('nij,nj->ni', axes, c)
    rad = np.einsum('nij,nj->ni', np.abs(np.einsum('nik,njk->nij', axes, r)), h)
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
        c = origin if (isinstance(origin, np.ndarray) and origin.dtype == np.float64 and origin.shape == (3,)) else np.asarray(origin, dtype=np.float64)
        d = delta if (isinstance(delta, np.ndarray) and delta.dtype == np.float64 and delta.shape == (3,)) else np.asarray(delta, dtype=np.float64)
        h = half if (isinstance(half, np.ndarray) and half.dtype == np.float64 and half.shape == (3,)) else np.asarray(half, dtype=np.float64)
        if c.shape != (3,) or d.shape != (3,) or h.shape != (3,):
            raise ValueError('invalid sweep')
        c0, c1, c2 = float(c[0]), float(c[1]), float(c[2])
        d0, d1, d2 = float(d[0]), float(d[1]), float(d[2])
        h0, h1, h2 = float(h[0]), float(h[1]), float(h[2])
        if not (math.isfinite(c0) and math.isfinite(c1) and math.isfinite(c2)
                and math.isfinite(d0) and math.isfinite(d1) and math.isfinite(d2)
                and math.isfinite(h0) and math.isfinite(h1) and math.isfinite(h2)) or h0 < 0.0 or h1 < 0.0 or h2 < 0.0:
            raise ValueError('invalid sweep')
        is_cal = (mode == 'calibrated')
        # Match capsule bottom support in the two surveyed strips only.
        if is_cal and not layer_only and 0<h0==h1<=h2:
            for q in getattr(self,'ramp_sections',()):
                if not (q['x'][0]<=c0<=q['x'][1] and q['y'][0]<=c1<=q['y'][1]):continue
                grade=q['grade']
                level=q['at'][1]+grade*(c1-q['at'][0])
                if abs(c2-h2-level)>12:continue
                lift=h0*(1+abs(grade)-math.hypot(1.0,grade))
                c2 += lift/2
                h2 -= lift/2
                c = np.array([c0, c1, c2], dtype=np.float64)
                h = np.array([h0, h1, h2], dtype=np.float64)
                break
        e0, e1, e2 = c0 + d0, c1 + d1, c2 + d2
        lo = ((c0 if c0 < e0 else e0) - h0 - EPS,
              (c1 if c1 < e1 else e1) - h1 - EPS,
              (c2 if c2 < e2 else e2) - h2 - EPS)
        hi = ((c0 if c0 > e0 else e0) + h0 + EPS,
              (c1 if c1 > e1 else e1) + h1 + EPS,
              (c2 if c2 > e2 else e2) + h2 + EPS)
        hit = None
        profile=getattr(self,'soffit',None) if is_cal and not layer_only else None
        local=profile.contact(c,d,h) if profile else None
        if local and local[0] is not None:
            hit=(float(local[0]),local[1],'soffit',profile.patch)
        if not layer_only:
            regions=()
            if is_cal and 0<h0==h1<=h2:
                cs = getattr(self,'cylinder_sections',())
                if cs:
                    lo_a, hi_a = np.array(lo), np.array(hi)
                    regions=[q for q in cs if (hi_a>=q['bounds'][0]).all() and (lo_a<=q['bounds'][1]).all()]
            padding=max((q['padding'] for q in regions),default=0.)
            pad=getattr(self,'vertical_probes',None) if is_cal else None
            if not (pad and d2<0 and d0==0.0 and d1==0.0 and 0<h0==h1==h2<=pad['max_half']
                    and c2-h2>pad['z']+pad['padding'] and lo[2]<=pad['z']+pad['padding']):
                pad=None
            lower = (lo[0], lo[1], lo[2] - pad['padding']) if pad else lo
            if padding:
                q_lo = (lower[0]-padding, lower[1]-padding, lower[2]-padding)
                q_hi = (hi[0]+padding, hi[1]+padding, hi[2]+padding)
            else:
                q_lo, q_hi = lower, hi
            idx = self.grid.query(q_lo, q_hi)
            if local:
                idx=idx[~np.isin(self.source_ids[idx],profile.exclude)]
            if len(idx):
                if not pad and not regions:
                    tj, nj, j = self.grid.trace_triangles_min(self.tri, idx, c, d, h)
                    if j >= 0 and (not hit or tj < hit[0] - EPS):
                        hit = tj, nj, 'tri', int(self.source_ids[idx[j]])
                else:
                    t,n = self.grid.trace_triangles(self.tri, idx, c, d, h)
                    if pad:
                        small=np.flatnonzero(np.isin(self.source_ids[idx],pad['triangles']))
                        if len(small):
                            # TraceHull expands the floor contact. An exact endpoint still reports fraction 1.
                            t[small],n[small]=self.grid.trace_triangles(self.tri, idx[small], c, d, h+np.array([0.,0.,pad['padding']]))
                            t[small[t[small]>=1.-1e-12]]=np.inf
                    if regions:
                        lo_a, hi_a = np.array(lo), np.array(hi)
                        for region in regions:
                            left,right=region['bounds']
                            if np.any(hi_a<left) or np.any(lo_a>right):continue
                            shape=h+region['padding']
                            broad,_=self.grid.trace_triangles(self.tri, idx, c, d, shape)
                            contacts=np.flatnonzero(np.isfinite(broad))
                            if not len(contacts):continue
                            at=c+broad[contacts,None]*d
                            sub=contacts[((at>=left)&(at<=right)).all(1)]
                            if len(sub):t[sub],n[sub]=cylinder_sweep(self.tri[idx[sub]].astype(float),c,d,shape)
                    j = int(t.argmin())
                    if math.isfinite(float(t[j])) and (not hit or t[j]<hit[0]-EPS):
                        hit = float(t[j]),n[j],'tri',int(self.source_ids[idx[j]])
        if self.layers[mode] is not None:
            ids,p,e,r,l,b = self.layers[mode]
            lo_a, hi_a = np.array(lo), np.array(hi)
            use = ((l<=hi_a)&(b>=lo_a)).all(1)
            if local:use &= ids!=profile.patch
            if use.any():
                t,n = boxes(p[use],e[use],r[use],c,d,h)
                if mode=='calibrated' and getattr(self,'bevel',()) and h0==h1:
                    mask=np.isin(ids[use],self.bevel)
                    if mask.any():
                        t[mask],n[mask]=bevel_sweep(p[use][mask],e[use][mask],c,d,h)
                j = int(t.argmin())
                if math.isfinite(float(t[j])) and (not hit or t[j]<hit[0]-EPS):
                    hit = float(t[j]),n[j],'clip',int(ids[use][j])
        return hit

    def trace_rays_batch(self, origin, deltas, mode='off', layer_only=False):
        """Batch zero-extent raycast from a shared origin, matching [trace(origin, d, (0,0,0), mode)]."""
        c = origin if (isinstance(origin, np.ndarray) and origin.dtype == np.float64 and origin.shape == (3,)) else np.asarray(origin, dtype=np.float64)
        ds = deltas if (isinstance(deltas, np.ndarray) and deltas.dtype == np.float64 and deltas.ndim == 2 and deltas.shape[1] == 3) else np.asarray(deltas, dtype=np.float64)
        if c.shape != (3,) or ds.ndim != 2 or ds.shape[1] != 3 or not (np.isfinite(c).all() and np.isfinite(ds).all()):
            raise ValueError('invalid ray batch')
        m = len(ds)
        if m == 0:
            return []
        zero_h = np.zeros(3, dtype=np.float64)
        is_cal = (mode == 'calibrated')
        profile = getattr(self, 'soffit', None) if is_cal and not layer_only else None
        if profile is not None:
            return [self.trace(c, ds[r], zero_h, mode, layer_only) for r in range(m)]

        hits = [None] * m
        ends = c[None, :] + ds
        lo_all = (
            float(min(c[0], ends[:, 0].min())) - EPS,
            float(min(c[1], ends[:, 1].min())) - EPS,
            float(min(c[2], ends[:, 2].min())) - EPS,
        )
        hi_all = (
            float(max(c[0], ends[:, 0].max())) + EPS,
            float(max(c[1], ends[:, 1].max())) + EPS,
            float(max(c[2], ends[:, 2].max())) + EPS,
        )
        if not layer_only:
            idx = self.grid.query(lo_all, hi_all)
            if len(idx) > 2048:
                return [self.trace(c, ds[r], zero_h, mode, layer_only) for r in range(m)]
            if len(idx):
                batch_res = self.grid.trace_ray_batch_min(self.tri, idx, c, ds)
                sids = self.source_ids
                for r, (tj, nj, j) in enumerate(batch_res):
                    if j >= 0:
                        hits[r] = (tj, nj, 'tri', int(sids[idx[j]]))
        layer = self.layers[mode]
        if layer is not None:
            ids, p, e, rot, l, b = layer
            lo_a, hi_a = np.array(lo_all), np.array(hi_all)
            cand = ((l <= hi_a) & (b >= lo_a)).all(1)
            if cand.any():
                c_ids, c_p, c_e, c_r, c_l, c_b = ids[cand], p[cand], e[cand], rot[cand], l[cand], b[cand]
                bevel_ids = self.bevel if (is_cal and getattr(self, 'bevel', ())) else ()
                for r in range(m):
                    er = ends[r]
                    r_lo = np.minimum(c, er) - EPS
                    r_hi = np.maximum(c, er) + EPS
                    use = ((c_l <= r_hi) & (c_b >= r_lo)).all(1)
                    if not use.any():
                        continue
                    t, n = boxes(c_p[use], c_e[use], c_r[use], c, ds[r], zero_h)
                    if bevel_ids:
                        mask = np.isin(c_ids[use], bevel_ids)
                        if mask.any():
                            t[mask], n[mask] = bevel_sweep(c_p[use][mask], c_e[use][mask], c, ds[r], zero_h)
                    j = int(t.argmin())
                    if math.isfinite(float(t[j])) and (hits[r] is None or t[j] < hits[r][0] - EPS):
                        hits[r] = (float(t[j]), n[j], 'clip', int(c_ids[use][j]))
        return hits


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
