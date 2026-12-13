"""OS-specific locking and standard pipe readiness for local CLI processes."""

import os
import subprocess
import time

CLI_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def lock_file(handle, *, wait: bool = False) -> None:
    """Hold an exclusive lock until the calling context closes the handle."""
    if os.name != "nt":
        import fcntl

        fcntl.flock(handle, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
        return

    import ctypes
    import msvcrt

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    native_handle = ctypes.c_void_p(msvcrt.get_osfhandle(handle.fileno()))
    while not kernel.LockFile(native_handle, 0, 0, 1, 0):
        error = ctypes.get_last_error()
        if error != 33:  # ERROR_LOCK_VIOLATION
            raise ctypes.WinError(error)
        if not wait:
            raise BlockingIOError("File already locked")
        time.sleep(0.1)


def pipe_ready(fd: int, timeout: float) -> bool:
    if os.name != "nt":
        import select

        return bool(select.select([fd], [], [], timeout)[0])

    import ctypes
    import msvcrt

    available = ctypes.c_ulong()
    handle = ctypes.c_void_p(msvcrt.get_osfhandle(fd))
    if not ctypes.windll.kernel32.PeekNamedPipe(handle, None, 0, None, ctypes.byref(available), None):
        return True  # Let read() report EOF or a closed pipe.
    if available.value:
        return True
    time.sleep(min(timeout, 0.04))
    return False
