"""登录器本地控制服务：管理擂台进程的启停，向登录器页面提供状态与局域网地址。

仅监听 127.0.0.1，供开房电脑上的登录器页面使用；不对外网暴露。
"""
import argparse
import errno
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import urllib.error
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "launcher_data.json"      # 记住的昵称/角色/小组（明文存本机）
ARENA_PORT = 8770                          # 擂台默认端口
LAUNCHER_PORT = 8780                       # 登录器控制端口


def detect_ipv4():
    try:
        candidates = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except socket.gaierror:
        return []
    return sorted({item[4][0] for item in candidates
                   if not item[4][0].startswith(("127.", "169.254."))})


def port_open(port, host="127.0.0.1"):
    s = socket.socket()
    s.settimeout(.3)
    try:
        return s.connect_ex((host, port)) == 0
    finally:
        s.close()


class ArenaProcess:
    """管理擂台子进程，记录启动时间与端口。"""

    def __init__(self, port=ARENA_PORT):
        self.port = port
        self.proc = None
        self.lock = threading.Lock()
        self.started_at = 0.0

    def status(self):
        running = self.proc is not None and self.proc.poll() is None
        # 进程活着的另一佐证：端口可连。兼容「登录器重启前已手动起过服务」的场景。
        listening = port_open(self.port)
        return {
            "running": running or listening,
            "managed": running,
            "port": self.port,
            "uptime": round(time.time() - self.started_at, 1) if running else 0,
            "addresses": [f"http://{ip}:{self.port}/" for ip in detect_ipv4()],
            "loopback": f"http://127.0.0.1:{self.port}/",
        }

    def start(self):
        with self.lock:
            if self.status()["running"]:
                return False, "擂台已经在运行。"
            if port_open(self.port):
                return False, f"端口 {self.port} 已被其它程序占用。"
            python = ROOT / "runtime" / "python.exe"
            if not python.exists():
                return False, "找不到自带运行环境 runtime/python.exe。"
            try:
                self.proc = subprocess.Popen(
                    [str(python), "-X", "utf8", "-u", "server.py",
                     "--port", str(self.port)],
                    cwd=str(ROOT),
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                self.started_at = time.time()
            except OSError as exc:
                return False, f"启动失败：{exc}"
            # 等待端口就绪
            for _ in range(40):
                if port_open(self.port):
                    return True, "擂台已启动。"
                if self.proc.poll() is not None:
                    return False, "擂台进程启动后立即退出。"
                time.sleep(.1)
            return False, "擂台启动超时，请检查端口或运行环境。"

    def stop(self):
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                return False, "没有由登录器启动的擂台进程。"
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)
            self.proc = None
            return True, "擂台已关闭。"


def json_bytes(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def handler_class(arena, launcher_port):
    files = {
        "/": ("launcher.html", "text/html; charset=utf-8"),
        "/launcher.html": ("launcher.html", "text/html; charset=utf-8"),
        "/launcher.js": ("launcher.js", "text/javascript; charset=utf-8"),
        "/launcher.css": ("launcher.css", "text/css; charset=utf-8"),
        "/style.css": ("style.css", "text/css; charset=utf-8"),
    }
    static = {}
    for url, (rel, mime) in files.items():
        path = ROOT / rel
        if path.exists():
            static[url] = (path.read_bytes(), mime)

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def setup(self):
            self.request.settimeout(9)
            self.request.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            super().setup()

        def log_message(self, *_):
            pass

        def reply(self, status, data, media="application/json; charset=utf-8"):
            payload = data if isinstance(data, bytes) else json_bytes(data)
            try:
                self.send_response(status)
                self.send_header("Content-Type", media)
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(payload)
            except (ConnectionError, TimeoutError):
                self.close_connection = True

        def proxy_to_arena(self, path, body=None, query=""):
            """把账号请求转发到擂台进程，账号数据只在擂台内共享。"""
            if not port_open(arena.port):
                self.reply(503, {"error": "擂台服务未启动，请先启动擂台。"})
                return
            url = f"http://127.0.0.1:{arena.port}{path}{query}"
            data = json.dumps(body).encode("utf-8") if body is not None else None
            req = urllib.request.Request(
                url, data, {"Content-Type": "application/json"} if data else {},
                method="POST" if data is not None else "GET")
            try:
                with urllib.request.urlopen(req, timeout=7) as response:
                    payload = response.read()
                    self.reply(response.status, payload)
            except urllib.error.HTTPError as exc:
                self.reply(exc.code, exc.read())
            except (urllib.error.URLError, TimeoutError):
                self.reply(502, {"error": "无法连接擂台服务。"})

        def read_request(self):
            n = int(self.headers.get("Content-Length", 0))
            if not 1 <= n <= 4096 or self.headers.get_content_type() != "application/json":
                raise ValueError("请求体过大或格式不正确。")
            data = json.loads(self.rfile.read(n))
            if not isinstance(data, dict):
                raise ValueError("请求必须是 JSON 对象。")
            return data

        def do_GET(self):
            parts = urlsplit(self.path)
            path = parts.path
            if path in static:
                self.reply(200, *static[path])
            elif path == "/api/status":
                self.reply(200, arena.status())
            elif path == "/api/identity":
                try:
                    data = json.loads(CONFIG.read_text("utf-8")) if CONFIG.exists() else {}
                except (ValueError, OSError):
                    data = {}
                self.reply(200, data)
            elif path == "/api/account":
                self.proxy_to_arena(path, query=("?" + parts.query) if parts.query else "")
            else:
                self.reply(404, {"error": "路径不存在。"})

        def do_POST(self):
            path = urlsplit(self.path).path
            origin = self.headers.get("Origin")
            if origin and origin != f"http://127.0.0.1:{launcher_port}":
                self.reply(403, {"error": "请从登录器页面操作。"})
                return
            try:
                body = self.read_request()
                if path == "/api/start":
                    ok, msg = arena.start()
                    self.reply(200, {"ok": ok, "message": msg, **arena.status()})
                elif path == "/api/stop":
                    ok, msg = arena.stop()
                    self.reply(200, {"ok": ok, "message": msg, **arena.status()})
                elif path == "/api/identity":
                    # 只保存白名单字段，避免写入任意内容。
                    clean = {k: body[k] for k in ("name", "role", "team")
                             if k in body}
                    CONFIG.write_text(json.dumps(clean, ensure_ascii=False), "utf-8")
                    self.reply(200, {"ok": True, "identity": clean})
                elif path.startswith("/api/account/"):
                    self.proxy_to_arena(path, body=body)
                else:
                    self.reply(404, {"error": "接口不存在。"})
            except ValueError as exc:
                self.reply(400, {"error": str(exc)})
            except OSError as exc:
                self.reply(500, {"error": str(exc)})

    return Handler


class LauncherServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def open_launcher_window(port):
    """用浏览器应用窗口打开登录器，外观接近独立桌面程序。"""
    url = f"http://127.0.0.1:{port}/"
    candidates = [
        os.environ.get("ProgramFiles(x86)", "") + r"\Microsoft\Edge\Application\msedge.exe",
        os.environ.get("ProgramFiles", "") + r"\Microsoft\Edge\Application\msedge.exe",
        os.environ.get("LOCALAPPDATA", "") + r"\Microsoft\Edge\Application\msedge.exe",
        os.environ.get("ProgramFiles", "") + r"\Google\Chrome\Application\chrome.exe",
        os.environ.get("ProgramFiles(x86)", "") + r"\Google\Chrome\Application\chrome.exe",
    ]
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    for exe in candidates:
        if exe and Path(exe).exists():
            try:
                subprocess.Popen([exe, f"--app={url}", "--window-size=1080,900"],
                                 creationflags=flags, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True
            except OSError:
                pass
    try:
        webbrowser.open(url)
        return True
    except Exception:
        return False


def main():
    cli = argparse.ArgumentParser(description="局域网擂台登录器")
    cli.add_argument("--port", type=int, default=LAUNCHER_PORT)
    cli.add_argument("--arena-port", type=int, default=ARENA_PORT)
    cli.add_argument("--no-browser", action="store_true", help="不自动打开登录器窗口")
    args = cli.parse_args()
    arena = ArenaProcess(args.arena_port)
    try:
        server = LauncherServer(("127.0.0.1", args.port),
                                handler_class(arena, args.port))
    except OSError as exc:
        print(f"登录器端口 {args.port} 启动失败：{exc}", flush=True)
        return
    print(f"登录器 http://127.0.0.1:{args.port}/", flush=True)
    print("按 Ctrl+C 结束（关闭登录器会同时关闭由它启动的擂台）。", flush=True)
    if not args.no_browser:
        threading.Timer(.4, lambda: open_launcher_window(args.port)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        # 关闭登录器时，若擂台由本登录器启动则一并关闭，避免遗留进程。
        if arena.proc is not None and arena.proc.poll() is None:
            arena.stop()
        server.server_close()


if __name__ == "__main__":
    main()
