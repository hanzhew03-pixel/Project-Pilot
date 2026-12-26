import unittest
from tools.field_codec import encode,decode,FLOATS
from tools.field_batch import Batch,Lane,controller
from tools.precision_panel import compare,panel


class Codec(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch=Batch([Lane("steps")])
        cls.obs=dict(cls.batch.frames[0].obs)

    def test_full(self):
        self.assertEqual(decode(encode(self.obs,64),64),self.obs)
        for bits in (16,32,64):
            blob=encode(self.obs,bits)
            self.assertEqual(len(blob),21*bits//8)
            self.assertEqual(encode(decode(blob,bits),bits),blob)

    def test_batch_order(self):
        import sys
        _,a=self.batch.inputs()
        if sys.byteorder!="little":
            a.byteswap()
        self.assertEqual(encode(self.obs),a.tobytes())

    def test_invalid_layout(self):
        for b in (True,0,8,16.0,None):
            with self.assertRaises(ValueError):
                encode(self.obs,b)
        for raw in (b"",b"x"*83,b"x"*85,bytearray(84)):
            with self.assertRaises(ValueError):
                decode(raw)

    def test_invalid_features(self):
        for delta in (dict(goal=(1,2)),dict(depth=(1,2,3,4)),dict(pitch=90),
                      dict(speed=False),dict(wall=1),dict(low=-1),dict(grace=.5),
                      dict(goal=(1e9,0,0)),dict(speed=float("nan")),dict(high=float("inf"))):
            with self.assertRaises(ValueError):
                encode({**self.obs,**delta},16)
        for i,v in ((0,float("nan")),(7,2),(13,.5),(18,300)):
            r=list(FLOATS[32].unpack(encode(self.obs)))
            r[i]=v
            with self.assertRaises(ValueError):
                decode(FLOATS[32].pack(*r))

    def test_roundoff_can_change_jump(self):
        for bits,delta in ((16,.001),(32,1e-7)):
            obs={**self.obs,"goal":(100.,0.,0.),"grounded":True,"floor":18+delta}
            self.assertTrue(controller(obs).jump)
            restored=decode(encode(obs,bits),bits)
            self.assertEqual(restored["floor"],18)
            self.assertFalse(controller(restored).jump)

    def test_feedback(self):
        self.assertEqual(len(set(panel())),300)
        r=compare((("steps",False),"public",10))
        self.assertEqual(r["f64_ticks"],671)
        self.assertEqual(r["f64_max_yaw_error"],0)
        self.assertEqual(r["f32_end"],"finish")
