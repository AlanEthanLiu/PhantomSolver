"""
overlay.py —— Tkinter 透明悬浮窗。主线程运行。
"""
import tkinter as tk
import config

class Overlay:
    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self._hidden = False
        self._pending_text = None
        self._pending_toggle = False
        self._label = None

    def _setup(self):
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg="#010101")
        self.root.wm_attributes("-transparentcolor", "#010101")

        self._label = tk.Label(
            self.root, text="就绪",
            font=("Consolas", config.FONT_SIZE + 2),  # 等宽无衬线，减少重影
            fg=config.TEXT_COLOR, bg="#010101",
            padx=8, pady=4,
            wraplength=500,
        )
        self._label.pack()
        self._reposition()

    def _reposition(self):
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        w = self.root.winfo_reqwidth()
        h = self.root.winfo_reqheight()
        self.root.geometry(f"+{sw-w-20}+{sh-h-80}")
        self.root.deiconify()

    def set_text(self, text):
        self._pending_text = text

    def update(self):
        if self._pending_toggle:
            self._hidden = not self._hidden
            if self._hidden:
                self.root.withdraw()
            else:
                self.root.deiconify()
            self._pending_toggle = False
        if self._pending_text is not None:
            self._label.config(text=self._pending_text)
            self._pending_text = None
            self._reposition()  # 文字变化后重新调整位置
        self.root.update()

    def toggle_visibility(self):
        self._pending_toggle = True  # 延迟到主线程处理

    def is_alive(self):
        try:
            self.root.winfo_exists()
            return True
        except tk.TclError:
            return False

    def destroy(self):
        try:
            self.root.destroy()
        except tk.TclError:
            pass
