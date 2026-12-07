"""房间、游戏循环与用于渲染的状态。"""
from collections import deque
import json, math, secrets, threading, time
from config import (WIDTH, HEIGHT, MAX_PLAYERS, TEAM_CAPACITY, TEAMS, ROLES, MODE_LABELS,
    MATCH_SECONDS, PLAYER_TIMEOUT, PLAYER_SPEED, DASH_DISTANCE, DASH_COOLDOWN)
from player import Player
from rules.combat import strike

def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class Arena:
    """在持有 lock 时读取和更新状态。测试可传入固定时钟。"""
    def __init__(self, features=()):
        self.features = tuple(features)
        self.team_scores = {}
        self.lock = threading.Lock()
        self.players = {}
        self.serial = self.revision = self.event_id = 0
        self.mode = "join"
        self.ends_at = None
        self.finished = False
        self.results = []
        self.effects = []
        self.log = deque(maxlen=60)
        self._payload = b""
        self.publish(time.monotonic())

    def event(self, kind, **data):
        self.event_id += 1
        self.log.appendleft({"id": self.event_id, "kind": kind, **data})

    def effect(self, kind, now, x, y, role, angle=0):
        self.effects.append((kind, now, round(x), round(y), role, round(angle, 2)))

    def expire(self, now):
        for token, participant in list(self.players.items()):
            if now - participant.seen >= PLAYER_TIMEOUT:
                self.leave(token, now, "超时")

    def join(self, name, role, now, team):
        if team not in TEAMS:
            raise ValueError("请选择小组。")
        self.expire(now)
        if sum(p.team == team for p in self.players.values()) >= TEAM_CAPACITY:
            raise ValueError("这一组已满。")
        if len(self.players) >= MAX_PLAYERS:
            raise ValueError("房间已有 30 人，可以打开观战页。")
        if any(p.name.casefold() == name.casefold() for p in self.players.values()):
            raise ValueError("这个昵称已经在场，请换一个。")
        used = {p.slot for p in self.players.values()}
        slot = next(i for i in range(MAX_PLAYERS) if i not in used)
        self.serial += 1
        token = secrets.token_urlsafe(18)
        p = Player(self.serial, name, role, slot, now)
        p.team = team
        p.spawn(now)
        if not self.finished:
            self.team_scores.setdefault(team, 0)
        self.players[token] = p
        self.effect("spawn", now, p.x, p.y, role)
        self.event("join", player=name, player_id=p.id, role=ROLES[role][0], team=team)
        self.publish(now)
        return token, p.id

    def leave(self, token, now, reason):
        p = self.players.pop(token)
        if p.hp:
            self.effect("leave", now, p.x, p.y, p.role)
        self.event("leave", player=p.name, player_id=p.id, reason=reason)
        self.publish(now)

    def submit(self, token, seq, dx, dy, attack, now, dash=False):
        p = self.players[token]
        p.seen = now
        if seq <= p.seq:
            return
        p.seq = seq
        was_moving = (p.dx, p.dy) != (dx, dy)
        p.dx, p.dy = dx, dy
        p.attack = p.attack or attack
        p.dash = p.dash or dash
        if was_moving and (dx or dy) and self.mode != "join" and not self.finished:
            self.event("move", player=p.name, dx=dx, dy=dy, seq=seq)

    def set_mode(self, mode, now):
        self.mode = mode
        self.finished = False
        self.results = []
        self.ends_at = now + MATCH_SECONDS if mode == "match" else None
        self.effects.clear()
        if mode in {"combat", "match"}:
            self.team_scores = {p.team: 0 for p in self.players.values()}
        for rule in self.features:
            rule.reset(now)
        for p in self.players.values():
            p.dx, p.dy, p.attack, p.dash = 0, 0, False, False
            if mode in {"combat", "match"}:
                p.score = 0
                p.spawn(now)
                self.effect("spawn", now, p.x, p.y, p.role)
        self.event("mode", label=MODE_LABELS[mode])
        self.publish(now)

    def step(self, now, dt):
        self.expire(now)
        self.effects = [e for e in self.effects if now - e[1] < .68]
        if self.ends_at is not None and not self.finished and now >= self.ends_at:
            self.finished = True
            self.results = sorted(
                [[p.name, p.role, p.score] for p in self.players.values()], key=lambda e: -e[2])
            self.event("round_end")
        if self.mode == "join" or self.finished:
            for p in self.players.values():
                p.attack = p.dash = False
            self.publish(now)
            return
        players = list(self.players.values())
        combat = self.mode in {"combat", "match"}
        for p in players:
            if not p.hp:
                if now < p.revive_at:
                    p.attack = p.dash = False
                    continue
                p.spawn(now)
                self.effect("spawn", now, p.x, p.y, p.role)
            dx, dy = (p.dx, p.dy) if now - p.seen < .65 else (0, 0)
            magnitude = max(1.0, math.hypot(dx, dy))
            if dx or dy:
                p.last_direction = (dx, dy)
            if dx:
                p.facing = 1 if dx > 0 else -1
            shift_x = dx * PLAYER_SPEED * dt / magnitude
            shift_y = dy * PLAYER_SPEED * dt / magnitude
            dashing, p.dash = p.dash, False
            if combat and dashing and now >= p.dash_ready_at:
                dash_x, dash_y = p.last_direction
                dash_magnitude = math.hypot(dash_x, dash_y)
                shift_x += dash_x * DASH_DISTANCE / dash_magnitude
                shift_y += dash_y * DASH_DISTANCE / dash_magnitude
                p.dash_ready_at = now + DASH_COOLDOWN
                self.effect("dash", now, p.x, p.y-12, p.role, math.atan2(dash_y, dash_x))
                self.event("dash", player=p.name, dx=dash_x, dy=dash_y)
            p.x = max(70, min(WIDTH - 70, p.x + shift_x))
            p.y = max(54, min(HEIGHT - 44, p.y + shift_y))
        for p in players:
            pressed, p.attack = p.attack, False
            if pressed and p.hp and combat and now >= p.cooldown:
                strike(self, p, players, now)
        if combat:
            for rule in self.features:
                rule.tick(self, now)
        self.publish(now)

    def publish(self, now):
        self.revision += 1
        # 状态表只发渲染当前画面需要的字段。
        roster = [[p.id, p.name, p.role, round(p.x), round(p.y), p.hp, p.score,
                   p.facing, int(now < p.shield_until), p.team, p.bonus_damage] for p in self.players.values()]
        effects = [[kind, round(now-stamp,3), x, y, role, angle]
                   for kind, stamp, x, y, role, angle in self.effects]
        self._payload = json_bytes({
            "rev": self.revision, "mode": self.mode, "players": roster, "fx": effects,
            "finished": self.finished,
            "results": self.results,
            "teams": sorted([[team, TEAMS[team], score] for team, score in self.team_scores.items()], key=lambda x:(-x[2],x[0])),
            "features": {rule.key: rule.snapshot() for rule in self.features},
            "seconds": None if self.ends_at is None else max(0, math.ceil(self.ends_at-now)),
        })


