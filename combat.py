"""Situational fire discipline and upgrade preferences.

The V3/V4 parent handles exact weapon mechanics, charge timing and aiming.
This module deliberately avoids overriding those mechanics.
"""


def apply_fire_discipline(obs, action, mode, threat):
    action.setdefault('fire', [False, False])
    # Long-range fights interrupt healing and expose an injured mech.
    if mode in ('RECOVER', 'RETREAT') and threat['nearest'] > 90:
        action['fire'] = [False, False]
    # Avoid firing expensive lightning into empty space when energy is low.
    weapons = obs['self'].get('weapons', [])
    if len(weapons) > 1 and weapons[1] and weapons[1].get('kind') == 'lightning':
        if obs['self'].get('energy', 0) < 14 or threat['nearest'] > 43:
            action['fire'][1] = False
    return action


def pick_upgrade(obs, threat):
    offer = obs.get('offer')
    if not offer or not offer.get('choices'):
        return None
    low = threat['health'] < .65
    danger = threat['risk'] > 1.2
    def score(choice):
        name = str(choice.get('id', '')).lower()
        priorities = (
            ('armor', 100 if danger else 88),
            ('regen', 100 if low else 90),
            ('health', 95 if low else 86),
            ('hp', 95 if low else 86),
            ('speed', 92), ('mobility', 92), ('boost', 85),
            ('energy', 78), ('gun_rate', 65), ('gun_damage', 64),
            ('laser', 55), ('mortar', 50), ('sensors', 35)
        )
        return max((val for part,val in priorities if part in name), default=45)
    choices = offer['choices']
    return max(range(len(choices)), key=lambda i: score(choices[i]))
