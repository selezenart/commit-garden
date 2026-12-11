"""macOS helper: show a window on all Spaces (ctypes + libobjc, no pyobjc)."""
from __future__ import annotations

import sys
from typing import Callable, Optional

_CAN_JOIN_ALL_SPACES = 1 << 0
_FULL_SCREEN_AUXILIARY = 1 << 8


def _native_view_ok() -> bool:
    """True only on the real cocoa platform: other Qt platforms (offscreen) hand out fake winIds."""
    try:
        from PySide6.QtGui import QGuiApplication

        return QGuiApplication.platformName() == "cocoa"
    except Exception:
        return False


def set_all_spaces(win_id, on: bool) -> bool:
    """Set NSWindow collectionBehavior bits for the window of NSView `win_id`.

    `win_id` may be an int or a zero-argument callable returning one; pass a callable (e.g.
    `widget.winId`) so the id is read fresh, after the window is shown, on the GUI thread.
    False on any failure; never calls into Objective-C for an invalid id or a non-cocoa platform.
    """
    if sys.platform != "darwin":
        return False
    try:
        if not _native_view_ok():  # first: reading winId would force a native window
            return False
        raw = win_id() if callable(win_id) else win_id
        view_ptr = int(raw)
        if view_ptr <= 0:
            return False

        import ctypes
        import ctypes.util

        lib = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc") or "libobjc.dylib")
        lib.objc_getClass.restype = ctypes.c_void_p
        lib.objc_getClass.argtypes = [ctypes.c_char_p]
        lib.sel_registerName.restype = ctypes.c_void_p
        lib.sel_registerName.argtypes = [ctypes.c_char_p]
        addr = ctypes.cast(lib.objc_msgSend, ctypes.c_void_p).value

        def fn(restype, *argtypes) -> Callable:
            # a separately typed function object per signature; the shared one is never mutated
            return ctypes.CFUNCTYPE(restype, *argtypes)(addr)

        def sel(n: str) -> Optional[int]:
            return lib.sel_registerName(n.encode())

        vp, ul = ctypes.c_void_p, ctypes.c_ulong
        get_ptr = fn(vp, vp, vp)
        get_ulong = fn(ul, vp, vp)
        set_ulong = fn(None, vp, vp, ul)
        window = get_ptr(view_ptr, sel("window"))
        if not window:
            return False
        behavior = int(get_ulong(window, sel("collectionBehavior")))
        bits = _CAN_JOIN_ALL_SPACES | _FULL_SCREEN_AUXILIARY
        behavior = (behavior | bits) if on else (behavior & ~bits)
        set_ulong(window, sel("setCollectionBehavior:"), behavior)
        return True
    except Exception:
        return False
