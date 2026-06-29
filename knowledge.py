"""
knowledge.py —— 加载 Markdown 知识库文件，提供检索上下文。
"""
from pathlib import Path
import config

_knowledge_loaded = False
_knowledge_text = ""


def init():
    """启动时调用，加载知识库文件。没有文件则跳过。"""
    global _knowledge_loaded, _knowledge_text
    _knowledge_loaded = True

    file_path = config.KNOWLEDGE_FILE_PATH
    if not file_path:
        return

    path = Path(file_path)
    if not path.is_absolute():
        path = config.ROOT / path

    if not path.exists():
        print(f"[知识库] 未找到: {path}", flush=True)
        return

    _knowledge_text = path.read_text(encoding="utf-8")
    print(f"[知识库] 已加载: {path} ({len(_knowledge_text)} 字符)", flush=True)


def get_context() -> str:
    """返回知识库全文，未加载时返回空字符串。"""
    if not _knowledge_loaded:
        init()
    return _knowledge_text
