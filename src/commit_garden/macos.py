"""macOS helper: show a window on all Spaces (ctypes + libobjc, no pyobjc)."""
from __future__ import annotations

import sys

_CAN_JOIN_ALL_SPACES = 1 << 0
_FULL_SCREEN_AUXILIARY = 1 << 8


def set_all_spaces(win_id: int, on: bool) -> bool:
    """Set NSWindow collectionBehavior bits for the window of NSView `win_id`. False on any failure."""
    if sys.platform != "darwin":
        return False
    try:
        import ctypes
        import ctypes.util

        lib = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc") or "libobjc.dylib")
        lib.objc_getClass.restype = ctypes.c_void_p
        lib.objc_getClass.argtypes = [ctypes.c_char_p]
        lib.sel_registerName.restype = ctypes.c_void_p
        lib.sel_registerName.argtypes = [ctypes.c_char_p]
        send = lib.objc_msgSend

        def sel(n: str) -> int:
            return lib.sel_registerName(n.encode())

        send.restype = ctypes.c_void_p
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        view = ctypes.c_void_p(int(win_id))
        if not view.value:
            return False
        window = send(view, sel("window"))
        if not window:
            return False
        send.restype = ctypes.c_ulong
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        behavior = int(send(window, sel("collectionBehavior")))
        bits = _CAN_JOIN_ALL_SPACES | _FULL_SCREEN_AUXILIARY
        behavior = (behavior | bits) if on else (behavior & ~bits)
        send.restype = None
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
        send(window, sel("setCollectionBehavior:"), ctypes.c_ulong(behavior))
        return True
    except Exception:
        return False
