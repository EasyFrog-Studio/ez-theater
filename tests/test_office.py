import json
import os
import re
import subprocess
import sys
import time

import pytest

from conftest import OFFICE, data_in, row, tool

OPUS, SONNET, HAIKU = "claude-opus-5-6", "claude-sonnet-5-6", "claude-haiku-5-5"


def calls_by_kind(data):
    return {k: n for i, k in enumerate(data["kinds"]) if (n := sum(e[2] == i for e in data["events"]))}


def test_every_real_call_model_token_and_line_is_counted(session, build, page_of):
    main = [row(0, OPUS, tool("Read", file_path="a/b.py")),
            row(5, OPUS, tool("Agent", prompt="x"), tool("mcp__crm__find")),
            row(9, OPUS, tool("Edit", file_path="b.ts", old_string="a", new_string="a\nb\nc"))]
    subs = [[row(6, HAIKU, tool("Bash", command="cd x && git status")), row(7, HAIKU, tool("WebSearch", query="q"))],
            [row(7, SONNET, tool("Write", file_path="n.md", content="1\n2"))]]
    data = data_in(page_of(build(session(main, *subs))))
    assert calls_by_kind(data) == {"read": 1, "write": 2, "run": 1, "web": 1, "agent": 1, "mcp": 1}
    assert [(a["role"], a["model"]) for a in data["actors"]] == [("lead", "opus"), ("agent", "haiku"), ("agent", "sonnet")]
    assert data["subagents"] == 2
    assert sum(n for _, n in data["tokens"]) == 60
    assert sorted((e[3], e[4]) for e in data["events"]) == [("", 0), ("", 0), ("", 0), ("git", 0), ("md", 2), ("py", 0), ("ts", 2)]
    assert data["realSeconds"] == 9


STYLES = ("hacker", "house", "room")


def test_every_style_holds_the_same_true_numbers(session, build, page_of):
    main = [row(0, OPUS, tool("Read", file_path="a.py")), row(3, OPUS, tool("Agent")), row(90, OPUS, tool("Bash", command="pytest", error=True))]
    path = session(main, [row(5, HAIKU, tool("Write", file_path="b.md", content="1\n2"))])
    shows = [data_in(page_of(build(path, "--name", "夜鴿", "--style", style))) for style in STYLES]
    assert shows[0] == shows[1] == shows[2]
    told = shows[0]
    assert (len(told["events"]), told["subagents"], sum(n for _, n in told["tokens"]), told["realSeconds"]) == (4, 1, 40, 90)
    assert (sum(e[4] for e in told["events"]), sum(e[7] for e in told["events"])) == (2, 1)


def test_the_hacker_style_is_used_when_none_is_named(session, build, page_of):
    path = session([row(0, OPUS, tool("Read"))])
    plain, named, cosy = [page_of(build(path, "--name", "夜鴿", *more)).read_bytes() for more in ([], ["--style", "hacker"], ["--style", "house"])]
    assert plain == named != cosy


@pytest.mark.parametrize("more, message", [(["--style", "pirate"], "pirate"), (["--style", "room", "--light", "noon"], "noon"),
                                           (["--light", "night"], "--light")])
def test_a_style_or_light_that_does_not_exist_is_refused(session, build, tmp_path, more, message):
    done = build(session([row(0, OPUS, tool("Read"))]), *more)
    assert done.returncode == 2 and message in done.stderr
    assert not (tmp_path / "ez-theater-output").exists()


def test_without_sub_agents_each_tool_kind_gets_a_specialist(session, build, page_of):
    main = [row(i, SONNET, tool("PowerShell", command="ls")) for i in range(3)] + [row(4, SONNET, tool("Grep", pattern="x"))]
    data = data_in(page_of(build(session(main))))
    assert [(a["role"], a.get("kind")) for a in data["actors"]] == [("lead", None), ("tool", 0), ("tool", 2)]
    assert [sum(e[1] == i for e in data["events"]) for i in range(3)] == [0, 1, 3]
    assert data["subagents"] == 0


def test_calls_and_tokens_copied_into_a_sub_agent_file_count_once(session, build, page_of):
    first = row(0, OPUS, tool("Read", file_path="a.py"))
    data = data_in(page_of(build(session([first, row(2, OPUS, tool("Agent"))], [first, row(3, OPUS, tool("Bash", command="node x"))]))))
    assert calls_by_kind(data) == {"read": 1, "run": 1, "agent": 1}
    assert sum(n for _, n in data["tokens"]) == 30


def test_a_message_split_over_lines_counts_its_tokens_once(session, build, page_of):
    lines = [row(0, OPUS, tool("Read"), msg="m"), row(1, OPUS, {**tool("Glob"), "id": "second"}, msg="m")]
    data = data_in(page_of(build(session(lines))))
    assert (len(data["events"]), sum(n for _, n in data["tokens"])) == (2, 10)


@pytest.mark.parametrize("calls, seconds", [(1, 8), (50, 20), (900, 45)])
def test_small_sessions_play_shorter(session, build, page_of, calls, seconds):
    data = data_in(page_of(build(session([row(i, OPUS, tool("Read")) for i in range(calls)]))))
    assert data["workSeconds"] == seconds
    assert max(e[0] for e in data["events"]) <= seconds


LOOK, CHANGE, CHECK, DELIVER = "摸清狀況", "動手修改", "測試驗證", "提交成果"


def deeds(page):
    data = data_in(page)
    return [(*data["actions"][e[6]], e[3]) for e in data["events"]]


@pytest.mark.parametrize("command, deed, phase, word", [
    ("cd app && python -m pytest -q | tail -3", "執行測試", CHECK, "python"),
    ("npm install && npm test", "執行測試", CHECK, "npm"),
    ("uv run pytest", "執行測試", CHECK, "pytest"),
    ("(X=1 .venv/Scripts/python.exe -m pytest)", "執行測試", CHECK, "python"),
    ("node --test src/", "執行測試", CHECK, "node"),
    ("python tools/test_api.py", "執行測試", CHECK, "python"),
    ("python tools/make_test_data.py", "執行腳本", None, "python"),
    ("python tools/latest.py", "執行腳本", None, "python"),
    ("node -e 'pytest()'", "執行臨時程式", None, "node"),
    ("python - x <<'EOF'\nprint(1)\nEOF", "執行臨時程式", None, "python"),
    ("python -m pip install pytest", "安裝套件", None, "python"),
    ("npx playwright install", "安裝套件", None, "npx"),
    ("npm run build", "建置專案", CHECK, "npm"),
    ("uv run ruff check .", "檢查程式品質", CHECK, "shell"),
    ("docker ps", "操作容器", None, "docker"),
    ("git add . && git commit -m 'run pytest; git push'", "提交版本", DELIVER, "git"),
    ("git add -A && git -C ../b -c a.b=c commit -m x && git status", "提交版本", DELIVER, "git"),
    ("git push origin main", "推送版本", DELIVER, "git"),
    ("try { git push } catch { exit 1 }", "推送版本", DELIVER, "git"),
    ("gh pr create --fill", "發出合併請求", DELIVER, "gh"),
    ("ls && git diff --stat", "比對改動", CHECK, "git"),
    ("git --no-pager log -5", "查看版本紀錄", LOOK, "git"),
    ("git show HEAD:a.py", "查看版本紀錄", LOOK, "git"),
    ("git branch -D old", "整理版本", None, "git"),
    ("grep -rn pytest docs", "搜尋內容", LOOK, "grep"),
    ("cat a.py 2>/dev/null | head", "查看檔案內容", LOOK, "cat"),
    ("sed -n 1p a -input", "查看檔案內容", LOOK, "sed"),
    ("sed -i s/a/b/ x.py", "批次修改檔案", CHANGE, "sed"),
    ("cat > a.py <<'EOF'\ngit push\npytest\nEOF\n", "寫入檔案", CHANGE, "cat"),
    ("ls x || echo missing >&2", "盤點檔案", LOOK, "ls"),
    ("find . -name a -delete", "整理檔案", None, "find"),
    ("for f in *; do node $f; done", "執行腳本", None, "node"),
    ("A=1 B=2 ./deploy", "執行指令", None, "shell"),
])
def test_a_command_is_told_by_what_it_does(session, build, page_of, command, deed, phase, word):
    assert deeds(page_of(build(session([row(0, OPUS, tool("Bash", command=command))])))) == [(deed, phase, word)]


@pytest.mark.parametrize("command", [
    "ls # later; git push",
    "ls\n# don't deploy\necho 'a; git push'",
    'ls; echo "say \\"hi; git push\\""',
    'ls; echo "say `"hi; git push`""',
    'ls; cat <<"END-X" | wc\ngit push\nEND-X',
    "ls; $t = @'\ndon't; git push\n'@",
    'ls; $t = @"\nsay "; git push\n"@',
])
def test_text_inside_a_command_is_not_taken_for_a_command(session, build, page_of, command):
    [(deed, _, _)] = deeds(page_of(build(session([row(0, OPUS, tool("PowerShell", command=command))]))))
    assert deed in ("盤點檔案", "查看檔案內容")


def test_a_huge_command_is_read_quickly(session, build, page_of):
    path = session([row(0, OPUS, tool("Bash", command="cat << name;\n" * 9000 + "node test" + "-test" * 9000))])
    began = time.monotonic()
    page_of(build(path))
    assert time.monotonic() - began < 3


@pytest.mark.parametrize("call, deed, phase", [
    (tool("Read", file_path="src/app.py"), "讀取程式", LOOK),
    (tool("Edit", file_path="C:\\x\\tests\\a.py"), "修改測試", CHANGE),
    (tool("Write", file_path="web/a.test.ts"), "撰寫測試", CHANGE),
    (tool("Read", file_path="D:/test/latest.py"), "讀取程式", LOOK),
    (tool("Read", file_path="tests/openapi.spec.json"), "讀取設定", LOOK),
    (tool("Write", file_path="docs/product-spec.md"), "撰寫文件", CHANGE),
    (tool("Read", file_path="secret.xyz"), "讀取檔案", LOOK),
    (tool("Grep", pattern="x"), "搜尋內容", LOOK),
    (tool("WebSearch", query="x"), "搜尋網路", LOOK),
    (tool("Skill", skill="code-review"), "審查程式", CHECK),
    (tool("Skill", skill="acme-merger"), "使用技能", None),
    (tool("mcp__crm__find"), "呼叫外部系統", None),
    (tool("AskUserQuestion"), "詢問使用者", None),
    (tool("SomethingNew"), "內部作業", None),
])
def test_a_tool_call_is_told_by_what_it_does(session, build, page_of, call, deed, phase):
    assert [d[:2] for d in deeds(page_of(build(session([row(0, OPUS, call)]))))] == [(deed, phase)]


def test_failed_calls_are_marked(session, build, page_of):
    calls = [row(0, OPUS, tool("Bash", command="pytest", error=True)), row(5, OPUS, tool("Bash", command="pytest"))]
    assert [e[7] for e in data_in(page_of(build(session(calls))))["events"]] == [1, 0]


@pytest.mark.parametrize("style", STYLES)
def test_nothing_private_reaches_the_page(session, build, page_of, style):
    secret = "ZQSECRET"
    main = [row(0, OPUS, tool("Bash", command=f"{secret}=1 ./{secret}.sh; curl https://{secret}.com", description=secret),
                tool("Read", file_path=f"C:/{secret}/{secret}.{secret}"), tool(f"mcp__{secret}__get", q=secret)),
            row(1, OPUS, tool("Agent", description=secret, prompt=secret, subagent_type=secret), tool(secret)),
            {"type": "user", "timestamp": "2026-12-06T00:00:02.000Z", "cwd": secret, "message": {"role": "user", "content": secret}}]
    page = page_of(build(session(main, [row(2, f"claude-{secret}", tool("Write", file_path=f"{secret}.py", content=secret))], name=secret), "--style", style))
    assert secret.lower() not in page.read_text(encoding="utf-8").lower()
    assert secret not in str(page.name)


def lines_shown(page):
    return sum(e[4] for e in data_in(page)["events"])


@pytest.mark.parametrize("calls, added", [
    ([tool("Edit", file_path="a.py", old_string="a\nb\nc", new_string="a\nB\nc\nd")], 2),
    ([tool("Edit", file_path="a.py", old_string="a", new_string="b", replace_all=True, patch=[" x", "-a", "+b", "-a", "+b"])], 2),
    ([tool("Edit", file_path="a.py", old_string="a", new_string="1\n2\n3", error=True)], 0),
    ([tool("Write", file_path="a.py", content="1\n2\n3")], 3),
    ([tool("Write", file_path="a.py", content="1\n2\n3", patch=[" 1", "+2", " 3"])], 1),
    ([tool("NotebookEdit", notebook_path="a.ipynb", new_source="1\n2")], 2),
    ([tool("Write", file_path="a.py", content="1"), tool("Edit", file_path="b.py", old_string="x\ny", new_string="x\nz")], 2),
], ids=["context lines", "replace all", "failed", "new file", "rewritten file", "notebook", "side by side"])
def test_only_lines_really_added_are_counted(session, build, page_of, calls, added):
    assert lines_shown(page_of(build(session([row(0, OPUS, *calls)])))) == added


def test_a_write_without_a_result_yet_adds_no_lines(session, build, page_of):
    path = session([row(0, OPUS, tool("Write", file_path="a.py", content="1\n2"))])
    path.write_text(path.read_text(encoding="utf-8").splitlines(keepends=True)[0], encoding="utf-8")
    assert lines_shown(page_of(build(path))) == 0


def test_long_pauses_are_cut_and_the_rest_keeps_its_pace(session, build, page_of):
    data = data_in(page_of(build(session([row(t, OPUS, tool("Read")) for t in (0, 2, 3602, 3604)]))))
    assert [e[0] for e in data["events"]] == [0, 2, 6, 8]
    assert [e[5] for e in data["events"]] == [0, 2, 3602, 3604]


def test_work_done_only_by_sub_agents_stays_theirs(session, build, page_of):
    data = data_in(page_of(build(session([], [row(5, HAIKU, tool("Read"))], [row(6, OPUS, tool("Bash", command="ls"))]))))
    assert [a["role"] for a in data["actors"]] == ["lead", "agent", "agent"]
    assert [(e[1], e[3]) for e in data["events"]] == [(1, ""), (2, "ls")]


def test_a_folder_that_takes_no_files_and_a_very_long_name(session, build, page_of, tmp_path):
    path = session([row(0, "opus", tool("Read", file_path="a.py"))])
    assert page_of(build(path, "--name", "長" * 300)).exists()
    folder = tmp_path / "ez-theater-output"
    for one in folder.iterdir():
        one.unlink()
    folder.rmdir()
    folder.write_text("in the way", encoding="utf-8")
    done = build(path)
    assert done.returncode == 1 and "Traceback" not in done.stderr and "ez-theater-output" in done.stderr


def test_a_page_without_a_name_is_called_after_its_style(session, build, page_of):
    path = session([row(0, OPUS, tool("Read"))])
    given = page_of(build(path, "--name", "</script>紫:羽"))
    assert data_in(given)["name"] == "</script>紫:羽"
    assert re.fullmatch(r"\d{8}---script-紫-羽\.html", given.name)
    for style, title in {"hacker": "AI-工作現場", "house": "貓咪的共享辦公室", "room": "貓店長的陽光客廳"}.items():
        nameless = page_of(build(path, "--style", style))
        assert re.fullmatch(rf"\d{{8}}-{title}\.html", nameless.name) and data_in(nameless)["name"] == ""


def test_running_again_keeps_the_first_page(session, build, page_of):
    path = session([row(0, OPUS, tool("Read"))])
    first = page_of(build(path, "--name", "夜鴿"))
    before = first.read_bytes()
    second = page_of(build(path, "--name", "夜鴿"))
    assert second != first and second.name.endswith("夜鴿-2.html")
    assert first.read_bytes() == before == second.read_bytes()
    assert sorted(p.name for p in first.parent.iterdir()) == sorted([first.name, second.name])
    assert first.parent.name == "ez-theater-output"


def test_a_line_still_being_written_is_left_out(session, build, page_of):
    path = session([row(0, OPUS, tool("Read"))], [])
    with path.open("a", encoding="utf-8") as f:
        f.write('{"type": "assist')
    data = data_in(page_of(build(path)))
    assert (len(data["events"]), data["subagents"]) == (1, 0)


@pytest.mark.parametrize("make, message", [
    (lambda s: s([row(0, OPUS)]), "no tool calls"),
    (lambda s: "no-such-session", "not found"),
])
def test_unusable_sessions_are_refused(session, build, tmp_path, make, message):
    done = build(make(session))
    assert done.returncode == 1 and message in done.stderr
    assert not (tmp_path / "ez-theater-output").exists()


def test_a_damaged_line_is_reported_by_place_not_content(session, build, tmp_path):
    path = session([row(0, OPUS, tool("Read"))])
    path.write_text('{"broken PRIVATE\n' + path.read_text(encoding="utf-8"), encoding="utf-8")
    done = build(path)
    assert done.returncode == 1 and "s1.jsonl:1" in done.stderr and "PRIVATE" not in done.stderr
    assert not (tmp_path / "ez-theater-output").exists()


def test_how_long_each_call_took_comes_from_its_result(session, build, page_of):
    main = [row(0, OPUS, tool("Agent")), row(10, OPUS, tool("Bash", command="pytest", took=48)), row(100, OPUS, tool("Read"))]
    path = session(main, [row(5, SONNET, tool("Write", file_path="a.md", content="1", took=3))])
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps({**row(130, OPUS, tool("Bash", command="ls")), "type": "assistant"}) + "\n")
    data = data_in(page_of(build(path)))
    assert [(e[5], e[8]) for e in data["events"]] == [(0, 0), (5, 3), (10, 48), (100, 0), (130, None)]


def test_newcomers_carry_the_second_they_began(session, build, page_of):
    lead = [row(0, OPUS, tool("Agent"), tool("Agent")), row(300, OPUS, tool("Read"))]
    assert [a["born"] for a in data_in(page_of(build(session(lead, [row(7, SONNET, tool("Read"))], [row(65, HAIKU, tool("Read"))]))))["actors"]] == [0, 7, 65]


@pytest.mark.parametrize("more, work", [([], "code"), (["--work", "video"], "video"), (["--style", "house", "--work", "slides"], "slides"), (["--style", "hacker", "--work", "data"], "data")])
def test_the_kind_of_task_on_the_big_screen_is_the_one_asked_for(session, build, page_of, more, work):
    assert data_in(page_of(build(session([row(0, OPUS, tool("Read"))]), *more)))["work"] == work


@pytest.mark.parametrize("more, message", [(["--style", "house", "--work", "rocket"], "rocket"), (["--work", "rocket"], "rocket"), (["--style", "room", "--work", "video"], "--work needs --style hacker or house")])
def test_a_kind_of_task_that_cannot_be_shown_is_refused(session, build, tmp_path, more, message):
    done = build(session([row(0, OPUS, tool("Read"))]), *more)
    assert done.returncode == 2 and message in done.stderr and not (tmp_path / "ez-theater-output").exists()


@pytest.mark.parametrize("name, deed", [("a.srt", "撰寫字幕"), ("b.VTT", "撰寫字幕")])
def test_subtitles_are_named(session, build, page_of, name, deed):
    assert data_in(page_of(build(session([row(0, OPUS, tool("Write", file_path=name, content="1"))]))))["actions"] == [[deed, "動手修改"]]


@pytest.mark.parametrize("odd", ["\n", "   \n", "[]\n", "7\n", "null\n", '"text"\n', '{"type": "user"}\n', '{"type": "user", "message": {"role": "user"}}\n', '{"type": "user", "message": {"role": "user", "content": null}}\n'])
@pytest.mark.parametrize("place", ["first", "last"])
def test_a_line_that_tells_nothing_is_passed_over(session, build, page_of, odd, place):
    path = session([row(0, OPUS, tool("Read")), row(9, OPUS, tool("Bash"))])
    text = path.read_text(encoding="utf-8")
    path.write_text(odd + text if place == "first" else text + odd, encoding="utf-8")
    assert len(data_in(page_of(build(path)))["events"]) == 2


def test_a_byte_order_mark_does_not_refuse_a_session(session, build, page_of):
    path = session([row(0, OPUS, tool("Read"))])
    path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
    assert len(data_in(page_of(build(path)))["events"]) == 1


@pytest.mark.parametrize("took, whole", [(300, 340), (0, 40), (7, 47)])
def test_the_real_length_reaches_to_the_last_result(session, build, page_of, took, whole):
    path = session([row(0, OPUS, tool("Read", took=2)), row(40, OPUS, tool("Bash", took=took))])
    assert data_in(page_of(build(path)))["realSeconds"] == whole


@pytest.mark.parametrize("style", ["hacker", "house", "room"])
def test_mixed_office_models(session, build, page_of, style):
    path = session([row(0, "claude-opus", tool("Agent"))],
                   [row(1, "gpt-6.2-sol", tool("Read"))],
                   [row(2, "gpt-5.4", tool("Bash", error=True))],
                   [row(3, "gpt-private-canary", tool("Read"))])
    page = page_of(build(path, "--style", style))
    show = data_in(page)
    assert [a["model"] for a in show["actors"]] == ["opus", "codex", "gpt", "other"]
    assert show["actors"][1]["modelLabel"] == "GPT-6.2 Sol"
    assert show["events"][2][7] == 1
    assert "private-canary" not in page.read_text(encoding="utf-8")


@pytest.mark.parametrize("failure", [False, True, "startup"])
def test_delegate_and_replay(session, build, page_of, tmp_path, monkeypatch, failure):
    import io
    import shutil

    monkeypatch.syspath_prepend(str(OFFICE / "scripts"))
    import office

    path = session([row(0, "claude-opus", tool("Agent"))], [row(1, "sonnet", tool("Read"))])
    sent = []

    def execute(command, **options):
        sent.append((command, options["input"]))
        if failure == "startup":
            return subprocess.CompletedProcess(command, 1, "", "private-startup")
        records = [{"type": "thread.started", "thread_id": "private-id"}, {"type": "turn.started"}]
        if failure:
            records.append({"type": "turn.failed", "error": {"message": "private-error"}})
        else:
            records.extend([
                {"type": "item.completed", "item": {"type": "agent_message", "text": "private-answer"}},
                {"type": "turn.completed", "usage": {"input_tokens": 30, "cached_input_tokens": 7, "output_tokens": 4}},
            ])
        return subprocess.CompletedProcess(command, int(failure), "\n".join(map(json.dumps, records)), "")

    monkeypatch.setattr(shutil, "which", lambda name: name)
    monkeypatch.setattr(subprocess, "run", execute)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"private-task"), encoding="utf8"))
    monkeypatch.setattr(sys, "argv", ["office.py", str(path), "--delegate", "gpt-6.2-sol"])
    with monkeypatch.context() as context:
        context.setattr(sys, "stdout", io.TextIOWrapper(io.BytesIO(), encoding="utf8", write_through=True))
        if failure:
            with pytest.raises(SystemExit, match="Codex"):
                office.main()
        else:
            office.main()
            assert "private-answer" in sys.stdout.buffer.getvalue().decode()
    monkeypatch.undo()
    assert len(sent) == 1
    command, prompt = sent[0]
    assert "exec" in command and "--json" in command and "gpt-6.2-sol" in command
    assert prompt == "private-task" and "private-task" not in command
    for style in ("house", "room", "hacker"):
        page = page_of(build(path, "--style", style))
        show = data_in(page)
        if failure == "startup":
            assert show["subagents"] == 1
            continue
        assert show["subagents"] == 2
        assert show["actors"][-1]["model"] == "codex"
        assert show["events"][-1][7] == int(failure)
        assert sum(n for _, n in show["tokens"]) == (20 if failure else 54)
        assert "private-" not in page.read_text(encoding="utf8")


STARTED, DONE = {"type": "turn.started"}, {"type": "turn.completed", "usage": {"input_tokens": 30, "output_tokens": 4}}


@pytest.fixture
def codex(tmp_path, monkeypatch):
    """Put a stand-in for the Codex CLI on the path; it keeps the task it got and says what it is told to."""
    folder = tmp_path / "bin"
    folder.mkdir()

    def install(*events, stderr="", code=0):
        script = folder / "fake.py"
        out, err = "\n".join(map(json.dumps, events)).encode(), stderr.encode()
        script.write_text(f"import sys\nopen({str(folder / 'task')!r}, 'wb').write(sys.stdin.buffer.read())\n"
                          f"sys.stdout.buffer.write({out!r})\nsys.stderr.buffer.write({err!r})\nsys.exit({code})\n", encoding="utf-8")
        if os.name == "nt":
            (folder / "codex.cmd").write_text(f'@"{sys.executable}" "{script}"\n', encoding="utf-8")
        else:
            (folder / "codex").write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}"\n', encoding="utf-8")
            (folder / "codex").chmod(0o755)
        monkeypatch.setenv("PATH", str(folder) + os.pathsep + os.environ["PATH"])
        return folder / "task"
    return install


def delegate(path, task):
    return subprocess.run([sys.executable, str(OFFICE / "scripts" / "office.py"), str(path), "--delegate", "gpt-5.4"], input=task.encode("utf-8"),
                          capture_output=True, env={**os.environ, "PYTHONIOENCODING": "cp950"})


@pytest.mark.parametrize("task", ["修正登入頁的錯誤", "Fix the café page ☕"])
def test_a_task_reaches_codex_word_for_word_each_time_it_is_sent(session, build, page_of, codex, task):
    kept = codex(STARTED, {"type": "item.completed", "item": {"type": "agent_message", "text": "好了 ✓"}}, DONE)
    path = session([row(0, OPUS, tool("Read"))])
    for times in (1, 2):
        done = delegate(path, task)
        assert (done.returncode, done.stdout.decode("utf-8").strip()) == (0, "好了 ✓"), done.stderr
        assert kept.read_text(encoding="utf-8") == task
        assert data_in(page_of(build(path)))["subagents"] == times


@pytest.mark.parametrize("events, stderr, reason, shown", [
    ([], "warning\n額度用完了 usage limit reached\n", "額度用完了 usage limit reached", 0),
    ([STARTED, {"type": "turn.failed", "error": {"message": "model not available"}}], "", "model not available", 1),
])
def test_why_codex_failed_is_told_but_stays_out_of_the_replay(session, build, page_of, codex, events, stderr, reason, shown):
    codex(*events, stderr=stderr, code=1)
    path = session([row(0, OPUS, tool("Read"))])
    done = delegate(path, "do it")
    assert done.returncode == 1 and reason in done.stderr.decode("utf-8")
    page = page_of(build(path))
    assert data_in(page)["subagents"] == shown and reason not in page.read_text(encoding="utf-8")


def test_a_task_that_cannot_be_sent_is_refused(session, codex, monkeypatch, tmp_path):
    kept = codex(STARTED, DONE)
    path = session([row(0, OPUS, tool("Read"))])
    done = delegate(path, " \n")
    assert done.returncode == 1 and b"needs a task" in done.stderr and not kept.exists()
    monkeypatch.setenv("PATH", str(tmp_path / "nothing here"))
    done = delegate(path, "do it")
    assert done.returncode == 1 and b"Codex CLI not found" in done.stderr
    assert list(path.with_suffix("").glob("office-codex/*")) == []


def test_a_damaged_codex_record_is_named(session, build):
    path = session([row(0, OPUS, tool("Read"))])
    record = path.with_suffix("") / "office-codex" / "broken.json"
    record.parent.mkdir(parents=True)
    record.write_text("{", encoding="utf-8")
    done = build(path)
    assert done.returncode == 1 and "broken.json" in done.stderr and "Traceback" not in done.stderr
