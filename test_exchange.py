import unittest
import numpy as np

from checks.duel import plan, N
from exchange import Exchange, simulate, verified_events


class ExchangeTests(unittest.TestCase):
    def test_block_transfers_more_to_attacker(self):
        shield, direct = Exchange(),Exchange()
        shield.strike(0,4,True)
        direct.strike(0,4,False)
        a,b = shield.advance(1/30)
        c,d = direct.advance(1/30)
        self.assertGreater(a,c)
        self.assertLess(b,d)
        self.assertAlmostEqual(shield.advance(2)[0],0,places=4)

    def test_chain_keeps_velocity_and_has_no_early_recoil(self):
        pair = Exchange()
        pair.strike(1,3,False)
        pair.advance(1/30)
        previous = pair.velocity[0]
        pair.strike(1,4,False)
        self.assertAlmostEqual(pair.velocity[0],previous+4*.49)
        events,_ = plan()
        timeline = np.asarray(simulate(events,N,30))
        np.testing.assert_array_equal(timeline[:24],0.)
        self.assertGreater(timeline[24,0],0.)
        self.assertGreater(timeline[124,1],0.)

    def test_contact_filter(self):
        e = dict(frame=24,attacker=0,side='Left',guard=True,speed=4.,gap_mm=5.,nearest_frame=23)
        self.assertEqual(verified_events([e],{})[0]['frame'],23)
        self.assertEqual(verified_events([dict(e,gap_mm=7),dict(e,nearest_frame=29)],{}),[])
        with self.assertRaises(ValueError):
            verified_events([e],{'Palm / Sleeve':[23]})

    def test_two_synchronized_tracks(self):
        events,actors = plan()
        self.assertEqual([e['attacker'] for e in events],[0,0,1,0,0])
        for root,q,contacts in actors:
            self.assertEqual(root.shape,(169,3))
            self.assertEqual(len(q),51)
            stance = np.zeros(N,bool)
            for c in contacts:
                stance[c['first']-1:c['last']] = True
            self.assertTrue(stance.all())
