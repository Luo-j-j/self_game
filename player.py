from dataclasses import dataclass
from config import SPAWNS, SPAWN_SHIELD

@dataclass
class Player:
    id: int
    name: str
    role: int
    slot: int
    seen: float
    team: int = 1
    bonus_damage: int = 0
    x: float = 0
    y: float = 0
    hp: int = 100
    score: int = 0
    facing: int = 1
    dx: int = 0
    dy: int = 0
    seq: int = 0
    attack: bool = False
    dash: bool = False
    cooldown: float = 0
    dash_ready_at: float = 0
    last_direction: tuple = (1, 0)
    revive_at: float = 0
    shield_until: float = 0

    def spawn(self, now):
        self.x, self.y = SPAWNS[self.slot]
        self.hp, self.revive_at = 100, 0
        self.bonus_damage = 0
        self.cooldown = now
        self.dash_ready_at = now
        self.facing, self.last_direction = 1, (1, 0)
        self.shield_until = now + SPAWN_SHIELD


