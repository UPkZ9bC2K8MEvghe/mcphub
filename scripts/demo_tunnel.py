"""本机演示：启动聚合网关 + SSH 反向隧道（serveo.net），得到一个临时公网 HTTPS 地址。

不需要域名、不需要注册账号；隧道地址每次重启都会变，仅适合演示/内测。
正式长期地址请用 Render（见 docs/RENDER.md）或自有服务器 + Cloudflare Tunnel。

用法：
  python scripts/demo_tunnel.py                # 启动，打印公网地址与 API key
  python scripts/demo_tunnel.py --stop         # 停止

文件位置：~/.mcphub/demo/{url.txt,key.txt,pids.json,gateway.log,tunnel.log}
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = Path.home() / ".mcphub" / "demo"
URL_RE = re.compile(r"https://[a-z0-9][a-z0-9.-]*\.serveousercontent\.com\b")


def _flags() -> int:
    if os.name == "nt":
        return subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    return 0


def _spawn(cmd: list[str], log: Path) -> subprocess.Popen:
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "wb") as out:
        return subprocess.Popen(
            cmd,
            cwd=str(ROOT),
            stdout=out,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            creationflags=_flags(),
            start_new_session=os.name != "nt",
        )


def _healthy(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def stop() -> int:
    pids_file = DEMO_DIR / "pids.json"
    if not pids_file.exists():
        print("没有正在运行的 demo 进程记录。")
        return 0
    pids = json.loads(pids_file.read_text(encoding="utf-8"))
    for name, pid in pids.items():
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, check=False)
            else:
                os.kill(pid, 15)
            print(f"stopped {name} (pid {pid})")
        except Exception as exc:  # noqa: BLE001
            print(f"skip {name}: {exc}")
    pids_file.unlink(missing_ok=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="mcphub 临时公网演示（SSH 反向隧道）")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--key", default="", help="API key；不填则生成 mcp_demo_ 随机 key")
    parser.add_argument("--stop", action="store_true")
    args = parser.parse_args()

    if args.stop:
        return stop()

    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    key = args.key or ("mcp_demo_" + secrets.token_urlsafe(18))
    (DEMO_DIR / "key.txt").write_text(key, encoding="utf-8")

    gw_log = DEMO_DIR / "gateway.log"
    tunnel_log = DEMO_DIR / "tunnel.log"
    gateway = _spawn(
        [
            sys.executable, "-X", "utf8", "-m", "mcphub.cli", "gateway",
            "--host", "127.0.0.1", "--port", str(args.port),
            "--api-key", key, "--rate-limit", "120",
        ],
        gw_log,
    )

    for _ in range(30):
        if _healthy(args.port):
            break
        time.sleep(1)
    else:
        print("网关启动失败，日志：", gw_log)
        return 1

    tunnel = _spawn(
        [
            "ssh", "-o", "StrictHostKeyChecking=no",
            "-o", "UserKnownHostsFile=" + ("NUL" if os.name == "nt" else "/dev/null"),
            "-o", "ServerAliveInterval=30", "-o", "ExitOnForwardFailure=yes",
            "-tt",
            "-R", f"80:127.0.0.1:{args.port}",
            "serveo.net",
        ],
        tunnel_log,
    )

    url = ""
    for _ in range(40):
        time.sleep(1)
        text = tunnel_log.read_text(encoding="utf-8", errors="ignore") if tunnel_log.exists() else ""
        found = URL_RE.findall(text)
        if found:
            url = found[-1]
            break
        if tunnel.poll() is not None:
            break

    (DEMO_DIR / "pids.json").write_text(
        json.dumps({"gateway": gateway.pid, "tunnel": tunnel.pid}), encoding="utf-8"
    )

    if not url:
        print("隧道建立失败，日志：", tunnel_log)
        return 1

    (DEMO_DIR / "url.txt").write_text(url, encoding="utf-8")
    print("public_url:", url)
    print("api_key:   ", key)
    print("endpoints: ", url + "/<server>/mcp")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
