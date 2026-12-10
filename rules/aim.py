"""朝向与正面扇形判定。移动方向即朝向，攻击只作用于正面。"""
import math

# 半角 72°，即正面约 144° 的扇形。
# 原 50° 太窄：对手稍微绕到侧面（哪怕还在攻击光效覆盖的距离内）就会落空，
# 玩家只会觉得「明明打到了却不掉血」。放宽到 144° 仍打不到正后方，
# 保留「只能打正面」的设定，同时让贴身缠斗的普攻稳定命中。
CONE_COS = math.cos(math.radians(72))

def vector(p):
    dx, dy = p.last_direction
    norm = math.hypot(dx, dy) or 1
    return dx / norm, dy / norm

def angle(p):
    fx, fy = vector(p)
    return math.atan2(fy, fx)

def in_cone(p, x, y, reach, cos_half=CONE_COS):
    vx, vy = x - p.x, y - p.y
    distance = math.hypot(vx, vy)
    if distance > reach:
        return False
    if distance < 1:
        return True
    fx, fy = vector(p)
    return (vx * fx + vy * fy) / distance >= cos_half
