"""Unit tests for Milestone 2 real Angel City spatially-split parkour trainer & verifier."""
import unittest

from training.angel_city_parkour import (
    AngelCityTrainBudget,
    BLIND_SECTOR,
    TRAIN_SECTOR,
    VAL_SECTOR,
    ground_sector_markers,
    mine_reachable_sector_routes,
)
from training.routes import _build_synthetic_geometry


class TestAngelCityParkour(unittest.TestCase):
    def test_spatial_sectors_are_pairwise_disjoint_and_budget_fails_closed(self):
        self.assertLessEqual(TRAIN_SECTOR[1], VAL_SECTOR[0])
        self.assertLessEqual(VAL_SECTOR[1], BLIND_SECTOR[0])
        with self.assertRaises(ValueError):
            AngelCityTrainBudget(max_wall_seconds=float("nan"))
        with self.assertRaises(ValueError):
            AngelCityTrainBudget(max_wall_seconds=0.0)
        with self.assertRaises(ValueError):
            AngelCityTrainBudget(learning_rate=-1e-3)

    def test_sector_mining_isolates_markers_and_returns_reachable_routes(self):
        geo = _build_synthetic_geometry([([-1200.0, -1200.0, -32.0], [2800.0, 1200.0, 0.0])])
        geo.spawns = [
            # Train sector (x < 600)
            {"origin_hu": [-400.0, -200.0, 12.0]},
            {"origin_hu": [-50.0, -200.0, 12.0]},
            {"origin_hu": [300.0, 100.0, 12.0]},
            {"origin_hu": [-100.0, 250.0, 12.0]},
            # Blind sector (x >= 1600)
            {"origin_hu": [1750.0, -200.0, 12.0]},
            {"origin_hu": [2100.0, -200.0, 12.0]},
            {"origin_hu": [2450.0, 100.0, 12.0]},
            {"origin_hu": [2100.0, 250.0, 12.0]},
        ]
        t_pts = ground_sector_markers(geo, x_min=TRAIN_SECTOR[0], x_max=TRAIN_SECTOR[1])
        b_pts = ground_sector_markers(geo, x_min=BLIND_SECTOR[0], x_max=BLIND_SECTOR[1])
        self.assertEqual(len(t_pts), 4)
        self.assertEqual(len(b_pts), 4)
        self.assertTrue(all(p[0] < TRAIN_SECTOR[1] for p in t_pts))
        self.assertTrue(all(p[0] >= BLIND_SECTOR[0] for p in b_pts))

        routes = mine_reachable_sector_routes(
            geo,
            sector_name="blind_mock",
            x_min=BLIND_SECTOR[0],
            x_max=BLIND_SECTOR[1],
            target_count=2,
            waypoints_per_route=2,
            seed=42,
            max_attempts=30,
        )
        self.assertEqual(len(routes), 2)
        for fam, bundle, _ in routes:
            self.assertEqual(fam, "angel_city/blind_mock")
            self.assertGreaterEqual(bundle.route.spawn[0], BLIND_SECTOR[0])
            for wp in bundle.route.waypoints:
                self.assertGreaterEqual(wp.pos[0], BLIND_SECTOR[0])


if __name__ == "__main__":
    unittest.main()
