import unittest
from tools.field_batch import Batch,Decisions,Lane,Map,Keys,controller,features,COLUMNS,reference,demo,HZ


class Mixed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city=Map()
        cls.street=next(iter(cls.city.data["streets"]))

    def test_reject(self):
        for spec in (dict(hz=True),dict(yaw=181),dict(reverse=1),dict(floor_distance=0),
                     dict(profile="none")):
            with self.assertRaises(ValueError):
                Lane("steps",**spec)
        for lanes in ((),(Lane("missing"),),(None,)):
            with self.assertRaises(ValueError):
                Batch(lanes,self.city)

    def test_grid(self):
        b=Batch([Lane("steps",hz=10),Lane("steps",hz=15)],self.city)
        self.assertEqual(b.inputs()[0],(0,1))
        b.step([Keys(w=True),Keys()])
        self.assertEqual((b.elapsed,b.inputs()[0]),(4,(1,)))
        b.step([None,Keys()])
        self.assertEqual((b.elapsed,b.inputs()[0]),(6,(0,)))
        b.step([Keys(w=True),None])
        self.assertEqual((b.elapsed,b.inputs()[0]),(8,(1,)))
        b.step([None,Keys()])
        self.assertEqual((b.elapsed,b.inputs()[0]),(12,(0,1)))
        self.assertEqual(b.frames[1].obs["speed"],0)
        self.assertGreater(b.frames[0].obs["speed"],0)

    def test_preflight(self):
        b=Batch([Lane("steps",hz=10),Lane("steps",hz=60)],self.city)
        before=b.frames
        for bad in [[Keys()], [Keys(),None], [Keys(),{}]]:
            with self.assertRaises(ValueError):
                b.step(bad)
            self.assertEqual(b.frames,before)
        b.step([Keys(),Keys()])
        with self.assertRaises(ValueError):
            b.step([Keys(),Keys()])
        self.assertEqual(b.elapsed,1)

    def test_snapshot(self):
        b=Batch([Lane("steps")],self.city)
        ids,values=b.inputs()
        self.assertEqual(len(values),len(COLUMNS))
        self.assertEqual(len(COLUMNS),21)
        self.assertEqual(len(set(COLUMNS)),21)
        for x,y in zip(values,features(b.frames[0].obs)):
            self.assertAlmostEqual(x,y,places=4)
        values[0]=12345
        self.assertNotEqual(b.inputs()[1][0],values[0])
        with self.assertRaises(TypeError):
            b.frames[0].obs["speed"]=430

    def test_terminal_and_reset(self):
        b=Batch([Lane(self.street,hz=60),Lane("steps",hz=10)],self.city)
        for _ in range(160):
            a=[controller(b.frames[0].obs,60),Keys() if b.frames[1].due else None]
            f=b.step(a)[0]
            if f.terminal:
                break
        self.assertTrue(f.terminal)
        self.assertEqual(f.end,"finish")
        self.assertFalse(f.due)
        with self.assertRaises(ValueError):
            b.step([Keys(),None])
        inert=b.step([None,Keys() if b.frames[1].due else None])[0]
        self.assertEqual((inert.reward,inert.ticks,inert.events,inert.terminal),(0,0,(),False))
        self.assertEqual((inert.obs,inert.tick),(f.obs,f.tick))
        old=b.frames
        for bad in ((0,0),(0,1),(-1,),(False,),(2,)):
            with self.assertRaises(ValueError):
                b.reset(bad)
            self.assertEqual(b.frames,old)
        new,=b.reset([0])
        self.assertEqual((new.episode,new.tick,new.due),(1,0,True))
        self.assertEqual(b.frames[1],old[1])

    def test_match_step_rewards(self):
        name=self.street
        solo,yaw=self.city.runner(name)
        obs=solo.reset(yaw)
        b=Batch([Lane(name,hz=10),Lane("steps",hz=60)],self.city)
        while True:
            keys=controller(obs,10)
            obs,reward,done,info=solo.step(keys,ticks=6)
            total=0.
            events=[]
            for tick in range(info["ticks"]):
                f=b.step((keys if not tick else None,Keys()))[0]
                total+=f.reward
                events.extend(f.events)
            self.assertAlmostEqual(total,reward,places=12)
            self.assertEqual(tuple(events),info["events"])
            self.assertEqual(f.obs,obs)
            self.assertEqual(f.terminal,done)
            if done:
                break

    def test_all_finish(self):
        b=Batch([Lane(self.street,hz=10)],self.city)
        while not b.frames[0].end:
            b.step([controller(b.frames[0].obs,10)])
        self.assertEqual(b.inputs()[0],())
        self.assertEqual(b.elapsed,b.frames[0].tick)
        with self.assertRaises(RuntimeError):
            b.step([None])

    def test_all_routes(self):
        result=demo(self.city)
        for l,row,decisions in zip(reference(self.city),result["episodes"],result["decisions"],strict=True):
            solo=self.city.play(l.route,l.reverse,hz=l.hz)
            self.assertEqual(row,(solo.end,solo.tick,len(solo.entries)))
            self.assertEqual(decisions,(solo.tick*l.hz+HZ-1)//HZ)
            self.assertEqual(solo.end,"finish")

    def test_empty_boundary(self):
        b=Batch([Lane("b17_arcade",hz=60),Lane("steps",hz=10)],self.city)
        for _ in range(98):
            b.step([controller(b.frames[0].obs,60),Keys() if b.frames[1].due else None])
        self.assertTrue(b.frames[0].terminal)
        self.assertEqual(b.inputs()[0],())
        self.assertFalse(b.finished)
        b.step([None,None])
        self.assertEqual((b.elapsed,b.inputs()[0]),(102,(1,)))

    def test_compact_decisions(self):
        lanes=[Lane("b17_arcade",hz=60),Lane("steps",hz=10)]
        group=Decisions(lanes,self.city)
        reference_runs=[]
        for l in lanes:
            sim,yaw=self.city.runner(l.route)
            reference_runs.append((sim,sim.reset(yaw)))
        ends=[]
        while not group.finished:
            ids,_=group.inputs()
            self.assertTrue(ids)
            actions=[controller(group.frames[i].obs,lanes[i].hz) for i in ids]
            records=group.step(actions)
            for t in records:
                sim,obs=reference_runs[t.lane]
                self.assertEqual(t.before,obs)
                self.assertEqual(t.start,sim.env.state.tick)
                obs,reward,done,info=sim.step(t.action,ticks=60//lanes[t.lane].hz)
                self.assertEqual(t.stop,sim.env.state.tick)
                self.assertEqual(t.after,obs)
                self.assertAlmostEqual(t.reward,reward,places=12)
                self.assertEqual(t.events,info["events"])
                self.assertEqual(t.end,info["end"])
                reference_runs[t.lane]=(sim,obs)
                if done:
                    ends.append((t.lane,t.stop))
        self.assertEqual(ends,[(0,98),(1,671)])
        with self.assertRaises(RuntimeError):
            group.step([])
        group.reset([0])
        self.assertEqual(group.inputs()[0],(0,))
        self.assertEqual(group.step([Keys()])[0].episode,1)

    def test_same_lane_reset_while_other_held(self):
        lanes=[Lane("b17_arcade",hz=60),Lane("steps",hz=10),Lane("market",hz=60)]
        group=Decisions(lanes,self.city)
        for _ in range(98):
            ids,_=group.inputs()
            group.step([controller(group.frames[0].obs,60) if not i else Keys() for i in ids])
        group.reset([0])
        self.assertEqual(group.inputs()[0],(0,2))
        before=group.frames
        with self.assertRaises(ValueError):
            group.step([Keys(),None])
        self.assertEqual(group.frames,before)
        for _ in range(4):
            records=group.step([Keys(),Keys()])
        hold,=[r for r in records if r.lane==1]
        self.assertEqual((hold.start,hold.stop,hold.episode),(96,102,0))
