from unittest import TestCase
from tools.ground_history import evaluate,simulate,trajectory_error,discrepancy,extract


def rows():
    drive,_=simulate(3000)
    data=[None]*17
    for i,n in enumerate((0,6,12,19,25,31,38),10):
        if n==0:
            x,v=0.,0.
        elif i<=14:
            x,v=drive[n-1].pos[0],drive[n-1].speed
        else:
            x,v=drive[24].pos[0]+(19 if i==15 else 26),120 if i==15 else 0
        data[i]=dict(position=[x,0,7],velocity=[v,0,0],grounded=True,time_s=n/60)
    return data


class History(TestCase):
    def test_paired_metrics(self):
        records=[rows() for _ in range(4)]
        records[0][14]["grounded"]=False
        r=evaluate(records)
        self.assertEqual((r["starts"],r["stops"]),(4,3))
        self.assertFalse(r["training_allowed"] or r["independent"])
        self.assertEqual(r["models"][3000]["curve_0"]["within_ten"],3)
        self.assertEqual(r["models"][1200]["curve_0"]["within_ten"],0)
        for v in r["models"].values():
            self.assertEqual(v["stop_ticks"],13)
            self.assertAlmostEqual(v["stop_distance"],26)

    def test_one_shared_shift(self):
        records=rows()
        drive,_=simulate(3000)
        records[12]["position"][0]=drive[12].pos[0]
        self.assertGreater(trajectory_error(drive,records),0)
        self.assertAlmostEqual(trajectory_error(drive,records,1),0)
        records[12]["time_s"]+=.003
        with self.assertRaises(ValueError):
            trajectory_error(drive,records,1)

    def test_no_cherry_picking(self):
        drive,_=simulate(3000)
        sample=(.10,drive[1].speed,drive[5].pos[0])
        self.assertGreater(discrepancy(drive,sample,0),.1)

    def test_braking_must_be_grounded(self):
        records=rows()
        records[15]["grounded"]=False
        with self.assertRaises(ValueError):
            extract(records)
        with self.assertRaises(ValueError):
            evaluate([rows()]*4)

    def test_ledge_exclusion(self):
        records=rows()
        records[14]["grounded"]=False
        self.assertIsNone(extract(records)[1])
        drive,_=simulate(3000)
        with self.assertRaises(ValueError):
            trajectory_error(drive,records)
