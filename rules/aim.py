"""朝向与正面扇形判定。移动方向即朝向，攻击只作用于正面。"""
import math

# 半角 50°，即正面约 100° 的扇形。
CONE_COS = math.cos(math.radians(50))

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
