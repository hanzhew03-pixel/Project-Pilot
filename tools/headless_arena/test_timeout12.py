import unittest
from motion import Arena
from test_geometry import world


class WallTimeout(unittest.TestCase):
    def test_exact_frame_boundary(self):
        for limit in (1.5,1.75):
            e=Arena(world(),mode='off')
            e.cfg['wall_limit']=limit
            e.reset([83.96,0.,75.])
            e.vel[:]=[0,230,10]
            e.wall_age=sum(1/60 for _ in range(round(limit*60)-1))
            def drive():
                e.step((1,0),sprint=True,view_yaw=70,view_pitch=0,wall_side=(1,0,0))
            drive()
            self.assertIsNotNone(e.wall_normal)
            drive()
            self.assertIsNone(e.wall_normal)
            self.assertNotIn('wall',e.events)

    def test_not_early(self):
        e=Arena(world(),mode='off')
        e.reset([83.96,0.,75.])
        e.wall_age=e.cfg['wall_limit']-1.e-6
        e.step((1,0),sprint=True,view_yaw=70,view_pitch=0,wall_side=(1,0,0))
        self.assertIsNotNone(e.wall_normal)
