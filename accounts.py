"""账号系统：注册登录、唯一 UID、好友、对战记录与在线邀请。

数据落盘在擂台服务目录，服务重启后仍保留。密码用 PBKDF2-HMAC 加盐派生，
不存明文。所有方法假定调用方持有 AccountStore.lock；对外通过 web.py 暴露。
"""
import hashlib
import hmac
import json
import secrets
import string
import threading
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "arena_accounts.json"
UID_PREFIX = "A"
UID_ALPHABET = string.ascii_uppercase + string.digits.replace("0", "").replace("O", "")
PBKDF2_ROUNDS = 20000
SESSION_TTL = 7 * 24 * 3600
INVITE_TTL = 5 * 60
FRIEND_REQUEST_TTL = 7 * 24 * 3600
HISTORY_LIMIT = 60


def normalize(value):
    """统一昵称大小写与全角字符，便于按名字精确查找。"""
    return unicodedata.normalize("NFKC", value.strip()).lower() if isinstance(value, str) else ""


def hash_password(password, salt):
    """加盐迭代 SHA-256 派生，兼容自带裁剪版 Python（无 pbkdf2_hmac）。"""
    digest = (salt + ":" + password).encode("utf-8")
    for _ in range(PBKDF2_ROUNDS):
        digest = hashlib.sha256(digest).digest()
    return digest.hex()


class AccountStore:
    def __init__(self, path=DATA_FILE):
        self.path = Path(path)
        self.lock = threading.RLock()
        self.users = {}       # uid -> {uid, name, pass_hash, salt, created, history, friends}
        self.names = {}       # normalized name -> uid
        self.sessions = {}    # token -> {uid, expires}
        self.invites = {}     # to_uid -> [{id, from_uid, code, kind, message, created}]
        self.requests = {}    # to_uid -> [{id, from_uid, from_name, created}] 好友申请
        self._load()

    # ---------- 持久化 ----------
    def _load(self):
        try:
            data = json.loads(self.path.read_text("utf-8"))
        except (OSError, ValueError):
            data = {}
        self.users = data.get("users", {}) if isinstance(data.get("users"), dict) else {}
        self.requests = data.get("requests", {}) if isinstance(data.get("requests"), dict) else {}
        self.names = {}
        for uid, user in self.users.items():
            if not isinstance(user, dict):
                continue
            user.setdefault("history", [])
            user.setdefault("friends", [])
            user.setdefault("created", time.time())
            self.names.setdefault(normalize(user.get("name")), uid)
        self._prune()

    def save(self):
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps({"users": self.users, "requests": self.requests},
                                  ensure_ascii=False, separators=(",", ":")), "utf-8")
        tmp.replace(self.path)

    def _prune(self):
        now = time.time()
        for token, session in list(self.sessions.items()):
            if session.get("expires", 0) < now:
                self.sessions.pop(token, None)
        for uid, rows in list(self.invites.items()):
            alive = [row for row in rows if row.get("created", 0) + INVITE_TTL > now]
            if alive:
                self.invites[uid] = alive
            else:
                self.invites.pop(uid, None)
        for uid, rows in list(self.requests.items()):
            alive = [row for row in rows
                     if row.get("created", 0) + FRIEND_REQUEST_TTL > now]
            if alive:
                self.requests[uid] = alive
            else:
                self.requests.pop(uid, None)

    # ---------- UID 与账号 ----------
    def new_uid(self):
        while True:
            uid = UID_PREFIX + "".join(secrets.choice(UID_ALPHABET) for _ in range(7))
            if uid not in self.users:
                return uid

    def register(self, name, password):
        name = normalize(name)
        if not 1 <= len(name) <= 16 or not all(c.isalnum() or c in "-_" for c in name):
            raise ValueError("昵称限 1–16 个中英文字符、数字或短横线、下划线。")
        if not isinstance(password, str) or not 6 <= len(password) <= 64:
            raise ValueError("密码需 6–64 位。")
        with self.lock:
            if name in self.names:
                raise ValueError("这个昵称已被注册。")
            uid = self.new_uid()
            salt = secrets.token_hex(12)
            self.users[uid] = {
                "uid": uid,
                "name": name,
                "pass_hash": hash_password(password, salt),
                "salt": salt,
                "created": time.time(),
                "history": [],
                "friends": [],
            }
            self.names[name] = uid
            self.save()
            return uid, self.login_token(uid)

    def login(self, name, password):
        key = normalize(name)
        if not isinstance(password, str):
            raise ValueError("账号或密码错误。")
        with self.lock:
            uid = self.names.get(key)
            user = self.users.get(uid) if uid else None
            if not user or not hmac.compare_digest(
                    hash_password(password, user["salt"]), user["pass_hash"]):
                raise ValueError("账号或密码错误。")
            return uid, self.login_token(uid)

    def login_token(self, uid):
        token = secrets.token_urlsafe(24)
        self.sessions[token] = {"uid": uid, "expires": time.time() + SESSION_TTL}
        return token

    def uid_for(self, token):
        if not isinstance(token, str):
            return None
        with self.lock:
            self._prune()
            session = self.sessions.get(token)
            return session["uid"] if session and session["expires"] > time.time() else None

    def online_uids(self):
        """在线 = 有有效登录会话；登录即在线，不必等进入决斗大厅。"""
        with self.lock:
            now = time.time()
            self._prune()
            return {session["uid"] for session in self.sessions.values()
                    if session.get("expires", 0) > now and session.get("uid") in self.users}

    def logout(self, token):
        with self.lock:
            self.sessions.pop(token, None)

    def resolve(self, query):
        """按昵称或 UID 查找账号，返回 uid；找不到返回 None。"""
        key = normalize(query)
        if not key:
            return None
        with self.lock:
            upper = key.upper()
            if upper.startswith(UID_PREFIX) and upper in self.users:
                return upper
            return self.names.get(key)

    def account_view(self, uid):
        user = self.users.get(uid)
        if not user:
            return None
        return {"uid": user["uid"], "name": user["name"],
                "created": round(user["created"]), "history": list(user["history"])}

    # ---------- 好友 ----------
    def _befriend(self, uid, target):
        """建立双向好友并清理两人之间的待处理申请；调用方持锁。"""
        me, other = self.users[uid], self.users[target]
        if target not in me["friends"]:
            me["friends"].append(target)
        if uid not in other["friends"]:
            other["friends"].append(uid)
        for to_uid, rows in list(self.requests.items()):
            alive = [row for row in rows
                     if not ((to_uid == uid and row.get("from_uid") == target)
                             or (to_uid == target and row.get("from_uid") == uid))]
            if alive:
                self.requests[to_uid] = alive
            else:
                self.requests.pop(to_uid, None)
        self.save()
        return {"uid": target, "name": other["name"]}

    def add_friend(self, uid, query):
        """内部直接建立好友（教师/测试使用）；玩家侧走好友申请流程。"""
        target = self.resolve(query)
        if not target:
            raise ValueError("找不到这个昵称或 UID。")
        if target == uid:
            raise ValueError("不能添加自己为好友。")
        with self.lock:
            if target not in self.users:
                raise ValueError("找不到这个昵称或 UID。")
            return self._befriend(uid, target)

    def lookup_friend(self, uid, query):
        """按昵称或 UID 查询待添加账号；只读，不产生好友申请。"""
        target = self.resolve(query)
        if not target:
            raise ValueError("找不到这个昵称或 UID。")
        with self.lock:
            self._prune()
            if uid not in self.users or target not in self.users:
                raise ValueError("找不到这个昵称或 UID。")
            if target == uid:
                raise ValueError("不能添加自己为好友。")
            other = self.users[target]
            incoming = any(row.get("from_uid") == target
                           for row in self.requests.get(uid, []))
            outgoing = any(row.get("from_uid") == uid
                           for row in self.requests.get(target, []))
            friend = target in self.users[uid]["friends"]
            if friend:
                status, can_request, note = "friend", False, "你们已经是好友了。"
            elif incoming:
                status, can_request, note = "incoming", True, "对方已申请添加你，确认后将直接成为好友。"
            elif outgoing:
                status, can_request, note = "outgoing", False, "已发送申请，等待对方同意。"
            else:
                status, can_request, note = "new", True, "确认无误后发送申请。"
            return {"uid": target, "name": other["name"], "status": status,
                    "can_request": can_request, "note": note,
                    "created": round(other.get("created", 0))}

    def request_friend(self, uid, query):
        """发起好友申请；若对方已先申请自己，则直接互为好友。"""
        target = self.resolve(query)
        if not target:
            raise ValueError("找不到这个昵称或 UID。")
        if target == uid:
            raise ValueError("不能添加自己为好友。")
        with self.lock:
            self._prune()
            if target not in self.users or uid not in self.users:
                raise ValueError("找不到这个昵称或 UID。")
            me, other = self.users[uid], self.users[target]
            if target in me["friends"]:
                raise ValueError("你们已经是好友了。")
            incoming = [row for row in self.requests.get(uid, [])
                        if row.get("from_uid") == target]
            if incoming:
                return {"accepted": True, "friend": self._befriend(uid, target)}
            if any(row.get("from_uid") == uid
                   for rows in self.requests.values() for row in rows):
                raise ValueError("已发送申请，请等待对方同意。")
            row = {"id": secrets.token_hex(4), "from_uid": uid,
                   "from_name": me["name"], "created": time.time()}
            self.requests.setdefault(target, []).append(row)
            self.requests[target] = self.requests[target][-8:]
            self.save()
            return {"accepted": False, "id": row["id"],
                    "uid": target, "name": other["name"]}

    def friend_requests_view(self, uid):
        """我收到的、尚未处理的好友申请。"""
        with self.lock:
            self._prune()
            user = self.users.get(uid)
            if not user:
                return []
            rows = []
            for row in self.requests.get(uid, []):
                from_uid = row.get("from_uid")
                other = self.users.get(from_uid)
                if other and from_uid not in user["friends"]:
                    rows.append({"id": row["id"], "uid": from_uid,
                                 "name": other["name"],
                                 "created": round(row.get("created", 0))})
            return rows

    def sent_requests_view(self, uid):
        """我发出的、仍在等待同意的好友申请。"""
        with self.lock:
            self._prune()
            rows = []
            for to_uid, items in self.requests.items():
                if to_uid == uid or to_uid not in self.users:
                    continue
                for row in items:
                    if row.get("from_uid") == uid:
                        rows.append({"id": row["id"], "uid": to_uid,
                                     "name": self.users[to_uid]["name"],
                                     "created": round(row.get("created", 0))})
            rows.sort(key=lambda row: -row["created"])
            return rows

    def accept_friend_request(self, uid, request_id):
        with self.lock:
            rows = self.requests.get(uid, [])
            hit = next((row for row in rows if row.get("id") == request_id), None)
            if not hit:
                raise ValueError("好友申请已过期。")
            from_uid = hit.get("from_uid")
            if from_uid not in self.users:
                rows.remove(hit)
                self.save()
                raise ValueError("申请账号不存在。")
            return {"friend": self._befriend(uid, from_uid)}

    def decline_friend_request(self, uid, request_id):
        with self.lock:
            rows = self.requests.get(uid, [])
            hit = next((row for row in rows if row.get("id") == request_id), None)
            if not hit:
                raise ValueError("好友申请已过期。")
            rows.remove(hit)
            if not rows:
                self.requests.pop(uid, None)
            self.save()
            return {"ok": True}

    def cancel_friend_request(self, uid, request_id):
        with self.lock:
            for to_uid, rows in list(self.requests.items()):
                hit = next((row for row in rows
                            if row.get("id") == request_id
                            and row.get("from_uid") == uid), None)
                if hit:
                    rows.remove(hit)
                    if not rows:
                        self.requests.pop(to_uid, None)
                    self.save()
                    return {"ok": True}
            raise ValueError("申请已不存在。")

    def remove_friend(self, uid, target):
        with self.lock:
            me = self.users[uid]
            if target not in me["friends"]:
                raise ValueError("这个用户不在你的好友列表里。")
            me["friends"].remove(target)
            other = self.users.get(target)
            if other and uid in other["friends"]:
                other["friends"].remove(uid)
            self.save()
            return {"uid": target}

    def friends_view(self, uid, online_uids=()):
        with self.lock:
            rows = []
            for fid in self.users[uid]["friends"]:
                other = self.users.get(fid)
                if other:
                    rows.append({"uid": fid, "name": other["name"],
                                 "online": fid in set(online_uids)})
            return rows

    # ---------- 邀请 ----------
    def invite(self, from_uid, to_uid, code, kind, message=""):
        if to_uid not in self.users:
            raise ValueError("好友账号不存在。")
        with self.lock:
            self._prune()
            rows = self.invites.setdefault(to_uid, [])
            row = {"id": secrets.token_hex(4), "from_uid": from_uid,
                   "from_name": self.users[from_uid]["name"], "code": code,
                   "kind": kind, "message": str(message)[:40], "created": time.time()}
            rows.append(row)
            self.invites[to_uid] = rows[-8:]
            return dict(row)

    def invites_view(self, uid):
        with self.lock:
            self._prune()
            return [dict(row) for row in self.invites.get(uid, [])]

    def dismiss_invite(self, uid, invite_id):
        with self.lock:
            rows = self.invites.get(uid, [])
            hit = next((row for row in rows if row["id"] == invite_id), None)
            if not hit:
                raise ValueError("邀请已过期。")
            rows.remove(hit)
            return dict(hit)

    def clear_invites(self, uid):
        with self.lock:
            self.invites.pop(uid, None)

    # ---------- 对战记录 ----------
    def record_match(self, uid, result, side, role, wins, rounds, mode, custom):
        with self.lock:
            user = self.users.get(uid)
            if not user:
                return
            row = {"time": time.time(), "result": result, "side": side,
                   "role": role, "wins": list(wins), "rounds": rounds,
                   "mode": mode, "custom": custom}
            history = user.setdefault("history", [])
            history.insert(0, row)
            del history[HISTORY_LIMIT:]
            self.save()

    def history_view(self, uid):
        with self.lock:
            return list(self.users[uid]["history"]) if uid in self.users else []

    # ---------- 教师后台 ----------
    def list_accounts(self, online_uids=()):
        with self.lock:
            self._prune()
            online = set(online_uids)
            rows = [{"uid": uid,
                     "name": user.get("name", ""),
                     "created": round(user.get("created", 0)),
                     "matches": len(user.get("history", [])),
                     "online": uid in online}
                    for uid, user in self.users.items() if isinstance(user, dict)]
            rows.sort(key=lambda row: (-row["created"], row["uid"]))
            return rows

    def reset_password(self, uid, password):
        if not isinstance(password, str) or not 6 <= len(password) <= 64:
            raise ValueError("密码需 6–64 位。")
        with self.lock:
            if uid not in self.users:
                raise ValueError("账号不存在。")
            salt = secrets.token_hex(12)
            self.users[uid]["salt"] = salt
            self.users[uid]["pass_hash"] = hash_password(password, salt)
            # 改密后原登录态立即失效。
            for token, session in list(self.sessions.items()):
                if session.get("uid") == uid:
                    self.sessions.pop(token, None)
            self.save()

    def delete_account(self, uid):
        with self.lock:
            user = self.users.pop(uid, None)
            if not user:
                raise ValueError("账号不存在。")
            self.names.pop(normalize(user.get("name", "")), None)
            self.invites.pop(uid, None)
            for rows in self.invites.values():
                rows[:] = [row for row in rows if row.get("from_uid") != uid]
            self.requests.pop(uid, None)
            for to_uid, rows in list(self.requests.items()):
                rows[:] = [row for row in rows if row.get("from_uid") != uid]
                if not rows:
                    self.requests.pop(to_uid, None)
            for other in self.users.values():
                friends = other.get("friends", [])
                if uid in friends:
                    friends.remove(uid)
            for token, session in list(self.sessions.items()):
                if session.get("uid") == uid:
                    self.sessions.pop(token, None)
            self.save()
            return {"uid": uid, "name": user.get("name", "")}
