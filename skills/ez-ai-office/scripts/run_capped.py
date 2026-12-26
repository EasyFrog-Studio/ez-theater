"""Run a command at low priority under a hard Windows CPU cap, and slow it down while the whole machine is too busy.

python run_capped.py [--cpu 40] [--limit 75] <command> [args...]

The cap covers the command and every process it starts, as a share of all cores.
While total CPU or NVIDIA GPU use is over the limit the cap halves every second, down to 5%, so the command goes on
without running into its own timeouts; then the cap grows back. Use --limit 80 while a game is running.
"""
import argparse, ctypes, shutil, subprocess, sys, threading
from ctypes import wintypes as w

LIMIT, GAME_LIMIT, FLOOR = 75, 80, 5
BELOW_NORMAL = 0x4000
k = ctypes.WinDLL("kernel32", use_last_error=True)
k.CreateJobObjectW.restype = w.HANDLE
k.GetCurrentProcess.restype = w.HANDLE
k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]


class CpuRate(ctypes.Structure):
    _fields_ = [("flags", w.DWORD), ("rate", w.DWORD)]


class Extended(ctypes.Structure):
    _fields_ = [("times", ctypes.c_int64 * 2), ("flags", w.DWORD), ("sizes", ctypes.c_size_t * 2), ("active", w.DWORD),
                ("affinity", ctypes.c_size_t), ("priority", w.DWORD), ("scheduling", w.DWORD),
                ("io", ctypes.c_uint64 * 6), ("memory", ctypes.c_size_t * 4)]


def check(ok):
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())


def set_cap(job, percent):
    rate = CpuRate(0x1 | 0x4, percent * 100)
    check(k.SetInformationJobObject(job, 15, ctypes.byref(rate), ctypes.sizeof(rate)))


def next_pace(pace, cap, busy):
    return max(min(FLOOR, cap), pace // 2) if busy else min(cap, pace + max(1, cap // 4))


def cap_this_process(percent):
    job = k.CreateJobObjectW(None, None)
    check(job)
    set_cap(job, percent)
    ext = Extended(flags=0x2000 | 0x20, priority=BELOW_NORMAL)
    check(k.SetInformationJobObject(job, 9, ctypes.byref(ext), ctypes.sizeof(ext)))
    check(k.AssignProcessToJobObject(job, k.GetCurrentProcess()))
    return job


def cpu_times():
    t = [ctypes.c_uint64() for _ in range(3)]
    check(k.GetSystemTimes(*map(ctypes.byref, t)))
    idle, kernel, user = (x.value for x in t)
    return idle, kernel + user


def gpu_percent(last):
    """The busiest GPU that tells its use, or the last known use when none does this time."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        return max(int(v) for v in out.stdout.split() if v.isdigit())
    except (OSError, subprocess.CalledProcessError, ValueError) as why:
        print(f"GPU use could not be read, going on with {last}%: {why}", file=sys.stderr)
        return last


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cpu", type=int, default=40, choices=range(1, 61), metavar="1-60")
    ap.add_argument("--limit", type=int, default=LIMIT, choices=range(1, GAME_LIMIT + 1), metavar=f"1-{GAME_LIMIT}")
    ap.add_argument("command", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    if not a.command:
        ap.error("no command given")
    if not shutil.which("nvidia-smi"):
        sys.exit("nvidia-smi not found: GPU use cannot be watched, so nothing was started")
    job = cap_this_process(a.cpu)
    try:
        child = subprocess.Popen(a.command)
    except OSError as why:
        sys.exit(f"cannot start {a.command[0]}: {why}")
    peak, pace, slowed, gpu, stop = [0, 0], a.cpu, 0, 0, threading.Event()
    threading.Thread(target=lambda: (child.wait(), stop.set()), daemon=True).start()
    last = cpu_times()
    while not stop.wait(1):
        now = cpu_times()
        cpu, gpu = 100 * (1 - (now[0] - last[0]) / max(1, now[1] - last[1])), gpu_percent(gpu)
        last, peak = now, [max(peak[0], cpu), max(peak[1], gpu)]
        busy = max(cpu, gpu) > a.limit
        slowed += busy
        pace = next_pace(pace, a.cpu, busy)
        set_cap(job, pace)
    print(f"[capped at {a.cpu}%] whole-machine peak: CPU {peak[0]:.0f}% GPU {peak[1]}%, gave way for {slowed} s", file=sys.stderr)
    return child.returncode


if __name__ == "__main__":
    sys.exit(main())
