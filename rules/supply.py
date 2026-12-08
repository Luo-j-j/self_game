"""一次性补给：靠近后回复生命并充能，单次刷新只归一人。

节奏放慢后每次掉血都更"贵"，补给因此从 25 → 30，并附带技能能量：
残血时不只是续命，还能反过来攒出一次翻盘大招。
"""
import math
import random
from config import (SUPPLY_INTERVAL, SUPPLY_LIMIT, SUPPLY_FIRST,
                    SUPPLY_HEAL, SUPPLY_RADIUS, ITEM_ENERGY, SKILL_ENERGY_MAX)

class SupplyRule:
    key = "supply"
    limit = SUPPLY_LIMIT
    interval = SUPPLY_INTERVAL
    heal = SUPPLY_HEAL
    radius = SUPPLY_RADIUS

    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.reset(0)

    def reset(self, now):
        self.items = []
        self.next_spawn = now + SUPPLY_FIRST

    def tick(self, arena, now):
        if now >= self.next_spawn:
            self.next_spawn = now + self.interval
            if len(self.items) < self.limit:
                for _ in range(12):
                    x, y = self.rng.randint(220, 1380), self.rng.randint(150, 670)
                    neighbors = [*[(p.x, p.y) for p in arena.players.values()],
                                 *[(item["x"], item["y"]) for item in self.items]]
                    if all(math.hypot(x-a, y-b) >= 75 for a, b in neighbors):
                        self.items.append({"x": x, "y": y})
                        break
        keep = []
        for item in self.items:
            near = [(math.hypot(p.x-item["x"], p.y-item["y"]), p.id, p)
                    for p in arena.players.values() if p.hp and p.hp < p.max_hp]
            if near and min(near)[0] <= self.radius:
                p = min(near)[2]
                healed = min(self.heal, p.max_hp - p.hp)
                p.hp += healed
                gain = min(ITEM_ENERGY["supply"], SKILL_ENERGY_MAX - p.energy)
                p.energy = min(SKILL_ENERGY_MAX, p.energy + ITEM_ENERGY["supply"])
                arena.effect("supply", now, item["x"], item["y"], p.role,
                             0, 1, .68, gain)
                arena.event("supply", player=p.name, healed=healed, energy=gain)
            else:
                keep.append(item)
        self.items = keep

    def snapshot(self, now=0):
        return [{"x": item["x"], "y": item["y"]} for item in self.items]
