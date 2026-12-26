"""Read a finished film, and the clips, sounds and subtitles it was made from, as the data of a show.

read_film(path, clips=(), sounds=(), subtitles=None, hide=(), project=None) -> (show data, names of what could not be reproduced)

Which clip a shot comes from, where in the clip and how fast it plays, is measured by comparing pictures, and where a sound
lies by comparing waveforms. What does not match with certainty is left open; file names are never looked at or passed on.
With a project the cuts, clips and texts are the project's own instead.
Pictures in a range to hide, under a subtitle with private data, or cut away from a clip are pixelated before they are encoded.
"""
import base64
import bisect
import collections
import html
import io
import math
import pathlib
import re
import subprocess

import numpy as np
from PIL import Image

from readers.cutlist import Refused, is_project, read_project
from video import Failed, find_ffmpeg
from readers.private import masked_words

SMALL = 32
PLAY, THUMB = 640, 160
MOST_PLAY, MOST_SHOTS, MOST_SUBTITLES = 160, 320, 400
COLS, ROWS = 8, 5
BLOCKS = 20
MARGIN = .1
MOST_CLIPS, CLIP_PICTURES, MOST_SOUNDS, MOST_EXTRAS = 12, 8, 4, 60
# Distances are 1 - correlation of two small frames: the same frame encoded twice lies below .001, another scene above .1.
UNLIKE, NOISE, STILL, SAME = .06, 2e-5, 1e-4, 1e-5
ANOTHER, RATHER, SLIP, ROOM = .1, 1.5, 2, .2
SWITCH, CLEAR = 6, 5
UNEXPLAINED = .25
HEARING, SILENT, LOOP = 4000, 1e-4, 60
LEVELS = 600
HOP, NEAR, CHANCE = .01, .05, .001
RATES = (.25, 1 / 3, .5, 2 / 3, .75, .8, .9, 1, 1.1, 1.2, 1.25, 1.5, 1.75, 2, 2.5, 3, 4)


def ffmpeg(*args, **how):
    try:
        program = find_ffmpeg()
    except Failed:
        raise Refused("找不到 ffmpeg：請先執行 pip install imageio-ffmpeg") from None
    return subprocess.Popen([program, "-hide_banner", "-nostdin", "-threads", "4", *map(str, args)], stdin=subprocess.DEVNULL, **how)


def pieces(name, size, *args, first=0):
    """What ffmpeg writes, in pieces of `size` bytes, so that a long file is never held as a whole."""
    process = ffmpeg("-v", "error", "-ss", first, "-i", pathlib.Path(name).absolute(), *args, "-", stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    with process.stdout:
        while piece := process.stdout.read(size):
            yield piece
    if process.wait():
        raise Refused(f"讀到一半讀不出來：{name}，請重新輸出這個檔案再試一次")


def described(name, kind):
    """What ffmpeg says about a file that has a stream of this kind."""
    if not pathlib.Path(name).is_file():
        raise Refused(f"找不到檔案：{name}，請檢查路徑和檔名")
    asked = ["-map", "0:V:0", "-vf", "scale=round(iw*sar):ih", "-frames:v", "1"] if kind == "畫面" else ["-map", "0:a:0", "-t", "0.1"]
    process = ffmpeg("-i", pathlib.Path(name).absolute(), *asked, "-f", "null", "-", stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    said = process.communicate()[1].decode("utf-8", "replace")
    if process.returncode and "matches no streams" in said:
        raise Refused(f"這個檔案沒有{kind}：{name}，請換一個有{kind}的檔案")
    if process.returncode:
        raise Refused(f"檔案讀不出來：{name}，請確認它能正常播放，或重新輸出成 mp4")
    return said


class Moving:
    """A file with moving pictures as a player shows it: turned upright, with square pixels, at a steady rate."""

    def __init__(self, name):
        said = described(name, "畫面")
        given, _, made = said.partition("Output #0")
        stream = next(line for line in re.findall(r"^ +Stream #0:\d+.*?: Video: (.*)$", given, re.M) if "(attached pic)" not in line)
        rates = [float(told[1]) for told in (re.search(r"([\d.]+) fps", stream), re.search(r"([\d.]+) tbr", stream)) if told]
        if not rates:
            raise Refused(f"檔案讀不出來：{name}，請重新輸出成 mp4")
        # The average is off by a little when the last frame is held; read at it, one frame would come twice.
        rate = rates[-1] if abs(rates[-1] / rates[0] - 1) < .02 else rates[0]
        length = re.search(r"Duration: (\d+):(\d+):([\d.]+)", given)
        self.told = sum(float(part) * unit for part, unit in zip(length.groups(), (3600, 60, 1))) if length else 0
        self.name, self.fps, self.sounds = name, rate, bool(re.search(r"^ +Stream #0:\d+.*?: Audio: ", given, re.M))
        slowed = round(self.fps * 1.001) * 1000 / 1001
        if abs(slowed - self.fps) < .006:
            self.fps = slowed
        self.w, self.h = map(int, re.search(r"Video: .*?, (\d+)x(\d+)", made).groups())

    def pictures(self, w, h, *, crop="null", picked="null"):
        filters = f"fps={self.fps!r}:start_time=0,{picked},scale=round(iw*sar):ih,setsar=1,{crop},scale={w}:{h}:flags=area"
        for piece in pieces(self.name, w * h * 3, "-map", "0:V:0", "-vf", filters, "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24"):
            yield np.frombuffer(piece, np.uint8).reshape(h, w, 3)

    def read(self, w, h, crop="null"):
        """Every frame, small; from here on the length of the file is known by count."""
        small = bytearray()
        for picture in self.pictures(w, h, crop=crop):
            small += picture.tobytes()
        self.small = np.frombuffer(small, np.uint8).reshape(-1, h, w, 3)
        self.frames, self.seconds = len(self.small), len(self.small) / self.fps

    def chosen(self, numbers, w, h, crop="null"):
        """The pictures of these frames, given in rising order."""
        picked = "+".join(f"eq(n,{n})" for n in numbers)
        yield from zip(numbers, self.pictures(w, h, crop=crop, picked=f"select='{picked}'") if numbers else (), strict=True)


class Named:
    """A clip as a project names it. Its pictures are fetched one by one; without a readable file they are black."""

    def __init__(self, clip, film):
        self.file, self.w, self.h, self.fps = None, film.w, film.h, film.fps
        if clip["file"]:
            try:
                source = Moving(clip["file"])
                self.file, self.w, self.h, self.fps = clip["file"], source.w, source.h, source.fps
            except Refused:
                # The caller counts it among the clips that could not be opened.
                pass
        self.seconds = clip["seconds"]
        self.frames = max(1, round(self.seconds * self.fps))

    def chosen(self, numbers, w, h, crop="null"):
        for n in numbers:
            filters = f"scale=round(iw*sar):ih,setsar=1,{crop},scale={w}:{h}:flags=area"
            args = ("-map", "0:V:0", "-vf", filters, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24")
            try:
                raw = b"".join(pieces(self.file, w * h * 3, *args, first=n / self.fps)) if self.file else b""
            except Refused:
                # A path the user did not type is never told.
                raise Refused("剪輯檔用到的一個素材讀到一半讀不出來，請確認素材都能播放，或改用 --clips 只給能播放的素材") from None
            yield n, np.frombuffer(raw or bytes(w * h * 3), np.uint8).reshape(h, w, 3)


def fitted(w, h, longest):
    scale = min(1, longest / max(w, h))
    return tuple(max(2, 2 * int(side * scale / 2)) for side in (w, h))


def pixelated(picture):
    h, w = picture.shape[:2]
    blocks = [max(1, round(side * BLOCKS / max(w, h))) for side in (w, h)]
    return np.asarray(Image.fromarray(picture).resize(blocks, Image.BOX).resize((w, h), Image.NEAREST))


def sheets(pictures, w, h, rows):
    """The pictures in reading order on JPEG sheets of COLS x rows."""
    out, sheet, full = [], None, COLS * rows

    def finish():
        packed = io.BytesIO()
        Image.fromarray(sheet).save(packed, "JPEG", quality=78)
        out.append("data:image/jpeg;base64," + base64.b64encode(packed.getvalue()).decode())
    for i, picture in enumerate(pictures):
        if i % full == 0:
            if i:
                finish()
            sheet = np.zeros((rows * h, COLS * w, 3), np.uint8)
        y, x = i % full // COLS * h, i % COLS * w
        sheet[y:y + h, x:x + w] = picture
    if sheet is not None:
        finish()
    return out


def cuts_seen(small):
    """Frames where the picture changes at once and stays changed, in more than one of six bands: a subtitle changes one."""
    steps = np.stack([np.abs(after.astype(np.int16) - before).mean(axis=(1, 2)) for before, after in zip(small, small[1:])])
    bands = np.stack([band.mean(1) for band in np.array_split(steps, 6, axis=1)], 1)
    around = np.pad(bands, ((4, 4), (0, 0)))
    near = np.max([around[4 + k:len(around) - 4 + k] for k in (-4, -3, -2, -1, 1, 2, 3, 4)], axis=0)
    sharp = np.sort(bands / (near + .3), axis=1)[:, -2]
    unit = unit_frames(small, 1)
    return [n for n in (np.flatnonzero(sharp > 2) + 1).tolist() if not flashes(small, unit, n)]


def flashes(small, unit, cut):
    """Whether only the light changes: the picture below it moves on as before, or is back at once."""
    apart = 1 - unit[cut:cut + 12] @ unit[cut - 1]
    around = unit[max(0, cut - 5):cut + 5]
    usual = np.sort(1 - (around[1:] * around[:-1]).sum(1))[-2]
    return abs(small[cut].mean() - small[cut - 1].mean()) > 10 and (apart.min() < .5 * apart[0] or apart[0] < 2 * usual)


def unit_frames(small, part=.8):
    """Frames as vectors of length 1 without their mean, so that brightness and contrast do not count; the top `part` of the picture."""
    rows = small[:, :round(small.shape[1] * part)].astype(np.float32)
    rows = rows.reshape(len(rows), math.prod(rows.shape[1:]))
    rows -= rows.mean(1, keepdims=True)
    return rows / np.maximum(np.linalg.norm(rows, axis=1, keepdims=True), 1e-3)


Line = collections.namedtuple("Line", "clip slope start")
Line.__doc__ = "The guess that film frame n shows frame start + slope * n of a clip."


class Match:
    """Finds for every stretch of the film the clip, the place in it and the speed."""

    def __init__(self, film, clips):
        self.film, self.clips, self.unit = film, clips, unit_frames(film.small)
        self.flat = film.small.reshape(film.frames, -1).std(1) < 1.5

    def distance(self, line, frames):
        """How unlike the film's frames and those of the line are; 1 where the clip has ended, UNLIKE where the film is blank."""
        clip = self.clips[line.clip]
        there = np.floor(line.start + line.slope * frames + .5).astype(int)
        inside = (there >= -1) & (there <= clip.frames)
        out = np.ones(len(frames), np.float32)
        out[inside] = 1 - np.einsum("ij,ij->i", self.unit[frames[inside]], unit_frames(clip.small[there[inside].clip(0, clip.frames - 1)]))
        out[self.flat[frames]] = UNLIKE
        return np.maximum(out, 0)

    def cost(self, line, a, b):
        return np.log(self.distance(line, np.arange(a, b)) + NOISE)

    def slopes(self, clip):
        return np.array(RATES) * self.clips[clip].fps / self.film.fps

    def guesses(self):
        """Lines that fit a third of a second of film well, with the film frames they fit around."""
        reach = max(1, round(self.film.fps / 12))
        ticks = np.arange(-2, 3) * reach
        centres = np.arange(2 * reach, self.film.frames - 2 * reach, 2 * reach)
        found = [[] for _ in centres]
        for number, clip in enumerate(self.clips):
            slopes, most = self.slopes(number), min(300, clip.frames)
            for first in range(0, len(centres), 64):
                some = centres[first:first + 64]
                near = np.concatenate([self.unit[some] @ unit_frames(clip.small[i:i + 8192]).T for i in range(0, clip.frames, 8192)], 1)
                for k in np.flatnonzero(near.max(1) > 1 - UNLIKE):
                    middle = some[k]
                    starts = np.argpartition(-near[k], most - 1)[:most]
                    there = np.floor(starts[:, None, None] + slopes[:, None] * ticks + .5).astype(int)
                    wanted, places = np.unique(there.clip(0, clip.frames - 1), return_inverse=True)
                    apart = 1 - unit_frames(clip.small[wanted]) @ self.unit[middle + ticks].T
                    each = apart[places.reshape(there.shape), np.arange(5)]
                    each[(there < 0) | (there >= clip.frames)] = 1
                    score = each.mean(2)
                    for rate in {int(np.unravel_index(score.argmin(), score.shape)[1]), RATES.index(1)}:
                        best = score[:, rate].argmin()
                        found[first + k].append((float(score[best, rate]), Line(number, float(slopes[rate]), float(starts[best] - slopes[rate] * middle)), int(middle)))
        for each in found:
            fit = min(each)[0] if each else 1
            yield from ((line, middle, middle + 1) for score, line, middle in each if score < min(UNLIKE, 4 * fit + 1e-3))

    def path(self, guesses, reach):
        """The cheapest way through the film along the guessed lines, or along none: [line or None, first frame, end frame]."""
        spans = {}
        for line, a, b in guesses:
            line = Line(line.clip, round(line.slope, 6), round(line.start, 2))
            low, high = spans.get(line, (a, b))
            spans[line] = min(low, a), max(high, b)
        lines = [None, *spans]
        starts, ends = collections.defaultdict(list), collections.defaultdict(list)
        costs, first = [None], [0]
        for i, (line, (a, b)) in enumerate(spans.items(), 1):
            a, b = max(0, a - reach), min(self.film.frames, b + reach)
            starts[a].append(i)
            ends[b].append(i)
            costs.append(self.cost(line, a, b))
            first.append(a)
        total, came = {0: 0.}, []
        for n in range(self.film.frames):
            best = min(total, key=total.get)
            change = total[best] + SWITCH if n else 0.
            live = [i for i in total if i not in ends[n]] + starts[n]
            before = {i: i if total.get(i, math.inf) <= change else best for i in live}
            total = {i: min(total.get(i, math.inf), change) + (float(costs[i][n - first[i]]) if i else math.log(UNLIKE)) for i in live}
            came.append(before)
        at, out = min(total, key=total.get), []
        for n in range(self.film.frames - 1, -1, -1):
            if out and out[-1][0] == at:
                out[-1][1] = n
            else:
                out.append([at, n, n + 1])
            at = came[n][at]
        return [[lines[i], a, b] for i, a, b in reversed(out)]

    def refined(self, line, a, b):
        """The line moved by up to 3 frames at each end, to a usual speed unless another one fits clearly better."""
        frames = np.unique(np.linspace(a, b - 1, min(b - a, 60)).round().astype(int))
        shifts = np.arange(-4, 5)
        table = np.stack([self.distance(line._replace(start=line.start + shift), frames) for shift in shifts])

        def score(slope, start):
            moved = np.floor(start + slope * frames + .5) - np.floor(line.start + line.slope * frames + .5) + 4
            return math.inf if moved.min() < 0 or moved.max() > 8 else float(table[moved.astype(int), np.arange(len(frames))].mean())
        middle = line.start + line.slope * (a + b - 1) / 2
        slopes = self.slopes(line.clip)
        usual = [(score(slope, start), abs(shift), slope, start) for slope in slopes for shift in np.arange(-3, 3.1, .25)
                 for start in [middle + shift - slope * (a + b - 1) / 2]]
        free = [(score(slope, start), abs(low) + abs(high), slope, start) for low in np.arange(-3, 3.1, .5) for high in np.arange(-3, 3.1, .5)
                for slope in [line.slope + (high - low) / max(1, b - 1 - a)] for start in [line.start + line.slope * a + low - slope * a]
                if slopes[0] <= slope <= slopes[-1]]
        clip = self.clips[line.clip]
        there = np.floor(line.start + line.slope * frames + .5).astype(int).clip(0, clip.frames - 1)
        still = unit_frames(clip.small[there]).var(0).sum() < STILL
        enough = math.inf if still else 1.1 * min(usual)[0] + NOISE
        usual = min(usual, key=lambda guess: (guess[0] > enough, abs(math.log(guess[2] * self.film.fps / clip.fps)), *guess))
        _, _, slope, start = usual if still else min([usual, *(guess for guess in free if guess[0] + NOISE < .7 * (usual[0] + NOISE))])
        return Line(line.clip, float(slope), float(start))

    def settled(self, line, a, b):
        """The line at the speed that fits best and whether that speed is only about right, because others fit as well or it is no usual one."""
        clip, slopes = self.clips[line.clip], self.slopes(line.clip)
        frames = np.unique(np.linspace(a + (b - a > 8), b - 1 - (b - a > 8), min(b - a, 200)).round().astype(int))
        source = unit_frames(clip.small[np.floor(line.start + line.slope * frames + .5).astype(int).clip(0, clip.frames - 1)])
        if source.var(0).sum() < STILL:
            return line, False
        middle, half = (a + b - 1) / 2, (b - a) / 2
        lines = [Line(line.clip, slope, line.start + line.slope * middle + shift - slope * middle)
                 for slope in [*slopes, line.slope] if abs(slope - line.slope) * half < 2 * clip.fps for shift in sorted(np.arange(-4, 4.1, .25), key=abs)]
        there = np.floor([[one.start + one.slope * n + .5 for n in frames] for one in lines]).astype(int)
        first, last = max(0, there.min()), min(clip.frames, there.max() + 1)
        apart = 1 - self.unit[frames] @ unit_frames(clip.small[first:last]).T
        fits = np.where((there >= first) & (there < last), apart[np.arange(len(frames)), (there - first).clip(0, last - first - 1)], 1)
        kept = max(1, round(.9 * len(frames)))
        scores, best = np.sort(fits, axis=1)[:, :kept].mean(1), {}
        for i, one in enumerate(lines):
            if one.slope not in best or scores[i] < scores[best[one.slope]]:
                best[one.slope] = i
        top = min(best.values(), key=lambda i: (round(float(scores[i]), 7), abs(math.log(lines[i].slope * self.film.fps / clip.fps))))
        clean = np.argsort(fits[top])[:kept]
        more = fits[list(best.values())][:, clean] - fits[top, clean]
        worse, better = (more > 1e-7).sum(1), (more < -1e-7).sum(1)
        told = ((worse - better > 3 * np.sqrt(worse + better)) | (more.mean(1) > 3 * more.std(1) / math.sqrt(kept) + 1e-9)
                | (more.mean(1) > CLEAR * max(SAME, fits[top, clean].mean())))
        alike = [lines[i] for i, clear in zip(best.values(), told) if not clear]
        plain = [one for one in alike if one.slope == slopes[RATES.index(1)]]
        chosen = plain[0] if plain else lines[top]
        return chosen, lines[top].slope != slopes[RATES.index(1)] and (len(alike) > 1 or chosen.slope not in slopes)

    def joined(self, path):
        """Neighbours of one clip are one shot when either line, or the one through both ends, explains both, or when it runs on but for a frame or two."""
        out = []
        for line, a, b in path:
            if out and line and out[-1][0] and out[-1][0].clip == line.clip:
                other, start, _ = out[-1]
                if (self.cost(other, a, b) - self.cost(line, a, b)).mean() < .25:
                    out[-1][2] = b
                    continue
                slope = (line.start + line.slope * (b - 1) - other.start - other.slope * start) / (b - 1 - start)
                whole = Line(line.clip, slope, other.start + (other.slope - slope) * start)
                if max((self.cost(whole, start, a) - self.cost(other, start, a)).mean(), (self.cost(whole, a, b) - self.cost(line, a, b)).mean()) < .25:
                    out[-1] = [whole, start, b]
                    continue
                slip = line.start + line.slope * a - other.start - other.slope * a
                if (abs(line.slope / other.slope - 1) < .1 or min(a - start, b - a) < .3 * self.film.fps) and abs(slip) < .13 * self.clips[line.clip].fps:
                    out[-1] = [other if a - start > b - a else line, start, b]
                    continue
                if (self.cost(line, start, a) - self.cost(other, start, a)).mean() < .25:
                    out[-1] = [line, start, b]
                    continue
            out.append([line, a, b])
        return out

    def certain(self, line, a, b):
        """The pictures are alike, and what moves in the film moves the same way in the clip.

        Another take shares only the backdrop; a frozen picture is not the clip playing very slowly; and where half a second
        changes the clip hardly more than film and clip differ all along, as in an enlarged shot, the second cannot be told.
        """
        frames = np.arange(a, b)
        apart = self.distance(line, frames)
        clip = self.clips[line.clip]
        there = np.floor(line.start + line.slope * frames + .5).astype(int).clip(0, clip.frames - 1)
        film, source = self.unit[frames], unit_frames(clip.small[there])
        unlike = ((film - source).mean(0) ** 2).sum() / 2
        for away in (-round(clip.fps / 2), round(clip.fps / 2)):
            inside = (there + away >= 0) & (there + away < clip.frames)
            if inside.any():
                near = np.median(1 - np.einsum("ij,ij->i", source[inside], unit_frames(clip.small[there[inside] + away])))
                if SAME < near < CLEAR * unlike:
                    return False
        film, source = film - film.mean(0), source - source.mean(0)
        if line.slope < 1.01 * self.slopes(line.clip)[0] and film.var(0).sum() < STILL < source.var(0).sum():
            return False
        moving, differing = (film ** 2).sum(1).mean(), ((film - source) ** 2).sum(1).mean()
        return np.median(apart) < UNLIKE / 2 and (differing < .5 * moving or moving < 4e-4)

    def shots(self):
        second = round(self.film.fps)
        path = self.path(self.guesses(), second)
        for _ in range(3):
            path = self.path([(self.refined(line, a, b), a, b) for line, a, b in path if line], 2 * second)
        path = self.joined(path)
        out = []
        for line, a, b in path:
            line, about = self.settled(self.refined(line, a, b), a, b) if line else (None, False)
            line = line if line and self.certain(line, a, b) else None
            if out and line is None and out[-1][0] is None:
                out[-1][2] = b
            else:
                out.append([line, a, b, about])
        return out


def shots_of(film, clips):
    """The shots with the clip's number; where no clip is certain, cut as the pictures tell."""
    seen, out = cuts_seen(film.small), []
    for line, a, b, about in Match(film, clips).shots() if clips else [[None, 0, film.frames, False]]:
        if line:
            clip = clips[line.clip]
            start = min(max(0, (line.start + line.slope * a) / clip.fps), clip.seconds)
            out.append({"at": a, "end": b, "clip": line.clip, "from": start, "rate": line.slope * film.fps / clip.fps, **({"about": True} if about else {})})
        else:
            edges = [a, *(n for n in seen if a + 2 * (a > 0) < n < b - 2 * (b < film.frames)), b]
            out += [{"at": low, "end": high, "clip": None} for low, high in zip(edges, edges[1:])]
    return out


def in_clip(shot):
    """The first and last second of the clip that the shot shows."""
    return shot["from"], shot["from"] + (shot["end"] - shot["at"]) * shot["rate"]


def play_numbers(shots, frames):
    """The frames shown large: at least one of every shot, or of the longer ones when there are more than MOST_SHOTS, and more of the longer ones."""
    count = min(frames, max(MOST_PLAY, min(MOST_SHOTS, len(shots))))
    if len(shots) > count:
        starts = [shot["at"] for shot in shots]
        kept = {bisect.bisect(starts, int((i + .5) * frames / count)) - 1 for i in range(count)}
        left, free = [n for n in range(len(shots)) if n not in kept], count - len(kept)
        kept |= {left[int((i + .5) * len(left) / free)] for i in range(free)}
        return [(shots[n]["at"] + shots[n]["end"]) // 2 for n in sorted(kept)]
    counts = [1] * len(shots)
    for _ in range(count - len(shots)):
        counts[max(range(len(shots)), key=lambda i: (shots[i]["end"] - shots[i]["at"]) / counts[i])] += 1
    return [shot["at"] + int((k + .5) * (shot["end"] - shot["at"]) / many) for shot, many in zip(shots, counts) for k in range(many)]


def keep_clips(shots, clips, missing):
    """The used clips in the order of their first use, at most MOST_CLIPS; the shots are renumbered."""
    lasting = collections.Counter()
    for shot in shots:
        if shot["clip"] is not None:
            lasting[shot["clip"]] += shot["end"] - shot["at"]
    kept = {number for number, _ in lasting.most_common(MOST_CLIPS)}
    order = [number for number in lasting if number in kept]
    for number in range(len(clips)):
        if number not in lasting:
            missing.append(f"第 {number + 1} 個素材（沒找到它用在哪裡）")
        elif number not in kept:
            missing.append(f"第 {number + 1} 個素材（最多放 {MOST_CLIPS} 個，留下用得最久的）")
    for shot in shots:
        if shot["clip"] in kept:
            shot["clip"] = order.index(shot["clip"])
        elif shot["clip"] is not None:
            shot["clip"] = None
            for key in ("from", "rate", "about", "back", "place"):
                shot.pop(key, None)
    return [clips[number] for number in order]


def shaped(clip, film):
    """The filter that crops a clip to the film's shape."""
    ratio = film.w / film.h
    return "null" if abs(clip.w / clip.h / ratio - 1) < .01 else f"crop='min(iw,ih*{ratio})':'min(ih,iw/{ratio})'"


def thumbs_of(clips, shots, covered, film):
    """The clips as the page lists them, and their pictures: clear ones come from the film, which may cover what the clip shows."""
    w, h = fitted(film.w, film.h, THUMB)
    listed, spots, pictures = [], [], []
    for number, clip in enumerate(clips):
        mine = [shot for shot in shots if shot["clip"] == number]
        used = [in_clip(shot) for shot in mine]
        count = min(CLIP_PICTURES, clip.frames)
        offline = {"offline": True} if isinstance(clip, Named) and not clip.file else {}
        listed.append({"seconds": round(clip.seconds, 3), "first": len(spots), "count": count, "used": [[round(at, 3) for at in span] for span in used], **offline})
        for n in (int((i + .5) * clip.frames / count) for i in range(count)):
            shot = next((shot for shot, (a, b) in zip(mine, used) if a <= n / clip.fps and (n + 1) / clip.fps <= b), None)
            into = shot and (n / clip.fps - shot["from"]) / shot["rate"]
            at = shot and (shot["end"] - into - 1 / film.fps if shot.get("back") else shot["at"] + into)
            spots.append((clip, n) if shot is None else (film, min(math.ceil(shot["end"] * film.fps - .01) - 1, round(at * film.fps))))
    for source in {id(source): source for source, _ in spots}.values():
        crop = "null" if source is film else shaped(source, film)
        for n, picture in source.chosen(sorted({n for one, n in spots if one is source}), w, h, crop):
            clear = source is film and not overlaps(covered, n / film.fps, (n + 1) / film.fps)
            pictures += [(i, picture if clear else pixelated(picture)) for i, spot in enumerate(spots) if spot == (source, n)]
    pictures = [picture for _, picture in sorted(pictures, key=lambda one: one[0])]
    rows = math.ceil(len(pictures) / COLS)
    return listed, {"w": w, "h": h, "cols": COLS, "rows": rows, "count": len(pictures), "sheets": sheets(pictures, w, h, rows)}


def waveform(name):
    filters = f"aresample={HEARING}:async=1:first_pts=0"
    return np.frombuffer(b"".join(pieces(name, 1 << 16, "-map", "0:a:0", "-af", filters, "-ac", "1", "-f", "f32le")), np.float32).astype(np.float64)


def places(film, sound, sure=9):
    """Where in the film the sound starts, in samples: one place for every way it was moved, or time a loop comes round."""
    size = max(8 * HEARING, len(film) // 40)
    length = 1 << (len(sound) + size).bit_length()
    whole, found = np.conj(np.fft.rfft(sound, length)), {}
    for first in range(0, max(1, len(film) - size // 2), size // 2):
        block = film[first:first + size]
        if block.std() < SILENT:
            continue
        cross = np.fft.rfft(block, length) * whole
        alike = np.fft.irfft(cross / (np.abs(cross) + 1e-9 * np.abs(cross).max() + 1e-30), length)
        peak = int(alike.argmax())
        others = np.delete(alike, np.arange(peak - 20, peak + 21) % length).max()
        height = alike[peak] / alike.std()
        # Music in the same key and beat reaches 30 at many places alike; a loop repeated to the sample is far above that.
        if height < sure or alike[peak] < 1.8 * others and height < LOOP:
            continue
        turns = 2j * np.pi * np.arange(len(cross)) / length
        parts = np.linspace(-.5, .5, 11)
        least, room = .15 * alike[peak], min(length // 2 - 1, max(HEARING // 10, int(.9 * len(sound))))
        while alike[peak] >= least:
            part = parts[np.argmax([(cross * np.exp(turns * (peak + part))).real.sum() for part in parts])]
            lag = first + (peak - length if peak >= size else peak) + part
            near = next((other for other in found if abs(other - lag) < 3), lag)
            found[near] = max(found.get(near, 0), height)
            if height < LOOP:
                break
            alike[np.arange(peak - room, peak + room + 1) % length] = 0
            peak = int(alike.argmax())
    return sorted(found, key=found.get, reverse=True)


def moved(sound, lag, length):
    """The sound as it would lie in the film, shifted by whole samples and a part of one."""
    full, whole = math.floor(lag), 1 << (len(sound) + 2).bit_length()
    turned = np.fft.rfft(sound, whole) * np.exp(-2j * np.pi * np.arange(whole // 2 + 1) / whole * (lag - full))
    sound, out = np.fft.irfft(turned, whole)[:len(sound) + 1], np.zeros(length)
    first, last = max(0, full), min(length, full + len(sound))
    if first < last:
        out[first:last] = sound[first - full:last - full]
    return out


def smooth(values, seconds):
    half = round(seconds * HEARING / 2)
    total = np.concatenate([np.zeros(half + 1), np.cumsum(values), np.full(half, values.sum())])
    return total[2 * half + 1:] - total[:-2 * half - 1]


def loudness(left, film, sound):
    """How loud the sound plays in what is left of the film, per sample; 0 where it was cut away."""
    both, own = left * sound, sound ** 2
    shared, power = smooth(both, .5), smooth(own, .5)
    alike = shared / np.sqrt(np.maximum(power * smooth(left ** 2, .5), 0) + 1e-12)
    present = (alike > .2) & (shared ** 2 > 1e-3 * power * smooth(film ** 2, .5)) & (power > HEARING * SILENT ** 2)
    out, slack = np.zeros(len(film)), HEARING // 4
    edges = np.flatnonzero(np.diff(np.concatenate([[False], present, [False]]).astype(int)))
    for a, b in edges.reshape(-1, 2):
        if b - a < HEARING // 10 or not own[a:b].any():
            continue
        usual = both[a:b].sum() / own[a:b].sum()
        low, high = max(0, a - slack), min(len(film), b + slack)
        gained = np.concatenate([[0], np.cumsum(both[low:high] - usual / 8 * own[low:high])])
        middle = (a + b) // 2 - low
        first, last = low + int(gained[:middle + 1].argmin()), low + middle + int(gained[middle:].argmax())
        inside = slice(first, last)
        out[inside] = np.maximum(0, smooth(both[inside], .3) / (smooth(own[inside], .3) + 1e-9))
    return out


def levels(wave):
    """The effective level in LEVELS even pieces."""
    edges = np.linspace(0, len(wave), LEVELS + 1).astype(int)
    return np.sqrt(np.add.reduceat(wave ** 2, edges[:-1]) / np.diff(edges))


def tracks_of(film, sounds, missing):
    """The sounds found in the film, the loudest first taken out so that a quiet one below it shows; else the film's own sound."""
    waves = []
    for name in sounds:
        described(name, "聲音")
        waves.append(waveform(name))
    length = round(film.seconds * HEARING)
    heard = waveform(film.name)[:length] if film.sounds else np.zeros(0)
    heard = np.pad(heard, (0, length - len(heard)))
    left, found, waiting = heard.copy(), {}, set(range(len(waves)))
    while waiting:
        best = {}
        for number in waiting:
            rest, out = left.copy(), np.zeros(length)
            for sure in (9, LOOP, LOOP):
                before = out.copy()
                for lag in places(rest, waves[number], sure):
                    sound = moved(waves[number], lag, length)
                    played = sound * loudness(rest, heard, sound)
                    rest -= played
                    out += played
                if np.array_equal(before, out):
                    break
            if out.any():
                best[number] = out
        if not best:
            break
        number = max(best, key=lambda one: (best[one] ** 2).sum())
        found[number] = best[number]
        left -= best[number]
        waiting.remove(number)
    missing += [f"第 {number + 1} 個聲音（沒聽到它用在哪裡）" for number in sorted(waiting)]
    if not found and heard.std() < SILENT:
        return []
    shown = [(levels(found[number]), True) for number in sorted(found)]
    if not found or left.std() > UNEXPLAINED * heard.std():
        shown.append((levels(left if found else heard), False))
    loudest = max(wave.max() for wave, _ in shown)
    return [{"wave": [round(float(level), 2) for level in wave / loudest], "file": file} for wave, file in shown]


def accents(wave):
    """The seconds at which the sound suddenly swells: the clear peaks of how fast its level rises."""
    step = round(HOP * HEARING)
    level = np.sqrt((wave[:len(wave) // step * step].reshape(-1, step) ** 2).mean(1)) if len(wave) >= step else np.zeros(1)
    level = level / max(level.max(), SILENT)
    reach = round(NEAR / HOP)
    # How much louder the moment is than the quietest one just before it.
    before = np.min([np.pad(level, (back, 0), mode="edge")[:len(level)] for back in range(1, 4)], 0)
    rise = np.maximum(0, level - before)
    around = np.max([np.pad(rise, (max(0, away), max(0, -away)))[max(0, -away):][:len(rise)] for away in range(-reach, reach + 1)], 0)
    return [number * HOP for number in np.flatnonzero((rise == around) & (rise > max(.05, rise.mean() + 1.5 * rise.std())))]


def beats_of(film, shots):
    """The cuts that lie on an accent of the film's sound; none unless they do so far more often than any moments would."""
    cuts = [shot["at"] for shot in shots[1:]]
    found = accents(waveform(film.name)[:round(film.seconds * HEARING)]) if film.sounds and cuts else []
    if not found:
        return []
    hit = [at for at in cuts if min(abs(at - one) for one in found) <= NEAR]
    told, share = len(hit) / len(cuts), min(.99, len(found) * (2 * NEAR + HOP) / film.seconds)
    if told <= share:
        return []
    # The bound of Chernoff: the binomial sum itself overflows with a thousand cuts.
    chance = math.exp(-len(cuts) * (told * math.log(told / share) + (told < 1 and (1 - told) * math.log((1 - told) / (1 - share)))))
    return hit if chance < CHANCE else []


TIME = r"(?:(\d+):)?(\d+):(\d+)[,.](\d+)"
CUE = re.compile(rf"^[ \t]*{TIME}[ \t]*-->[ \t]*{TIME}[^\n]*\n(.*?)(?=\n[ \t]*\n|\n\d+[ \t]*\n[ \t]*[\d:]+[,.]\d+[ \t]*-->|\Z)", re.M | re.S)


def cues_in(name):
    """What a subtitle file says and when."""
    if not pathlib.Path(name).is_file():
        raise Refused(f"找不到檔案：{name}，請檢查路徑和檔名")
    raw = pathlib.Path(name).read_bytes()
    for encoding in ("utf-16",) if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp950"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            text = ""
    found = CUE.findall(re.sub(r"\r\n?", "\n", text) + "\n\n")
    if not found:
        raise Refused(f"字幕檔讀不出來：{name}，請給 .srt 或 .vtt 檔")
    return [(*(int(h or 0) * 3600 + int(m) * 60 + int(s) + float("0." + part) for h, m, s, part in (times[:4], times[4:])),
             html.unescape(re.sub(r"<[^>]*>|\{[^}]*\}", "", said))) for *times, said in found]


def subtitles_of(told, seconds, hide):
    """The subtitles within the film, private text and what is said in a range to hide masked, and the times of the masked ones."""
    out, masked, cues = [], [], []
    for at, end, said in told:
        said, end = " ".join(said.split()), min(end, seconds)
        if at < end and said:
            cues.append((at, end, said))
    cues.sort(key=lambda cue: cue[0])
    for (at, end, said), told in zip(cues, masked_words([said for *_, said in cues])):
        told = "•" * len(said) if overlaps(hide, at, end) else told
        out.append({"at": round(at, 3), "end": round(end, 3), "text": told})
        if told != said:
            masked.append((at, end))
    return out, masked


def overlaps(ranges, start, end):
    return any(a < end and start < b for a, b in ranges)


def judge_of(film):
    """Tells whether a project's cuts agree with the film."""
    seen, reach = cuts_seen(film.small), round(film.fps / 2)

    def change(numbers):
        """How unlike the pictures half a second before and after are."""
        before, after = (unit_frames(film.small[(np.array(numbers) + away).clip(0, film.frames - 1)]) for away in (-reach, reach))
        return 1 - (before * after).sum(1)
    # In a moving take the picture changes too; at a soft change it does so more than in the calmer part of the film.
    another = max(ANOTHER, RATHER * np.percentile(change(np.linspace(0, film.frames - 1, 200).astype(int)), 25))

    def near(n, others, reach):
        return any(abs(n - other) <= reach for other in others)

    def enough(others):
        """Half of what lies beyond chance: how many of any frames lie as near to one of these."""
        return (1 + min(1, len(others) * (2 * SLIP + 1) / film.frames)) / 2

    def judge(cuts):
        numbers, found = [round(at * film.fps) for at, _ in cuts], []
        for n, (_, same) in zip(numbers, cuts):
            if near(n, seen, reach):
                found.append(near(n, seen, SLIP))
            elif not same:
                found.append(change([n])[0] > another)
        shown = sum(found) / len(found) if found else 1.
        told = sum(near(n, numbers, SLIP) for n in seen) / len(seen) if seen else 1.
        return bool(shown >= enough(seen) or seen and told >= enough(numbers))
    return judge


def cut_by_project(project, film, missing):
    """The shots, clips, sounds, texts and tracks of the project that made the film; what of it cannot be shown is counted, never named."""
    cuts, skipped = read_project(project, film.seconds, max(ROOM, 3 / film.fps) + 1e-6, judge_of(film)), []
    shots = [{**shot, "at": round(shot["at"] * film.fps), "end": round(shot["end"] * film.fps)} for shot in cuts["shots"]]
    shots = [shot for shot in shots if shot["at"] < shot["end"]]
    kept = keep_clips(shots, cuts["clips"], skipped)
    clips = [Named(clip, film) for clip in kept]
    cuts["lost"] += sum(clip["file"] is not None and named.file is None for clip, named in zip(kept, clips))
    sounds = []
    for sound in cuts["sounds"]:
        try:
            waveform(sound)
            sounds.append(sound)
        except Refused:
            cuts["lost"] += 1
    if cuts["lost"]:
        missing.append(f"剪輯檔用到的 {cuts['lost']} 個檔案（在它記的位置找不到或打不開；畫面改用成品影片裡的）")
    if skipped:
        missing.append(f"另外 {len(skipped)} 個素材（最多放 {MOST_CLIPS} 個，留下用得最久的）")
    if len(sounds) > MOST_SOUNDS:
        missing.append(f"另外 {len(sounds) - MOST_SOUNDS} 個聲音檔（最多放 {MOST_SOUNDS} 個，留下用得最久的）")
    return cuts, shots, clips, sounds[:MOST_SOUNDS]


def read_film(path, clips=(), sounds=(), subtitles=None, hide=(), project=None):
    if is_project(path):
        raise Refused(f"這是剪輯專案，不是影片：{path}。請先在剪輯軟體裡匯出成 mp4，再兩個一起給：film.py 影片.mp4 --project 剪輯檔")
    film, missing = Moving(path), []
    tiny = [max(8, round(side * SMALL / max(film.w, film.h))) for side in (film.w, film.h)]
    film.read(*tiny)
    if film.seconds < 1:
        raise Refused(f"影片不到 1 秒：{path}，請給長一點的影片")
    for a, b in hide:
        if not 0 <= a < b <= math.ceil(film.seconds):
            raise Refused(f"要遮住的時間 {a}-{b} 不在影片裡：影片長 {film.seconds:g} 秒，請給「開始-結束」的秒數")
    cuts = {"lanes": 1, "extras": [], "texts": []}
    if project:
        cuts, shots, clips, own = cut_by_project(project, film, missing)
        sounds = sounds or own
    words, masked = subtitles_of(cues_in(subtitles) if subtitles else cuts["texts"], film.seconds, hide)
    if not project:
        clips = [Moving(clip) for clip in clips]
        for clip in clips:
            clip.read(*tiny, shaped(clip, film))
            if clip.frames < 2:
                raise Refused(f"素材沒有會動的畫面：{clip.name}，請給影片檔")
        shots = shots_of(film, clips)
        clips = keep_clips(shots, clips, missing)
    numbers = play_numbers(shots, film.frames)
    if film.told - film.seconds > 1:
        missing.append(f"影片最後 {film.told - film.seconds:.1f} 秒（讀不到畫面）")
    for shot in shots:
        shot["at"], shot["end"] = shot["at"] / film.fps, shot["end"] / film.fps
    covered = [(a - MARGIN, b + MARGIN) for a, b in (*hide, *masked)]
    listed, thumbs = thumbs_of(clips, shots, covered, film)
    for shot in shots:
        if overlaps([*hide, *masked], shot["at"], shot["end"]):
            shot["hidden"] = True
        shot.update({key: round(shot[key], 3) for key in ("at", "end", "from", "rate") if key in shot})
    w, h = fitted(film.w, film.h, PLAY)
    shown = (pixelated(picture) if overlaps(covered, n / film.fps, (n + 1) / film.fps) else picture for n, picture in film.chosen(numbers, w, h))
    play = {"w": w, "h": h, "cols": COLS, "rows": ROWS, "count": len(numbers), "times": [round(n / film.fps, 3) for n in numbers], "sheets": sheets(shown, w, h, ROWS)}
    tracks = tracks_of(film, sounds, missing)
    if len(words) > MOST_SUBTITLES:
        missing.append(f"第 {MOST_SUBTITLES} 句以後的字幕")
    data = {"film": {"seconds": round(film.seconds, 3), "w": film.w, "h": film.h, "fps": round(film.fps, 2), "frames": film.frames},
            "play": play, "shots": shots, "clips": listed, "thumbs": thumbs, "tracks": tracks, "beats": beats_of(film, shots), "subtitles": words[:MOST_SUBTITLES], "said": len(words),
            "guessed": not project and any(shot["clip"] is None for shot in shots),
            "project": bool(project), "lanes": cuts["lanes"], "extras": [{**one, "at": round(one["at"], 3), "end": round(one["end"], 3)} for one in cuts["extras"][:MOST_EXTRAS]]}
    return data, missing
