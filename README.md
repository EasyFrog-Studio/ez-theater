# ez-theater

**English** | [繁體中文](README.zh-TW.md)

Turn finished work, or a session of working with AI, into a looping animation.

The purpose of this project is to turn the abstract process of AI at work into something you can see.

This is a set of agent skills. They work in [Claude Code](https://code.claude.com/docs) and in [Codex](https://developers.openai.com/codex), and each one can be installed on its own. You give it a finished piece of work, and it gives you one HTML file. Double-click it to play it, or record it as a video.

**The content and the numbers come from your files or from the record of the AI's work. Who does it, in what order and how fast is acted.**

## Watch the work take shape

### Excel · Annual profit and loss

![Animated Excel demo showing cursors filling formulas and assembling an annual report](docs/demos/excel.gif)

### Video editing · Café ad

![Animated video editing demo showing cursors arranging café footage and subtitles on a timeline](docs/demos/video.gif)

### Website building · Event landing page

![Animated website demo showing code and a browser preview growing section by section](docs/demos/website.gif)

## The skills

| Skill | What you have | What you will see |
|---|---|---|
| `ez-ai-office` | A Claude Code or Codex session in which AI did some work | A crew of little pixel people acting out that work, in a high-tech control room or in a house run by a cat |
| `ez-showtime` | A finished Excel file (`.xlsx`, `.xlsm`) | A crowd of mouse pointers merging data, filling whole columns and drawing charts in a spreadsheet window |
| `ez-showtime` | An exported video | A crowd of mouse pointers cutting it together, piece by piece, in a film editor window |
| `ez-showtime` | A web page file that opens directly in a browser (`.html`) | A crowd of mouse pointers writing it in a code editor, while the preview beside it grows block by block |

Excel, video and web page each come in a **high-tech style** and a **warm, cute style**. The AI work replay has three settings: a high-tech control room, an office shared with cats, and a living room run by a cat.

## Install

First install Claude Code or Codex, Git and Python 3.10 or later. On Windows, run the commands below in Git Bash.

```bash
git clone https://github.com/EasyFrog-Studio/ez-theater.git
cd ez-theater
pip install -r skills/ez-showtime/scripts/requirements.txt
playwright install chromium
```

If you only want the AI office, use this `pip` line instead. It installs less. You still need the `playwright` line:

```bash
pip install -r skills/ez-ai-office/scripts/requirements.txt
```

Then copy the whole folder of each skill you want into your skills folder. If you want only one, copy only that one.

For Claude Code:

```bash
mkdir -p ~/.claude/skills
cp -r skills/ez-ai-office skills/ez-showtime ~/.claude/skills/
```

For Codex:

```bash
mkdir -p ~/.agents/skills
cp -r skills/ez-ai-office skills/ez-showtime ~/.agents/skills/
```

On Windows you can also use File Explorer: the folders are `.claude\skills` and `.agents\skills` in `C:\Users\your-name`. Create the one you need if it is not there.

## How to use it

Open Claude Code or Codex in the folder that holds your files, and call a skill by its name. Claude Code uses `/`, Codex uses `$`:

```text
/ez-ai-office
$ez-ai-office
```

Not sure what you want? That's fine. It introduces itself in plain words first, and if you have nothing at hand it plays an example for you.

If you already know, just say so. In Codex, type `$` instead of `/` in these examples:

```text
/ez-ai-office replay what we just did, hacker style
/ez-showtime make a cool one from report.xlsx, the sources are orders.xlsx and goods.xlsx
/ez-showtime make a cute one from ad.mp4, the CapCut draft is in the ad-draft folder
/ez-showtime make a cool one from trip.mp4, the footage is in the clips folder, the music is music.mp3, the subtitles are trip.srt
/ez-showtime animate index.html, then record it as a video
```

You can ask AI to analyse an Excel file first, then animate the finished spreadsheet. Once the spreadsheet is saved, run the second step. You can also provide the original data. If it says the formulas have no stored results, open the file in Excel, save it once and try again.

```text
Analyse the Excel file sales.xlsx. Keep the sales rows and add monthly totals and a chart on the same worksheet. Save it as sales-analysis.xlsx.
/ez-showtime animate sales-analysis.xlsx, using sales.xlsx as the source
```

The result is saved in `ez-theater-output/` in your current folder. Double-click to open it, and press F11 for full screen.

## What is real and what is acted

| | Real | Acted |
|---|---|---|
| AI work replay | Counts, lines, times, successes and failures | What the little people do, and the pictures on the big screen |
| Excel | The values, formulas, colours and charts it can read, and the source columns it can match | The pointers, the order and the speed |
| Video | The pictures, length, subtitles and volume; the cuts come from the draft, or are judged from the pictures when there is none | The pointers, the order and the speed |
| Web page | The blocks, the code, the style rules, the preview at each step, and the phone version | The pointers, the order and the speed |

## Privacy

- The shows are made on your computer, and no files are uploaded anywhere else. The one exception is when you use Claude Code and ask `ez-ai-office` to send out OpenAI workers: the task and the files they read then go to OpenAI through the Codex CLI on your computer, and they can change files in the current folder. It never does this unless you agree. The AI you use sees your files and the finished pictures, just as it does whenever you work with it. The web page show opens your page in a browser, so its scripts run and it connects to the internet as usual. In Codex, which has no network by default, it asks you first when the page needs it.
- Names, phone numbers, addresses and account numbers in text are blurred automatically by rules, but some will always slip through. **Faces, screens and documents inside videos and pictures are not blurred automatically.**
- A replay of AI work shows only a fixed set of words and numbers (program names such as pytest and npm do appear), plus a name if you chose one. It shows no file names, full commands or conversations.
- **Watch the result yourself from start to end before you share it.** If you want more words hidden, or certain seconds of a video, just say so.

## Known limits

- The text on screen is in Traditional Chinese.
- With Codex this was tested on Windows, with version 0.180. Sessions recorded by an older version may be unreadable, or show only their newer part.
- The Excel show covers one worksheet at a time. For a very large table, only the top left part is acted out, while counts such as rows and columns still cover the whole sheet. For a very long web page, too, only the first part is shown.
- Some things cannot be read or drawn, such as the source of a page made by a script. The AI then tells you what is missing.
- CapCut does not publish its draft format. When a draft cannot be read, or its cuts do not match the video, the tool stops and says why, and the AI works from the video itself instead.
- The animations have no sound.
- The video show and video recording need ffmpeg, which the install steps above already include. The tool that limits how much of your computer is used works only on Windows with an NVIDIA graphics card.

## Folders

```text
skills/
├─ ez-ai-office/      replays AI work
└─ ez-showtime/       Excel, video, web page
   ├─ SKILL.md        choosing a show, introducing it, handing it over
   ├─ references/     how each show is made
   ├─ scripts/        the commands; readers/ reads files and hides private data
   ├─ assets/         the visuals; shared/ is common, the rest is one folder per show
   └─ examples/       made-up material to try it with
tests/                the tests
```

## Changing it

```bash
pip install pytest
python -m pytest tests
```

Install the `ez-showtime` packages first, as described above. There are about 1,900 tests. They open a browser many times, so they take a while. If you change only one show, running its own test file is enough.

The tests of the tool that limits computer use run only on Windows with an NVIDIA graphics card. On other computers, leave them out:

```bash
python -m pytest tests --ignore=tests/test_run_capped.py
```

- Each show has three stages: `scripts/readers/` (for the AI work replay, `scripts/office.py` in `ez-ai-office`) reads the files → `*-plan.js` or `clock.js` decides what happens when → the other files draw it.
- Every moment on screen depends only on the time, so you can jump around in it or record it frame by frame.
- Each skill must work when installed alone, so the files both need (`stage.py`, `browser.py`, `look.py`, `video.py`, `run_capped.py`, `page.html`, `references/video.md` and the three JS files in `shared/`) exist once in each. After changing one, copy it to the other. `tests/test_skills.py` checks that they match.
- All the JS files of a page are joined into one, so top-level names must not repeat.
- The AI work replay may show only words written in `scripts/` and `assets/office/` of `ez-ai-office`, numbers, and a name the user chose. Please keep to this when you add new actions.

## License

[MIT](LICENSE) © 2026 EasyDove. You are free to use and change it. When you pass it on, keep the copyright and license notices.
