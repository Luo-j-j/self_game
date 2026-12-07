WIDTH, HEIGHT, MAX_PLAYERS = 1600, 806, 30
MATCH_SECONDS = 90
PLAYER_TIMEOUT = 8.0
PLAYER_SPEED, ATTACK_RADIUS, DAMAGE = 285, 82, 34
ATTACK_COOLDOWN, REJOIN_DELAY, SPAWN_SHIELD = .55, 2.2, 1.15
DASH_DISTANCE, DASH_COOLDOWN = 105, 1.2
SPAWNS = [(175 + 245 * col + (row % 2) * 12, 112 + 145 * row)
          for row in range(5) for col in range(6)]
MODE_LABELS = {"join": "进退房间", "move": "同步移动",
               "combat": "命中练习", "match": "全班对战"}
ROLES = [
    ("梁小岚", "中国功夫", "#62baff"),
    ("阿迪", "印度·Kalari", "#ff8c79"),
    ("杰登", "美国·拳击", "#ffd275"),
    ("露娜", "巴西·卡波耶拉", "#6ee0ae"),
    ("火面", "墨西哥·摔角", "#c69cff"),
    ("娜琳", "泰国·泰拳", "#43dce8"),
]



TEAMS = {i: f"第 {i} 组" for i in range(1,7)}
TEAM_CAPACITY = 5
