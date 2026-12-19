import unittest
from core import Config, Engine

class StateTests(unittest.TestCase):
    def test_approach_leave_and_timeout(self):
        e=Engine(Config(window=3,hold=1))
        for t in (0,.5,1,1.5,2): e.feed(-50,t)
        self.assertEqual((e.baseline,e.improved),('NEAR','NEAR'))
        for t in (3,3.5,4,4.5,5):e.feed(-90,t)
        self.assertEqual(e.improved,'FAR')
        e.tick(10)
        self.assertEqual(e.improved,'LOST')
        self.assertEqual(e.avg,None)
        e.feed(-50,10.1)
        self.assertEqual(e.improved,'FAR') # no stale history/hold survives loss
    def test_boundary_chatter(self):
        e=Engine(Config(window=3,hold=.5))
        for i in range(10):e.feed(-50,i*.25)
        self.assertEqual(e.improved,'NEAR')
        for i,v in enumerate([-64,-66]*20): e.feed(v,3+i*.25)
        self.assertGreater(e.toggles['baseline'],30)
        self.assertEqual(e.improved,'NEAR')
        self.assertEqual(e.toggles['improved'],1) # initial FAR -> NEAR only
    def test_hold_requires_fresh_evidence(self):
        e=Engine(Config(window=1,hold=1))
        e.feed(-50,0);e.tick(2)
        self.assertEqual(e.improved,'FAR')
        e.feed(-50,2)
        self.assertEqual(e.improved,'NEAR')
    def test_cancel_pending(self):
        e=Engine(Config(window=1,hold=1))
        e.feed(-50,0);e.feed(-80,.7);e.feed(-50,1)
        self.assertEqual(e.improved,'FAR')
        e.feed(-50,2.1);self.assertEqual(e.improved,'NEAR')
    def test_invalid_config(self):
        with self.assertRaises(ValueError):Config(enter=-80,leave=-60).validate()
        with self.assertRaises(ValueError):Config(window=0).validate()

if __name__=='__main__':unittest.main()
