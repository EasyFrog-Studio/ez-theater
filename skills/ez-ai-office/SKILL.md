---
name: ez-ai-office
description: 把跟 AI 做完的事演給你看：一群像素小人在科技感的工作現場，或貓咪當店長的房子裡，把剛才的工作重播成循環動畫。也能先派 AI 同事做事，再重播。
argument-hint: "[哪一段對話，或直接說想要什麼感覺]"
disable-model-invocation: true
---

# ez-ai-office

Replay a Claude Code or Codex session as a looping **show**: one HTML file in which little pixel people act out what the AI did. Every number comes from the session's record; the page holds only words from closed lists and plain numbers, so nothing private reaches it. Reply in the user's language.

`<skill>` stands for the folder this file is in; put its full path there in every command.

When the request says nothing, or the user asks what this can do, introduce it first, the way one person tells a friend about it: short sentences, everyday words, what they will see. Leave out options, commands and style codes. For a user who writes Chinese:

> 你跟 AI 聊完、做完一件事，我可以把剛剛做的事演一遍：一群像素小人在工作現場（或貓咪當店長的房子裡）動手做，次數、時間、成功和失敗都是真的。
>
> 要演這次的對話，還是以前的某一次？想先看看的話，我放一段範例給你。

They have nothing yet, or want to see it first → build it from `<skill>/examples/session/sample.jsonl` and tell them it is an example.

An Excel file, a video or a web page is for the skill `ez-showtime`: tell the user to call it (`/ez-showtime` in Claude Code, `$ez-showtime` in Codex), or to install it from the same repo.

When they ask for real workers to be sent out first, follow [references/dispatch.md](references/dispatch.md), then come back here.

## 1. Build it

Run the commands from the folder the user works in; a page lands in `./ez-theater-output/`.

1. **Pick the session.** Confirm the match with the user when more than one fits what they describe.

   | You are | The current session | An earlier one |
   |---|---|---|
   | Claude Code | `${CLAUDE_SESSION_ID}` | the `ai-title` lines in `~/.claude/projects/*/*.jsonl` |
   | Codex | `"$CODEX_THREAD_ID"`, in PowerShell `"$env:CODEX_THREAD_ID"`, passed on by the shell | the `thread_name` in `~/.codex/session_index.jsonl` |

   Either program can replay a session of the other. An id that is not found may belong to a record kept elsewhere: pass the path of its `.jsonl` file. Done when you hold one id or transcript path.
2. **Build the page**:

   ```bash
   python "<skill>/scripts/office.py" <id or path> --style <style>
   ```

   Take the style from the user's words; without a hint take `hacker` and say that the others exist.

   | `--style` | Look | Fits |
   |---|---|---|
   | `hacker` | 「AI 工作現場」, a dark, high-tech control room: people at stations and desks fill one wide screen with the thing the user asked for | 帥、神秘、駭客 |
   | `house` | 「貓咪的共享辦公室」, a sunny home office cut open, with a cat as the boss | 可愛、溫暖: take this one unless they want the room |
   | `room` | 「貓店長的陽光客廳」, one room seen at an angle | 客廳、房間, or everyone in one place |

   For `hacker` and `house` add `--work <kind>`: it tells their big screen what was being made. Judge by what the user asked the session for:

   | `--work` | The screen shows | The session was about |
   |---|---|---|
   | `code` | a program and the page it becomes | code, a website, a tool, an automation |
   | `video` | a film and its timeline | cutting video, subtitles, recording |
   | `document` | pages that end up bound as a book | a script, article, report, translation |
   | `slides` | a deck filling up | a presentation |
   | `data` | charts and a map of findings | spreadsheets, analysis, research |

   For a mixed session take the kind the user would name as the result. When none fits, take `data` for looking things up or sorting them out, and `code` for anything done to the computer or a project.

   `house` and `room` open in daylight; add `--light dusk` (傍晚) or `--light night` (深夜) when the user wants another. While watching, the L key, or the buttons that appear when the mouse moves, switch it.

   Add `--name "<name>"` only with a name the user gave: it is the one free text in the page, so a name taken from the work would leak it. Without it the page shows no name and its file is called after the style.

Done when the command has printed the page's path.

To record a video, Playwright and ffmpeg are needed; to look at the page, Playwright. When one is missing, name it, and install it with `pip install -r "<skill>/scripts/requirements.txt"` and `playwright install chromium` once the user agrees.

## 2. Look, then hand over

The page is finished as the command wrote it: hand over that file, and leave it and the scripts unchanged. When something looks wrong or is missing, tell the user instead.

1. Run `python "<skill>/scripts/look.py" "<page.html>"` and look at each photo it names; the counts are the session's.
2. Tell the user the path and how to watch: double-click, F11 for full screen.
3. Ask them to look once more before they share it.
4. They ask what they are looking at → [references/meaning.md](references/meaning.md). They want a video file → [references/video.md](references/video.md).

Done when the user has the path and the reminder.
