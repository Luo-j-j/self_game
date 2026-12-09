"""连击展示：累计命中数并发出事件，不改变伤害。"""

class ComboRule:
    key = "combo"
    window = 4.0
    step = 3

    def reset(self, now):
        pass

    def on_hit(self, arena, attacker, victim, now):
        if now > attacker.combo_until:
            attacker.combo = 0
        attacker.combo += 1
        attacker.combo_until = now + self.window
        if attacker.combo >= self.step and attacker.combo % self.step == 0:
            arena.event("combo", player=attacker.name, hits=attacker.combo)

    def tick(self, arena, now):
        for p in arena.players.values():
            if p.combo and now > p.combo_until:
                p.combo = 0

    def snapshot(self, now=0):
        return []
