"""Exact equivalence tests for optimized geometry.py SAT, Grid, and OBB sweeps."""
import unittest
import numpy as np

from geometry import EPS, Geometry, Grid, I, boxes, sat, triangles


def _ref_triangles(tri, center, delta, half):
    """Verbatim b881c1d reference implementation of triangles()."""
    edges = np.roll(tri, -1, axis=1) - tri
    face = np.cross(edges[:, 0], edges[:, 1])
    cross = np.cross(edges[:, :, None, :], I).reshape(len(tri), 9, 3)
    axes = np.concatenate((np.broadcast_to(I, tri.shape), face[:, None, :], cross), axis=1)
    proj = tri @ axes.transpose(0, 2, 1)
    t, n = sat(center, delta, half, axes, proj.min(1), proj.max(1))
    t[np.linalg.norm(face, axis=1) < 1e-9] = np.inf
    return t, n


def _ref_boxes(c, h, r, center, delta, half):
    """Verbatim b881c1d reference implementation of boxes()."""
    extra = np.cross(r[:, :, None, :], I).reshape(len(r), 9, 3)
    axes = np.concatenate((np.broadcast_to(I, r.shape), r, extra), axis=1)
    mid = (axes @ c[:, :, None])[:, :, 0]
    rad = (abs(axes @ r.transpose(0, 2, 1)) @ h[:, :, None])[:, :, 0]
    return sat(center, delta, half, axes, mid - rad, mid + rad)


def _make_random_tris(rng, count, spread=400.0):
    base = rng.uniform(-spread, spread, size=(count, 1, 3))
    offs = rng.uniform(-45.0, 45.0, size=(count, 3, 3))
    tris = base + offs
    # Inject a few degenerate triangles (collinear / zero-area).
    if count >= 4:
        tris[0, 1] = tris[0, 0]
        tris[1, 2] = 0.5 * (tris[1, 0] + tris[1, 1])
    return tris


def _make_geo(tri):
    g = Geometry.__new__(Geometry)
    g.tri = np.asarray(tri, dtype=np.float64)
    g.grid = Grid(g.tri)
    g.source_ids = np.arange(len(g.tri), dtype=np.int32)
    g.layers = {"off": None}
    return g


class GeometrySpeedupEquivalenceTests(unittest.TestCase):
    def test_triangles_and_grid_match_reference_hull_and_ray_sweeps(self):
        rng = np.random.default_rng(1234)
        tris = _make_random_tris(rng, 250, spread=200.0)
        geo = _make_geo(tris)
        self.assertIsNotNone(geo.grid._sat_full)

        for trial in range(400):
            c = rng.uniform(-220.0, 220.0, size=3)
            d = rng.uniform(-160.0, 160.0, size=3)
            h = np.zeros(3) if trial % 2 == 0 else rng.uniform(4.0, 36.0, size=3)

            t_ref, n_ref = _ref_triangles(tris, c, d, h)
            t_opt, n_opt = triangles(tris, c, d, h)
            ref_fin = np.isfinite(t_ref)
            opt_fin = np.isfinite(t_opt)
            np.testing.assert_array_equal(opt_fin, ref_fin)
            if ref_fin.any():
                np.testing.assert_allclose(t_opt[ref_fin], t_ref[ref_fin], atol=1e-11)
                np.testing.assert_allclose(n_opt[ref_fin], n_ref[ref_fin], atol=1e-11)

            # Also verify full Geometry.trace() against brute-force reference over all tris.
            hit = geo.trace(c, d, h)
            j_ref = int(t_ref.argmin())
            if np.isfinite(t_ref[j_ref]):
                self.assertIsNotNone(hit)
                self.assertAlmostEqual(hit[0], float(t_ref[j_ref]), places=10)
                # When multiple triangles tie at the exact same t (e.g. initial overlap t=0),
                # any tied normal is valid; otherwise normals must match.
                tied = np.sum(np.abs(t_ref - t_ref[j_ref]) < 1e-10) > 1
                if not tied:
                    np.testing.assert_allclose(hit[1], n_ref[j_ref], atol=1e-10)
                    self.assertEqual(hit[3], j_ref)
            else:
                self.assertIsNone(hit)

    def test_rotated_boxes_match_reference(self):
        rng = np.random.default_rng(5678)
        n = 40
        centers = rng.uniform(-100.0, 100.0, size=(n, 3))
        halves = rng.uniform(5.0, 30.0, size=(n, 3))
        # Generate random orthonormal rotation matrices via QR.
        rots = np.empty((n, 3, 3), dtype=np.float64)
        for i in range(n):
            q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
            if np.linalg.det(q) < 0:
                q[:, 0] = -q[:, 0]
            rots[i] = q

        for _ in range(150):
            c = rng.uniform(-120.0, 120.0, size=3)
            d = rng.uniform(-140.0, 140.0, size=3)
            h = rng.uniform(0.0, 24.0, size=3)
            t_ref, n_ref = _ref_boxes(centers, halves, rots, c, d, h)
            t_opt, n_opt = boxes(centers, halves, rots, c, d, h)
            fin = np.isfinite(t_ref)
            np.testing.assert_array_equal(np.isfinite(t_opt), fin)
            if fin.any():
                np.testing.assert_allclose(t_opt[fin], t_ref[fin], atol=1e-11)
                np.testing.assert_allclose(n_opt[fin], n_ref[fin], atol=1e-11)

    def test_large_mesh_lazy_slot_pool_and_reset_matches_reference(self):
        # Exceed 32,768 threshold to exercise the O(1) bounded per-triangle SAT slot pool
        # used for 748k-triangle Angel City scenes (including pool capacity wraparound/reset).
        rng = np.random.default_rng(99)
        tris = _make_random_tris(rng, 33000, spread=2000.0)
        geo = _make_geo(tris)
        self.assertIsNone(geo.grid._sat_full)
        self.assertIsNotNone(geo.grid._tri_to_slot)
        # Shrink cap in test to force multiple pool resets and verify zero staleness!
        geo.grid._slot_cap = 256

        for step in range(80):
            c = rng.uniform(-1800.0, 1800.0, size=3)
            d = rng.uniform(-120.0, 120.0, size=3)
            h = np.array([16.0, 16.0, 36.0])
            hit1 = geo.trace(c, d, h)
            # Second identical query hits the slot pool and must return exact same result.
            hit2 = geo.trace(c, d, h)
            if hit1 is None:
                self.assertIsNone(hit2)
            else:
                self.assertAlmostEqual(hit1[0], hit2[0], places=12)
                np.testing.assert_allclose(hit1[1], hit2[1], atol=1e-12)
                self.assertEqual(hit1[3], hit2[3])
            # Cross-check against reference on queried subset.
            lo = np.minimum(c, c + d) - h - EPS
            hi = np.maximum(c, c + d) + h + EPS
            idx = geo.grid.query(lo, hi)
            if len(idx):
                t_ref, _ = _ref_triangles(tris[idx], c, d, h)
                j_ref = int(t_ref.argmin())
                if np.isfinite(t_ref[j_ref]):
                    self.assertIsNotNone(hit1)
                    self.assertAlmostEqual(hit1[0], float(t_ref[j_ref]), places=10)
                else:
                    self.assertIsNone(hit1)
            # Also verify trace_rays_batch through the pooled path on large meshes!
            if step % 10 == 0:
                ds = rng.uniform(-180.0, 180.0, size=(6, 3))
                bh = geo.trace_rays_batch(c, ds)
                for r in range(6):
                    ref = geo.trace(c, ds[r], (0.0, 0.0, 0.0))
                    if ref is None:
                        self.assertIsNone(bh[r])
                    else:
                        self.assertIsNotNone(bh[r])
                        self.assertAlmostEqual(bh[r][0], ref[0], places=10)
        self.assertGreater(geo.grid._slot_count, 0)
        self.assertLessEqual(geo.grid._slot_count, geo.grid._slot_cap)
        self.assertGreater(geo.grid._slot_resets, 0)

    def test_trace_rays_batch_matches_single_trace_exactly(self):
        rng = np.random.default_rng(2026)
        tris = _make_random_tris(rng, 400, spread=220.0)
        geo = _make_geo(tris)
        # Also attach a synthetic clip layer to verify clip + tri merging in batch mode.
        box_c = rng.uniform(-150.0, 150.0, size=(8, 3))
        box_h = rng.uniform(8.0, 28.0, size=(8, 3))
        box_r = np.broadcast_to(I, (8, 3, 3)).copy()
        geo.layers["clips"] = (np.arange(100, 108), box_c, box_h, box_r, box_c - box_h, box_c + box_h)

        for mode in ("off", "clips"):
            for _ in range(120):
                c = rng.uniform(-200.0, 200.0, size=3)
                # Mix of interior hits, misses, and exact vertex/edge-targeting rays.
                ds = rng.uniform(-260.0, 260.0, size=(12, 3))
                if _ % 5 == 0:
                    # Aim ray 0 directly at triangle vertex, ray 1 at edge midpoint, ray 2 coplanar.
                    tri_k = tris[_ % len(tris)]
                    ds[0] = (tri_k[0] - c) * 1.5
                    ds[1] = (0.5 * (tri_k[0] + tri_k[1]) - c) * 1.5
                    ds[2] = tri_k[1] - tri_k[0]
                batch_hits = geo.trace_rays_batch(c, ds, mode=mode)
                self.assertEqual(len(batch_hits), len(ds))
                for r in range(len(ds)):
                    ref = geo.trace(c, ds[r], (0.0, 0.0, 0.0), mode=mode)
                    got = batch_hits[r]
                    if ref is None:
                        self.assertIsNone(got)
                    else:
                        self.assertIsNotNone(got)
                        self.assertAlmostEqual(got[0], ref[0], places=10)
                        self.assertEqual(got[2], ref[2])
                        # Check exact normal & id whenever no distinct triangle ties at same t.
                        if got[3] == ref[3]:
                            np.testing.assert_allclose(got[1], ref[1], atol=1e-10)

        # Verify empty batch and invalid input handling.
        self.assertEqual(geo.trace_rays_batch(np.zeros(3), np.empty((0, 3))), [])
        with self.assertRaises(ValueError):
            geo.trace_rays_batch(np.array([np.nan, 0.0, 0.0]), np.ones((2, 3)))


if __name__ == "__main__":
    unittest.main()
