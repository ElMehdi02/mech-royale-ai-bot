import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from threat_analysis import analyze
from strategy import decide, safe_movement
from combat import apply_fire_discipline, pick_upgrade


def observation(hp=1400, enemies=None, zone=None, offers=None):
    return {
        'type': 'obs', 'tick': 1, 't': 100,
        'self': {'pos': [0.,0.,0.], 'hp':hp, 'max_hp':1400, 'energy':80,
                 'max_energy':100, 'weapons':[{'kind':'gun'}, None]},
        'mechs': enemies or [], 'projectiles': [], 'events': [],
        'zone': zone or {'center':[0,0], 'radius':200, 'next_center':[0,0],
                         'next_radius':130, 'shrink_start':180},
        'offer':offers, 'cubes':[], 'pickups':[]
    }

class StrategyTests(unittest.TestCase):
    def test_no_threat_patrol(self):
        o=observation()
        self.assertEqual(decide(o, analyze(o)), 'PATROL')
    def test_zone_priority(self):
        z={'center':[200,0], 'radius':190, 'next_center':[210,0],
           'next_radius':120, 'shrink_start':105}
        o=observation(zone=z)
        self.assertEqual(decide(o, analyze(o)), 'ZONE')
    def test_low_health_escapes_close_enemy(self):
        e={'kind':'mech', 'pos':[25,0,0], 'aim':[3.14,0], 'weapons':['gun']}
        o=observation(hp=280, enemies=[e])
        self.assertEqual(decide(o, analyze(o)), 'RETREAT')
    def test_fire_discipline(self):
        o=observation(hp=600)
        action={'fire':[True,True]}
        apply_fire_discipline(o, action, 'RECOVER', {'nearest':180})
        self.assertEqual(action['fire'], [False,False])
    def test_zone_direction_toward_center(self):
        o=observation(zone={'center':[0,0], 'radius':500, 'next_center':[100,0],
                            'next_radius':30, 'shrink_start':90})
        o['self']['pos']=[40,0,0]
        movement=safe_movement('ZONE', o, {'retreat':(0,0)}, [0,1])
        self.assertGreater(movement[0], 0)
    def test_upgrade_selection(self):
        o=observation(offers={'choices':[{'id':'sensors'}, {'id':'regen'}, {'id':'gun_damage'}]})
        self.assertEqual(pick_upgrade(o, {'risk':0, 'health':.3}), 1)
    def test_v5_import_safe(self):
        from example_bot import Bot
        self.assertEqual(Bot.name, 'Oval-Survivor-v5')

if __name__ == '__main__':
    unittest.main()
