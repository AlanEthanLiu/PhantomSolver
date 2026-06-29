"""
state_machine.py —— 核心状态机。
截图在主线程执行；API 调用在独立 worker 线程。
"""
import time
import queue
import threading
import logging
from typing import Optional

import config

logger = logging.getLogger("answer_agent")

STATE_IDLE       = "idle"
STATE_INCREMENTAL = "incremental"
STATE_PROCESSING = "processing"


class StateMachine:

    def __init__(self, overlay):
        self.overlay = overlay
        self.state = STATE_IDLE

        self._questions: list = []       # [{"text":..., "box":[x1,y1,x2,y2]}, ...]
        self._current_q = 0              # 当前正在答的题目索引
        self._full_answer: Optional[str] = None

        self._lock = threading.Lock()
        self._last_task_done_time = 0.0
        self._pending_reset = False

        # ── 双队列架构 ──
        # 触摸队：pynput 回调 → worker 的触发信号
        self._trigger_queue = queue.Queue(maxsize=2)
        # 截图队：worker → 主线程的截图请求（主线程轮询取出执行）
        self._capture_queue = queue.Queue(maxsize=1)
        # 结果队：主线程截图完成 → 把结果放回给 worker
        self._capture_result: Optional[object] = None
        self._capture_done = threading.Event()

        self._worker = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker.start()

    # ── 工作线程 ──

    def _worker_loop(self):
        while True:
            task = self._trigger_queue.get()
            if task is None:
                break
            try:
                self._process()
            except Exception as e:
                logger.error(f"[worker] error: {e}")
                self._clear_cache()
                self.state = STATE_IDLE
            finally:
                if self._pending_reset:
                    self._clear_cache()
                    self._pending_reset = False
                self.state = STATE_IDLE if not self._questions else STATE_INCREMENTAL
                self._last_task_done_time = time.time()
                self._lock.release()

    # ── 鼠标事件入口 ──

    def on_mouse_event(self, x: int, y: int, button):
        btn_name = str(button).lower()
        if "scroll" in btn_name:
            self._reset()
            return
        if "left" in btn_name or "right" in btn_name:
            self._trigger()

    def _trigger(self):
        now = time.time()
        if now - self._last_task_done_time < config.COOLDOWN_SECONDS:
            return
        if not self._lock.acquire(blocking=False):
            return
        try:
            self.state = STATE_PROCESSING
            self._trigger_queue.put_nowait(True)
        except queue.Full:
            self._lock.release()

    # ── 核心逻辑 ──

    def _process(self):
        if not self._questions:
            self._do_anchor()
        else:
            self._do_increment()

    def _do_anchor(self):
        logger.info("[state] === Anchoring ===")
        from vision import anchor
        from reasoner import solve

        self.overlay.set_text("...")

        img = self._request_capture("full")
        if img is None:
            return
        logger.info(f"[state] fullscreen: {img.size}")

        result = anchor(img)
        qlist = result.get("questions", [])
        if not qlist:
            qt = result.get("question_text", "") or result.get("text", "")
            bx = result.get("answer_box_area") or result.get("box")
            if qt:
                qlist = [{"number": result.get("number",""), "text": qt, "box": bx}]
        if not qlist:
            self.overlay.set_text("?")
            return

        self._questions = qlist
        self._current_q = 0
        logger.info(f"[state] found {len(qlist)} questions")

        all_q = "\n\n".join(
            f"{q.get('number', f'题{i+1}')}：{q.get('question_text', q.get('text', ''))}"
            for i, q in enumerate(qlist)
        )
        self._full_answer = solve(all_q)
        if not self._full_answer:
            self.overlay.set_text("?")
            return

        hint = self._full_answer[:config.MAX_CHARS]
        self.overlay.set_text(hint)
        logger.info(f"[state] anchor done, hint: '{hint}'")

    def _do_increment(self):
        logger.info("[state] === Incremental ===")
        from screenshot import resize_to_width
        from vision import read_input

        # 请求主线程截图
        img = self._request_capture("full")
        if img is None:
            return

        img = resize_to_width(img, target_width=1280)
        logger.info(f"[state] increment screenshot: {img.size}")

        typed_text = read_input(img)
        logger.info(f"[state] typed: '{typed_text}'")

        if typed_text and self._full_answer:
            match_len = _longest_common_prefix(typed_text, self._full_answer)
            if 0 < match_len < len(self._full_answer):
                hint = self._full_answer[match_len:][:config.MAX_CHARS]
                self.overlay.set_text(hint)
                logger.info(f"[state] hint: '{hint}' (matched {match_len})")
                return

        hint = (self._full_answer or "?")[:config.MAX_CHARS]
        self.overlay.set_text(hint)

    # ── 跨线程截图 ──

    def _request_capture(self, mode: str):
        """向主线程请求截图，阻塞等待结果。"""
        try:
            self._capture_done.clear()
            self._capture_queue.put_nowait(mode)
        except queue.Full:
            logger.error("[state] capture queue full")
            return None
        # 等待主线程完成截图（最多等 5 秒）
        if not self._capture_done.wait(timeout=5):
            logger.error("[state] capture timeout")
            return None
        return self._capture_result

    # ── 主线程接口 ──

    def poll_capture(self):
        """主线程每轮调用：检查是否有截图请求，有则执行。"""
        try:
            mode = self._capture_queue.get_nowait()
        except queue.Empty:
            return

        try:
            from screenshot import capture_fullscreen
            self._capture_result = capture_fullscreen()
        except Exception as e:
            logger.error(f"[state] capture error: {e}")
            self._capture_result = None
        self._capture_done.set()

    # ── Reset / Shutdown ──

    def _reset(self):
        acquired = self._lock.acquire(blocking=False)
        if not acquired:
            self._pending_reset = True
            return
        try:
            logger.info("[state] === Reset ===")
            self._clear_cache()
            self._pending_reset = False
            self.state = STATE_IDLE
        finally:
            self._lock.release()

    def _clear_cache(self):
        self._questions   = []
        self._current_q   = 0
        self._full_answer = None

    def shutdown(self):
        try:
            self._trigger_queue.put(None, timeout=3)
        except Exception:
            pass


def _longest_common_prefix(a: str, b: str) -> int:
    length = 0
    for ca, cb in zip(a, b):
        if ca == cb:
            length += 1
        else:
            break
    return length
