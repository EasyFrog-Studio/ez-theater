import os
import subprocess
import sys

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "scripts"))
import run_capped
from run_capped import next_pace


def capped(*args):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "run_capped.py"), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")


def test_a_command_keeps_its_own_result():
    done = capped("--cpu", "5", sys.executable, "-c", "print('made it'); raise SystemExit(7)")
    assert (done.returncode, done.stdout.strip()) == (7, "made it")


BURNERS = """import subprocess, sys
burn = "import time; end = time.time() + 8\\nwhile time.time() < end: pass\\nprint(time.process_time())"
team = [subprocess.Popen([sys.executable, "-c", burn], stdout=subprocess.PIPE, text=True) for _ in range(int(sys.argv[1]))]
print(sum(float(one.communicate()[0]) for one in team))"""


def test_a_busy_machine_slows_the_command_and_lets_it_finish():
    cores = os.cpu_count()
    done = capped("--cpu", "12", "--limit", "1", sys.executable, "-c", BURNERS, str(cores // 6 + 1))
    assert done.returncode == 0 and "gave way" in done.stderr
    share = 100 * float(done.stdout) / (8 * cores)
    assert 0 < share < 9


def test_the_pace_never_drops_to_a_standstill_and_comes_back():
    pace, paces = 40, []
    for busy in [True] * 6 + [False] * 6:
        pace = next_pace(pace, 40, busy)
        paces.append(pace)
    assert paces[0] < 40 and min(paces) == paces[5] == 5 and paces[-1] == 40
    assert next_pace(3, 3, True) == 3


def test_the_command_gives_way_to_what_the_user_is_doing():
    ask = "import ctypes; k = ctypes.windll.kernel32; k.GetCurrentProcess.restype = ctypes.c_void_p; print(k.GetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess())))"
    assert capped("--cpu", "5", sys.executable, "-c", ask).stdout.strip() == str(0x4000)


@pytest.mark.parametrize("lines", [["3", "fail", "3"], ["3", "[N/A]", "3"], ["fail"], ["45\n[N/A]", "[N/A]"]])
def test_a_reading_that_fails_is_told_and_does_not_end_the_command(monkeypatch, capsys, lines):
    answers = iter([*lines, *[lines[-1]] * 9])

    def smi(*_, **__):
        said = next(answers)
        if said == "fail":
            raise subprocess.CalledProcessError(9, "nvidia-smi")
        return subprocess.CompletedProcess([], 0, stdout=said + "\n")
    monkeypatch.setattr(run_capped.subprocess, "run", smi)
    assert [run_capped.gpu_percent(1) for _ in range(3)] == {"3": [3, 1, 3], "f": [1, 1, 1], "4": [45, 1, 1]}[lines[0][0]]
    assert "GPU" in capsys.readouterr().err


def test_a_command_that_does_not_exist_is_named():
    for words in (["no-such-program"], []):
        done = capped("--cpu", "5", *words)
        assert done.returncode == 1 + (not words) and "Traceback" not in done.stderr and (not words or "no-such-program" in done.stderr)


def test_cpu_stays_under_the_cap():
    burn = "import time\nend = time.time() + 3\nwhile time.time() < end: pass\nprint(time.process_time())"
    assert float(capped("--cpu", "1", sys.executable, "-c", burn).stdout) < 1.5


@pytest.mark.parametrize("option, value", [("--limit", "81"), ("--limit", "0"), ("--cpu", "61")])
def test_limits_can_only_be_tightened(option, value):
    done = capped(option, value, sys.executable, "-c", "print('ran')")
    assert done.returncode == 2 and done.stdout == ""


def test_the_limit_for_a_running_game_is_accepted():
    done = capped("--cpu", "5", "--limit", "80", sys.executable, "-c", "print('ran')")
    assert (done.returncode, done.stdout.strip()) == (0, "ran")
