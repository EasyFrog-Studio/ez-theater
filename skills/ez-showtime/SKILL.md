---
name: ez-showtime
description: 把做好的東西變成一段很帥的循環動畫：看一大群鼠標把你的 Excel、影片、網頁從頭做到完成。酷炫風、溫暖可愛風任選；還沒想好，也會先介紹給你聽。
argument-hint: "[檔案，或直接說想要什麼感覺]"
disable-model-invocation: true
---

# ez-showtime

Turn finished work into a looping **show**: one HTML file that looks impressive to anyone and stays true on a close look. What the user made is real in every show; only the workers, the order and the pace are acted. Reply in the user's language.

`<skill>` stands for the folder this file is in; put its full path there in every command.

## 1. Pick the show

| The user points at | Show | Follow |
|---|---|---|
| an Excel file | **workbook**: mouse pointers do the analysis in a spreadsheet window | [references/excel.md](references/excel.md) |
| a video | **film**: mouse pointers cut it in a film editor window | [references/film.md](references/film.md) |
| a web page | **website**: mouse pointers build it in a code editor with a live preview | [references/website.md](references/website.md) |

When the request names none of these, or the user asks what this can do, [introduce the shows](#introduce-the-shows) first. Work you finished for them in this session counts as pointed at: offer the show that fits it.

A conversation or "what the AI did" is not one of them: that is for the skill `ez-ai-office`. Tell the user to call it (`/ez-ai-office` in Claude Code, `$ez-ai-office` in Codex), or to install it from the same repo.

Done when one show is chosen and you hold the file paths it needs.

## 2. Pick the style

Take it from the user's words; without a hint take the first one and say that the other exists.

`tech` for 酷、科技、厲害, `cozy` for 可愛、溫暖、療癒.

## 3. Build it

Read the reference of the show and follow it. Run the commands from the folder the user works in; a page lands in `./ez-theater-output/`. Done when the command has printed the page's path.

A missing Python package or program: name it, and install it with `pip install -r "<skill>/scripts/requirements.txt"` and `playwright install chromium` once the user agrees; ffmpeg comes with them.

## 4. Look, then hand over

The page is finished as the command wrote it: hand over that file, and leave it and the scripts unchanged. When something looks wrong or is missing, tell the user instead.

1. Run `python "<skill>/scripts/look.py" "<page.html>"`, for a film or a website with `--closing`, since the film plays and the page scrolls there. Look at each photo it names and compare it with the user's file.

   Private text still readable → build again with the reference's way to hide it.
2. Tell the user the path and how to watch: double-click, F11 for full screen. Pass on what the command listed after 「畫面裡沒有重現」; when it listed nothing, nothing is missing.
3. Ask them to look once more before they share it: private text is found by rules, and rules miss some.
4. They want a video file → [references/video.md](references/video.md).

Done when the user has the path, what is missing, and the reminder.

## Introduce the shows

Talk the way one person tells a friend about it: short sentences, everyday words, what they give and what they will see. Leave out file formats, options, commands and style codes. Cover all three, then ask the one question that decides: what do they have at hand?

The tone, for a user who writes Chinese:

> 簡單說，我可以把你做好的東西，變成一段看起來超厲害的動畫，朋友看了會問「這怎麼弄的」。
>
> - 你有一份 Excel → 一群鼠標幫你把資料合併、算好、畫成圖
> - 你有一支影片 → 一群鼠標把它一段一段剪出來
> - 你有一個網頁 → 看著它從空白一塊一塊蓋好
>
> 每一種都有帥氣版和可愛版。東西是真的，數字也是真的，只有「誰在動手」是演的。
>
> 你手邊有哪一種？沒有也沒關係，我先放一段範例給你看。

They have nothing yet, or want to see it first → build one from `<skill>/examples/` (invented material for every show; the references name the files) and tell them it is an example. Then go on with step 1.
