"""3v3 决斗状态机：大厅、组队、匹配、自定义房间、人机席位与选角。

战斗阶段的实体是 Arena.players 里的 Player；本模块只管理大厅成员、小队、
房间、匹配结果和选角进度，都是可独立测试的纯逻辑。所有方法假定调用方持有
Arena.lock。
"""
from dataclasses import dataclass, field
import secrets
import string

from config import (DUEL_TEAM_SIZE, DUEL_TOTAL, DUEL_PICK_SECONDS,
                    DUEL_LOBBY_TIMEOUT, DUEL_SQUAD_CODE_LEN, DUEL_ROOM_CODE_LEN,
                    DUEL_ROOM_DEFAULTS, DUEL_BOT_LEVELS, BOT_NAMES, DUEL_MIN_SEATS,
                    DUEL_TEAM_SIZE as _TS)


@dataclass
class LobbyMember:
    token: str
    id: int
    name: str
    squad: str = ""
    ready: bool = False
    seen: float = 0.0
    bot: bool = False
    room: str = ""
    side: int = 0
    uid: str = ""          # 绑定的账号 uid，未登录为空


@dataclass
class DuelState:
    phase: str = "lobby"          # lobby | picking | fighting | over
    lobby: dict = field(default_factory=dict)     # token -> LobbyMember
    squads: dict = field(default_factory=dict)    # code -> {code, leader, members:[token]}
    rooms: dict = field(default_factory=dict)     # code -> 自定义房间
    match: dict = field(default_factory=lambda: dict())
    serial: int = 0

    # ---------- 邀请码 ----------
    def new_code(self, length=None, pool=None):
        alphabet = string.ascii_uppercase + string.digits
        length = length or DUEL_SQUAD_CODE_LEN
        pool = self.squads if pool is None else pool
        while True:
            code = "".join(secrets.choice(alphabet) for _ in range(length))
            if code not in pool:
                return code

    # ---------- 大厅成员 ----------
    def join(self, name, now, bot=False, room="", side=0, uid=""):
        token = secrets.token_urlsafe(18)
        self.serial += 1
        member = LobbyMember(token, self.serial, name, "", False, now,
                             bot, room, side, uid)
        self.lobby[token] = member
        if not bot:
            code = self.new_code()
            member.squad = code
            self.squads[code] = {"code": code, "leader": token, "members": [token]}
        return token, member

    def get(self, token):
        return self.lobby.get(token)

    def touch(self, token, now):
        member = self.lobby.get(token)
        if member:
            member.seen = now
        return member

    def expire(self, now):
        """清理超时的大厅玩家；人机与对局中的玩家不清理。"""
        for token, member in list(self.lobby.items()):
            if member.bot:
                continue
            if now - member.seen < DUEL_LOBBY_TIMEOUT:
                continue
            if self.match and token in self._all_match_tokens():
                continue
            self.leave(token)

    def leave(self, token):
        member = self.lobby.pop(token, None)
        if not member:
            return
        if self.match and token in self._all_match_tokens():
            self.abort()
        if member.room:
            self.leave_room(token, member)
        code = member.squad
        squad = self.squads.get(code)
        if squad:
            if token in squad["members"]:
                squad["members"].remove(token)
            if squad["leader"] == token:
                squad["leader"] = squad["members"][0] if squad["members"] else ""
            if not squad["members"]:
                self.squads.pop(code, None)

    def join_squad(self, token, code):
        member = self.lobby.get(token)
        squad = self.squads.get(code)
        if not member or not squad:
            raise ValueError("邀请码无效。")
        if member.squad == code:
            return squad
        if len(squad["members"]) >= DUEL_TEAM_SIZE:
            raise ValueError("这个队伍已经满了。")
        old = self.squads.get(member.squad)
        if old and token in old["members"]:
            old["members"].remove(token)
            if old["leader"] == token:
                old["leader"] = old["members"][0] if old["members"] else ""
            if not old["members"]:
                self.squads.pop(member.squad, None)
        squad["members"].append(token)
        member.squad = code
        return squad

    def queue(self, token, now):
        member = self.lobby.get(token)
        if not member:
            raise ValueError("请先进入大厅。")
        member.ready = True
        member.seen = now

    def unqueue(self, token):
        member = self.lobby.get(token)
        if member:
            member.ready = False

    # ---------- 自定义房间 ----------
    def _seat_counts(self, code):
        room = self.rooms.get(code)
        counts = {1: 0, 2: 0}
        if not room:
            return counts
        for token in room["members"] + room["bots"]:
            member = self.lobby.get(token)
            if member and member.side in counts:
                counts[member.side] += 1
        return counts

    def _free_side(self, code):
        counts = self._seat_counts(code)
        if counts[1] < DUEL_TEAM_SIZE and counts[1] <= counts[2]:
            return 1
        if counts[2] < DUEL_TEAM_SIZE:
            return 2
        return 1

    def _require_leader(self, token):
        member = self.lobby.get(token)
        room = self.rooms.get(member.room) if member else None
        if not room:
            raise ValueError("你不在自定义房间里。")
        if room["leader"] != token:
            raise ValueError("只有房主可以操作。")
        return room

    def create_room(self, token):
        member = self.lobby.get(token)
        if not member:
            raise ValueError("请先进入大厅。")
        if member.room:
            self.leave_room(token)
        if self.match:
            raise ValueError("对局进行中，暂时不能开房。")
        code = self.new_code(DUEL_ROOM_CODE_LEN, self.rooms)
        self.rooms[code] = {"code": code, "leader": token, "members": [token],
                            "bots": [], "config": dict(DUEL_ROOM_DEFAULTS),
                            "started": False}
        member.room = code
        member.side = 1
        member.ready = False
        return self.rooms[code]

    def join_room(self, token, code):
        code = str(code or "").strip().upper()
        room = self.rooms.get(code)
        if not room:
            raise ValueError("房间不存在或已解散，请检查邀请码。")
        if room["started"]:
            raise ValueError("对局已经开始，无法加入。")
        if len(room["members"]) + len(room["bots"]) >= DUEL_TOTAL:
            raise ValueError("房间已满（最多 6 人）。")
        member = self.lobby.get(token)
        if not member:
            raise ValueError("请先进入大厅。")
        if member.room == code:
            return room
        if member.room:
            self.leave_room(token)
        room["members"].append(token)
        member.room = code
        member.side = self._free_side(code)
        member.ready = False
        return room

    def leave_room(self, token, member=None):
        member = member or self.lobby.get(token)
        if not member or not member.room:
            return
        code = member.room
        room = self.rooms.get(code)
        if room:
            if token in room["members"]:
                room["members"].remove(token)
            if token in room["bots"]:
                room["bots"].remove(token)
                self.lobby.pop(token, None)
            if room["leader"] == token:
                room["leader"] = room["members"][0] if room["members"] else ""
            if not room["members"] and not room["bots"]:
                self.rooms.pop(code, None)
        if token in self.lobby:
            member.room = ""
            member.side = 0
            member.ready = False

    def add_bot(self, token):
        room = self._require_leader(token)
        if room["started"]:
            raise ValueError("对局进行中，不能添加人机。")
        if len(room["members"]) + len(room["bots"]) >= DUEL_TOTAL:
            raise ValueError("房间已满（最多 6 人）。")
        bot_token, member = self.join("", 0.0, bot=True,
                                      room=room["code"], side=self._free_side(room["code"]))
        index = (member.id - 1) % len(BOT_NAMES)
        member.name = "AI·" + BOT_NAMES[index][2:]
        room["bots"].append(bot_token)
        return room

    def remove_bot(self, token, seat):
        room = self._require_leader(token)
        if room["started"]:
            raise ValueError("对局进行中，不能移除人机。")
        if seat not in room["bots"]:
            raise ValueError("只能移除智能人机席位。")
        room["bots"].remove(seat)
        self.lobby.pop(seat, None)
        return room

    def move_seat(self, token, seat, side):
        room = self._require_leader(token)
        if room["started"]:
            raise ValueError("对局进行中，不能调整席位。")
        target = self.lobby.get(seat)
        seats = room["members"] + room["bots"]
        if seat not in seats or not target:
            raise ValueError("这个席位不在房间里。")
        side = int(side)
        if side not in (1, 2):
            raise ValueError("队伍只能是红队或蓝队。")
        if target.side == side:
            return room
        if self._seat_counts(room["code"])[side] >= DUEL_TEAM_SIZE:
            raise ValueError("这一队已经满了。")
        target.side = side
        return room

    def configure_room(self, token, patch):
        room = self._require_leader(token)
        if room["started"]:
            raise ValueError("对局进行中，不能修改规则。")
        if not isinstance(patch, dict):
            raise ValueError("规则参数格式无效。")
        numbers = {"rounds": (3, 15), "win_rounds": (2, 8), "revives": (0, 3),
                   "pick_seconds": (10, 180), "round_seconds": (15, 300),
                   "hp": (.5, 3), "damage": (.3, 3),
                   "speed": (.5, 2), "energy": (.3, 3)}
        config = room["config"]
        for key, value in patch.items():
            if key in numbers:
                low, high = numbers[key]
                if type(value) not in (int, float) or not low <= value <= high:
                    raise ValueError("规则参数 " + key + " 超出范围。")
                if key in {"rounds", "win_rounds", "revives", "pick_seconds", "round_seconds"} and type(value) is not int:
                    raise ValueError("规则参数 " + key + " 必须是整数。")
                config[key] = value
            elif key == "bot_level":
                if value not in DUEL_BOT_LEVELS:
                    raise ValueError("人机难度无效。")
                config[key] = value
            else:
                raise ValueError("未知的规则参数：" + key)
        if config["win_rounds"] > config["rounds"]:
            raise ValueError("先胜回合数不能超过总回合数。")
        return room

    def _balance_sides(self, seats):
        """把席位匀到红蓝两边：人数差不超过 1，各边不超过 DUEL_TEAM_SIZE。

        自定义房间不再要求凑满 6 人，所以不能再用"两边必须各 3 人"硬校验。
        规则改成"多的一边往少的一边挪"：5 人＝3v2、4 人＝2v2、3 人＝2v1、2 人＝1v1。
        挪人时优先动人机，让真人留在自己选的队伍里；side 没被正确设置的席位按红队算，
        保证每个席位都被分到某一边，不会在匀人的过程中丢掉。
        """
        blue = [t for t in seats if self.lobby[t].side == 2]
        red = [t for t in seats if self.lobby[t].side != 2]

        def hand_over(src, dst, to_side):
            move = next((t for t in reversed(src) if self.lobby[t].bot), src[-1])
            src.remove(move)
            self.lobby[move].side = to_side
            dst.append(move)

        while len(red) - len(blue) > 1:
            hand_over(red, blue, 2)
        while len(blue) - len(red) > 1:
            hand_over(blue, red, 1)
        return red, blue

    def start_room(self, token, now):
        room = self._require_leader(token)
        if room["started"]:
            raise ValueError("房间已经开始对局。")
        seats = room["members"] + room["bots"]
        # 不满 6 人也能开局：只要凑得出红蓝各 1 人（2 人）即可，其余席位空着。
        if len(seats) < DUEL_MIN_SEATS:
            raise ValueError(
                f"至少要 {DUEL_MIN_SEATS} 人才能开局（红蓝各 1 人），也可以添加智能人机补位。")
        red, blue = self._balance_sides(seats)
        if not red or not blue:
            raise ValueError("红蓝两边各需要至少 1 人，请调整席位。")
        picks = {}
        for seat in seats:
            member = self.lobby[seat]
            if member.bot:
                picks[seat] = member.id % len(_ROLES)
            member.ready = False
            member.seen = now
        config = dict(room["config"])
        self.match = {
            "red": red, "blue": blue, "picks": picks,
            "pick_deadline": now + config["pick_seconds"],
            "round": 0, "wins": {1: 0, 2: 0}, "revives": {}, "down": {},
            "phase": "picking", "break_until": 0, "winner": None,
            "config": config, "custom": room["code"],
        }
        self.phase = "picking"
        room["started"] = True
        return self.match

    def room_view(self, token):
        member = self.lobby.get(token)
        room = self.rooms.get(member.room) if member else None
        if not room:
            return None
        seats = []
        for seat in room["members"] + room["bots"]:
            m = self.lobby.get(seat)
            if m:
                seats.append({"token": seat, "id": m.id, "name": m.name,
                              "bot": m.bot, "side": m.side, "me": seat == token})
        return {
            "code": room["code"], "leader": room["leader"],
            "is_leader": room["leader"] == token, "seats": seats,
            "config": dict(room["config"]), "started": room["started"],
            "count": len(seats),
        }

    # ---------- 匹配 ----------
    def _all_match_tokens(self):
        if not self.match:
            return set()
        return set(self.match.get("red", [])) | set(self.match.get("blue", []))

    def try_match(self, now):
        """凑够 6 名已匹配的散人玩家后分队；房间成员走房间开局流程。"""
        if self.phase != "lobby" or self.match:
            return None
        ready = [m for m in self.lobby.values()
                 if m.ready and not m.bot and not m.room]
        if len(ready) < DUEL_TOTAL:
            return None
        # 按小队分组，组内按就位时间排序；小队满员优先。
        units = {}
        for member in sorted(ready, key=lambda m: (not (m.squad and len(self.squads.get(m.squad, {}).get("members", [])) > 1), -m.seen)):
            key = member.squad or ("solo", member.token)
            units.setdefault(key, []).append(member.token)
        ordered = sorted(units.values(), key=len, reverse=True)
        picked = []
        for unit in ordered:
            if len(picked) + len(unit) <= DUEL_TOTAL:
                picked.extend(unit)
            if len(picked) == DUEL_TOTAL:
                break
        if len(picked) < DUEL_TOTAL:
            for unit in ordered:
                for token in unit:
                    if token not in picked:
                        picked.append(token)
                    if len(picked) == DUEL_TOTAL:
                        break
                if len(picked) == DUEL_TOTAL:
                    break
        if len(picked) < DUEL_TOTAL:
            return None

        # 贪心分队：小队整体放入当前人数较少的一队。
        red, blue = [], []
        for unit in ordered:
            usable = [t for t in unit if t in picked]
            if not usable:
                continue
            target = red if len(red) <= len(blue) else blue
            if len(target) + len(usable) > DUEL_TEAM_SIZE:
                other = blue if target is red else red
                if len(other) + len(usable) <= DUEL_TEAM_SIZE:
                    target = other
            for token in usable:
                (red if target is red else blue).append(token)
        while len(red) > DUEL_TEAM_SIZE and len(blue) < DUEL_TEAM_SIZE:
            blue.append(red.pop())
        while len(blue) > DUEL_TEAM_SIZE and len(red) < DUEL_TEAM_SIZE:
            red.append(blue.pop())
        if len(red) != DUEL_TEAM_SIZE or len(blue) != DUEL_TEAM_SIZE:
            return None

        self.match = {
            "red": red, "blue": blue,
            "picks": {},
            "pick_deadline": now + DUEL_PICK_SECONDS,
            "round": 0,
            "wins": {1: 0, 2: 0},
            "revives": {},
            "down": {},
            "phase": "picking",
            "break_until": 0,
            "winner": None,
            "config": dict(DUEL_ROOM_DEFAULTS),
            "custom": None,
        }
        self.phase = "picking"
        for token in red + blue:
            member = self.lobby.get(token)
            if member:
                member.ready = False
        return self.match

    def pick(self, token, role):
        m = self.match
        if not m or m["phase"] != "picking":
            raise ValueError("当前不是选角阶段。")
        if token not in self._all_match_tokens():
            raise ValueError("你不在这场对局中。")
        if not isinstance(role, int) or not 0 <= role < len(_ROLES):
            raise ValueError("请选择有效角色。")
        m["picks"][token] = role
        # 选角完成 = 每个席位都有角色；人机的角色在开局时已经预填，
        # 所以人少时只要真人选完就开打，不用再等齐 6 个人。
        return all(seat in m["picks"] for seat in m["red"] + m["blue"])

    def abort(self):
        """选角超时或有人退出：解散对局；自定义房间保留席位等待下一局。"""
        custom = self.match.get("custom") if self.match else None
        if custom and custom in self.rooms:
            self.rooms[custom]["started"] = False
        for token in self._all_match_tokens():
            member = self.lobby.get(token)
            if member:
                member.ready = False
        self.match = dict()
        self.phase = "lobby"

    def result_view(self, token, now=0.0):
        """给大厅页/选角页的状态快照。"""
        squad = None
        member = self.lobby.get(token)
        if member and member.squad in self.squads:
            s = self.squads[member.squad]
            squad = {"code": s["code"], "leader": s["leader"],
                     "members": [{"id": self.lobby[t].id, "name": self.lobby[t].name}
                                 for t in s["members"] if t in self.lobby]}
        in_match = bool(self.match and token in self._all_match_tokens())
        view = {
            "phase": self.phase,
            "token": token,
            "id": member.id if member else None,
            "name": member.name if member else None,
            "squad": squad,
            "ready": member.ready if member else False,
            "in_match": in_match,
            "room": self.room_view(token),
        }
        if in_match:
            m = self.match
            view["match"] = {
                "side": 1 if token in m["red"] else 2,
                "picks": dict(m["picks"]),
                "round": m["round"],
                "wins": dict(m["wins"]),
                "phase": m["phase"],
                "winner": m["winner"],
                "pick_left": round(max(0, m["pick_deadline"] - now), 1),
                "picked": m["picks"].get(token),
                "custom": m.get("custom"),
                "config": dict(m.get("config", {})),
            }
        return view


# 角色数量只在自动选角时使用，避免再引入 config 的循环依赖。
_ROLES = range(6)
