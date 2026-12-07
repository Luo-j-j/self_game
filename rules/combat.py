import math
from config import ATTACK_COOLDOWN, ATTACK_RADIUS, DAMAGE, REJOIN_DELAY

def strike(arena, p, players, now):
    p.cooldown = now + ATTACK_COOLDOWN
    nearest, distance = None, ATTACK_RADIUS ** 2
    for other in players:
        if other.team == p.team or not other.hp or now < other.shield_until:
            continue
        squared = (other.x - p.x) ** 2 + (other.y - p.y) ** 2
        if squared <= distance:
            nearest, distance = other, squared
    angle = (math.atan2(nearest.y-p.y, nearest.x-p.x) if nearest is not None
             else (0 if p.facing > 0 else math.pi))
    arena.effect("attack", now, p.x, p.y-17, p.role, angle)
    if nearest is None:
        if not any(rule.on_attack(arena, p, now) for rule in arena.features):
            arena.event("miss", player=p.name, range=ATTACK_RADIUS)
        return
    nearest.hp = max(0, nearest.hp - DAMAGE - p.bonus_damage)
    arena.effect("hit", now, nearest.x, nearest.y-25, p.role)
    if nearest.hp == 0:
        nearest.revive_at = now + REJOIN_DELAY
        p.score += 1
        arena.team_scores[p.team] += 1
    arena.event("hit", player=p.name, target=nearest.name, distance=round(math.sqrt(distance),1),
               hp=nearest.hp, score=p.score)

