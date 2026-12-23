"""Oval Survivor v3: rule-based placement bot for mechfight/1.

Python standard library only. No network, model weights, or disk writes.
The checker verifies protocol/timing, NOT placement strength.
"""
import json
import math
import os
import random

import mechfight as mf

PI = math.pi
TAU = 2 * PI


def unit(x, y):
    n = math.hypot(x, y)
    return (x / n, y / n) if n > 1e-8 else (0.0, 0.0)


def distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def angle_delta(a, b):
    return (a - b + PI) % TAU - PI


def inside(x, y, ring):
    result = False
    n = len(ring) // 2
    j = n - 1
    for i in range(n):
        xi, yi = ring[2*i], ring[2*i+1]
        xj, yj = ring[2*j], ring[2*j+1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            result = not result
        j = i
    return result


def intercept(relx, rely, vx, vy, speed):
    """Positive intercept time for a constant-velocity target and straight projectile."""
    a = vx*vx + vy*vy - speed*speed
    b = 2 * (relx*vx + rely*vy)
    c = relx*relx + rely*rely
    if abs(a) < 1e-7:
        return max(0, -c/b) if b < -1e-7 else math.sqrt(c) / max(speed, 1)
    disc = b*b - 4*a*c
    if disc < 0:
        return math.sqrt(c) / max(speed, 1)
    root = math.sqrt(disc)
    times = [s for s in ((-b-root)/(2*a), (-b+root)/(2*a)) if s > 0]
    return min(times) if times else math.sqrt(c) / max(speed, 1)


class Bot:
    name = 'Oval-Survivor-v3'

    def __init__(self, hello: mf.Hello):
        self.rng = random.Random(hello.get('seed', 0))
        cfg = hello.get('config', {})
        self.pickup_range = cfg.get('loot', {}).get('pickup_radius', 4)
        self.phase = self.rng.uniform(-PI, PI)
        self.last_pos = None
        self.stuck = 0
        self.escape_until = 0
        self.loot_id = None
        self.prev_tick = -1
        self.side_bias = 1 if self.rng.random() > .5 else -1
        self.blocked_ticks = 0
        self.last_target = None
        self.prisms = []
        self.cells = {}
        self.cell_size = 32
        map_dir = hello.get('map', {}).get('dir', '/arena')
        try:
            with open(os.path.join(map_dir, 'v2', 'world.json')) as f:
                world = json.load(f)
            for prism in world.get('prisms', []):
                ring = prism.get('ring', [])
                if len(ring) < 6:
                    continue
                xs, ys = ring[::2], ring[1::2]
                bounds = (min(xs), max(xs), min(ys), max(ys))
                data = (bounds, prism['base'], prism['top'], ring, prism.get('holes', []))
                idx = len(self.prisms)
                self.prisms.append(data)
                # Spatial index reduces polygon checks on each action.
                for ix in range(math.floor((bounds[0]-4)/self.cell_size), math.floor((bounds[1]+4)/self.cell_size)+1):
                    for iy in range(math.floor((bounds[2]-4)/self.cell_size), math.floor((bounds[3]+4)/self.cell_size)+1):
                        self.cells.setdefault((ix, iy), []).append(idx)
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def blocked(self, x, y, z):
        indices = self.cells.get((math.floor(x/self.cell_size), math.floor(y/self.cell_size)), ())
        for idx in indices:
            bounds, base, top, ring, holes = self.prisms[idx]
            if not (bounds[0] <= x <= bounds[1] and bounds[2] <= y <= bounds[3]):
                continue
            # Don't treat a roof below our feet as a wall.
            if top < z + 1.2 or base > z + 8.5:
                continue
            if inside(x, y, ring) and not any(inside(x, y, hole) for hole in holes):
                return True
        return False

    def obstructed_path(self, start, end, eye_z, target_z):
        # Conservative center-line screening, enough to avoid wasting many gun shots.
        dx, dy = end[0]-start[0], end[1]-start[1]
        length = math.hypot(dx, dy)
        if length < 8:
            return False
        samples = min(12, max(3, int(length/13)))
        for i in range(1, samples):
            q = i / samples
            xx, yy = start[0]+q*dx, start[1]+q*dy
            # Use projected projectile height, rather than ground height.
            zz = eye_z+(target_z-eye_z)*q
            indices = self.cells.get((math.floor(xx/self.cell_size), math.floor(yy/self.cell_size)), ())
            for idx in indices:
                bounds, base, top, ring, holes = self.prisms[idx]
                if bounds[0] <= xx <= bounds[1] and bounds[2] <= yy <= bounds[3] and base <= zz <= top:
                    if inside(xx, yy, ring) and not any(inside(xx, yy, hole) for hole in holes):
                        return True
        return False

    def projectile_danger(self, x, y, z, projectiles, horizon=0.85):
        """Cheap closest-approach penalty. Projectiles are observed velocities, not predictions of bounce/cover."""
        penalty = 0.0
        for q in projectiles[:32]:
            qpos = q.get('pos', (0, 0, 0))
            vel = q.get('vel', (0, 0, 0))
            rx, ry = x - qpos[0], y - qpos[1]
            vx, vy = vel[0], vel[1]
            speed2 = vx * vx + vy * vy
            if speed2 < 4:
                continue
            tt = max(0.0, min(horizon, (rx*vx + ry*vy) / speed2))
            # Ignore shots which already passed and are departing.
            if tt <= 0.015:
                continue
            px = qpos[0] + vx*tt
            py = qpos[1] + vy*tt
            pz = qpos[2] + (vel[2] if len(vel)>2 else 0)*tt
            sep = math.hypot(x-px, y-py)
            dz = abs((z+4.5) - pz)
            if dz < (9 if q.get('kind')=='mortar' else 6) and sep < 17:
                weight = 16 if q.get('kind')=='mortar' else 7
                penalty += weight * (1-sep/17) * (1-.5*tt/horizon)
        return penalty

    def choose_direction(self, p, desired, threats, zone, urgent, t, projectiles=()):
        x,y,z = p
        base = math.atan2(desired[1], desired[0]) if math.hypot(*desired) > .2 else self.phase + .015*t
        best = (-1e20, (math.cos(base), math.sin(base)))
        for off in (0, .3, -.3, .65, -.65, 1.05, -1.05, 1.55, -1.55, 2.15, -2.15, PI):
            a = base + off
            u,v = math.cos(a), math.sin(a)
            score = 3.2 * math.cos(off)
            if self.stuck > 5:
                score += 2 * math.sin(a + self.phase)
            for step, penalty in ((6, 17), (12, 14), (23, 7), (36, 3)):
                px,py = x+u*step, y+v*step
                if self.blocked(px, py, z):
                    score -= penalty
            # The direction is cheaper if it avoids a linear projectile intersection.
            score -= self.projectile_danger(x+u*9, y+v*9, z, projectiles)
            # Favor a consistent side when skirting buildings instead of oscillating.
            if self.stuck>3:
                score += 2.4*self.side_bias*math.sin(off)
            # Predicted enemy proximity in roughly the next second.
            for enemy,d in threats[:6]:
                ex,ey=enemy['pos'][:2]
                ev=enemy.get('vel', [0,0,0])
                dnext = math.hypot(ex+ev[0]*.8-(x+u*12), ey+ev[1]*.8-(y+v*12))
                if dnext < 90:
                    score -= 5.2 * (1-dnext/90)**2
            c=zone['center']; r=zone['radius']
            dc=math.hypot(x+u*20-c[0],y+v*20-c[1])
            if dc > r-12:
                score -= (14 if urgent else 7)*min(2,(dc-r+12)/35+1)
            # Steer ahead of future shrink when its start is close.
            next_c=zone.get('next_center', c)
            next_r=zone.get('next_radius', r)
            if zone.get('shrink_start',t)-t<35:
                nf=math.hypot(x+u*28-next_c[0], y+v*28-next_c[1])
                if nf > max(5,next_r-14):
                    score -= (8 if urgent else 3)*min(2, (nf-next_r+14)/30+1)
            if score > best[0]:
                best=(score,(u,v))
        return best[1]

    def act(self, obs: mf.Observation) -> mf.Action:
        me = obs['self']
        pos=me['pos']; x,y,z=pos
        tick=obs['tick']; t=obs.get('t',0)
        hp=me['hp']/max(1,me['max_hp'])
        energy=me['energy']/max(1,me['max_energy'])
        zone=obs['zone']
        center=zone['next_center']; radius=zone['next_radius']
        current=zone['center']; current_radius=zone['radius']
        enemies=sorted(((e,distance(pos,e['pos'])) for e in obs.get('mechs',[]) if e.get('kind')=='mech'),key=lambda v:v[1])
        closest=enemies[0][1] if enemies else 1e9
        action={'tick':tick,'fire':[False,False]}
        held=[w['kind'] for w in me['weapons'] if w]

        # Take upgrades immediately: survival and mobility tend to help placement.
        offer=obs.get('offer')
        if offer and offer.get('choices'):
            pri={'armor':95,'regen':93,'hp':90,'health':90,'speed':86,
                 'boost':80,'energy':73,'gun_rate':58,'laser':61,'mortar':48,
                 'gun_damage':56,'sensors':29,'vision':22}
            def upgrade_score(choice):
                ident=choice.get('id','').lower()
                return max((v for key,v in pri.items() if key in ident), default=43)
            action['pick']=max(range(len(offer['choices'])),key=lambda i:upgrade_score(offer['choices'][i]))

        # Equip powerful secondary weapon safely; don't swap out charging lasers.
        weapon_pickups=[q for q in obs.get('pickups',[]) if q['kind'] not in held and q['kind']!='gun']
        near_pickups=[q for q in weapon_pickups if distance(q['pos'],pos) < self.pickup_range-.2 and abs(q['pos'][2]-z)<3.5]
        if near_pickups:
            pref={'laser':3,'mortar':2,'lightning':1}
            q=max(near_pickups,key=lambda q:pref.get(q['kind'],0))
            if me['weapons'][1] is None:
                action['take']=q['id']
            elif q['kind']=='laser' and me['weapons'][1]['kind']!='laser':
                action['take']=q['id'];action['drop']=1

        # Decide whether to prioritize the next circle; leave a safety buffer.
        nd=distance(pos,center); cd=distance(pos,current)
        buffer=min(42,max(12,.20*radius))
        need_zone = nd > max(5,radius-buffer)
        outside = cd>current_radius-6
        urgent=outside or nd>radius-8
        imminent=(zone.get('shrink_start', t)-t)<24 or t>=zone.get('shrink_start',t)
        fx=fy=0.0
        if need_zone:
            u,v=unit(center[0]-x,center[1]-y)
            priority=15 if urgent else (8 if imminent else 4.8)
            fx+=priority*u;fy+=priority*v

        # Threat avoidance is based on both distance and the direction enemies aim.
        for enemy,d in enemies[:8]:
            ex,ey=enemy['pos'][:2]
            u,v=unit(x-ex,y-ey)
            if d < 140:
                pressure=9*(1-d/140)**2
                # A weak mech is especially vulnerable to focus fire.
                pressure *= 1.4 if hp<.6 else 1
                yaw=enemy.get('aim',[0,0])[0]
                toward=math.atan2(y-ey,x-ex)
                if abs(angle_delta(toward,yaw)) < .42:
                    pressure *= 1.7
                fx+=pressure*u;fy+=pressure*v
            if d < 38:
                fx+=5*u;fy+=5*v
        damaged=False
        for event in obs.get('events',[]):
            if event.get('type')=='damaged':
                damaged=True
                bearing=event.get('bearing')
                if bearing is not None:
                    fx-=7*math.cos(bearing);fy-=7*math.sin(bearing)
        if damaged:
            self.escape_until=max(self.escape_until,t+5.0)
        # Dodge observable incoming projectiles (not just enemy aim).
        # Sample tangential escapes from each nearby incoming path.
        for shot in obs.get('projectiles',[])[:24]:
            sp=shot.get('pos',[0,0,0]); sv=shot.get('vel',[0,0,0])
            rx,ry=x-sp[0],y-sp[1]
            speed2=sv[0]*sv[0]+sv[1]*sv[1]
            if speed2<16:continue
            tau=max(0,min(.9,(rx*sv[0]+ry*sv[1])/speed2))
            if tau<.02:continue
            cx,cy=sp[0]+tau*sv[0],sp[1]+tau*sv[1]
            sep=math.hypot(x-cx,y-cy)
            if sep<22 and abs(z+4.5-sp[2]-(sv[2] if len(sv)>2 else 0)*tau)<9:
                ux,uy=unit(x-cx,y-cy)
                scale=10*(1-sep/22)
                fx+=ux*scale;fy+=uy*scale


        # Pursue resources only when safe and not late for the next zone.
        if not urgent and closest > (80 if hp < .75 else 55):
            destinations=[]
            for item in obs.get('cubes',[]):
                d=distance(pos,item['pos'])
                if d < 80:
                    destinations.append((d-20,item['pos'],item['id']))
            if me['weapons'][1] is None:
                for item in weapon_pickups:
                    d=distance(pos,item['pos'])
                    if d<90:
                        destinations.append((d-(22 if item['kind']=='laser' else 8),item['pos'],item['id']))
            destinations.sort(key=lambda a:a[0])
            if destinations:
                _,goal,ident=destinations[0]
                if distance(goal,center)<radius-buffer and (not need_zone or nd<radius+15):
                    self.loot_id=ident
                    u,v=unit(goal[0]-x,goal[1]-y)
                    fx+=6*u;fy+=6*v

        # Keep enough space to let HP regenerate, rather than taking every fight.
        if t<self.escape_until or hp<.45:
            for e,d in enemies[:4]:
                if d<180:
                    u,v=unit(x-e['pos'][0],y-e['pos'][1]);fx+=5*u;fy+=5*v
        if cd>current_radius-32:
            u,v=unit(current[0]-x,current[1]-y);fx+=10*u;fy+=10*v

        if math.hypot(fx,fy)<.2:
            # Orbit within a comfortable safety region, not straight into the crowd.
            u,v=unit(x-center[0],y-center[1])
            if u==0 and v==0:
                u,v=math.cos(self.phase),math.sin(self.phase)
            sign=1 if self.phase>0 else -1
            fx,fy=sign*-v,sign*u

        if self.last_pos is not None:
            progress=distance(pos,self.last_pos)
            if progress<.5 and me.get('grounded',True):
                self.stuck=min(20,self.stuck+1)
            else:
                self.stuck=max(0,self.stuck-2)
        self.last_pos=pos[:]
        sx,sy=self.choose_direction(pos,(fx,fy),enemies,zone,urgent,t,obs.get('projectiles',()))
        if self.stuck>9:
            # Deliberate consistent side-step, not a new random angle every tick.
            a=math.atan2(fy,fx) + self.side_bias*1.35
            sx,sy=math.cos(a),math.sin(a)
            if self.stuck>16 and tick%25==0:
                self.side_bias *= -1
        action['move']=[sx,sy]
        action['boost']=bool(energy>.30 and (urgent or (closest<65 and hp<.85) or (need_zone and imminent and nd>radius+25) or (damaged and closest<100)))
        action['jump']=bool(me.get('grounded') and self.stuck>5 and tick%14==0)
        if self.stuck>8 and not me.get('grounded') and energy>.35:
            action['boost']=True

        # Combat: use aim shared by both slots, with a reliable priority order.
        options=[]
        for enemy,d in enemies:
            if d<205:
                # Favor threatening close mechs; discourage unnecessary chases.
                priority=d + (45 if t<self.escape_until and d>75 else 0)
                options.append((priority,enemy,d))
        if not options and hp>.7:
            for e in obs.get('mechs',[]):
                if e.get('kind')=='npc':
                    d=distance(pos,e['pos'])
                    if d<90 and closest>115:
                        options.append((d+25,e,d))
        target=None
        if options:
            _,target,d=min(options,key=lambda item:item[0])
            secondary=me['weapons'][1]
            gun=me['weapons'][0]
            # Give a charged laser priority, then gun and close-range lightning.
            use_mortar=bool(secondary and secondary['kind']=='mortar' and 40<d<165 and not gun)
            speed=72 if use_mortar else (gun.get('stats',{}).get('speed',252) if gun else 252)
            relx=target['pos'][0]-x;rely=target['pos'][1]-y
            vel=target.get('vel',[0,0,0])
            tt=min(1.4,intercept(relx,rely,vel[0],vel[1],speed))
            tx=target['pos'][0]+vel[0]*tt
            ty=target['pos'][1]+vel[1]*tt
            tz=target['pos'][2]+(1.8 if target['kind']=='npc' else 4.5)+vel[2]*tt
            horizontal=math.hypot(tx-x,ty-y)
            muzzle=z+me.get('stats',{}).get('muzzle_height',7)
            yaw=math.atan2(ty-y,tx-x)
            pitch=math.atan2(tz-muzzle,max(.01,horizontal))
            actual=me.get('aim',[yaw,0])
            aim_rate=me.get('stats',{}).get('turn_rate',4)
            align_tol=.08+.05*min(1,d/150)
            # Check rough static cover before expensive/limited shots.
            cover=self.obstructed_path((x,y),(tx,ty),muzzle,tz)
            laser=bool(secondary and secondary['kind']=='laser')
            mortar=bool(secondary and secondary['kind']=='mortar')
            lightning=bool(secondary and secondary['kind']=='lightning')
            # Charge lasers while engaging, release when the barrel is aligned.
            if laser and secondary.get('charge',0)>=.57 and d<265:
                tt_laser=min(.3, d/2500)
                tx=target['pos'][0]+vel[0]*tt_laser
                ty=target['pos'][1]+vel[1]*tt_laser
                tz=target['pos'][2]+(1.8 if target['kind']=='npc' else 4.5)
                yaw=math.atan2(ty-y,tx-x)
                pitch=math.atan2(tz-muzzle,max(.01,math.hypot(tx-x,ty-y)))
                cover=self.obstructed_path((x,y),(tx,ty),muzzle,tz)
            action['aim']=[yaw,pitch]
            aligned=abs(angle_delta(yaw,actual[0]))<align_tol and abs(pitch-actual[1])<.16
            action['fire'][0]=bool(gun and gun['kind']=='gun' and d<min(220,gun.get('stats',{}).get('range',230)) and aligned and not cover)
            if lightning:
                action['fire'][1]=bool(d<min(39,secondary.get('stats',{}).get('range',45)) and aligned and not cover and me['energy']>12)
            elif laser:
                charge=secondary.get('charge',0)
                if d<min(250,secondary.get('stats',{}).get('range',280)) and not cover:
                    # Holding charges; release when charged and aligned.
                    # Avoid a near-full charge being held forever due to turn jitter.
                    action['fire'][1]=bool(charge<.67 or (not aligned and charge<1.25))
                else:
                    action['fire'][1]=False
            elif mortar and 35<d<175 and secondary.get('cooldown',0)<=.1:
                # Ballistic low-angle solution with the correct muzzle-to-target height.
                speed=secondary.get('stats',{}).get('speed',72)
                gravity=secondary.get('stats',{}).get('gravity',22)
                h=tz-(z+9.5)
                r=max(1,horizontal)
                disc=speed**4 - gravity*(gravity*r*r+2*h*speed*speed)
                if disc>=0:
                    pitch=math.atan((speed*speed-math.sqrt(disc))/(gravity*r))
                    action['aim']=[yaw,pitch]
                    ready=abs(angle_delta(yaw,actual[0]))<.13 and abs(pitch-actual[1])<.13
                    # Don't fire a mortar at close range where self-splash is dangerous.
                    action['fire'][1]=bool(ready and d>36)
        else:
            # Sweep the field while patrolling to improve discovery.
            a=math.atan2(sy,sx)+.55*math.sin(.8*t+self.phase)
            action['aim']=[a,0]

        for weapon in me['weapons']:
            if weapon and weapon['kind']=='gun' and weapon.get('reload',0)<=0 and weapon.get('ammo',12)<=3:
                action['reload']=True
        return action



if __name__ == "__main__":
    mf.run(Bot)