# 测试报告 · 手机横置渲染修复与大厅入口（PR #5）

- 提交：`19dd07f`（修复）、`f12ac78`（功能）
- 分支：`fix/front-and-lobby`（基于 `develop` 的 `81b65f2`）
- 执行人：罗俊杰（软件2502）、姜怡聪（软件2502）
- 时间：2026-12-09
- 环境：Windows 11 · 擂台 `server.py --port 8770` · Edge 无头（`--headless=new`）· 视口 390×844（强制横置）与 844×390（原生横屏）

## 1. 自动化校验

```
python -X utf8 -u verify.py
Ran 152 tests in 9.0s
OK
```

本轮新增 / 改写的用例：

| 用例 | 覆盖点 |
| --- | --- |
| `test_mobile_landscape_layout` | 画布必须用 `clientWidth` 取尺寸、禁止再用 `getBoundingClientRect`；舞台像素尺寸与 `visualViewport` 监听必须存在 |
| `test_touch_stick_follows_stage_rotation` | 摇杆位移必须走 `toLocal()`，禁止直传屏幕位移；必须有 18px 接指范围 |
| `test_student_root_opens_lobby` | `/` 与 `/home` 是大厅，`/play` 是练习页；登录器不再有练习页入口 |
| `test_lobby_brawl_entry` | 大厅存在 `#brawl-view`，状态轮询与 `/play?brawl=1` 跳转存在 |
| `test_teacher_starts_brawl` | 教师台存在 `data-mode="match"` / `data-mode="join"` 与 `#brawl-status` |
| `test_brawl_needs_teacher_and_runs_two_minutes` | 无教师会话调 `/api/mode` → 403；`MATCH_SECONDS = 120` |
| `test_leave_returns_to_lobby` | 玩家页两条离场路径都回大厅；决斗页必须单独绑 `#leave` |

同步修改的老断言（不改会直接失败）：`test_room_capacity_and_http` 的 `/` 断言、`test_teacher_admin_ui_replaces_lesson_panel` 的「只有 2 个 data-mode」、`test_launcher_ui_removed_identity_qr_and_account` 的按钮数。

## 2. 屏幕渲染（截图核对）

| 场景 | 结果 | 证据 |
| --- | --- | --- |
| 390×844 竖屏 + `body.force-land` | 擂台铺满整屏，无黑边；摇杆左上、三个按键左下、HUD 沿右边缘一条；文字随舞台上转 90° | 修复前擂台为屏幕中间一条竖带 |
| 844×390 原生横屏 | 与改动前逐字节一致，无回归 | 同一份代码，不加 `force-land` |

## 3. 摇杆方向（同源 iframe 派发真实 PointerEvent）

测试页在游戏页同源 iframe 内派发 `pointerdown/pointermove/pointerup`，读摇杆输出 `touch`，再把世界方向按舞台角度投回屏幕，算与手指方向的点积：

```
改动前：手指向右 → touch=(1,0)  屏幕表现=(0,1)   dot=0.00  FAIL
       手指向下 → touch=(0,1)  屏幕表现=(-1,0)  dot=0.00  FAIL
       手指向左 → touch=(-1,0) 屏幕表现=(0,-1)  dot=0.00  FAIL
       手指向上 → touch=(0,-1) 屏幕表现=(1,0)   dot=0.00  FAIL
改动后：四个方向 dot=1.00，全 PASS；松手后 touch=(0,0)、小球回中
```

`dot=0.00` 表示角色走向与手指**正好垂直**，即方向偏了 90°。接指范围实测命中半径由 56px 提升到约 72px。

## 4. 大厅与 30 人大乱斗（对真实服务端）

| 项 | 命令 / 操作 | 结果 |
| --- | --- | --- |
| 自动进场 | 打开 `/play?brawl=1&name=测试员&team=1&role=0` | 无需点「加入」，状态为 `1 / 30`、`测试员 · 第 1 组` |
| 教师开局 | 登录后 `POST /api/mode {"mode":"match"}` | `mode=match, seconds=119` |
| 结束回等待 | `POST /api/mode {"mode":"join"}` | `seconds=null`，可再开一轮 |
| 学生越权 | 无 cookie `POST /api/mode {"mode":"match"}` | 403 |
| 退出房间 | iframe 内点一次 `#leave` | `path=/play` → `path=/`，`#brawl-view` 存在 |

## 5. 未执行（需在教室用真机确认）

- **手指真实推杆与连按的录屏**：合成事件能证明坐标换算正确，但接触面积、多点触控、微信内置浏览器的指针捕获行为只能真机验证。
- **iOS Safari 竖屏强制横置**：本轮只在 Edge/Chromium 内核验证，iOS 的 `visualViewport` 行为差异较大，若课堂有 iOS 设备建议补测。

## 6. 已知限制

1. 路由是破坏性变更：`/` 现在是大厅，练习页在 `/play`；分享过旧链接的需改用 `/play`。
2. `web.py`、`launcher_server.py` 在启动时把静态文件读进内存，改完前端必须重启进程，否则浏览器拿到旧字节。
3. 8780 登录器只绑 `127.0.0.1` 且无鉴权，不应暴露到局域网；学生入口只有 `http://<局域网IP>:8770/`。
