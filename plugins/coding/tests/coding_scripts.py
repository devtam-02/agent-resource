"""What the tests of this plugin share to run a shell or node script: the right bash, and a container.

Not a test module. ``find_bash`` gives the bash the scripts are written for;
``run_contained`` runs a command inside a container (a job object on Windows,
a process group elsewhere), so that a process the command leaves behind is
counted and stopped.
"""

import os
import shutil
import signal
import subprocess
import tempfile
import time
from pathlib import Path

WINDOWS = os.name == "nt"
GRACE = 5.0  # seconds a finished script's children get to end by themselves


def find_bash():
    """The bash the scripts are written for. On Windows that is Git's.

    Not the first ``bash.exe`` of PATH: that can be the WSL launcher in
    System32 (another file system) or the small shell of a C toolkit.
    """
    if not WINDOWS:
        return shutil.which("bash")
    git = shutil.which("git")
    if git:
        for root in Path(git).resolve().parents:
            candidate = root / "bin" / "bash.exe"
            if candidate.is_file():
                return str(candidate)
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        candidate = Path(folder) / "bash.exe"
        if folder and candidate.is_file() and (Path(folder) / "cygpath.exe").is_file():
            return str(candidate)  # an MSYS2 or Cygwin bash
    return None


BASH = find_bash()
NODE = shutil.which("node")
GIT = shutil.which("git")
DOT = shutil.which("dot")


# --- containment ---------------------------------------------------------

if WINDOWS:
    import ctypes
    from ctypes import wintypes

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.CreateJobObjectW.restype = wintypes.HANDLE
    _k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    _k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _k32.QueryInformationJobObject.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p]
    _k32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]
    _k32.OpenProcess.restype = wintypes.HANDLE
    _k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]

    class _Accounting(ctypes.Structure):
        _fields_ = [("user", ctypes.c_longlong), ("kernel", ctypes.c_longlong),
                    ("period_user", ctypes.c_longlong), ("period_kernel", ctypes.c_longlong),
                    ("page_faults", wintypes.DWORD), ("total", wintypes.DWORD),
                    ("active", wintypes.DWORD), ("terminated", wintypes.DWORD)]


class Container:
    """Holds one started process and everything it starts."""

    def __init__(self, process):
        self.process = process
        self.job = None
        if WINDOWS:
            job = _k32.CreateJobObjectW(None, None)
            if job and _k32.AssignProcessToJobObject(job, int(process._handle)):
                self.job = job
            elif job:
                _k32.CloseHandle(job)

    def alive(self):
        """How many processes of the container still run (the POSIX side knows only 0 or 1)."""
        if WINDOWS:
            if self.job is None:
                return 0
            info = _Accounting()
            ok = _k32.QueryInformationJobObject(self.job, 1, ctypes.byref(info), ctypes.sizeof(info), None)
            return int(info.active) if ok else 0
        try:
            os.killpg(self.process.pid, 0)
        except (ProcessLookupError, PermissionError):
            return 0
        return 1

    def stop(self):
        if WINDOWS:
            if self.job is not None:
                _k32.TerminateJobObject(self.job, 1)
            elif self.process.poll() is None:
                self.process.kill()
            return
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(self.process.pid, sig)
            except (ProcessLookupError, PermissionError):
                return
            if self._wait_empty(2.0):
                return

    def _wait_empty(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if not self.alive():
                return True
            time.sleep(0.1)
        return not self.alive()

    def close(self):
        if WINDOWS and self.job is not None:
            _k32.CloseHandle(self.job)
            self.job = None


def run_contained(command, cwd=None, timeout=300, env=None):
    """Run ``command`` to its end. Returns ``(exit code, output, processes left behind)``.

    Whatever the command left running is stopped before this returns. The exit
    code is ``None`` when the command ran past ``timeout``.
    """
    # Output goes to a file, not a pipe: a process left behind keeps a pipe open,
    # and reading it would wait for that process instead of catching it.
    with tempfile.TemporaryFile() as sink:
        process = subprocess.Popen(
            command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
            stdout=sink, stderr=subprocess.STDOUT,
            start_new_session=not WINDOWS)
        box = Container(process)
        try:
            left = 0
            try:
                code = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                code = None
                box.stop()
                process.kill()
                process.wait()
            else:
                if not box._wait_empty(GRACE):
                    left = box.alive()
                    box.stop()
                    box._wait_empty(GRACE)
        finally:
            box.close()
        sink.seek(0)
        return code, sink.read().decode("utf-8", "replace"), left


def process_runs(pid):
    if WINDOWS:
        handle = _k32.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if not handle:
            return False
        try:
            return _k32.WaitForSingleObject(handle, 0) != 0  # 0: it has ended
        finally:
            _k32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True
