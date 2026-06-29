"""
config.py —— 加载 .env 和 config.ini，集中管理所有配置项。
所有路径均相对于 exe/脚本所在目录，不硬编码。
"""
import sys
import os
import configparser
from pathlib import Path
from dotenv import load_dotenv

# 项目根目录 = exe/脚本所在文件夹（打包后和开发环境均正确）
ROOT = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent

# 加载 .env
load_dotenv(ROOT / ".env")

# ---- API 配置（来自 .env）----
QWEN_API_KEY = os.getenv("QWEN_API_KEY", "")
QWEN_BASE_URL = os.getenv("QWEN_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
QWEN_VL_MODEL = os.getenv("QWEN_VL_MODEL", "qwen-vl-max")

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = "deepseek-reasoner"  # 深度推理模式

# ---- 显示 / 行为配置（来自 config.ini）----
_ini = configparser.ConfigParser()
_ini.read(ROOT / "config.ini", encoding="utf-8")

FONT_SIZE = _ini.getint("display", "font_size", fallback=10)
ALPHA = _ini.getfloat("display", "alpha", fallback=0.3)
TEXT_COLOR = _ini.get("display", "text_color", fallback="#C0C0C0")

MAX_CHARS = _ini.getint("behavior", "max_chars", fallback=8)
COOLDOWN_SECONDS = _ini.getfloat("behavior", "cooldown_seconds", fallback=0.8)

# 知识库路径
KNOWLEDGE_FILE_PATH = _ini.get("knowledge", "file_path", fallback="")
