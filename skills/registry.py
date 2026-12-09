"""角色技能统一分发：被动与主动的持续状态走同一组事件。"""
from config import SKILL_TUNING
from skills.passives import PASSIVES
from skills.actives import ACTIVES

def emit(arena, event, player, result, **ctx):
    name = "on_" + event
    for group in (PASSIVES, ACTIVES):
        handler = getattr(group[player.role], name, None)
        if handler:
            handler(arena, player, result, **ctx)
    return result

def cast(arena, player, now):
    return ACTIVES[player.role].cast(arena, player, now)

def info():
    return [[t["passive"], t["passive_desc"], t["active"], t["active_desc"]]
            for t in SKILL_TUNING]
