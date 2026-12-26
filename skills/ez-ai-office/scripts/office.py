"""Replay a Claude Code or Codex session as an animated office in one HTML file.

python office.py <session id or transcript path> [--name NAME] [--style hacker|house|room] [--light day|dusk|night]
                 [--work code|video|document|slides|data]
python office.py <session id or transcript path> --delegate MODEL < task.txt

The second form, for a Claude Code session, sends a task to Codex, prints its answer and adds its turn to the replay. The first one
prints the path of the page it wrote under ./ez-theater-output/.
Only words from the lists below and plain numbers leave the transcript.
"""
import argparse
import collections
import datetime
import difflib
import json
import pathlib
import re
import sys
import shutil
import subprocess
import time
import uuid
import math

from stage import page, save

STYLES = {"hacker": ("AI 工作現場", ("shared/engine.js", "shared/pigeon.js", "office/facts.js", "office/command-map.js", "office/clock.js", "office/command-people.js", "office/command-screen.js", "office/command.js")),
          "house": ("貓咪的共享辦公室", ("shared/engine.js", "shared/pigeon.js", "office/facts.js", "office/house-map.js", "office/clock.js", "shared/mates.js", "office/cosy.js", "office/house-people.js",
                                "office/house-screen.js", "office/house.js")),
          "room": ("貓店長的陽光客廳", ("shared/engine.js", "shared/pigeon.js", "office/facts.js", "office/replay.js", "shared/mates.js", "office/cosy.js", "office/room-show.js", "office/room.js"))}
LIGHTS = ("day", "dusk", "night")
WORKS = ("code", "video", "document", "slides", "data")

KINDS = ["read", "write", "run", "web", "agent", "skill", "mcp", "other"]
KIND_OF = {"Read": "read", "Glob": "read", "Grep": "read", "Edit": "write", "Write": "write", "NotebookEdit": "write",
           "Bash": "run", "PowerShell": "run", "WebFetch": "web", "WebSearch": "web", "Agent": "agent", "Task": "agent",
           "Skill": "skill"}
MODELS = ("opus", "sonnet", "haiku", "fable")
OPENAI_MODELS = {
    "gpt-6.2-sol": ("codex", "GPT-6.2 Sol"), "gpt-6-sol": ("codex", "GPT-6 Sol"),
    "gpt-6.1-sol": ("codex", "GPT-6.1 Sol"),
    "gpt-6.3-astra": ("gpt", "GPT-6.3 Astra"), "gpt-6.2-astra": ("gpt", "GPT-6.2 Astra"),
    "gpt-6-astra": ("gpt", "GPT-6 Astra"), "gpt-6.1-terra": ("gpt", "GPT-6.1 Terra"),
    "gpt-6-luna": ("gpt", "GPT-6 Luna"), "gpt-5.6-luna": ("gpt", "GPT-5.6 Luna"),
    "gpt-5.3-codex": ("codex", "GPT-5.3 Codex"), "gpt-5.2-codex": ("codex", "GPT-5.2 Codex"),
    "gpt-5-codex": ("codex", "GPT-5 Codex"), "gpt-5.4": ("gpt", "GPT-5.4"),
    "gpt-5.5": ("gpt", "GPT-5.5"), "gpt-5.4-mini": ("gpt", "GPT-5.4 Mini"),
}
COMMANDS = set("git gh python node npm npx pnpm pip pytest docker curl grep rg sed awk cat find ls ffmpeg cargo go "
               "make".split())
LOOK, CHANGE, CHECK, DELIVER = PHASES = ("摸清狀況", "動手修改", "測試驗證", "提交成果")
SUBJECTS = {"程式": "py js ts tsx jsx sql sh ps1 go rs java c cpp cs php rb vue", "網頁": "html", "樣式": "css", "文件": "md txt",
            "設定": "json yml yaml toml", "資料": "csv xlsx", "筆記本": "ipynb",
            "字幕": "srt vtt ass"}
SUBJECT_OF = {extension: subject for subject, extensions in SUBJECTS.items() for extension in extensions.split()}
TEST_FILE = re.compile(r"(^|[/\\])((tests|__tests__)[/\\]|test_[^/\\]*$)|[._-](test|spec)\.\w+$", re.I)
FILE_DEEDS = {"Read": ("讀取", LOOK), "Edit": ("修改", CHANGE), "Write": ("撰寫", CHANGE), "NotebookEdit": ("修改", CHANGE)}
TOOL_DEEDS = {
    "Glob": ("尋找檔案", LOOK), "Grep": ("搜尋內容", LOOK), "WebSearch": ("搜尋網路", LOOK), "WebFetch": ("閱讀網頁", LOOK),
    "Agent": ("請同事幫忙", None), "Task": ("請同事幫忙", None), "SendMessage": ("聯絡同事", None), "SubagentHandback": ("回報成果", None),
    "TaskStop": ("停止任務", None), "Monitor": ("等待結果", None), "TaskOutput": ("等待結果", None), "BashOutput": ("等待結果", None),
    "TodoWrite": ("更新待辦", None), "TaskCreate": ("更新待辦", None), "TaskUpdate": ("更新待辦", None),
    "EnterPlanMode": ("擬定計畫", None), "ExitPlanMode": ("擬定計畫", None), "AskUserQuestion": ("詢問使用者", None),
    "ToolSearch": ("尋找工具", None),
}
# The steps of a Codex thread, each as the tool above that does the same; what is only said or thought is no step.
CODEX_TALK = {"UserMessage", "AgentMessage", "Reasoning", "Plan", "HookPrompt", "ContextCompaction", "EnteredReviewMode", "ExitedReviewMode"}
CODEX_TOOLS = {"started": "Agent", "interacted": "SendMessage", "interrupted": "TaskStop", "search": "WebSearch", "openPage": "WebFetch",
               "findInPage": "WebFetch", "web.search": "WebSearch", "clock.sleep": "Monitor", "wait": "Monitor"}
# Codex has no tool for reading: it reads with commands.
CODEX_READS = {"查看檔案內容", "搜尋內容", "盤點檔案"}
SKILL_DEEDS = {"code-review": ("審查程式", CHECK), "security-review": ("安全檢查", CHECK)}
# The first rule that fits any part of a command line names the whole line, so the most telling deeds come first.
COMMAND_DEEDS = [(re.compile(pattern, re.I), deed) for pattern, *deed in (
    (r"git push\b", "推送版本", DELIVER),
    (r"gh pr create\b", "發出合併請求", DELIVER),
    (r"git commit\b", "提交版本", DELIVER),
    (r"(npx )?(pytest|jest|vitest|mocha|playwright test)\b|(python\S*|py|coverage)\b.* -m (pytest|unittest)\b|node\b.* --test\b"
     r"|(npm|pnpm|yarn)( run)? test\b|(cargo|go|dotnet|make) test\b"
     r"|(node|python\S*|bash|sh) (\S*[/\\])?(tests?|test[_-][\w.-]*|[\w.-]*[_.-](test|spec))\.\w+(\s|$)", "執行測試", CHECK),
    (r"(npm|pnpm|yarn|(uv )?pip3?|uv|cargo|winget|apt|python\S* -m pip|(npx )?playwright) (install|i|add|ci|sync)\b", "安裝套件", None),
    (r"(npm|pnpm|yarn) (run )?build\b|(cargo|go|docker|dotnet) build\b|make\b|(npx )?vite build\b", "建置專案", CHECK),
    (r"(npx |npm run |python\S* -m )?(eslint|ruff|mypy|tsc|prettier|black|lint)\b|node --check\b", "檢查程式品質", CHECK),
    (r"docker\b", "操作容器", None),
    (r"ffmpeg\b", "處理影片", None),
    (r"sed\b.* -i(\.\S+)?(\s|$)", "批次修改檔案", CHANGE),
    (r"(curl|wget|Invoke-WebRequest|Invoke-RestMethod)\b", "發出網路請求", None),
    (r"(node|bun|deno|python\S*|py|bash|sh|pwsh|powershell)( -\S+)* (-(e|c|p|command)?(\s|$)|<<)", "執行臨時程式", None),
    (r"(node|bun|deno|python\S*|py|bash|sh|pwsh|powershell)\b", "執行腳本", None),
    (r"(npm|pnpm|yarn|npx)\b", "執行專案指令", None),
    (r"(cat|echo|printf)\b.*(?<![\d>])>{1,2}(?!\s*(/dev/|\$null|nul\b))|(tee|Set-Content|Add-Content|Out-File)\b", "寫入檔案", CHANGE),
    (r"git diff\b|(diff|cmp|sha256sum)\b", "比對改動", CHECK),
    (r"git (branch\b.* -[dm]\b|remote (add|remove|set-url)\b)", "整理版本", None),
    (r"git (show|status|log|branch|remote|rev-parse|ls-files|ls-tree|check-ignore|blame)\b", "查看版本紀錄", LOOK),
    (r"(git grep|grep|rg|Select-String|findstr)\b", "搜尋內容", LOOK),
    (r"git\b", "整理版本", None),
    (r"gh\b", "操作 GitHub", None),
    (r"find\b.* -delete\b", "整理檔案", None),
    (r"(cat|head|tail|sed|awk|jq|less|Get-Content)\b", "查看檔案內容", LOOK),
    (r"(ls|find|tree|du|df|wc|stat|file|dir|Get-ChildItem|Get-Item)\b", "盤點檔案", LOOK),
    (r"(rm|mv|cp|mkdir|touch|chmod|tar|Remove-Item|Copy-Item|Move-Item|New-Item)\b", "整理檔案", None),
)]
# Read left to right, so a quote inside a comment or a "#" inside a quote cannot start the wrong thing.
NOT_COMMANDS = re.compile(r"""@'\n.*?\n'@ | @"\n.*?\n"@ | '[^']*' | "(?:[\\`].|[^"\\`])*" | (?:^|(?<=\s))\#[^\n]* | \d*>&\d | \\\n
    | (?<!<)<<-?[ ]*["']?(?P<tag>[\w-]+)["']? """, re.S | re.M | re.X)
LEAD_IN = re.compile(r"\s*((do|then|else|elif|if|while|until|try|catch|finally|time|sudo|env|nohup|exec|!|timeout \S+|(uv|poetry) run"
                     r"|xargs( -\S+( \d+)?)*|\w+=\S*)\s+)*")
PROGRAM_PATH = re.compile(r"^(?:\S*[/\\])?([\w.-]+?)(?:\.exe)?(?=\s|$)")
GIT_OPTIONS = re.compile(r"^git( -c \S+| --no-pager| --(git-dir|work-tree)=\S+)+", re.I)
CODEX_FOLDERS = ("sessions", "archived_sessions")
CODEX_STAMP = "????-??-??T??-??-??"
TOKEN_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")

IDLE_CAP = 4
SECONDS_PER_CALL = 0.4
WORK_SECONDS = (8, 45)


class Refused(Exception):
    """The session cannot be replayed; the message is safe to show."""


def find_session(text):
    path = pathlib.Path(text)
    if path.is_file():
        return path
    home, name = pathlib.Path.home(), glob_safe(text)
    found = [*(home / ".claude" / "projects").glob(f"*/{name}.jsonl"), *codex_threads(home / ".codex", f"rollout-{CODEX_STAMP}-{name}.jsonl")]
    if len(found) != 1:
        raise Refused(f"session not found: {len(found)} transcripts match the given id")
    return found[0]


def codex_threads(home, name):
    return [path for folder in CODEX_FOLDERS for path in (home / folder).rglob(name)]


def glob_safe(text):
    return re.sub(r"[^\w-]", "", text)


def rows(path):
    with path.open(encoding="utf-8-sig") as lines:
        for number, line in enumerate(lines, 1):
            if not line.strip():
                continue
            try:
                told = json.loads(line)
            except json.JSONDecodeError:
                if line.endswith("\n"):
                    raise Refused(f"damaged line at {path.name}:{number}") from None
                continue
            if isinstance(told, dict):
                yield told


def seconds(stamp):
    return datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()


def kind_of(name):
    return KINDS.index("mcp" if name.startswith("mcp__") else KIND_OF.get(name, "other"))


def only_commands(command):
    """The command line without the text it carries: quotes, comments, here-documents."""
    lines, kept, at = {line.strip() for line in command.split("\n")}, [], 0
    while found := NOT_COMMANDS.search(command, at):
        kept.append(command[at:found.start()])
        at, tag = found.end(), found["tag"]
        if tag is None:
            kept.append("''" if found[0][0] in "'\"@" else " ")
        elif tag in lines:
            header = command.find("\n", at)
            kept.append(" << " + only_commands(command[at:header]))
            closing = re.compile(rf"^\s*{re.escape(tag)}\s*$", re.M).search(command, header)
            at = closing.end() if closing else len(command)
    return "".join(kept) + command[at:]


def command_deed(command):
    """What a command line mainly does, and the known program that does it."""
    parts = []
    for part in re.split(r"[;&|\n(){}]+", only_commands(command)):
        part = PROGRAM_PATH.sub(r"\1", LEAD_IN.sub("", part, count=1))
        parts.append(GIT_OPTIONS.sub("git", part))
    for rule, deed in COMMAND_DEEDS:
        for part in parts:
            if rule.match(part):
                head = part.split()[0]
                return (*deed, head if head in COMMANDS else "shell")
    return "執行指令", None, "shell"


def deed_of(name, given):
    """A call as (what it does, phase, known extension or program), every word from a closed list."""
    if name in ("Bash", "PowerShell"):
        return command_deed(given.get("command", ""))
    if name in FILE_DEEDS:
        path = str(given.get("file_path") or given.get("notebook_path") or "")
        extension = path.rpartition(".")[2].lower()
        verb, phase = FILE_DEEDS[name]
        subject = SUBJECT_OF.get(extension, "檔案")
        if subject == "程式" and TEST_FILE.search(path):
            subject = "測試"
        return verb + subject, phase, extension if extension in SUBJECT_OF else ""
    if name == "Skill":
        return (*SKILL_DEEDS.get(given.get("skill"), ("使用技能", None)), "")
    return (*TOOL_DEEDS.get(name, ("呼叫外部系統" if name.startswith("mcp__") else "內部作業", None)), "")


def lines_added(name, given, outcome):
    """Lines a finished edit really added; Claude Code's own patch wins over comparing the texts."""
    if KIND_OF.get(name) != "write" or outcome is None or outcome["failed"]:
        return 0
    if outcome["patch"]:
        return sum(line.startswith("+") for hunk in outcome["patch"] for line in hunk["lines"])
    after = given.get("new_string") or given.get("content") or given.get("new_source") or ""
    changes = difflib.ndiff((given.get("old_string") or "").splitlines(), after.splitlines())
    return sum(change.startswith("+ ") for change in changes)


def outcomes_in(line):
    blocks = [b for b in (line.get("message") or {}).get("content") or [] if isinstance(b, dict) and b.get("type") == "tool_result"]
    told = line.get("toolUseResult")
    patch = told.get("structuredPatch") if isinstance(told, dict) else None
    return {b["tool_use_id"]: {"failed": bool(b.get("is_error")), "patch": patch, "at": seconds(line["timestamp"])} for b in blocks}


def read_actor(path, seen):
    """One transcript file; `seen` holds message and tool ids of earlier files, which forks copy."""
    earlier, models, times, calls, usage, outcomes = set(seen), collections.Counter(), [], [], {}, {}
    for line in rows(path):
        if line.get("type") == "user":
            outcomes |= outcomes_in(line)
        if line.get("type") != "assistant" or line["message"]["id"] in earlier:
            continue
        message, at = line["message"], seconds(line["timestamp"])
        times.append(at)
        models[message["model"]] += 1
        usage[message["id"]] = (at, sum(message["usage"].get(key) or 0 for key in TOKEN_KEYS))
        seen.add(message["id"])
        for block in message["content"]:
            if block.get("type") == "tool_use" and block["id"] not in seen:
                seen.add(block["id"])
                calls.append((at, block["id"], block["name"], block["input"]))
    used = " ".join(name for name, _ in models.most_common(1))
    model = next((m for m in MODELS if m in used), "other")
    model, label = OPENAI_MODELS.get(used, (model, None))
    calls = [(at, kind_of(name), *deed_of(name, given), lines_added(name, given, outcomes.get(call)),
              int(outcomes.get(call, {"failed": False})["failed"]),
              outcomes[call]["at"] - at if call in outcomes else None) for at, call, name, given in calls]
    return {"model": model, "modelLabel": label, "times": times, "calls": calls, "usage": list(usage.values())}


def codex_calls(item):
    """An item of a Codex thread as the calls it stands for, each (tool, what it was given, lines added)."""
    kind = item["type"]
    if kind in CODEX_TALK or (kind, item.get("kind")) == ("SubAgentActivity", "completed"):
        return []
    if kind == "CommandExecution":
        return [("Bash", {"command": item["command"][-1]}, 0)]
    if kind == "ImageView":
        return [("Read", {"file_path": item["path"]}, 0)]
    if kind == "FileChange":
        return [codex_change(name, told, item["status"] == "completed") for name, told in item["changes"].items()]
    if kind == "McpToolCall":
        return [("mcp__", {}, 0)]
    told = ((item.get("action") or {}).get("type"), item.get("kind"), item.get("tool"))
    return [(next((CODEX_TOOLS[one] for one in told if one in CODEX_TOOLS), ""), {}, 0)]


def codex_change(name, told, done):
    if told["type"] == "delete":
        return "Bash", {"command": "rm"}, 0
    if told["type"] == "add":
        return "Write", {"file_path": name}, len(told["content"].splitlines()) * done
    return "Edit", {"file_path": name}, sum(line.startswith("+") for line in told["unified_diff"].splitlines()) * done


def read_thread(path, seen):
    """One Codex thread; `seen` holds turn, item and response ids of earlier files, which forks copy."""
    models, times, calls, usage, items, older = collections.Counter(), [], [], [], 0, False
    for line in rows(path):
        told = line.get("payload") or {}
        if line.get("type") == "turn_context" and told["turn_id"] not in seen:
            seen.add(told["turn_id"])
            models[told["model"]] += 1
        elif line.get("type") == "token_usage_record" and told["response_id"] not in seen:
            seen.add(told["response_id"])
            usage.append((seconds(line["timestamp"]), told["usage"]["total_tokens"]))
        elif told.get("type") in ("function_call", "custom_tool_call", "local_shell_call"):
            older = True
        elif told.get("type") == "item_completed":
            items += 1
            item, at, end = told["item"], told["started_at_ms"] / 1000, told["completed_at_ms"] / 1000
            failed = int(item.get("status") not in (None, "completed"))
            if item["id"] not in seen:
                seen.add(item["id"])
                for name, given, lines in codex_calls(item):
                    deed = deed_of(name, given)
                    kind = KINDS.index("read") if deed[0] in CODEX_READS else kind_of(name)
                    calls.append((at, kind, *deed, lines, failed, end - at))
    times = sorted([at for at, *_ in calls] + [at for at, _ in usage])
    model, label = OPENAI_MODELS.get(max(models, key=models.get, default=""), ("other", None))
    return {"model": model, "modelLabel": label, "times": times, "calls": calls, "usage": usage, "older": older and not items}


def codex_helpers(path):
    """The threads of the helpers a Codex thread sent out; a helper's file is never older than the lead's."""
    lead = next(rows(path))["payload"]["id"]
    home = next((folder.parent for folder in path.resolve().parents if folder.name in CODEX_FOLDERS), None)
    beside = codex_threads(home, "rollout-*.jsonl") if home else path.parent.glob("rollout-*.jsonl")
    for other in sorted(beside, key=lambda one: one.name):
        if other.name > path.name:
            told = next(rows(other), {}).get("payload") or {}
            if (told.get("session_id"), told.get("thread_source")) == (lead, "subagent"):
                yield other


def delegate(path, model):
    """Run one Codex turn. Keep the prompt and answer out of the replay record."""
    if is_codex(path):
        raise Refused("a Codex session sends out its own helpers; --delegate is for a Claude Code session")
    prompt = sys.stdin.read()
    if not prompt.strip():
        raise Refused("Codex needs a task on stdin")
    program = shutil.which("codex")
    if not program:
        raise Refused("Codex CLI not found: install it and log in first")
    folder = path.with_suffix("") / "office-codex"
    folder.mkdir(parents=True, exist_ok=True)
    record = folder / f"{uuid.uuid4().hex}.json"
    job = {"model": model, "start": time.time()}
    started = False
    command = [program, "exec", "--json", "--ephemeral",
               "--sandbox", "workspace-write", "--model", model, "-"]
    answer, why, completed, failed = "", "", False, False
    try:
        result = subprocess.run(command, input=prompt, capture_output=True, encoding="utf8", errors="replace")
        failed = result.returncode != 0
        why = (result.stderr.strip().splitlines() or [""])[-1]
        for line in result.stdout.splitlines():
            event = json.loads(line)
            if event["type"] == "turn.started":
                started = True
            elif event["type"] == "turn.completed":
                completed = True
                usage = event.get("usage") or {}
                job["tokens"] = usage.get("input_tokens", 0) + usage.get("output_tokens", 0)
            elif event["type"] == "turn.failed":
                failed, why = True, (event.get("error") or {}).get("message") or why
            elif event["type"] == "item.completed" and event["item"]["type"] == "agent_message":
                answer = event["item"]["text"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        failed = True
        raise Refused(f"Codex execution or output error ({type(exc).__name__})") from None
    finally:
        if started:
            job.update(end=time.time(), failed=failed or not completed)
            part = record.with_suffix(".part")
            part.write_text(json.dumps(job), encoding="utf8")
            part.replace(record)
    if not started:
        raise Refused("Codex did not start a turn. Check CLI login, model access and project trust. " + why)
    if job["failed"]:
        raise Refused("Codex task failed or returned no completion. " + why)
    print(answer)


def codex_actor(path):
    try:
        job = json.loads(path.read_text(encoding="utf8"))
        model, label = OPENAI_MODELS[job["model"]]
        start, end = job["start"], job["end"]
        if not math.isfinite(start) or not math.isfinite(end) or start > end or type(job["failed"]) is not bool:
            raise ValueError
        tokens = job.get("tokens", 0)
        if not isinstance(tokens, int) or tokens < 0:
            raise ValueError
        duration = end - start
        call = (start, kind_of("Agent"), "執行委派任務", None, "", 0, int(job["failed"]), duration)
        return {"model": model, "modelLabel": label, "times": [start, end],
                "calls": [call], "usage": [(end, tokens)] if tokens else []}
    except (ValueError, KeyError, TypeError, OverflowError):
        raise Refused(f"damaged Codex task record: {path.name}") from None


def is_codex(path):
    return next(rows(path), {}).get("type") == "session_meta"


def read_session(path):
    seen = set()
    if is_codex(path):
        try:
            lead, *subs = [read_thread(p, seen) for p in (path, *codex_helpers(path))]
        except (KeyError, TypeError, AttributeError):
            raise Refused("this Codex session is written in a form that cannot be read") from None
    else:
        lead = read_actor(path, seen)
        subs = [read_actor(p, seen) for p in sorted(path.with_suffix("").glob("subagents/**/*.jsonl"))]
        subs.extend(codex_actor(p) for p in sorted(path.with_suffix("").glob("office-codex/*.json")))
    subs = sorted((s for s in subs if s["times"]), key=lambda s: s["times"][0])
    if not any(a["calls"] for a in [lead, *subs]):
        if lead.get("older"):
            raise Refused("this session was recorded by an older version of Codex, in a form that cannot be replayed")
        raise Refused("this session has no tool calls to replay")
    return lead, subs


def playback(stamps, length):
    """Map real times to show seconds, with long pauses cut short."""
    clock, now = {stamps[0]: 0.0}, 0.0
    for before, after in zip(stamps, stamps[1:]):
        now += min(after - before, IDLE_CAP)
        clock[after] = now
    return lambda t: round(clock[t] / (now or 1) * length, 3)


def make_show(lead, subs, name, work, leader):
    everyone = [lead, *subs]
    calls = sorted(((t, i, *rest) for i, actor in enumerate(everyone) for t, *rest in actor["calls"]), key=lambda call: call[:3])
    actions = list(dict.fromkeys((deed, phase) for _, _, _, deed, phase, *_ in calls))
    stamps = sorted({t for actor in everyone for t in actor["times"]})
    last = max(stamps[-1], *(t + (took or 0) for t, *_, took in calls))
    shortest, longest = WORK_SECONDS
    length = round(min(longest, max(shortest, len(calls) * SECONDS_PER_CALL)), 1)
    at = playback(stamps, length)
    spans = [a["times"] or stamps[:1] for a in everyone]
    actors = [{"role": "agent" if i else "lead", "model": a["model"], "born": round(span[0] - stamps[0]), "start": at(span[0]), "end": at(span[-1])}
              for i, (a, span) in enumerate(zip(everyone, spans))]
    for actor, source in zip(actors, everyone):
        if source.get("modelLabel"):
            actor["modelLabel"] = source["modelLabel"]
    if not subs:
        kinds = sorted({kind for _, _, kind, *_ in calls})
        for kind in kinds:
            when = [t for t, _, k, *_ in calls if k == kind]
            actors.append({"role": "tool", "kind": kind, "model": "tool", "born": 0, "start": at(when[0]), "end": at(when[-1])})
        calls = [(t, kinds.index(kind) + 1, kind, *rest) for t, _, kind, *rest in calls]
    return {
        "name": name, "work": work, "kinds": KINDS, "workSeconds": length, "realSeconds": round(last - stamps[0]),
        "leader": leader, "subagents": len(subs), "actors": actors,
        "phases": PHASES, "actions": actions,
        "events": [[at(t), i, kind, word, lines, round(t - stamps[0]), actions.index((deed, phase)), failed, None if took is None else round(took)]
                   for t, i, kind, deed, phase, word, lines, failed, took in calls],
        "tokens": sorted([at(t), n] for actor in everyone for t, n in actor["usage"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("session")
    parser.add_argument("--delegate", choices=OPENAI_MODELS, help="send the task on stdin to Codex")
    parser.add_argument("--name", default="", help="a name shown on the page and used for its file")
    parser.add_argument("--style", default="hacker", choices=STYLES)
    parser.add_argument("--light", choices=LIGHTS, help="light the house or room style opens with; the viewer can switch it")
    parser.add_argument("--work", choices=WORKS, help="what the big screen of the hacker and house styles shows being made")
    args = parser.parse_args()
    if args.light and args.style == "hacker":
        parser.error("--light needs --style house or room")
    if args.work and args.style == "room":
        parser.error("--work needs --style hacker or house")
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        path = find_session(args.session)
        if args.delegate:
            sys.stdin.reconfigure(encoding="utf-8")
            return delegate(path, args.delegate)
        show = make_show(*read_session(path), args.name.strip(), args.work or WORKS[0], "Codex" if is_codex(path) else "Claude")
    except (Refused, OSError) as why:
        sys.exit(str(why))
    title, scripts = STYLES[args.style]
    print(save(page(show, title, scripts, args.light or LIGHTS[0]), args.name.strip() or title))


if __name__ == "__main__":
    main()
