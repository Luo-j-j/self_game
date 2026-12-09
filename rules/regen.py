"""生命回复机制（沿用 develop 上已合并的同学实现）。

原实现：角色每 10 秒判定一次，50% 概率恢复 2 点生命，上限写死 100
（对应原版"全员 100 血"）。本版每角色血量 180~260，风格上还要和补给、
技能回血共存，所以只改了两处：

1. 上限取 ``p.max_hp``，不再是 100；
2. 间隔/概率/回复量移到 ``config``，改节奏不用翻规则文件。

判定节奏、随机源、事件名、光效名一律保持原样，避免改变同学验证过的手感。
"""
import random

from config import REGEN_INTERVAL, REGEN_CHANCE, REGEN_HEAL


class RegenRule:
    key = "regen"
    interval = REGEN_INTERVAL
    chance = REGEN_CHANCE
    heal = REGEN_HEAL

    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.reset(0)

    def reset(self, now):
        self.next_heal = {}

    def tick(self, arena, now):
        alive = {p.id for p in arena.players.values()}
        for pid in [pid for pid in self.next_heal if pid not in alive]:
            del self.next_heal[pid]
        for p in arena.players.values():
            due = self.next_heal.get(p.id)
            if due is None:
                self.next_heal[p.id] = now + self.interval
                continue
            if now < due:
                continue
            self.next_heal[p.id] = now + self.interval
            # 只有活着且没满血的人才判定：倒地等人复活时不该偷偷回血。
            if not p.hp or p.hp >= p.max_hp:
                continue
            if self.rng.random() >= self.chance:
                continue
            amount = min(self.heal, p.max_hp - p.hp)
            p.hp += amount
            arena.effect("heal", now, p.x, p.y, p.role)
            arena.event("regen", player=p.name, amount=amount, hp=p.hp)

    def on_attack(self, arena, player, now):
        # 保留原实现的占位返回：不拦截攻击，只是让机制表里有一致的接口。
        return False

    def snapshot(self, now=None):
        # 回复没有场上实体可看，快照留空（与箱子/补给/加速带不同）。
        return {}
