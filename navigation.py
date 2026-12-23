"""Bounded A* pathfinding over a coarse 2D world grid, Python standard library only.

Used only when forward movement is blocked, leaving the original V3 reflexes
available when routing isn't possible. No filesystem writes.
"""
import heapq
import math


class GridNavigator:
    def __init__(self, blocked, step=12.0, max_expansions=650):
        self.blocked = blocked
        self.step = float(step)
        self.max_expansions = max_expansions
        self._cache = {}
        self._height = None

    def cell(self, xy):
        return (round(xy[0] / self.step), round(xy[1] / self.step))

    def center(self, cell):
        return (cell[0] * self.step, cell[1] * self.step)

    def free(self, c, z):
        # Cache by quantized height to avoid treating an elevated roof as a wall.
        layer = round(z / 4)
        key = (c[0], c[1], layer)
        if key not in self._cache:
            x, y = self.center(c)
            # Sample a 2.5 m clearance for the mech's cylindrical radius.
            self._cache[key] = not any(self.blocked(x + dx, y + dy, z) for dx, dy in
                ((0, 0), (2.5, 0), (-2.5, 0), (0, 2.5), (0, -2.5)))
            if len(self._cache) > 24000:
                self._cache.clear()
        return self._cache[key]

    def line_open(self, start, end, z):
        length = math.dist(start[:2], end[:2])
        if length < 1:
            return True
        n = max(1, int(math.ceil(length / 5)))
        for i in range(1, n + 1):
            f = i / n
            x = start[0] + (end[0] - start[0]) * f
            y = start[1] + (end[1] - start[1]) * f
            if any(self.blocked(x + dx, y + dy, z) for dx,dy in ((0, 0), (2.5, 0), (-2.5, 0), (0, 2.5), (0, -2.5))):
                return False
        return True

    def route(self, start, goal, z, threats=()):
        """Return XY waypoints or [] if no route within bounded search.

        A* checks only nearby cells; no full-map scan or unbounded work.
        """
        first = self.cell(start)
        last = self.cell(goal)
        if first == last:
            return [goal[:2]]
        # Goal may be inside geometry; try nearby navigable cells.
        if not self.free(last, z):
            candidates = [(last[0] + dx, last[1] + dy) for r in range(1, 5)
                          for dx in range(-r, r + 1) for dy in range(-r, r + 1)
                          if max(abs(dx), abs(dy)) == r]
            last = next((c for c in candidates if self.free(c, z)), None)
            if last is None:
                return []
        if not self.free(first, z):
            # Real spawn can be near a coarse-grid obstacle center.
            first = next((c for c in ((first[0]+dx, first[1]+dy) for dx,dy in
                         ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(1,-1),(-1,-1)))
                          if self.free(c, z)), None)
            if first is None:
                return []
        def heuristic(c):
            return math.hypot(c[0] - last[0], c[1] - last[1])
        queue = [(heuristic(first), 0, first)]
        cost = {first: 0.0}
        parent = {}
        count = 0
        neighbors = ((1,0,1),(-1,0,1),(0,1,1),(0,-1,1),
                     (1,1,1.41421356),(1,-1,1.41421356),(-1,1,1.41421356),(-1,-1,1.41421356))
        while queue and count < self.max_expansions:
            _, _, current = heapq.heappop(queue)
            count += 1
            if current == last:
                path = [current]
                while path[-1] != first:
                    path.append(parent[path[-1]])
                path.reverse()
                # Keep waypoints coarse and let V3 steering maintain spacing from threats.
                return [self.center(c) for c in path[1:]] or [goal[:2]]
            for dx, dy, length in neighbors:
                nxt = (current[0] + dx, current[1] + dy)
                if not self.free(nxt, z):
                    continue
                # Don't cut diagonally between two blocked cells.
                if dx and dy and (not self.free((current[0]+dx, current[1]), z)
                                  or not self.free((current[0], current[1]+dy), z)):
                    continue
                px, py = self.center(nxt)
                hazard = sum(max(0, 45 - math.hypot(px - e[0], py - e[1])) / 45 * 2.0 for e in threats[:5])
                tentative = cost[current] + length + hazard
                if tentative < cost.get(nxt, float('inf')):
                    cost[nxt] = tentative
                    parent[nxt] = current
                    heapq.heappush(queue, (tentative + heuristic(nxt), count, nxt))
        return []
