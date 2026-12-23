"""Oval Survivor V4: bounded global navigation + V3 survival/combat logic.

Works with mechfight/1. The official checker tests protocol, not placement.
"""
import math
import mechfight as mf
from example_bot_v3 import Bot as V3Bot
from navigation import GridNavigator


class Bot(V3Bot):
    name = 'Oval-Survivor-v4'

    

    def __init__(self, hello):
        super().__init__(hello)
        self.name = "Oval-Survivor-v4"

        self.navigator = GridNavigator(
        self.blocked,
        step=12,
        max_expansions=650
                      )
        self.nav_path = []
        self.nav_goal = None
        self.nav_until = 0

    def choose_direction(self, p, desired, threats, zone, urgent, t, projectiles=()):
        direct = super().choose_direction(p, desired, threats, zone, urgent, t, projectiles)
        strength = math.hypot(desired[0], desired[1])
        if strength < .2:
            return direct
        dx, dy = desired[0] / strength, desired[1] / strength
        x, y, z = p
        # Try a modest future point in the desired travel direction. This is a
        # local-to-global escape goal, not a guaranteed optimal safe-zone route.
        goal = (x + 96 * dx, y + 96 * dy)
        if self.navigator.line_open((x, y), (x + 30 * dx, y + 30 * dy), z):
            self.nav_path = []
            return direct
        new_goal = self.nav_goal is None or math.dist(goal, self.nav_goal) > 45
        if new_goal or t >= self.nav_until or not self.nav_path:
            self.nav_path = self.navigator.route((x, y), goal, z,
                                                 [e['pos'] for e, d in threats])
            self.nav_goal = goal
            self.nav_until = t + 1.6
        while self.nav_path and math.dist((x,y), self.nav_path[0]) < 9:
            self.nav_path.pop(0)
        if not self.nav_path:
            return direct
        waypoint = self.nav_path[0]
        vx, vy = waypoint[0] - x, waypoint[1] - y
        r = math.hypot(vx, vy)
        if r < .1:
            return direct
        # Reuse V3 hazard/zone/projectile scoring with the route direction.
        return super().choose_direction(p, (vx / r, vy / r), threats, zone, urgent, t, projectiles)


if __name__ == "__main__":
    mf.run(Bot)
