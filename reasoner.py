"""
reasoner.py —— DeepSeek V4 Pro 推理模型调用。
根据题目文本生成完整答案。
"""
import logging
from openai import OpenAI

import config

logger = logging.getLogger("answer_agent")

_client = OpenAI(api_key=config.DEEPSEEK_API_KEY, base_url=config.DEEPSEEK_BASE_URL)

SOLVE_PROMPT = """你是一个答题助手。请根据以下题目和参考知识，逐一给出完整、准确的答案。

【参考知识】
{knowledge}

【题目列表】
{question}

请按以下格式逐一作答（使用题目列表中给出的原始题号）：

题号1。答案内容
题号2。答案内容
...

如果有多道题，确保每道题都有对应的答案，不要遗漏任何一道。"""


def solve(question_text: str) -> str:
    """
    根据题目文本生成完整答案字符串。自动加载知识库。
    """
    from knowledge import get_context
    kb = get_context()
    prompt = SOLVE_PROMPT.format(knowledge=kb or "（无参考资料）", question=question_text)
    try:
        resp = _client.chat.completions.create(
            model=config.DEEPSEEK_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=4000,
            temperature=0.3,
            timeout=30,
        )
        answer = resp.choices[0].message.content.strip()
        logger.info(f"[solve] answer length: {len(answer)} chars, preview: {answer[:50]}...")
        return answer
    except Exception as e:
        logger.error(f"[solve] API error: {e}")
        raise
