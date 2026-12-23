"""Oval Survivor V5: adaptive decision-making on top of V4 navigation.

Safety-focused heuristics; no claims of superior real-match placement without
live match evaluation. Designed for the mechfight/1 JSON-lines protocol.
"""
import math
import mechfight as mf
from example_bot_v4 import Bot as V4Bot
from threat_analysis import analyze
from strategy import decide, safe_movement
from combat import apply_fire_discipline, pick_upgrade


class Bot(V4Bot):
    name = 'Oval-Survivor-v5'

    def __init__(self, hello):
        super().__init__(hello)
        self.name = 'Oval-Survivor-v5'
        self.mode = 'PATROL'

    def act(self, obs):
        # The parent computes navigation, aim, weapon behavior and zone steering.
        action = super().act(obs)
        threat = analyze(obs)
        mode = decide(obs, threat)
        self.mode = mode
        action['move'] = safe_movement(mode, obs, threat, action.get('move', [0., 0.]))
        apply_fire_discipline(obs, action, mode, threat)
        choice = pick_upgrade(obs, threat)
        if choice is not None:
            action['pick'] = choice
        me = obs['self']
        energy_fraction = me.get('energy', 0) / max(1, me.get('max_energy', 100))
        if mode in ('RETREAT', 'EVADE', 'ZONE') and energy_fraction > .28:
            action['boost'] = True
        elif mode == 'RECOVER' and threat['nearest'] > 120:
            action['boost'] = False
        return action


if __name__ == '__main__':
    mf.run(Bot)
