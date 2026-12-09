"""加速带：踏入区域后提高移速并充能。

节奏调慢后跑图成本更高，加速带的机动价值上升；同时给能量，
让"绕路吃加速"也变成一种攒大招的选择，而不是纯跑得快。
"""
import math
import random
from config import (BOOST_INTERVAL, BOOST_LIMIT, BOOST_FIRST, BOOST_LIFETIME,
                    BOOST_DURATION, BOOST_MULTIPLIER, BOOST_RADIUS,
                    ITEM_ENERGY, SKILL_ENERGY_MAX)

class BoostRule:
    key = "boost"
    limit = BOOST_LIMIT
    interval = BOOST_INTERVAL
    lifetime = BOOST_LIFETIME
    duration = BOOST_DURATION
    multiplier = BOOST_MULTIPLIER
    radius = BOOST_RADIUS

    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.reset(0)

    def reset(self, now):
        self.items = []
        self.next_spawn = now + BOOST_FIRST

    def tick(self, arena, now):
        # 加速带会消失再刷新，避免三个旧点永久占位导致后续再也刷不出来。
        self.items = [item for item in self.items if item.get("expires", now + 1) > now]
        if now >= self.next_spawn:
            self.next_spawn = now + self.interval
            if len(self.items) < self.limit:
                for _ in range(12):
                    x, y = self.rng.randint(220, 1380), self.rng.randint(150, 670)
                    neighbors = [*[(p.x, p.y) for p in arena.players.values()],
                                 *[(item["x"], item["y"]) for item in self.items]]
                    if all(math.hypot(x-a, y-b) >= 75 for a, b in neighbors):
                        self.items.append({"x": x, "y": y, "expires": now + self.lifetime})
                        break
        for item in self.items:
            for p in arena.players.values():
                if (p.hp and now >= p.boost_until
                        and math.hypot(p.x-item["x"], p.y-item["y"]) <= self.radius):
                    p.speed_boost = self.multiplier
                    p.boost_until = now + self.duration
                    gain = min(ITEM_ENERGY["boost"], SKILL_ENERGY_MAX - p.energy)
                    p.energy = min(SKILL_ENERGY_MAX, p.energy + ITEM_ENERGY["boost"])
                    arena.effect("boost", now, p.x, p.y-14, p.role,
                                 0, 1, .68, gain)
                    arena.event("boost", player=p.name, boost=self.multiplier, energy=gain)
                    break

    def snapshot(self, now=0):
        return [{"x": item["x"], "y": item["y"], "r": self.radius,
                 "life": max(0, min(1, (item.get("expires", now + 1)-now)/self.lifetime))}
                for item in self.items]
