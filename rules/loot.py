"""扩展示例：随机箱子与武器。学生通常从这里开始。"""
import math
import random
from config import ATTACK_RADIUS

class CrateRule:
    key = "crates"
    limit = 5
    interval = 3.0
    weapon_bonus = 16

    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.reset(0)

    def reset(self, now):
        self.items = []
        self.next_spawn = now + 1.5

    def tick(self, arena, now):
        if now >= self.next_spawn:
            self.next_spawn = now + self.interval
            if sum(item["type"] == "crate" for item in self.items) < self.limit:
                for _ in range(12):
                    x, y = self.rng.randint(220,1380), self.rng.randint(150,670)
                    neighbors = [*[(p.x,p.y) for p in arena.players.values()],
                                 *[(item["x"],item["y"]) for item in self.items]]
                    if all(math.hypot(x-a,y-b) >= 75 for a,b in neighbors):
                        self.items.append({"type":"crate","x":x,"y":y,"hp":2})
                        break
        keep = []
        for item in self.items:
            if item["type"] != "weapon":
                keep.append(item)
                continue
            if now >= item["expires"]:
                continue
            near = [(math.hypot(p.x-item["x"],p.y-item["y"]),p.id,p)
                    for p in arena.players.values() if p.hp and not p.bonus_damage]
            if near and min(near)[0] <= 38:
                p = min(near)[2]
                p.bonus_damage = self.weapon_bonus
                arena.event("pickup",player=p.name,bonus=self.weapon_bonus)
            else:
                keep.append(item)
        self.items = keep

    def on_attack(self, arena, player, now):
        near = [item for item in self.items if item["type"]=="crate"
                and math.hypot(player.x-item["x"],player.y-item["y"]) <= ATTACK_RADIUS]
        if not near:
            return False
        item = min(near,key=lambda x:math.hypot(player.x-x["x"],player.y-x["y"]))
        item["hp"] -= 1
        if item["hp"] <= 0:
            item.update(type="weapon",expires=now+16)
            arena.event("crate",player=player.name)
        return True

    def snapshot(self):
        return [{k:v for k,v in item.items() if k!="expires"} for item in self.items]
