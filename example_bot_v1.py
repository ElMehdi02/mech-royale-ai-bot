"""Survival-focused Mech Royale bot. Python standard library only."""
import json
import math
import os
import random
import mechfight as mf

PI = math.pi

def norm(x, y):
    d = math.hypot(x, y)
    return (x / d, y / d) if d > 1e-7 else (0.0, 0.0)

def dst(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])

def wrap(a):
    return (a + PI) % (2 * PI) - PI

class Bot:
    name = 'Oval-Survivor-v1'

    def __init__(self, hello: mf.Hello):
        self.rng = random.Random(hello.get('seed', 1))
        cfg = hello['config']
        self.pickup_radius = cfg['loot']['pickup_radius']
        self.cube_radius = cfg.get('cubes', {}).get('pickup_radius', 3.5)
        self.phase = self.rng.uniform(-PI, PI)
        self.stuck = 0
        self.last_pos = None
        self.last_tick = -100
        self.obstacles = []
        path = os.path.join(hello.get('map', {}).get('dir', '/arena'), 'v2', 'world.json')
        try:
            with open(path) as f:
                world = json.load(f)
            for prism in world.get('prisms', []):
                ring = prism.get('ring', [])
                if len(ring) < 6:
                    continue
                xs, ys = ring[0::2], ring[1::2]
                self.obstacles.append((min(xs), max(xs), min(ys), max(ys), prism['base'], prism['top'], ring, prism.get('holes', [])))
        except (OSError, ValueError, KeyError):
            pass

    def inside_poly(self, x, y, ring):
        hit = False
        n = len(ring)//2
        j = n-1
        for i in range(n):
            xi, yi, xj, yj = ring[2*i], ring[2*i+1], ring[2*j], ring[2*j+1]
            if (yi > y) != (yj > y) and x < (xj-xi)*(y-yi)/(yj-yi) + xi:
                hit = not hit
            j = i
        return hit

    def is_blocked(self, x, y, feet_z):
        # Check only local geometry, and only walls that reach the mech body.
        for lo_x, hi_x, lo_y, hi_y, base, top, ring, holes in self.obstacles:
            if x < lo_x-3 or x > hi_x+3 or y < lo_y-3 or y > hi_y+3:
                continue
            if top < feet_z + 1.5 or base > feet_z + 8.0:
                continue
            if self.inside_poly(x, y, ring) and not any(self.inside_poly(x, y, h) for h in holes):
                return True
        return False

    def steer(self, pos, dx, dy, goal, danger, t):
        # Score a handful of alternative short-horizon directions to avoid walls.
        baseline = math.atan2(dy, dx) if abs(dx)+abs(dy) > 0.01 else self.phase + t * 0.03
        best = (-1e30, (math.cos(baseline), math.sin(baseline)))
        for a_off in (0, .35, -.35, .75, -.75, 1.2, -1.2, 1.75, -1.75, PI):
            a = baseline+a_off
            u, v = math.cos(a), math.sin(a)
            score = 2.8*(u*math.cos(baseline)+v*math.sin(baseline))
            for d in (8, 17):
                xx, yy = pos[0]+u*d, pos[1]+v*d
                if self.is_blocked(xx, yy, pos[2]):
                    score -= 9 if d == 8 else 3
            for enemy, ed in danger:
                qx = enemy['pos'][0] - (pos[0]+u*14)
                qy = enemy['pos'][1] - (pos[1]+v*14)
                dd = math.hypot(qx, qy)
                if dd < 70:
                    score -= 3.0 * (1 - dd/70) ** 2
            if self.stuck > 3:
                score += 1.2*math.sin(a+self.phase)
            if score > best[0]:
                best = (score, (u, v))
        return best[1]

    def act(self, obs: mf.Observation) -> mf.Action:
        me = obs['self']
        p = me['pos']; x, y, z = p
        t = obs.get('t', 0)
        zone = obs['zone']
        center = zone['next_center']
        radius = zone['next_radius']
        current_center = zone['center']
        current_radius = zone['radius']
        hp = me['hp']/max(1,me['max_hp'])
        energy = me['energy']/max(1,me['max_energy'])
        enemies = [(e, dst(e['pos'], p)) for e in obs.get('mechs', []) if e['kind']=='mech']
        enemies.sort(key=lambda e: e[1])
        act = {'tick': obs['tick']}
        if obs.get('offer'):
            choices = obs['offer']['choices']
            weights = {'armor': 100, 'regen': 95, 'speed': 90, 'boost': 85, 'energy': 70,
                       'hp': 95, 'health': 95, 'gun_rate': 55, 'gun_damage': 60,
                       'sensors': 25, 'vision': 25}
            def value(opt):
                ident = opt['id'].lower()
                return max((v for k,v in weights.items() if k in ident), default=35)
            act['pick'] = max(range(len(choices)), key=lambda i: value(choices[i]))

        # Prefer an empty secondary slot and avoid redundant weapons.
        choices = [q for q in obs.get('pickups', []) if q['kind'] != 'gun']
        held = {w['kind'] for w in me['weapons'] if w}
        choices = [q for q in choices if q['kind'] not in held]
        reachable = [q for q in choices if dst(q['pos'],p)<self.pickup_radius-.15 and abs(q['pos'][2]-z)<3.5]
        if reachable:
            pref = {'laser': 3, 'mortar': 2, 'lightning': 1}
            choice = max(reachable,key=lambda q:pref.get(q['kind'],0))
            if me['weapons'][1] is None:
                act['take'] = choice['id']
            elif me['weapons'][1]['kind'] != 'laser' and choice['kind']=='laser':
                act['take'] = choice['id']
                act['drop'] = 1

        # Keep ahead of the shrinking safe zone. Select a point comfortably inward.
        cx, cy = center
        dist_to_next = math.hypot(x-cx,y-cy)
        safe_margin = min(52, max(17, radius * .23))
        want_inward = dist_to_next > max(9, radius-safe_margin)
        outside_now = math.hypot(x-current_center[0],y-current_center[1]) > current_radius-8
        urgent = outside_now or (dist_to_next > radius-8)
        fx=fy=0.0
        if want_inward:
            u,v=norm(cx-x,cy-y)
            fx += u*5; fy += v*5
        elif dist_to_next < max(12, radius*.6):
            # Move gently toward a less congested position instead of clustering at center.
            u,v=norm(x-cx,y-cy)
            fx+=u*.6;fy+=v*.6

        # Avoid close enemies: squad AI concentrates fire on weak/isolated targets.
        for enemy,d in enemies:
            ex,ey=enemy['pos'][:2]
            u,v=norm(x-ex,y-ey)
            if d < 120:
                strength = (1-d/120)**2 * (11 if hp < .65 else 7)
                fx += strength*u; fy += strength*v
            if d < 40:
                fx += 4*u; fy += 4*v
        for event in obs.get('events', []):
            if event.get('type')=='damaged' and event.get('bearing') is not None:
                a=event['bearing']
                fx -= 5*math.cos(a); fy -= 5*math.sin(a)

        # Collect nearby safe cubes and weapons. Only pursue loot if not under pressure.
        nearest_enemy = enemies[0][1] if enemies else 1e9
        loot = []
        for q in obs.get('cubes', []):
            d=dst(q['pos'],p)
            if d<65 and (not enemies or nearest_enemy>36):
                loot.append((d-13,q['pos']))
        if me['weapons'][1] is None:
            for q in choices:
                d=dst(q['pos'],p)
                if d<95 and (not enemies or nearest_enemy>42):
                    loot.append((d-12 if q['kind']=='laser' else d,q['pos']))
        if loot and not urgent and not (want_inward and dist_to_next>radius-12):
            _,target = min(loot,key=lambda z:z[0])
            if math.hypot(target[0]-cx,target[1]-cy)<radius-15:
                u,v=norm(target[0]-x,target[1]-y)
                fx+=5*u;fy+=5*v

        # Avoid drifting out of the current zone even when the next circle is far away.
        if math.hypot(x-current_center[0],y-current_center[1])>current_radius-35:
            u,v=norm(current_center[0]-x,current_center[1]-y)
            fx+=5*u;fy+=5*v

        # If the combined force is nearly zero, patrol tangentially within safety.
        if math.hypot(fx,fy)<.5:
            u,v=norm(x-cx,y-cy)
            fx=-v if t%90 < 45 else v
            fy=u if t%90 < 45 else -u
        sx,sy=self.steer(p, fx,fy,center,enemies[:5],t)
        if self.last_pos is not None and obs['tick']-self.last_tick < 12:
            if dst(self.last_pos,p)<.4 and math.hypot(sx,sy)>.4:
                self.stuck+=1
            else:
                self.stuck=max(0,self.stuck-2)
        self.last_pos=list(p)
        self.last_tick=obs['tick']
        if self.stuck>9:
            angle=self.phase + t*.1
            sx,sy=math.cos(angle),math.sin(angle)
        act['move']=[sx,sy]
        act['boost']=bool((urgent or (nearest_enemy<45 and hp<.8) or (want_inward and dist_to_next>radius+30)) and energy>.22)
        act['jump']=bool(me['grounded'] and self.stuck>5 and obs['tick']%16==0)
        if self.stuck>6 and not me['grounded'] and energy>.35:
            act['boost']=True

        # Combat: guns lead target velocity, but keep movement independent of aim.
        target = None
        candidates = [(e,d) for e,d in enemies if d < 185]
        if candidates:
            target, d = min(candidates,key=lambda ed: ed[1]*(1+.45*(ed[0].get('hp',1400)/1400)))
        elif not enemies and hp>.55:
            npcs=[(e,dst(e['pos'],p)) for e in obs.get('mechs',[]) if e['kind']=='npc']
            if npcs:
                target,d=min(npcs,key=lambda ed:ed[1])
                if d>100:target=None
        shots = [False,False]
        if target is not None:
            epos=target['pos']; evel=target.get('vel',[0,0,0])
            w=me['weapons'][0]
            sp=w['stats'].get('speed',252) if w else 252
            fly=d/max(1,sp)
            tx=epos[0]+evel[0]*fly
            ty=epos[1]+evel[1]*fly
            tz=epos[2]+(1.6 if target['kind']=='npc' else 4.5)+evel[2]*fly
            aimyaw=math.atan2(ty-y,tx-x)
            aimpitch=math.atan2(tz-z-me['stats'].get('muzzle_height',7),max(1,math.hypot(tx-x,ty-y)))
            act['aim']=[aimyaw,aimpitch]
            actualyaw=me['aim'][0]
            alignment=abs(wrap(aimyaw-actualyaw))
            shots[0] = bool(d < 220 and alignment<.18)
            secondary=me['weapons'][1]
            if secondary and secondary['cooldown'] <= .1:
                kind=secondary['kind']
                if kind=='lightning':
                    shots[1] = bool(d<38 and alignment<.20 and me['energy']>12)
                elif kind=='laser':
                    # Keep charging; releasing fires a strong beam.
                    charge=secondary.get('charge',0)
                    shots[1]=bool(charge<.7 or alignment>.13)
                elif kind=='mortar':
                    if 30<d<160:
                        speed=secondary['stats'].get('speed',72)
                        grav=secondary['stats'].get('gravity',22)
                        theta= .5*math.asin(min(.99,grav*d/(speed*speed)))
                        act['aim']=[aimyaw,theta]
                        shots[1]=bool(alignment<.22)
        else:
            # Scan while moving, but occasionally rotate to preserve broad visibility.
            scan_angle=math.atan2(sy,sx)+.42*math.sin(t*.9+self.phase)
            act['aim']=[scan_angle,0]
        act['fire']=shots
        if me['weapons'][0] and me['weapons'][0]['kind']=='gun':
            gun=me['weapons'][0]
            if gun.get('reload',0)<=0 and gun.get('ammo',12)<=3:
                act['reload']=True
        return act

mf.run(Bot)
