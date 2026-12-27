"""Global keyboard shortcut to start a capture, registered with Windows."""

import ctypes
import logging
import sys

from PySide6 import QtCore, QtWidgets

logger = logging.getLogger(__name__)

WM_HOTKEY = 0x0312
_HOTKEY_ID = 0xB0C
_MOD_NOREPEAT = 0x4000
_MAX_FUNCTION_KEY = 24
_MODIFIERS = {
    "ctrl": 0x0001,
    "control": 0x0001,
    "alt": 0x0002,
    "shift": 0x0004,
    "win": 0x0008,
    "meta": 0x0008,
}


def parse_shortcut(shortcut: str) -> tuple[int, int] | None:
    """Parse 'ctrl+alt+s' style text into (modifiers, virtual key).

    Returns None for an empty shortcut (feature disabled). Raises ValueError for
    unknown modifiers or keys, so a typo in the setting fails loudly at startup.
    """
    parts = [part.strip().lower() for part in shortcut.split("+") if part.strip()]
    if not parts:
        return None
    if len(parts) == 1:
        raise ValueError("Shortcut needs at least one modifier, e.g. 'ctrl+alt+s'")
    key = parts[-1]
    modifiers = 0
    for part in parts[:-1]:
        if part not in _MODIFIERS:
            raise ValueError(f"Unknown shortcut modifier: {part}")
        modifiers |= _MODIFIERS[part]
    if len(key) == 1 and key.isalnum():
        virtual_key = ord(key.upper())
    elif (
        key.startswith("f")
        and key[1:].isdigit()
        and (1 <= int(key[1:]) <= _MAX_FUNCTION_KEY)
    ):
        virtual_key = 0x70 + int(key[1:]) - 1
    else:
        raise ValueError(f"Unknown shortcut key: {key}")
    return modifiers, virtual_key


class GlobalShortcut(QtWidgets.QWidget):
    """A hidden window that owns the OS-wide hotkey and re-emits it in Qt."""

    activated = QtCore.Signal()

    def __init__(self, shortcut: str) -> None:
        super().__init__()
        self.setWindowTitle("NormCap shortcut")
        self.hide()
        parsed = parse_shortcut(shortcut)
        if parsed is None:
            raise ValueError("Empty shortcut")
        self._modifiers, self._virtual_key = parsed
        self._registered = False

    def register(self) -> bool:
        """Reserve the hotkey; False if another program already owns it."""
        if sys.platform != "win32":
            return False
        # wintypes only exists on Windows; imported here so the module loads
        # everywhere and the feature can stay Windows-only.
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        user32.RegisterHotKey.argtypes = [
            wintypes.HWND,
            ctypes.c_int,
            wintypes.UINT,
            wintypes.UINT,
        ]
        self._registered = bool(
            user32.RegisterHotKey(
                wintypes.HWND(int(self.winId())),
                _HOTKEY_ID,
                self._modifiers | _MOD_NOREPEAT,
                self._virtual_key,
            )
        )
        if not self._registered:
            logger.warning(
                "Could not register global shortcut; another program may use it."
            )
        return self._registered

    def unregister(self) -> None:
        if sys.platform != "win32":
            return
        from ctypes import wintypes

        if self._registered:
            ctypes.windll.user32.UnregisterHotKey(
                wintypes.HWND(int(self.winId())), _HOTKEY_ID
            )
            self._registered = False

    def nativeEvent(  # noqa: N802
        self,
        event_type: QtCore.QByteArray | bytes | bytearray | memoryview,
        message: int,
        /,
    ) -> object:
        from ctypes import wintypes

        if event_type == b"windows_generic_MSG":
            msg = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
            if msg.message == WM_HOTKEY and msg.wParam == _HOTKEY_ID:
                self.activated.emit()
        return super().nativeEvent(event_type, message)
