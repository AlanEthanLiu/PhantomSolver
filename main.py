"""
main.py —— 主线程 Tkinter + pynput 启动；daemon 线程只做轮询等待。
"""
import sys, threading, traceback, logging, time, signal
from pathlib import Path

IS_FROZEN = getattr(sys, "frozen", False)
LOG_FILE = (Path(sys.executable).parent if IS_FROZEN else Path(__file__).parent) / "error.log"
logging.basicConfig(filename=LOG_FILE, level=logging.ERROR,
                    format="%(asctime)s [%(levelname)s] %(message)s")

def _p(msg):
    if not IS_FROZEN: print(msg, flush=True)

def _exc_hook(t, v, tb):
    if issubclass(t, KeyboardInterrupt): return
    logging.getLogger("answer_agent").error(
        f"Unhandled:\n{''.join(traceback.format_exception(t,v,tb))}")
sys.excepthook = _exc_hook

def main():
    from overlay import Overlay
    from state_machine import StateMachine
    from listener import MouseListener

    shutdown = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: shutdown.set())

    _p("[AnswerAgent] 启动...")
    from knowledge import init as kb_init
    kb_init()

    overlay = Overlay()
    overlay._setup()   # 必须在主线程
    _p("[AnswerAgent] 窗口已创建")

    machine = StateMachine(overlay)

    listener = MouseListener(
        on_click=machine.on_mouse_event,
        on_scroll=machine.on_mouse_event,
    )
    listener.set_gesture_callback(overlay.toggle_visibility)
    listener.set_quit_callback(lambda: shutdown.set())

    # 关键：pynput 必须在主线程中启动
    listener.start()
    time.sleep(0.5)
    if not listener.is_alive():
        _p("[AnswerAgent] 鼠标监听失败")
        overlay.destroy()
        return
    _p("[AnswerAgent] 已就绪。点击鼠标触发答题，Ctrl+C 退出")

    # 主循环：Tkinter + poll_capture
    while not shutdown.is_set() and overlay.is_alive() and listener.is_alive():
        machine.poll_capture()
        overlay.update()
        time.sleep(0.01)

    _p("[AnswerAgent] 退出...")
    listener.stop()
    machine.shutdown()
    overlay.destroy()
    _p("[AnswerAgent] 已退出")

if __name__ == "__main__":
    _p("[AnswerAgent] 启动中...")
    try:
        main()
    except Exception as e:
        _p(f"[AnswerAgent] 失败: {e}")
        traceback.print_exc()
