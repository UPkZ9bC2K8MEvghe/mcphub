"""命令行工具（不经 LLM 也能直接调工具，方便测试与脚本化）。

用法：
  python -m mcphub.cli list
  python -m mcphub.cli tools cn-bidding
  python -m mcphub.cli call cn-tariff hs_detail code=8517130000
  python -m mcphub.cli call cn-tariff duty_calc code=8517130000 amount=10000
  python -m mcphub.cli call trade-compliance sanctions_screen name="HUAWEI"
  python -m mcphub.cli serve cn-bidding --transport http --port 8011
  python -m mcphub.cli gateway --host 0.0.0.0 --port 8080 --api-key xxx
"""

from __future__ import annotations

import importlib
import inspect
import json
import sys

from .servers import SERVERS


def _load(name: str):
    if name not in SERVERS:
        raise SystemExit(f"未知 server: {name}；可选：{', '.join(SERVERS)}")
    return importlib.import_module(SERVERS[name]["module"])


def _wants_str(fn, key: str) -> bool:
    try:
        ann = inspect.signature(fn).parameters.get(key)
    except (TypeError, ValueError):
        return False
    if ann is None:
        return False
    text = ann.annotation if isinstance(ann.annotation, str) else getattr(ann.annotation, "__name__", "")
    return text == "str" or text.replace(" ", "").startswith("str|")


def _coerce(value: str, fn=None, key: str | None = None):
    if fn is not None and key is not None and _wants_str(fn, key):
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            try:
                parsed = json.loads(value)
                if isinstance(parsed, str):
                    return parsed
            except Exception:
                pass
        return value
    try:
        return json.loads(value)
    except Exception:
        return value


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in {"-h", "--help"}:
        print(__doc__)
        return 0
    cmd = argv[0]
    if cmd == "list":
        for k, v in SERVERS.items():
            print(f"{k:18s} :{v['port']}  {v['title']}")
        return 0
    if cmd == "tools":
        mod = _load(argv[1])
        for name, fn in mod.TOOLS.items():
            doc = (fn.__doc__ or "").strip().splitlines()[0] if fn.__doc__ else ""
            print(f"{name:22s} {doc}")
        return 0
    if cmd == "call":
        mod = _load(argv[1])
        tool = argv[2]
        if tool not in mod.TOOLS:
            raise SystemExit(f"未知工具 {tool}；可选：{', '.join(mod.TOOLS)}")
        kwargs = {}
        for kv in argv[3:]:
            if "=" not in kv:
                raise SystemExit(f"参数格式应为 key=value，收到：{kv}")
            k, v = kv.split("=", 1)
            kwargs[k] = _coerce(v, mod.TOOLS[tool], k)
        result = mod.TOOLS[tool](**kwargs)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if cmd == "serve":
        name = argv[1]
        mod = _load(name)
        sys.argv = [f"mcphub.{name}"] + argv[2:]
        from .server import run

        run(mod.build(), SERVERS[name]["port"])
        return 0
    if cmd == "gateway":
        from .gateway import main as gateway_main

        return gateway_main(argv[1:])
    raise SystemExit(f"未知命令：{cmd}")


if __name__ == "__main__":
    raise SystemExit(main())
