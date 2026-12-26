# Film: cut a video

A crew edits the user's film again in a film editor window: import the clips, cut each at its real in and out points, join the shots, lay the sounds, set speeds and subtitles, play it back, export. An operation starts as soon as what it needs is there, so several are under way at once; the status line names the one that started last. Every pointer has one job, told by its name tag; those beside the operations look through clips, measure shots, listen to the sound, hold a cut against its accent and check subtitles.

1. **Collect the files**: the finished film, always as an exported video, and whatever it was made from:
   - the CapCut or 剪映 draft it was cut in: the draft folder, `draft_content.json` or `draft_info.json`. The cuts, clips, speeds and texts are then the project's own.
   - or else the clips. A shot that matches one for certain is traced to the second it was taken from; an enlarged, strongly graded or very short shot may stay open.
   - the music or voice files, and the subtitles (`.srt`, `.vtt`).

   For open shots, and from the film alone, the cuts are judged from the pictures, and the ending says so. When you cut the film yourself in this session, you know these files: use them. Done when you hold the paths.
2. **Build the page**:

   ```bash
   python "${CLAUDE_SKILL_DIR}/scripts/film.py" "<film.mp4>" --clips "<clip>" "<clip>" --sounds "<music>" --subtitles "<film.srt>" --style <tech|cozy>
   ```

   `tech` is 「一支影片的誕生」, `cozy` 「貓咪的剪輯工作室」. Example: `examples/film/cafe.mp4` with `clip1.mp4` to `clip9.mp4`, `music.m4a`, `rain.m4a` and `cafe.srt`.

   With a project, give `--project "<draft folder or JSON file>"` in place of `--clips`. Clips are read from where the project says they lie; one that has moved shows as 離線 with pictures taken from the film. A project the command cannot read, or one whose length or cuts are not those of the film, is refused with the reason: build from the film then, with its clips when you have them, and tell the user the cuts were measured instead of read, and that a project saved again in its program may give the real ones.
3. **Mind what the pictures show.** Nothing here recognises faces, screens or papers: the page carries the film's pictures as they are. Watch the film's stills yourself, and ask the user which stretches must not be seen; `--hide 12-15.5` pixelates those seconds. Parts of the clips that were not used, and the time of a subtitle with a phone number, account, password, address, name or the like, are pixelated without asking. Read every subtitle before you build, and put the time of each one that still tells a name, number, code or address in `--hide`, which masks its words and its pictures.

Then go on with step 4 of SKILL.md. The page is silent.

## What is real

Real: every picture, cut, length, clip, speed, sound level, cut on an accent of the sound and subtitle, measured from the files or read from the project. What the pointers measure or read aloud is real as well. Acted: the pointers, the tools they pick, and the order and speed of the work.
