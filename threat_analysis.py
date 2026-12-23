"""Fast, deterministic risk estimates for Mech Royale observations.

Not a learned model: these are bounded heuristics, designed to fit a 50 ms tick.
"""
import math


def clamp(value, lo, hi):
    return max(lo, min(hi, value))


def analyze(obs):
    me = obs['self']
    x, y, z = me['pos']
    max_hp = max(1.0, float(me.get('max_hp', 1400)))
    health = clamp(me.get('hp', max_hp) / max_hp, 0., 1.)
    enemies = []
    risk = 0.0
    retreat_x = retreat_y = 0.0
    for enemy in obs.get('mechs', [])[:32]:
        if enemy.get('kind') != 'mech':
            continue
        ex, ey = enemy['pos'][:2]
        dx, dy = x-ex, y-ey
        dist = max(1., math.hypot(dx, dy))
        if dist > 210:
            continue
        dist_risk = clamp((145-dist)/145, 0., 1.)
        pointing = False
        aim = enemy.get('aim') or [0, 0]
        toward = math.atan2(dy, dx)
        if abs((toward-aim[0]+math.pi) % (2*math.pi)-math.pi) < 0.48:
            pointing = True
        weapons = enemy.get('weapons') or []
        attack_factor = 1.3 if 'laser' in weapons or 'mortar' in weapons else 1.
        if 'lightning' in weapons and dist < 55:
            attack_factor += 0.5
        danger = dist_risk * (1.55 if pointing else 1.) * attack_factor
        enemies.append((dist, enemy, danger))
        risk += danger
        weight = danger * (1.0 if dist < 100 else .6)
        retreat_x += dx/dist*weight
        retreat_y += dy/dist*weight

    enemies.sort(key=lambda v: v[0])
    projectile_risk = 0.0
    for shot in obs.get('projectiles', [])[:32]:
        p = shot.get('pos', [0, 0, 0]); v = shot.get('vel', [0, 0, 0])
        dx, dy = x-p[0], y-p[1]
        speed2 = v[0]*v[0]+v[1]*v[1]
        if speed2 < 16:
            continue
        tau = clamp((dx*v[0]+dy*v[1])/speed2, 0., .8)
        if tau < .025:
            continue
        hx, hy = p[0]+tau*v[0], p[1]+tau*v[1]
        near = math.hypot(x-hx, y-hy)
        altitude = p[2]+(v[2] if len(v) > 2 else 0)*tau
        if near < 17 and abs(z+4.5-altitude) < 10:
            value = (1-near/17) * (1.5 if shot.get('kind')=='mortar' else .8)
            projectile_risk += value
            sep = max(1., near)
            retreat_x += (x-hx)/sep * value
            retreat_y += (y-hy)/sep * value

    # Recent hits are strong evidence even when an opponent is behind cover.
    recent_hits = sum(1 for e in obs.get('events', []) if e.get('type') == 'damaged')
    risk += projectile_risk + min(2., recent_hits*.85)
    nearest = enemies[0][0] if enemies else float('inf')
    return {
        'risk': round(risk, 4), 'nearest': nearest, 'near_count': sum(d < 85 for d,_,_ in enemies),
        'health': health, 'enemies': enemies, 'retreat': (retreat_x, retreat_y),
        'projectile_risk': projectile_risk, 'recent_hits': recent_hits
    }
