"""独立测试：验证 Tkinter 透明窗口能否正常工作"""
import tkinter as tk

root = tk.Tk()
root.overrideredirect(True)          # 无边框
root.attributes("-topmost", True)     # 置顶
root.attributes("-alpha", 0.5)        # 50% 透明度（明显可见）
root.geometry("300x50+1800+800")      # 右下角附近
root.configure(bg="#010101")          # 设为透明色键

# 尝试 transparentcolor
root.wm_attributes("-transparentcolor", "#010101")

label = tk.Label(root, text="测试文字", fg="#FF4444", bg="#010101",
                 font=("Microsoft YaHei", 14))
label.pack()

print("窗口已创建。看右下角有没有红色'测试文字'。关窗口退出。")
root.mainloop()
