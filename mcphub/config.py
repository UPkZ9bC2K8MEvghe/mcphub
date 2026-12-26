"""全局配置：路径、UA、超时、限速。"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(__file__).resolve().parent / "data"

CACHE_DIR = Path(os.environ.get("MCPHUB_CACHE_DIR", str(Path.home() / ".mcphub")))
CACHE_DB = CACHE_DIR / "cache.sqlite"

USER_AGENT = os.environ.get(
    "MCPHUB_USER_AGENT",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0 Safari/537.36 McpHub/0.1",
)
DEFAULT_TIMEOUT = float(os.environ.get("MCPHUB_TIMEOUT", "25"))
DEFAULT_MIN_INTERVAL = float(os.environ.get("MCPHUB_MIN_INTERVAL", "0.8"))
DEFAULT_TTL = int(os.environ.get("MCPHUB_CACHE_TTL", "300"))

# 可选：专利 provider
USPTO_API_KEY = os.environ.get("USPTO_API_KEY", "")
EPO_OPS_KEY = os.environ.get("EPO_OPS_KEY", "")
EPO_OPS_SECRET = os.environ.get("EPO_OPS_SECRET", "")
PATENTSVIEW_API_KEY = os.environ.get("PATENTSVIEW_API_KEY", "")

# 可选：SAM.gov（美国政府合同机会）
SAM_API_KEY = os.environ.get("SAM_API_KEY", "")
