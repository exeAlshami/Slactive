"""Low-overhead OS idle time monitors (mouse & keyboard, zero keystroke logging)."""

from __future__ import annotations

import ctypes
import ctypes.util
import shutil
import subprocess
import sys
from types import TracebackType

from slactive.core.ports import IdleMonitor, IdleReadError


class _BaseIdleMonitor:
    name: str = "base"

    def close(self) -> None:
        pass

    def __enter__(self) -> _BaseIdleMonitor:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()


class _XScreenSaverInfo(ctypes.Structure):
    _fields_ = [
        ("window", ctypes.c_ulong),
        ("state", ctypes.c_int),
        ("kind", ctypes.c_int),
        ("til_or_since", ctypes.c_ulong),
        ("idle", ctypes.c_ulong),
        ("event_mask", ctypes.c_ulong),
    ]


class X11IdleMonitor(_BaseIdleMonitor):
    """Direct ctypes binding to libX11 + libXss (XScreenSaverQueryInfo)."""

    name = "x11-libxss"

    def __init__(self, display_name: str | None = None) -> None:
        x11_path = ctypes.util.find_library("X11")
        xss_path = ctypes.util.find_library("Xss")
        if not x11_path or not xss_path:
            raise IdleReadError(
                "libX11 or libXss not found. Install libxss1 (Debian/Ubuntu) or libXScrnSaver."
            )

        try:
            self._xlib = ctypes.cdll.LoadLibrary(x11_path)
            self._xss = ctypes.cdll.LoadLibrary(xss_path)
        except OSError as exc:
            raise IdleReadError(f"Failed to load X11/Xss shared libraries: {exc}") from exc

        self._xlib.XOpenDisplay.argtypes = [ctypes.c_char_p]
        self._xlib.XOpenDisplay.restype = ctypes.c_void_p
        self._xlib.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        self._xlib.XDefaultRootWindow.restype = ctypes.c_ulong
        self._xlib.XCloseDisplay.argtypes = [ctypes.c_void_p]
        self._xlib.XCloseDisplay.restype = ctypes.c_int
        self._xlib.XFree.argtypes = [ctypes.c_void_p]
        self._xlib.XFree.restype = ctypes.c_int

        self._xss.XScreenSaverAllocInfo.argtypes = []
        self._xss.XScreenSaverAllocInfo.restype = ctypes.POINTER(_XScreenSaverInfo)
        self._xss.XScreenSaverQueryInfo.argtypes = [
            ctypes.c_void_p,
            ctypes.c_ulong,
            ctypes.POINTER(_XScreenSaverInfo),
        ]
        self._xss.XScreenSaverQueryInfo.restype = ctypes.c_int

        encoded_display = display_name.encode("utf-8") if display_name else None
        self._display = self._xlib.XOpenDisplay(encoded_display)
        if not self._display:
            raise IdleReadError("Could not open X11 display (is DISPLAY set and X11 running?).")

        self._root = self._xlib.XDefaultRootWindow(self._display)
        self._info = self._xss.XScreenSaverAllocInfo()
        if not self._info:
            self._xlib.XCloseDisplay(self._display)
            self._display = None
            raise IdleReadError("XScreenSaverAllocInfo returned NULL.")

        ok = self._xss.XScreenSaverQueryInfo(self._display, self._root, self._info)
        if not ok:
            self.close()
            raise IdleReadError(
                "XScreenSaverQueryInfo failed (MIT-SCREEN-SAVER X11 extension unavailable)."
            )

    def get_idle_ms(self) -> int:
        if not self._display or not self._info:
            raise IdleReadError("X11IdleMonitor has already been closed.")
        ok = self._xss.XScreenSaverQueryInfo(self._display, self._root, self._info)
        if not ok:
            raise IdleReadError("XScreenSaverQueryInfo failed while querying X11.")
        return int(self._info.contents.idle)

    def close(self) -> None:
        if getattr(self, "_info", None):
            self._xlib.XFree(self._info)
            self._info = None
        if getattr(self, "_display", None):
            self._xlib.XCloseDisplay(self._display)
            self._display = None


class XPrintIdleMonitor(_BaseIdleMonitor):
    """Fallback Linux X11 idle monitor using `xprintidle`."""

    name = "xprintidle"

    def __init__(self) -> None:
        binary = shutil.which("xprintidle")
        if not binary:
            raise IdleReadError("xprintidle binary not found in PATH.")
        self._binary = binary
        self.get_idle_ms()

    def get_idle_ms(self) -> int:
        try:
            res = subprocess.run(
                [self._binary],
                capture_output=True,
                text=True,
                check=True,
                timeout=2.0,
            )
            value = int(res.stdout.strip())
            if value < 0:
                raise ValueError("negative idle time")
            return value
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            raise IdleReadError(f"xprintidle failed: {exc}") from exc


class MacOSIdleMonitor(_BaseIdleMonitor):
    """macOS idle monitor via CoreGraphics CGEventSourceSecondsSinceLastEventType."""

    name = "macos-coregraphics"
    _K_CG_EVENT_SOURCE_STATE_COMBINED_SESSION = 0
    _K_CG_ANY_INPUT_EVENT_TYPE = 0xFFFFFFFF

    def __init__(self) -> None:
        path = ctypes.util.find_library("ApplicationServices") or ctypes.util.find_library(
            "CoreGraphics"
        )
        if not path:
            raise IdleReadError("CoreGraphics/ApplicationServices framework not found.")
        self._cg = ctypes.cdll.LoadLibrary(path)
        self._cg.CGEventSourceSecondsSinceLastEventType.argtypes = [
            ctypes.c_int32,
            ctypes.c_uint32,
        ]
        self._cg.CGEventSourceSecondsSinceLastEventType.restype = ctypes.c_double

    def get_idle_ms(self) -> int:
        seconds = self._cg.CGEventSourceSecondsSinceLastEventType(
            self._K_CG_EVENT_SOURCE_STATE_COMBINED_SESSION,
            self._K_CG_ANY_INPUT_EVENT_TYPE,
        )
        return max(0, int(seconds * 1000.0))


class _LastInputInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_uint),
        ("dwTime", ctypes.c_uint),
    ]


class WindowsIdleMonitor(_BaseIdleMonitor):
    """Windows idle monitor via user32.GetLastInputInfo."""

    name = "windows-user32"

    def __init__(self) -> None:
        if not hasattr(ctypes, "windll"):
            raise IdleReadError("Windows ctypes.windll not available.")
        self._user32 = ctypes.windll.user32
        self._kernel32 = ctypes.windll.kernel32
        self._info = _LastInputInfo()
        self._info.cbSize = ctypes.sizeof(_LastInputInfo)

    def get_idle_ms(self) -> int:
        if not self._user32.GetLastInputInfo(ctypes.byref(self._info)):
            raise IdleReadError("GetLastInputInfo failed.")
        tick_now = int(self._kernel32.GetTickCount())
        return (tick_now - int(self._info.dwTime)) & 0xFFFFFFFF


def create_idle_monitor() -> IdleMonitor:
    """Create the best available low-overhead IdleMonitor for the current OS."""
    errors: list[str] = []

    if sys.platform.startswith("linux"):
        for cls in (X11IdleMonitor, XPrintIdleMonitor):
            try:
                return cls()
            except IdleReadError as exc:
                errors.append(f"{cls.name}: {exc}")
        raise IdleReadError(
            "No supported Linux idle monitor available. "
            "Slactive uses X11 MIT-SCREEN-SAVER (libxss1 / xprintidle). "
            f"Details: {'; '.join(errors)}"
        )

    if sys.platform == "darwin":
        return MacOSIdleMonitor()

    if sys.platform in ("win32", "cygwin"):
        return WindowsIdleMonitor()

    raise IdleReadError(f"Unsupported platform: {sys.platform}")
