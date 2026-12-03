"""
Utility to generate high-resolution application icons (.ico and .png)
using Pillow, and reliably apply multi-resolution icons to Qt/Win32 windows.
"""

import sys
from pathlib import Path
from typing import List

from PIL import Image, ImageDraw

from expense_tracker.config import get_app_icon_paths

# Keep strong references to Win32 HICON handles so Windows taskbar/titlebar keep them alive
_WIN32_ICON_HANDLES: List[int] = []


def generate_app_icon(output_ico_path: Path, output_png_path: Path) -> None:
    """
    Programmatically creates a modern, sleek 256x256 financial app icon
    with Indian Rupee glyph and emerald/blue gradient shield.
    """
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Background rounded rectangle: Elegant deep navy to sapphire gradient
    margin = 12
    card_bounds = [margin, margin, size - margin, size - margin]
    corner_radius = 48

    # Base background: Deep Royal Navy
    draw.rounded_rectangle(card_bounds, radius=corner_radius, fill=(30, 58, 138, 255))

    # Inner card accent
    inner_margin = margin + 10
    draw.rounded_rectangle(
        [inner_margin, inner_margin, size - inner_margin, size - inner_margin],
        radius=corner_radius - 8,
        fill=(15, 23, 42, 255),
    )

    # Accent decorative arcs / financial upward trend line
    trend_color = (34, 197, 94, 255)  # Emerald green
    points = [
        (40, 180),
        (80, 150),
        (120, 160),
        (160, 110),
        (210, 75),
    ]
    draw.line(points, fill=trend_color, width=8, joint="curve")

    # Trend dots
    for x, y in points:
        draw.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(74, 222, 128, 255))

    # Arrow head at the top right
    draw.polygon([(215, 65), (195, 75), (205, 95)], fill=(34, 197, 94, 255))

    # Rupee symbol (₹) emblem in circular badge
    badge_center = (90, 100)
    badge_radius = 40
    badge_bounds = [
        badge_center[0] - badge_radius,
        badge_center[1] - badge_radius,
        badge_center[0] + badge_radius,
        badge_center[1] + badge_radius,
    ]
    draw.ellipse(badge_bounds, fill=(30, 58, 138, 255), outline=(96, 165, 250, 255), width=3)

    # Draw Rupee glyph manually for crisp rendering
    # Horizontal top bar
    draw.line([(70, 80), (110, 80)], fill=(255, 255, 255, 255), width=4)
    # Horizontal second bar
    draw.line([(70, 92), (105, 92)], fill=(255, 255, 255, 255), width=4)
    # Vertical stem & top loop
    draw.line([(78, 80), (78, 105)], fill=(255, 255, 255, 255), width=4)
    draw.arc([(70, 80), (105, 105)], start=270, end=90, fill=(255, 255, 255, 255), width=4)
    # Diagonal leg
    draw.line([(85, 103), (106, 124)], fill=(255, 255, 255, 255), width=4)

    # Save PNG
    output_png_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(output_png_path), format="PNG")

    # Save ICO with multiple sizes for Windows Explorer, Taskbar, and Alt-Tab
    icon_sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)]
    img.save(str(output_ico_path), format="ICO", sizes=icon_sizes)


def build_app_qicon():
    """
    Build a multi-resolution QIcon preferring the multi-size .ico file,
    falling back to icon.png or the frozen Windows executable's embedded PE icon.
    """
    from PySide6.QtGui import QIcon, QPixmap

    ico_path, png_path = get_app_icon_paths()
    icon = QIcon()

    if ico_path is not None:
        icon.addFile(str(ico_path))
    if png_path is not None and (icon.isNull() or not icon.availableSizes()):
        icon.addFile(str(png_path))

    # Last-resort fallback on frozen Windows builds: extract PE icon from sys.executable
    if icon.isNull() and sys.platform == "win32" and getattr(sys, "frozen", False):
        try:
            import ctypes
            from ctypes import wintypes
            from PySide6.QtGui import QImage

            shell32 = ctypes.windll.shell32
            user32 = ctypes.windll.user32
            shell32.ExtractIconExW.argtypes = [
                wintypes.LPCWSTR,
                ctypes.c_int,
                ctypes.POINTER(wintypes.HANDLE),
                ctypes.POINTER(wintypes.HANDLE),
                wintypes.UINT,
            ]
            shell32.ExtractIconExW.restype = wintypes.UINT
            user32.DestroyIcon.argtypes = [wintypes.HICON]
            user32.DestroyIcon.restype = wintypes.BOOL

            h_large = wintypes.HANDLE()
            h_small = wintypes.HANDLE()
            extracted = shell32.ExtractIconExW(
                sys.executable, 0, ctypes.byref(h_large), ctypes.byref(h_small), 1
            )
            if extracted > 0:
                for h_icon in (h_large.value, h_small.value):
                    if h_icon:
                        try:
                            pixmap = QPixmap.fromImage(QImage.fromHICON(h_icon))
                            if not pixmap.isNull():
                                icon.addPixmap(pixmap)
                        finally:
                            user32.DestroyIcon(h_icon)
        except Exception:
            pass

    return icon


def apply_win32_window_icons(hwnd: int) -> bool:
    """
    Explicitly bind native Windows ICON_SMALL and ICON_BIG handles via WM_SETICON
    and window class icons (GCLP_HICON / GCLP_HICONSM) so the Windows Taskbar,
    Alt-Tab switcher, and title bar display the custom logo even when running
    inside a standalone PyInstaller .exe on any machine.
    """
    if sys.platform != "win32" or not hwnd:
        return False

    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        shell32 = ctypes.windll.shell32

        user32.IsWindow.argtypes = [wintypes.HWND]
        user32.IsWindow.restype = wintypes.BOOL
        if not user32.IsWindow(hwnd):
            return False

        user32.GetSystemMetrics.argtypes = [ctypes.c_int]
        user32.GetSystemMetrics.restype = ctypes.c_int
        user32.LoadImageW.argtypes = [
            wintypes.HINSTANCE,
            wintypes.LPCWSTR,
            wintypes.UINT,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.UINT,
        ]
        user32.LoadImageW.restype = wintypes.HANDLE
        user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        user32.SendMessageW.restype = ctypes.c_ssize_t
        shell32.ExtractIconExW.argtypes = [
            wintypes.LPCWSTR,
            ctypes.c_int,
            ctypes.POINTER(wintypes.HANDLE),
            ctypes.POINTER(wintypes.HANDLE),
            wintypes.UINT,
        ]
        shell32.ExtractIconExW.restype = wintypes.UINT

        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x0010
        WM_SETICON = 0x0080
        ICON_SMALL = 0
        ICON_BIG = 1
        SM_CXICON = 11
        SM_CYICON = 12
        SM_CXSMICON = 49
        SM_CYSMICON = 50
        GCLP_HICON = -14
        GCLP_HICONSM = -34

        h_small = 0
        h_big = 0
        ico_path, _ = get_app_icon_paths()

        if ico_path is not None:
            cx_big = user32.GetSystemMetrics(SM_CXICON) or 32
            cy_big = user32.GetSystemMetrics(SM_CYICON) or 32
            cx_small = user32.GetSystemMetrics(SM_CXSMICON) or 16
            cy_small = user32.GetSystemMetrics(SM_CYSMICON) or 16
            h_big = user32.LoadImageW(None, str(ico_path), IMAGE_ICON, cx_big, cy_big, LR_LOADFROMFILE) or 0
            h_small = user32.LoadImageW(None, str(ico_path), IMAGE_ICON, cx_small, cy_small, LR_LOADFROMFILE) or 0

        if not h_big and getattr(sys, "frozen", False):
            large_ptr = wintypes.HANDLE()
            small_ptr = wintypes.HANDLE()
            if shell32.ExtractIconExW(sys.executable, 0, ctypes.byref(large_ptr), ctypes.byref(small_ptr), 1) > 0:
                h_big = large_ptr.value or 0
                h_small = small_ptr.value or h_big

        if not h_big and not h_small:
            return False

        set_class_long = getattr(user32, "SetClassLongPtrW", None) or getattr(user32, "SetClassLongW", None)
        if set_class_long is not None:
            set_class_long.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
            set_class_long.restype = ctypes.c_size_t

        if h_big:
            _WIN32_ICON_HANDLES.append(h_big)
            user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, h_big)
            if set_class_long is not None:
                set_class_long(hwnd, GCLP_HICON, h_big)
        if h_small:
            _WIN32_ICON_HANDLES.append(h_small)
            user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, h_small)
            if set_class_long is not None:
                set_class_long(hwnd, GCLP_HICONSM, h_small)
        return True
    except Exception:
        return False


if __name__ == "__main__":
    base_dir = Path(__file__).resolve().parent.parent.parent
    assets_dir = base_dir / "assets"
    ico_dest = base_dir / "expense_tracker.ico"
    png_dest = assets_dir / "icon.png"
    generate_app_icon(ico_dest, png_dest)
    print(f"Generated icons: {ico_dest} and {png_dest}")

