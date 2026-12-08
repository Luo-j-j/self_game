"""扩展机制：角色每 10 秒有 50% 的概率恢复 2 点生命值。"""
import random

class RegenRule:
    key = "regen"
    interval = 10.0   # 秒：每名角色各自的判定间隔，从加入/开局的第一次 tick 算起
    chance = 0.5      # 单次判定触发恢复的概率
    heal = 2          # 生命值：单次恢复量
    cap = 100         # 生命值：恢复上限，与 Player.hp 初始值保持一致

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
            if not p.hp or p.hp >= self.cap:
                continue
            if self.rng.random() >= self.chance:
                continue
            amount = min(self.heal, self.cap - p.hp)
            p.hp += amount
            arena.effect("heal", now, p.x, p.y, p.role)
            arena.event("regen", player=p.name, amount=amount, hp=p.hp)

    def on_attack(self, arena, player, now):
        return False

    def snapshot(self):
        return {}
