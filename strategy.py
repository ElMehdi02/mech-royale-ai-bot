"""Small adaptive state machine with zone safety overriding other goals."""
import math


def decide(obs, threat):
    me = obs['self']; zone = obs['zone']; t = float(obs.get('t', 0))
    x, y = me['pos'][:2]
    current = math.hypot(x-zone['center'][0], y-zone['center'][1])
    next_d = math.hypot(x-zone['next_center'][0], y-zone['next_center'][1])
    next_r = max(0, zone['next_radius'])
    until_shrink = zone.get('shrink_start', t) - t
    # Strongly prioritize immediate zone damage; anticipate the next shrink.
    if current > zone['radius'] - 15:
        return 'ZONE'
    if next_d > max(8, next_r-20) and until_shrink < 28:
        return 'ZONE'
    if threat['health'] < .42 and (threat['nearest'] < 150 or threat['recent_hits']):
        return 'RETREAT'
    if threat['risk'] > 2.0 or (threat['near_count'] >= 2 and threat['health'] < .80):
        return 'EVADE'
    if threat['health'] < .72 and threat['nearest'] > 85:
        return 'RECOVER'
    if threat['risk'] < .8 and (obs.get('cubes') or obs.get('pickups')):
        return 'COLLECT'
    return 'PATROL'


def safe_movement(mode, obs, threat, fallback):
    """Conservative steering overlay. Base V4 steering remains responsible for walls."""
    if mode not in ('RETREAT', 'EVADE', 'ZONE'):
        return list(fallback)
    x, y = obs['self']['pos'][:2]
    if mode == 'ZONE':
        zone = obs['zone']
        center = zone['center'] if math.hypot(x-zone['center'][0], y-zone['center'][1]) > zone['radius']-15 else zone['next_center']
        vx, vy = center[0]-x, center[1]-y
    else:
        vx, vy = threat['retreat']
    length = math.hypot(vx, vy)
    if length < .15:
        return list(fallback)
    vx, vy = vx/length, vy/length
    # Keep the base avoidance direction if it strongly disagrees with the
    # suggested direction: often indicates a wall or an impassable corridor.
    dot = fallback[0]*vx + fallback[1]*vy
    if dot < -.15:
        return list(fallback)
    weight = .3 if mode != 'ZONE' else .48
    ax = (1-weight)*fallback[0] + weight*vx
    ay = (1-weight)*fallback[1] + weight*vy
    mag = math.hypot(ax, ay)
    return [ax/mag, ay/mag] if mag > 1e-6 else list(fallback)
