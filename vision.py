"""
vision.py —— 千问-VL 识图模型调用。
两个接口：
  1. anchor() —— 锚定：全屏图 → 返回题目区域坐标 + 题干文字
  2. read_input() —— 增量：答题框局部图 → 返回用户已输入的文字
"""
import json
import logging
from openai import OpenAI

import config
from screenshot import image_to_base64

logger = logging.getLogger("answer_agent")

_client = OpenAI(api_key=config.QWEN_API_KEY, base_url=config.QWEN_BASE_URL)

ANCHOR_PROMPT = """分析这张屏幕截图。提取所有题目，用 JSON 数组返回。

必须返回屏幕上的每一道题，不要遗漏。如果屏幕上没有题目，返回空数组。

{
  "questions": [
    {"number": "题号原文", "text": "题目完整内容含选项", "box": [x1,y1,x2,y2]}
  ]
}

number 必须是屏幕上显示的原样（如 "1." "2、" "第3题"）。
text 是完整题目文本。
box 是答题/答案区域坐标（截图左上角为原点）。"""

INPUT_CHECK_PROMPT = """你是一个屏幕理解助手。请仔细看这张电脑屏幕截图。

这张截图来自一次答题场景。请找到界面中的"答题输入框"（用户填写答案的地方），识别里面目前已经写了什么文字。

只返回输入框中已有的文字内容，不要任何其他解释。如果没有文字，返回空字符串。"""


def anchor(image) -> dict:
    """
    锚定阶段：全屏截图 → 返回 {
        "question_area": [x1,y1,x2,y2],
        "answer_box_area": [x1,y1,x2,y2],
        "question_text": "..."
    }
    """
    b64 = image_to_base64(image)
    try:
        resp = _client.chat.completions.create(
            model=config.QWEN_VL_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                        {"type": "text", "text": ANCHOR_PROMPT},
                    ],
                }
            ],
            max_tokens=4000,
            temperature=0.1,
            timeout=30,
        )
        raw = resp.choices[0].message.content.strip()
        logger.info(f"[anchor] raw response: {raw[:200]}...")
        # 尝试提取 JSON 块
        return _parse_json_block(raw)
    except Exception as e:
        logger.error(f"[anchor] API error: {e}")
        raise


def read_input(image) -> str:
    """
    增量阶段：答题框局部截图 → 返回用户当前已输入的文字。
    """
    b64 = image_to_base64(image)
    try:
        resp = _client.chat.completions.create(
            model=config.QWEN_VL_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                        {"type": "text", "text": INPUT_CHECK_PROMPT},
                    ],
                }
            ],
            max_tokens=200,
            temperature=0.0,
            timeout=15,
        )
        text = resp.choices[0].message.content.strip()
        logger.info(f"[read_input] detected: '{text}'")
        return text
    except Exception as e:
        logger.error(f"[read_input] API error: {e}")
        raise


def _parse_json_block(raw: str) -> dict:
    """从模型返回的文本中提取 JSON 对象。"""
    # 尝试直接解析
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    # 尝试提取 ```json ... ``` 代码块
    if "```json" in raw:
        start = raw.index("```json") + 7
        end = raw.index("```", start) if "```" in raw[start:] else len(raw)
        block = raw[start:end].strip()
        try:
            return json.loads(block)
        except json.JSONDecodeError:
            pass
    # 尝试找到第一个 { 和最后一个 }
    try:
        start = raw.index("{")
        end = raw.rindex("}") + 1
        return json.loads(raw[start:end])
    except (ValueError, json.JSONDecodeError):
        raise ValueError(f"Failed to parse JSON from response: {raw[:300]}")
