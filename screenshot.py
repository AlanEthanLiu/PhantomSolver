"""
screenshot.py —— 纯 Win32 GDI 截图，不依赖 Pillow ImageGrab。
零 COM、零 wintypes 依赖，线程安全。
"""
import io
import base64
import ctypes
from PIL import Image

# ── 类型 ──
HDC     = ctypes.c_void_p
HWND    = ctypes.c_void_p
HBITMAP = ctypes.c_void_p
HGDIOBJ = ctypes.c_void_p

# ── DLL ──
user32 = ctypes.windll.user32
gdi32  = ctypes.windll.gdi32

# ── 签名（64 位安全）──
user32.GetDC.argtypes           = [HWND]
user32.GetDC.restype            = HDC
user32.ReleaseDC.argtypes       = [HWND, HDC]
user32.ReleaseDC.restype        = ctypes.c_int
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetSystemMetrics.restype  = ctypes.c_int

gdi32.CreateCompatibleDC.argtypes     = [HDC]
gdi32.CreateCompatibleDC.restype      = HDC
gdi32.CreateCompatibleBitmap.argtypes = [HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype  = HBITMAP
gdi32.SelectObject.argtypes           = [HDC, HGDIOBJ]
gdi32.SelectObject.restype            = HGDIOBJ
gdi32.DeleteObject.argtypes           = [HGDIOBJ]
gdi32.DeleteObject.restype            = ctypes.c_int
gdi32.DeleteDC.argtypes               = [HDC]
gdi32.DeleteDC.restype                = ctypes.c_int

gdi32.BitBlt.argtypes = [HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                          HDC, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
gdi32.BitBlt.restype  = ctypes.c_int

gdi32.GetDIBits.argtypes = [HDC, HBITMAP, ctypes.c_uint, ctypes.c_uint,
                              ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
gdi32.GetDIBits.restype  = ctypes.c_int

SRCCOPY        = 0x00CC0020
DIB_RGB_COLORS = 0


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize",          ctypes.c_ulong),
        ("biWidth",         ctypes.c_long),
        ("biHeight",        ctypes.c_long),
        ("biPlanes",        ctypes.c_ushort),
        ("biBitCount",      ctypes.c_ushort),
        ("biCompression",   ctypes.c_ulong),
        ("biSizeImage",     ctypes.c_ulong),
        ("biXPelsPerMeter", ctypes.c_long),
        ("biYPelsPerMeter", ctypes.c_long),
        ("biClrUsed",       ctypes.c_ulong),
        ("biClrImportant",  ctypes.c_ulong),
    ]


def _capture_raw(w: int, h: int) -> Image.Image:
    """Win32 GDI 截取全屏，返回 PIL RGB Image。"""
    hdc_screen = user32.GetDC(None)
    hdc_mem    = gdi32.CreateCompatibleDC(hdc_screen)
    hbmp       = gdi32.CreateCompatibleBitmap(hdc_screen, w, h)
    old_bmp    = gdi32.SelectObject(hdc_mem, hbmp)

    gdi32.BitBlt(hdc_mem, 0, 0, w, h, hdc_screen, 0, 0, SRCCOPY)

    bmi = BITMAPINFOHEADER()
    bmi.biSize        = ctypes.sizeof(BITMAPINFOHEADER)
    bmi.biWidth       = w
    bmi.biHeight      = -h
    bmi.biPlanes      = 1
    bmi.biBitCount    = 32
    bmi.biCompression = 0

    buf_size = w * h * 4
    buf = (ctypes.c_byte * buf_size)()
    gdi32.GetDIBits(hdc_mem, hbmp, 0, h, buf, ctypes.byref(bmi), DIB_RGB_COLORS)

    gdi32.SelectObject(hdc_mem, old_bmp)
    gdi32.DeleteObject(hbmp)
    gdi32.DeleteDC(hdc_mem)
    user32.ReleaseDC(None, hdc_screen)

    # frombytes 安全复制，显式 stride=w*4
    return Image.frombytes("RGB", (w, h), bytes(buf), "raw", "BGRX", w * 4, 1)


def _screen_size() -> tuple[int, int]:
    return (user32.GetSystemMetrics(0), user32.GetSystemMetrics(1))


def capture_fullscreen() -> Image.Image:
    w, h = _screen_size()
    return _capture_raw(w, h)


def capture_region(x1: int, y1: int, x2: int, y2: int, padding: int = 30) -> Image.Image:
    left   = max(0, min(x1, x2) - padding)
    top    = max(0, min(y1, y2) - padding)
    right  = max(x1, x2) + padding
    bottom = max(y1, y2) + padding
    sw, sh = _screen_size()
    full   = _capture_raw(sw, sh)
    left   = max(0, min(left, sw - 1))
    top    = max(0, min(top, sh - 1))
    right  = max(left + 1, min(right, sw))
    bottom = max(top + 1, min(bottom, sh))
    return full.crop((left, top, right, bottom))


def image_to_base64(image: Image.Image, fmt: str = "PNG") -> str:
    buf = io.BytesIO()
    image.save(buf, format=fmt)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def resize_to_width(image: Image.Image, target_width: int = 1280) -> Image.Image:
    if image.width <= target_width:
        return image
    ratio = target_width / image.width
    return image.resize((target_width, int(image.height * ratio)), Image.LANCZOS)


def merge_images_horizontal(img1: Image.Image, img2: Image.Image) -> Image.Image:
    merged = Image.new("RGB", (img1.width + img2.width, max(img1.height, img2.height)),
                       (255, 255, 255))
    merged.paste(img1, (0, 0))
    merged.paste(img2, (img1.width, 0))
    return merged
