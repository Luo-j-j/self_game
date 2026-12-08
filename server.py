"""启动局域网擂台，Python 3.11+，仅标准库。"""
import argparse, errno, ipaddress, threading, time, webbrowser
from hub import MultiArena
from web import ArenaServer, detect_ipv4, handler_class
from rules.features import make_features

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--port", type=int, default=8770)
    cli.add_argument("--lan-ip", type=ipaddress.IPv4Address, help="指定教师电脑连接路由器的网卡 IPv4")
    cli.add_argument("--loopback", action="store_true", help="单机双窗口预演")
    cli.add_argument("--open", action="store_true", help="打开教师台")
    cli.add_argument("--no-crates", action="store_true", help="关闭箱子示例，留给学生实现")
    args = cli.parse_args()
    if not 1 <= args.port <= 65535:
        cli.error("端口须在 1 到 65535 之间。")
    addresses = [] if args.loopback else ([str(args.lan_ip)] if args.lan_ip else detect_ipv4())
    hub, stopping = MultiArena(make_features(args.no_crates)), threading.Event()

    def simulate():
        last = time.monotonic()
        while not stopping.wait(.045):
            now = time.monotonic()
            with hub.lock:
                hub.step(now, min(.12, now-last))
            last = now

    listen = "127.0.0.1" if args.loopback else "0.0.0.0"
    try:
        handler = handler_class(hub, addresses)
        try:
            server = ArenaServer((listen,args.port),handler)
        except OSError as exc:
            if exc.errno not in {errno.EADDRINUSE, 10048, 10013}:
                raise
            server = ArenaServer((listen,0),handler)
            print("指定端口不可用，已自动选择可用端口。",flush=True)
        with server:
            url = f"http://127.0.0.1:{server.server_port}/teacher"
            print(f"教师台 {url}", flush=True)
            print(f"单机玩家 http://127.0.0.1:{server.server_port}/", flush=True)
            for ip in addresses:
                print(f"路由器局域网学生地址 http://{ip}:{server.server_port}/", flush=True)
            if not addresses:
                print("当前无已选局域网地址。可先双窗口预演，实际联网可用 --lan-ip 指定。", flush=True)
            print("按 Ctrl+C 结束。",flush=True)
            threading.Thread(target=simulate,daemon=True).start()
            if args.open:
                threading.Thread(target=webbrowser.open,args=(url,),daemon=True).start()
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                stopping.set()
    except OSError as exc:
        cli.exit(1, f"开房失败：{exc}。如果端口已被使用，请用 --port 8770 再开一次。\n")


if __name__ == "__main__":
    main()
