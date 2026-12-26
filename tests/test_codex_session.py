"""Codex keeps one file per thread: session_meta first, then what each finished item was, when it began and when it ended."""
import json

import pytest

from conftest import data_in, row, stamp, tool
from test_office import codex, delegate  # noqa: F401

LOOK, CHANGE, CHECK = "摸清狀況", "動手修改", "測試驗證"
EPOCH_MS = 1796515200000
LEAD = "019f0000-0000-7000-8000-00000000aaaa"


def line(second, kind, /, **payload):
    return {"timestamp": stamp(second), "type": kind, "payload": payload}


def context(thread, model):
    return line(0, "turn_context", turn_id=f"turn of {thread}", model=model)


def item(second, kind, took=0, /, **given):
    return line(second + took, "event_msg", type="item_completed", item={"type": kind, "id": f"{kind}-{second}-{given.get('tool', '')}", **given},
                started_at_ms=EPOCH_MS + second * 1000, completed_at_ms=EPOCH_MS + (second + took) * 1000)


def command(second, text, took=0, code=0):
    return item(second, "CommandExecution", took, command=["pwsh.exe", "-Command", text], cwd="D:\\x", source="unified_exec_startup",
                status="failed" if code else "completed", aggregated_output="", exit_code=code)


def change(second, status="completed", **files):
    return item(second, "FileChange", changes={name.replace("__", "."): told for name, told in files.items()}, status=status, stdout="", stderr="")


def edited(diff):
    return {"type": "update", "unified_diff": diff, "move_path": None}


def added(text):
    return {"type": "add", "content": text}


def tokens(second, response, given, cached, made):
    usage = {"input_tokens": given, "cached_input_tokens": cached, "cache_write_input_tokens": 0, "output_tokens": made, "reasoning_output_tokens": 0, "total_tokens": given + made}
    return line(second, "token_usage_record", response_id=response, usage=usage)


@pytest.fixture
def codex_session(tmp_path, monkeypatch):
    """Write a thread where Codex would; the home folder of the test is an empty one."""
    home = tmp_path / "home"
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(home))

    def write(*rows, thread=LEAD, root=None, source="user", cwd=tmp_path, model="gpt-6.2-sol", day="2026/12/06", folder="sessions"):
        file = home / ".codex" / folder / day / f"rollout-2026-12-06T00-00-00-{thread}.jsonl"
        file.parent.mkdir(parents=True, exist_ok=True)
        head = [line(0, "session_meta", id=thread, session_id=root or thread, cwd=str(cwd), thread_source=source), context(thread, model)]
        file.write_text("".join(json.dumps(one) + "\n" for one in [*head, *rows]), encoding="utf-8")
        return file
    return write


def deeds(data):
    return [(*data["actions"][e[6]], e[3]) for e in data["events"]]


def test_a_codex_thread_is_replayed_with_its_true_numbers(codex_session, build, page_of):
    path = codex_session(
        command(1, "Get-Content a.md", took=2), change(5, a__py=edited("@@ -1 +1,2 @@\n x\n-a\n+b\n+c\n"), b__md=added("1\n2\n3\n")),
        command(9, "python -m pytest -q", took=30, code=1), tokens(40, "r1", 100, 80, 7), tokens(41, "r2", 10, 0, 3))
    data = data_in(page_of(build(path)))
    assert deeds(data) == [("查看檔案內容", LOOK, "shell"), ("修改程式", CHANGE, "py"), ("撰寫文件", CHANGE, "md"), ("執行測試", CHECK, "python")]
    assert [(e[5], e[8], e[4], e[7]) for e in data["events"]] == [(0, 2, 0, 0), (4, 0, 2, 0), (4, 0, 3, 0), (8, 30, 0, 1)]
    assert (sum(n for _, n in data["tokens"]), data["realSeconds"], data["subagents"]) == (120, 40, 0)
    assert (data["actors"][0]["model"], data["leader"]) == ("codex", "Codex")


def test_helpers_of_a_codex_thread_come_along_and_others_stay_out(codex_session, build, page_of):
    path = codex_session(item(1, "SubAgentActivity", kind="started"), command(50, "git push"), tokens(51, "r1", 10, 0, 1))
    codex_session(command(5, "ls"), tokens(9, "r2", 20, 0, 2), thread=LEAD[:-1] + "b", root=LEAD, source="subagent", model="gpt-6-luna")
    codex_session(command(7, "ls"), command(8, "ls"), thread=LEAD[:-1] + "c", root=LEAD, source="subagent", day="2026/12/07")
    codex_session(command(6, "ls"), thread=LEAD[:-1] + "d", root=LEAD, source="guardian_review", model="codex-auto-review")
    codex_session(command(6, "ls"), thread=LEAD[:-1] + "e")
    data = data_in(page_of(build(path)))
    assert [(a["role"], a["model"], a.get("modelLabel"), a["born"]) for a in data["actors"]] == [
        ("lead", "codex", "GPT-6.2 Sol", 0), ("agent", "gpt", "GPT-6 Luna", 4), ("agent", "codex", "GPT-6.2 Sol", 6)]
    assert [e[1] for e in data["events"]] == [0, 1, 2, 2, 0]
    assert (data["subagents"], sum(n for _, n in data["tokens"])) == (2, 33)


@pytest.mark.parametrize("folder", ["sessions", "archived_sessions"])
def test_a_codex_thread_is_found_by_its_id(codex_session, build, page_of, folder):
    codex_session(command(1, "ls"), command(2, "ls"), folder=folder)
    codex_session(command(1, "ls"), thread=LEAD[:-1] + "e")
    assert [len(data_in(page_of(build(given)))["events"]) for given in (LEAD, LEAD, LEAD[:-1] + "e")] == [2, 2, 1]


def test_an_id_no_program_knows_is_refused(codex_session, build, tmp_path):
    codex_session(command(1, "ls"))
    for wrong in (LEAD[-4:], LEAD[:-1] + "f"):
        done = build(wrong)
        assert done.returncode == 1 and "not found" in done.stderr
    assert not (tmp_path / "ez-theater-output").exists()


@pytest.mark.parametrize("given, kind, deed", [
    (item(1, "SubAgentActivity", kind="started"), "agent", "請同事幫忙"),
    (item(1, "SubAgentActivity", kind="interacted"), "other", "聯絡同事"),
    (item(1, "SubAgentActivity", kind="interrupted"), "other", "停止任務"),
    (item(1, "Extension", kind="web.search", action={"type": "search"}), "web", "搜尋網路"),
    (item(1, "Extension", kind="web.search", action={"type": "openPage"}), "web", "閱讀網頁"),
    (item(1, "Extension", kind="web.search", action={"type": "findInPage"}), "web", "閱讀網頁"),
    (item(1, "Extension", kind="clock.sleep", durationMs=5), "other", "等待結果"),
    (item(1, "CollabAgentToolCall", tool="wait", status="completed"), "other", "等待結果"),
    (item(1, "ImageView", path="D:\\x\\a.png"), "read", "讀取檔案"),
    (item(1, "McpToolCall", server="crm", tool="find", status="failed"), "mcp", "呼叫外部系統"),
    (item(1, "McpToolCall", server="crm", tool="search", status="completed"), "mcp", "呼叫外部系統"),
    (item(1, "McpToolCall", server="crm", tool="wait", status="completed"), "mcp", "呼叫外部系統"),
    (item(1, "SomethingNew"), "other", "內部作業"),
    (change(1, a__py={"type": "delete", "content": "x"}), "run", "整理檔案"),
])
def test_what_codex_did_is_told_by_what_it_does(codex_session, build, page_of, given, kind, deed):
    data = data_in(page_of(build(codex_session(given))))
    assert [(data["kinds"][e[2]], data["actions"][e[6]][0]) for e in data["events"]] == [(kind, deed)]


@pytest.mark.parametrize("text, kind", [("Get-Content a.md", "read"), ("rg -n x src", "read"), ("ls", "read"), ("python a.py", "run"), ("git status", "run"), ("rg x; git push", "run")])
def test_a_command_that_reads_files_is_reading_since_codex_has_no_other_way(codex_session, build, page_of, text, kind):
    data = data_in(page_of(build(codex_session(command(1, text)))))
    assert [data["kinds"][e[2]] for e in data["events"]] == [kind]


def test_what_was_only_said_or_thought_is_no_step(codex_session, build, page_of):
    talk = [item(n, kind, content=[]) for n, kind in enumerate(("UserMessage", "Reasoning", "AgentMessage", "Plan", "ContextCompaction"), 1)]
    path = codex_session(*talk, item(8, "SubAgentActivity", kind="completed"), command(9, "ls"))
    assert len(data_in(page_of(build(path)))["events"]) == 1


def test_a_change_that_failed_adds_no_lines(codex_session, build, page_of):
    path = codex_session(change(1, "failed", a__py=added("1\n2\n")), change(2, a__py=added("1\n")))
    assert [(e[4], e[7]) for e in data_in(page_of(build(path)))["events"]] == [(0, 1), (1, 0)]


@pytest.mark.parametrize("status, failed", [("completed", 0), ("failed", 1), ("declined", 1)])
def test_only_what_was_really_done_counts_as_done(codex_session, build, page_of, status, failed):
    push = command(1, "git push")
    push["payload"]["item"]["status"] = status
    path = codex_session(push, change(2, status, a__py=added("1\n")))
    assert [(e[7], e[4]) for e in data_in(page_of(build(path)))["events"]] == [(failed, 0), (failed, 1 - failed)]


def test_a_forked_helper_keeps_its_own_model(codex_session, build, page_of):
    turns = [context(LEAD, "gpt-6.2-sol"), context(LEAD + " again", "gpt-6.2-sol")]
    path = codex_session(turns[1], command(1, "ls"))
    codex_session(*turns, command(5, "ls"), thread=LEAD[:-1] + "b", root=LEAD, source="subagent", model="gpt-6-luna")
    assert [a.get("modelLabel") for a in data_in(page_of(build(path)))["actors"]] == ["GPT-6.2 Sol", "GPT-6 Luna"]


def test_a_helper_stopped_before_it_began_does_not_spoil_the_replay(codex_session, build, page_of):
    path = codex_session(command(1, "ls"))
    codex_session(line(1, "response_item", type="function_call", name="wait", call_id="c"), thread=LEAD[:-1] + "b", root=LEAD, source="subagent")
    data = data_in(page_of(build(path)))
    assert (len(data["events"]), data["subagents"]) == (1, 0)


def test_what_a_fork_copied_counts_once(codex_session, build, page_of):
    first, spent = command(1, "ls"), tokens(2, "r1", 10, 0, 1)
    path = codex_session(first, spent)
    codex_session(first, spent, command(5, "ls"), thread=LEAD[:-1] + "b", root=LEAD, source="subagent")
    data = data_in(page_of(build(path)))
    assert (len(data["events"]), sum(n for _, n in data["tokens"])) == (2, 11)


@pytest.mark.parametrize("rows, message", [
    ([], "no tool calls"),
    ([line(1, "response_item", type="function_call", name="shell", arguments="PRIVATE", call_id="c")], "older version of Codex"),
    ([line(1, "event_msg", type="item_completed", item={"type": "PRIVATE", "id": "i"})], "cannot be read"),
    ([line(1, "event_msg", type="item_completed", item=["PRIVATE"], started_at_ms=0, completed_at_ms=0)], "cannot be read"),
])
def test_codex_threads_that_cannot_be_replayed_are_refused(codex_session, build, tmp_path, rows, message):
    done = build(codex_session(*rows))
    assert done.returncode == 1 and message in done.stderr and "PRIVATE" not in done.stderr
    assert not (tmp_path / "ez-theater-output").exists()


def test_a_codex_thread_is_not_sent_more_workers(codex_session, codex, tmp_path):
    path, kept = codex_session(command(1, "ls")), codex()
    before = sorted(tmp_path.joinpath("home").rglob("*"))
    done = delegate(path, "do it")
    assert done.returncode == 1 and b"its own helpers" in done.stderr
    assert not kept.exists() and sorted(tmp_path.joinpath("home").rglob("*")) == before


@pytest.mark.parametrize("style", ["hacker", "house", "room"])
def test_nothing_private_of_codex_reaches_the_page(codex_session, build, page_of, style):
    secret = "ZQSECRET"
    path = codex_session(
        command(1, f"{secret}=1 ./{secret}.sh"), change(2, **{f"C:/{secret}/{secret}.{secret}": added(secret)}),
        item(3, "McpToolCall", server=secret, tool=secret, arguments={"q": secret}, status="completed"),
        item(4, "Extension", kind=secret, query=secret), item(5, "AgentMessage", content=[{"type": "text", "text": secret}]),
        line(6, "response_item", type="message", content=secret), cwd=f"D:/{secret}", model=f"gpt-{secret}")
    assert secret.lower() not in page_of(build(path, "--style", style)).read_text(encoding="utf-8").lower()


NAMES = {"hacker": "主管", "house": "店長", "room": "店長"}


@pytest.mark.parametrize("style", NAMES)
@pytest.mark.parametrize("program, model", [("Codex", "gpt-6.2-sol"), ("Codex", "gpt-unknown"), ("Claude", "claude-opus-5-6")])
def test_the_lead_is_named_after_the_program_that_led(session, codex_session, build, page_of, browser, style, program, model):
    if program == "Codex":
        path = codex_session(item(1, "SubAgentActivity", kind="started"), command(30, "ls"), model=model)
        codex_session(command(5, "ls"), thread=LEAD[:-1] + "b", root=LEAD, source="subagent")
    else:
        path = session([row(0, model, tool("Agent"))], [row(1, "gpt-6.2-sol", tool("Read"))])
    tab = browser.new_page()
    tab.goto(page_of(build(path, "--style", style)).as_uri())
    assert tab.evaluate("ACTORS[0].name") == f"{program} {NAMES[style]}"
    tab.close()
