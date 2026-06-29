"""
test_core.py —— 纯命令行验证核心链路。
点击鼠标 → 截屏 → 千问识图 → DeepSeek 推理 → 打印到终端。
不创建任何 GUI 窗口。
"""
import time
import threading
from pynput import mouse

from screenshot import capture_fullscreen
from vision import anchor
from reasoner import solve

processing = False
last_time = 0

def do_work():
    global processing, last_time
    print("\n[截屏中...]", flush=True)
    img = capture_fullscreen()
    print(f"[截图完成: {img.size}]", flush=True)

    print("[千问识图中...]", flush=True)
    result = anchor(img)
    q = result.get("question_text", "")
    print(f"[识别结果: {q[:100]}...]", flush=True)

    if not q:
        print("[无题目]", flush=True)
        return

    print("[DeepSeek推理中...]", flush=True)
    ans = solve(q)
    print(f"\n===== 答案 =====\n{ans}\n================\n", flush=True)

    last_time = time.time()
    processing = False

def on_click(x, y, button, pressed):
    global processing
    if not pressed:
        return
    if processing:
        return
    if time.time() - last_time < 1.0:
        return
    processing = True
    t = threading.Thread(target=do_work, daemon=True)
    t.start()

print("已就绪。点击鼠标触发答题，Ctrl+C 退出。")
with mouse.Listener(on_click=on_click) as listener:
    listener.join()
