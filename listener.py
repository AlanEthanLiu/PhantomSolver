"""
listener.py —— 全局鼠标监听 + 画圈检测。
只监听鼠标事件（不监听键盘）。
"""
import math
import time
from typing import Callable
from pynput import mouse


class MouseListener:
    """全局鼠标事件监听器。基于 pynput（自身就是线程）。"""

    def __init__(self, on_click: Callable, on_scroll: Callable = None):
        self._on_click = on_click
        self._on_scroll = on_scroll or on_click
        self._listener: mouse.Listener | None = None

        # 画圈检测
        self._positions: list[tuple[int, int]] = []
        self._circle_count = 0
        self._last_circle_time = 0.0
        self._on_gesture: Callable | None = None

        # 五角星检测（退出用）
        self._on_quit: Callable | None = None
        self._star_positions: list[tuple[int, int]] = []

    def set_gesture_callback(self, callback: Callable):
        self._on_gesture = callback

    def set_quit_callback(self, callback: Callable):
        self._on_quit = callback

    def start(self):
        """启动监听（非阻塞）。"""
        self._listener = mouse.Listener(
            on_click=self._on_click_handler,
            on_scroll=self._on_scroll_handler,
            on_move=self._on_move_handler,
        )
        self._listener.start()

    def join(self):
        if self._listener:
            self._listener.join()

    def is_alive(self) -> bool:
        return self._listener is not None and self._listener.is_alive()

    def stop(self):
        if self._listener:
            self._listener.stop()

    # ── 事件处理器 ──

    def _on_click_handler(self, x, y, button, pressed):
        if pressed:
            self._on_click(x, y, button)

    def _on_scroll_handler(self, x, y, dx, dy):
        self._on_scroll(x, y, "scroll")

    def _on_move_handler(self, x, y):
        self._positions.append((x, y))
        if len(self._positions) > 150:
            self._positions.pop(0)
        self._detect_circles()
        self._star_positions.append((x, y))
        if len(self._star_positions) > 300:
            self._star_positions.pop(0)
        self._detect_star()

    def _detect_circles(self):
        if len(self._positions) < 30:
            return

        pts = self._positions[-100:]
        start = pts[0]
        end = pts[-1]
        if math.hypot(end[0] - start[0], end[1] - start[1]) > 50:
            return

        total_dist = 0.0
        for i in range(1, len(pts)):
            total_dist += math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
        if total_dist < 150:
            return

        now = time.time()
        if now - self._last_circle_time > 3.0:
            self._circle_count = 0

        self._circle_count += 1
        self._last_circle_time = now
        self._positions.clear()

        if self._circle_count >= 3 and self._on_gesture:
            self._circle_count = 0
            self._on_gesture()

    def _detect_star(self):
        """检测五角星手势——连续 4+ 次方向剧变 + 轨迹闭合。"""
        pts = self._star_positions[-250:]
        if len(pts) < 50:
            return

        # 采样：每 6 个点取 1 个，减少噪声
        sampled = pts[::6]
        if len(sampled) < 15:
            return

        # 计算方向变化次数
        turns = 0
        prev_angle = None
        for i in range(2, len(sampled)):
            dx1 = sampled[i - 1][0] - sampled[i - 2][0]
            dy1 = sampled[i - 1][1] - sampled[i - 2][1]
            dx2 = sampled[i][0] - sampled[i - 1][0]
            dy2 = sampled[i][1] - sampled[i - 1][1]
            if dx1 == 0 and dy1 == 0: continue
            if dx2 == 0 and dy2 == 0: continue
            a1 = math.atan2(dy1, dx1)
            a2 = math.atan2(dy2, dx2)
            diff = abs(a2 - a1)
            if diff > math.pi: diff = 2 * math.pi - diff
            if diff > 2.3:  # 约 130° 以上算拐弯
                turns += 1

        # 轨迹是否回到起点附近
        start = sampled[0]
        end = sampled[-1]
        closed = math.hypot(end[0] - start[0], end[1] - start[1]) < 60

        # 总路径长度
        total = 0.0
        for i in range(1, len(pts)):
            total += math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])

        if turns >= 5 and closed and total > 300 and self._on_quit:
            self._star_positions.clear()
            self._on_quit()
