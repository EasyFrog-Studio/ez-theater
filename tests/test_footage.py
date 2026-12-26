import base64
import io
import json
import pathlib
import subprocess
import sys
import types
import wave

import numpy as np
import pytest
from PIL import Image

ROOT = pathlib.Path(__file__).parent.parent / "skills" / "ez-showtime"
sys.path.insert(0, str(ROOT / "scripts"))
from readers import footage  # noqa: E402
import video  # noqa: E402

FPS, W, H = 24, 320, 180
RATE = 44100


def scene(seed, seconds, take=0, fps=FPS, shape=(H // 2, W // 2), disc=1 / 7):
    """Invented picture: a soft backdrop given by `seed` and four discs whose paths are given by `seed` and `take`."""
    look, move = np.random.default_rng(seed), np.random.default_rng([seed, take])
    h, w = shape
    backdrop = np.asarray(Image.fromarray(look.integers(30, 220, (4, 6, 3), np.uint8)).resize((w, h), Image.BICUBIC))
    y, x = np.mgrid[:h, :w]
    colours, pace, start = look.integers(0, 255, (4, 3)), move.uniform(.3, .9, (4, 2)), move.uniform(0, 6, (4, 2))
    frames = np.repeat(backdrop[None], round(seconds * fps), 0)
    for n, frame in enumerate(frames):
        for colour, speed, phase in zip(colours, pace, start):
            cy, cx = (.45 + .4 * np.sin(phase + speed * 2.4 * n / fps)) * (h, w)
            frame[(y - cy) ** 2 + (x - cx) ** 2 < (h * disc) ** 2] = colour
    return frames


def write(path, frames, fps=FPS, sound=None, before=(), after=()):
    """Encode the frames at twice their size; `before` are options of the picture input, `after` of the film."""
    h, w = frames.shape[1:3]
    heard = []
    if sound is not None:
        write_wav(path.with_suffix(".mix.wav"), sound)
        heard = ["-i", str(path.with_suffix(".mix.wav")), "-c:a", "aac", "-b:a", "160k"]
    subprocess.run([video.find_ffmpeg(), "-y", "-v", "error", *before, "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
                    *heard, "-vf", f"scale={2 * w}:{2 * h}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", *after, str(path)],
                   input=frames.tobytes(), check=True)
    return path


def write_wav(path, sound):
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes((np.clip(sound, -1, 1) * 32767).astype("<i2").tobytes())
    return path


def pictures(sheet):
    """Every picture of `play` or `thumbs`, cut out of the sheets."""
    sheets = [np.asarray(Image.open(io.BytesIO(base64.b64decode(url.partition("base64,")[2]))).convert("RGB")).astype(float) for url in sheet["sheets"]]
    w, h, cols, full = sheet["w"], sheet["h"], sheet["cols"], sheet["cols"] * sheet["rows"]
    return [sheets[i // full][i % full // cols * h:, i % cols * w:][:h, :w] for i in range(sheet["count"])]


def detail(picture):
    """Mean step between neighbouring pixels, leaving out the few largest steps: blocks have none in between."""
    steps = np.abs(np.diff(picture.mean(2), axis=1))
    return float(np.median(steps))


@pytest.fixture(scope="module")
def noisy():
    """Pictures with fine detail everywhere, so that a pixelated one can be told from a clear one."""
    grain = np.random.default_rng(5).integers(-40, 40, (1, H // 2, W // 2, 1))
    return lambda frames: np.clip(frames.astype(int) + grain, 0, 255).astype(np.uint8)


@pytest.fixture(scope="module")
def plain(tmp_path_factory):
    """Three scenes, cut at 1.5 and 3.25 seconds; 5 seconds long, silent."""
    parts = [scene(1, 1.5), scene(2, 1.75), scene(3, 1.75)]
    return write(tmp_path_factory.mktemp("plain") / "secret-name.mp4", np.concatenate(parts))


def spans(data):
    return [(shot["at"], shot["end"]) for shot in data["shots"]]


def test_a_film_alone_is_described_and_cut_where_the_picture_changes(plain):
    data, missing = footage.read_film(plain)
    assert data["film"] == {"seconds": 5, "w": 320, "h": 180, "fps": 24, "frames": 120}
    assert spans(data) == [(0, 1.5), (1.5, 3.25), (3.25, 5)]
    assert [shot["clip"] for shot in data["shots"]] == [None] * 3 and not any("from" in shot or "rate" in shot for shot in data["shots"])
    assert data["guessed"] is True and data["clips"] == [] and data["tracks"] == [] and data["subtitles"] == [] and missing == []


@pytest.mark.parametrize("before, after, shown", [
    (["-display_rotation", "90"], ["-c:v", "copy"], (180, 320)), ([], ["-vf", "setsar=4/3"], (427, 180))])
def test_size_is_the_one_a_player_shows(plain, tmp_path, before, after, shown):
    turned = tmp_path / "turned.mp4"
    subprocess.run([video.find_ffmpeg(), "-v", "error", *before, "-i", str(plain), *after, str(turned)], check=True)
    data, _ = footage.read_film(turned)
    assert (data["film"]["w"], data["film"]["h"]) == shown
    assert spans(data) == [(0, 1.5), (1.5, 3.25), (3.25, 5)]
    assert (data["play"]["w"] > data["play"]["h"]) == (shown[0] > shown[1])


@pytest.mark.parametrize("fading", [True, False])
def test_flashes_moving_cameras_and_subtitles_are_not_cuts(tmp_path, fading):
    wide = np.concatenate([scene(4, 2, shape=(H // 2, W))[:, :, 20 + 2 * n:][n:n + 1, :, :W // 2] for n in range(48)])
    flash, light = scene(5, 2), (np.linspace(1, 0, 9)[1:] if fading else np.array([1, 1, 1, .6, .2, 0, 0, 0]))[:, None, None, None]
    flash[20:28] = (flash[20:28] * (1 - light) + 255 * light).astype(np.uint8)
    titled = scene(6, 2)
    titled[24:, 70:80, 40:120][:, ::3, ::2] = 255
    data, _ = footage.read_film(write(tmp_path / "f.mp4", np.concatenate([wide, flash, titled])))
    assert spans(data) == [(0, 2), (2, 4), (4, 6)]


def test_play_holds_evenly_spread_pictures_of_the_film(tmp_path):
    grey = np.repeat(np.linspace(20, 235, 200).astype(np.uint8), 45 * 80 * 3).reshape(200, 45, 80, 3)
    data, _ = footage.read_film(write(tmp_path / "f.mp4", grey, fps=30))
    play = data["play"]
    assert (play["w"], play["h"], play["cols"], play["rows"], play["count"]) == (160, 90, 8, 5, 160) and len(play["sheets"]) == 4
    assert np.diff(play["times"]).min() > 0 and np.diff(play["times"]).max() < 3 / 30
    for at, picture in zip(play["times"], pictures(play), strict=True):
        assert picture.mean() == pytest.approx(20 + 215 * round(at * 30) / 199, abs=3)


@pytest.mark.parametrize("cuts, count", [(60, 160), (200, 200), (400, 320)])
def test_every_shot_has_a_picture_of_its_own_as_far_as_they_reach(cuts, count):
    shots = [{"at": n * 8, "end": n * 8 + 8} for n in range(cuts)]
    numbers = footage.play_numbers(shots, cuts * 8)
    assert len(numbers) == count == len(set(numbers)) and numbers == sorted(numbers) and 0 <= numbers[0] and numbers[-1] < cuts * 8
    assert len({n // 8 for n in numbers}) == min(cuts, count)


def test_among_too_many_shots_the_long_ones_keep_their_pictures():
    lengths = [2] * 700
    lengths[301] = lengths[650] = 300
    ends = np.cumsum(lengths)
    numbers = footage.play_numbers([{"at": int(end - long), "end": int(end)} for end, long in zip(ends, lengths)], int(ends[-1]))
    assert len(numbers) == 320 and numbers == sorted(numbers) and all(any(ends[n] - 300 <= at < ends[n] for at in numbers) for n in (301, 650))
    assert numbers[0] < 20 and numbers[-1] > ends[-1] - 20


def test_a_large_film_is_shown_at_most_640_wide(tmp_path):
    data, _ = footage.read_film(write(tmp_path / "f.mp4", scene(7, 1, shape=(270, 482))))
    assert (data["film"]["w"], data["film"]["h"], data["play"]["w"], data["play"]["h"], data["play"]["count"]) == (964, 540, 640, 358, 24)


def test_hidden_ranges_are_pixelated_and_the_rest_is_not(tmp_path, noisy):
    film = write(tmp_path / "f.mp4", noisy(np.concatenate([scene(1, 2), scene(2, 2)])))
    data, _ = footage.read_film(film, hide=[(2.5, 3)])
    assert [shot.get("hidden") for shot in data["shots"]] == [None, True]
    for at, picture in zip(data["play"]["times"], pictures(data["play"]), strict=True):
        if 2.5 <= at <= 3:
            assert detail(picture) == 0
        elif not 2.3 < at < 3.2:
            assert detail(picture) > 3


def test_subtitles_are_cleaned_clipped_and_masked_with_their_pictures(tmp_path, noisy):
    film = write(tmp_path / "f.mp4", noisy(scene(1, 4)))
    words = tmp_path / "s.srt"
    words.write_text("1\n00:00:00,500 --> 00:00:01,250\n<i>早安</i>，{\\an8}台北\n第二行\n\n2\n00:00:02,000 --> 00:00:02,500\n電話 0912-345-678\n\n"
                     "3\n00:00:03,000 --> 00:00:09,000\n再見\n\n4\n00:00:08,000 --> 00:00:09,000\n太晚了\n", encoding="utf-8")
    data, missing = footage.read_film(film, subtitles=words)
    first, second, third = data["subtitles"]
    assert first == {"at": .5, "end": 1.25, "text": "早安，台北 第二行"} and third == {"at": 3, "end": 4, "text": "再見"}
    assert (second["at"], second["end"]) == (2, 2.5) and "0912" not in json.dumps(data) and "•" in second["text"] and missing == []
    clear = [detail(picture) > 3 for picture in pictures(data["play"])]
    at = np.array(data["play"]["times"])
    assert not any(np.array(clear)[(at >= 2) & (at <= 2.5)]) and all(np.array(clear)[(at < 1.8) | (at > 2.7)])


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16", "cp950"])
def test_vtt_and_other_encodings(plain, tmp_path, encoding):
    words = tmp_path / "s.vtt"
    words.write_text("WEBVTT\n\nNOTE x\n\n00:01.000 --> 00:02.500 align:start\n<v 店長>咖啡 &amp; 茶\n", encoding=encoding)
    assert footage.read_film(plain, subtitles=words)[0]["subtitles"] == [{"at": 1, "end": 2.5, "text": "咖啡 & 茶"}]


def test_more_than_400_subtitles_are_cut_off_and_named_but_still_masked(tmp_path, noisy):
    film = write(tmp_path / "f.mp4", noisy(scene(1, 5)))
    words = tmp_path / "s.srt"
    said = [f"{n + 1}\n00:00:0{n // 100},{n % 100 * 10:03} --> 00:00:0{n // 100},{n % 100 * 10 + 9:03}\n第{n}句\n" for n in range(450)]
    words.write_text("\n".join([*said, "451\n00:00:04,600 --> 00:00:04,900\n電話 0912-345-678\n"]), encoding="utf-8")
    data, missing = footage.read_film(film, subtitles=words)
    assert len(data["subtitles"]) == 400 and data["subtitles"][-1]["text"] == "第399句" and missing == ["第 400 句以後的字幕"] and data["said"] == 451
    assert [detail(pictures(data["play"])[n]) > 3 for n in (int(4.75 * 24), 24)] == [False, True]


@pytest.mark.parametrize("said, secret", [("帳號 012-345678901234 謝謝", "345678901234"), ("密碼是 abc12345", "abc12345"), ("車牌 ABC-1234 請移車", "ABC-1234"),
                                          ("LINE ID: coffee_amy", "coffee_amy"), ("寄到台北市信義區松仁路100號5樓", "松仁路100號"), ("大家好，我叫王小明", "王小明"),
                                          ("帳號 012 345 678901234", "678901234"), ("我的帳號叫 amylin88", "amylin88"), ("郵局帳號 0001234 0567890", "0567890"),
                                          ("密碼就是 abc12345", "abc12345"), ("密碼 qwerty", "qwerty"), ("密碼是coffee", "coffee"), ("my password is hunter22", "hunter22"),
                                          ("驗證碼是 88 42 13", "42 13"), ("我的手機零九一二三四五六七八", "一二三四五"), ("call me at 415-555-0132", "555-0132"),
                                          ("高雄市前鎮區中山二路 2 號", "中山二路 2"), ("送到信義路五段七號", "五段七號"), ("LINE ID 是 amylin", "amylin"), ("車號 ABC-1234", "ABC-1234"),
                                          ("統一編號 12345678", "12345678"), ("我叫陳美玲今年三十歲", "陳美玲"), ("我叫 Amy Lin", "Amy Lin"), ("12 Baker Street, London", "Baker"),
                                          ("My name is Amy Lin", "Amy Lin"), ("Hi, I'm Amy Lin", "Amy Lin"), ("大家好我是歐陽娜娜", "歐陽娜娜"), ("我姓陳，叫陳志明", "陳志明"),
                                          ("打這支 0912,345,678 就找得到我", "345,678"), ("我的電話零九八七、六五四、三二一", "六五四"), ("電話是２３４５６７８９", "５６７"), ("家裡電話 2345-6789", "6789"),
                                          ("text me on 555-0199", "0199"), ("提款卡密碼我設 770821", "770821"), ("密碼改成了 cat2020", "cat2020"), ("my PIN is 4821", "4821"),
                                          ("username amy_lin88", "amy_lin88"), ("my password's hunter22", "hunter22"), ("在板橋文化路二段182巷3弄", "182巷3弄"), ("我的 Line 是 amy123", "amy123"), ("寄到大同街１２號", "１２號"), ("I live at 221B Baker Street", "221B"),
                                          ("我是王小明，你好", "王小明"), ("生日 1990/05/12", "05/12"),
                                          ("驗證碼 884213", "884213")])
def test_personal_words_in_a_subtitle_are_masked_with_their_pictures(tmp_path, noisy, said, secret):
    words = tmp_path / "s.srt"
    words.write_text(f"1\n00:00:01,000 --> 00:00:02,000\n{said}\n", encoding="utf-8")
    data, _ = footage.read_film(write(tmp_path / "f.mp4", noisy(scene(1, 3))), subtitles=words)
    told = " ".join(cue["text"] for cue in data["subtitles"])
    assert secret not in told and "•" in told
    assert [detail(picture) > 3 for at, picture in zip(data["play"]["times"], pictures(data["play"])) if 1 <= at <= 2 or at > 2.3] == [False] * 25 + [True] * 16
    assert data["shots"][0]["hidden"] is True


def test_a_code_told_in_the_next_subtitle_is_masked(tmp_path, noisy):
    words = tmp_path / "s.srt"
    words.write_text("1\n00:00:00,500 --> 00:00:01,000\n我的帳號是\n\n2\n00:00:01,000 --> 00:00:02,000\namylin\n\n3\n00:00:02,300 --> 00:00:02,900\n歡迎光臨\n", encoding="utf-8")
    data, _ = footage.read_film(write(tmp_path / "f.mp4", noisy(scene(1, 3))), subtitles=words)
    assert [cue["text"] for cue in data["subtitles"]] == ["我的帳號是", "••••••", "歡迎光臨"]
    assert not any(detail(picture) > 3 for at, picture in zip(data["play"]["times"], pictures(data["play"])) if 1 <= at <= 2)


@pytest.mark.parametrize("lines, told", [(("我的電話是0912", "345678"), ["我的電話是••••", "••••••"]), (("我住在中正路", "123號5樓"), ["••••••", "••••••"]),
                                         (("my password is", "hunter22"), ["my password is", "••••••••"]), (("密碼 qwerty", "歡迎光臨"), ["密碼 ••••••", "歡迎光臨"]),
                                         (("忘記密碼沒關係", "Open at 8:30"), ["忘記密碼沒關係", "Open at 8:30"]), (("今年是2025", "2026 會更好"), ["今年是2025", "2026 會更好"])])
def test_what_runs_over_two_subtitles_is_masked_in_both(plain, tmp_path, lines, told):
    words = tmp_path / "s.srt"
    words.write_text("".join(f"{n}\n00:00:0{n},000 --> 00:00:0{n},900\n{said}\n\n" for n, said in enumerate(lines, 1)), encoding="utf-8")
    assert [cue["text"] for cue in footage.read_film(plain, subtitles=words)[0]["subtitles"]] == told


@pytest.mark.parametrize("lines, told", [
    (["我叫王 小明"], ["我叫" + "•" * 4]), (["我住台北市信義 路五段7號"], ["我" + "•" * 12]), (["我叫王", "小明"], ["我叫•", "••"]), (["這條 路很長", "我叫了 兩杯拿鐵"], ["這條 路很長", "我叫了 兩杯拿鐵"]),
    (["歡迎光臨…營業到九點，電話 0912345678 感謝"], ["歡迎光臨…營業到九點，電話 •••••••••• 感謝"]), (["e\u0301e\u0301e\u0301 amy@example.com 請寄"], ["e\u0301e\u0301e\u0301 ••••••••••••••• 請寄"])])
def test_the_mask_lies_on_the_private_letters_and_nowhere_else(lines, told):
    """A line that breaks inside a name, or signs that are written longer, must not move it."""
    assert footage.masked_words(lines) == told


@pytest.mark.parametrize("said", ["密碼只有店長知道", "我叫了兩杯拿鐵", "這條路很長", "帳號已經開好了", "第 100 號客人", "車牌很髒", "密碼忘記了怎麼辦", "我是高中生", "祝你生日快樂", "票價 1,200,000 元", "從 2024/12/25 開始", "一共 123456 人參加", "他叫我明天來", "I'm happy today", "帳號 5 分鐘就能開好",
                                  "IG 2026 最紅的店", "走路 5 號出口", "在這條路 3 號公車站旁", "The big line is 12 metres long",
                                  "Batch 20261225 is ready", "一二三，開始", "營業額成長 1200000 元"])
def test_ordinary_sentences_stay_readable(plain, tmp_path, said):
    words = tmp_path / "s.srt"
    words.write_text(f"1\n00:00:01,000 --> 00:00:02,000\n{said}\n", encoding="utf-8")
    assert footage.read_film(plain, subtitles=words)[0]["subtitles"][0]["text"] == said


def test_a_subtitle_in_a_hidden_range_is_masked(plain, tmp_path):
    words = tmp_path / "s.srt"
    words.write_text("1\n00:00:01,000 --> 00:00:02,000\n新品名稱\n\n2\n00:00:03,000 --> 00:00:04,000\n早安\n", encoding="utf-8")
    assert [cue["text"] for cue in footage.read_film(plain, subtitles=words, hide=[(.5, 1.5)])[0]["subtitles"]] == ["••••", "早安"]


def test_refusals_name_the_file_as_typed_and_say_what_to_do(plain, tmp_path):
    text = tmp_path / "text.mp4"
    text.write_text("not a film", encoding="utf-8")
    sound = write_wav(tmp_path / "only.wav", np.zeros(RATE * 2))
    short = write(tmp_path / "short.mp4", scene(1, .5))
    mute = tmp_path / "s.srt"
    mute.write_text("沒有時間的文字", encoding="utf-8")
    for given, said in (((tmp_path / "gone.mp4",), "找不到"), ((text,), "讀不出來"), ((sound,), "沒有畫面"), ((short,), "1 秒"),
                        ((plain, [text]), "讀不出來"), ((plain, [tmp_path / "gone.mp4"]), "找不到"), ((plain, [sound]), "沒有畫面"),
                        ((plain, (), [text]), "讀不出來"), ((plain, (), [short]), "沒有聲音"), ((plain, (), [tmp_path / "gone.wav"]), "找不到"),
                        ((plain, (), (), mute), "字幕"), ((plain, (), (), tmp_path / "gone.srt"), "找不到")):
        with pytest.raises(footage.Refused) as why:
            footage.read_film(*given)
        wrong = given[-1][0] if isinstance(given[-1], list) else given[-1]
        assert said in str(why.value) and str(wrong) in str(why.value) and "：" in str(why.value), str(why.value)


@pytest.mark.parametrize("hide", [(3, 2), (2, 2), (-1, 2), (4, 6), (float("nan"), 2)])
def test_a_hidden_range_must_lie_in_the_film(plain, hide):
    with pytest.raises(footage.Refused, match="5"):
        footage.read_film(plain, hide=[hide])


@pytest.fixture(scope="module")
def takes(tmp_path_factory):
    """Clips of 6 seconds: three scenes, and a second take of the first one with the same backdrop."""
    folder = tmp_path_factory.mktemp("takes")
    frames = {"one": scene(1, 6), "two": scene(2, 6), "three": scene(3, 6), "one-again": scene(1, 6, take=1)}
    return {name: (write(folder / f"secret-{name}.mp4", picture), picture) for name, picture in frames.items()}


def cut(takes, *shots):
    """The frames of a film cut from the takes: (name, from second, film seconds, rate)."""
    return np.concatenate([takes[name][1][np.round(start * FPS + np.arange(round(seconds * FPS)) * rate).astype(int)] for name, start, seconds, rate in shots])


def files(takes, *names):
    return [takes[name][0] for name in names]


def told(data):
    """(at, end, clip, from, rate) of every shot, for comparison with some room."""
    return [tuple(shot.get(key) for key in ("at", "end", "clip", "from", "rate")) for shot in data["shots"]]


def same(shot, *expected):
    return shot[:2] == expected[:2] and shot[2] == expected[2] and shot[3:] == (pytest.approx(expected[3], abs=.05), pytest.approx(expected[4], rel=.02))


def test_every_shot_is_traced_to_its_clip_even_over_jumps_and_speed_changes(takes, tmp_path):
    film = write(tmp_path / "f.mp4", cut(takes, ("two", 1, 1.5, 1), ("two", 3.5, 1, 1), ("one", 0, 2, 2), ("one", 4.5, 1, .5), ("two", 0, .5, 1)))
    data, missing = footage.read_film(film, files(takes, "one", "three", "two"))
    expected = [(0, 1.5, 0, 1, 1), (1.5, 2.5, 0, 3.5, 1), (2.5, 4.5, 1, 0, 2), (4.5, 5.5, 1, 4.5, .5), (5.5, 6, 0, 0, 1)]
    assert len(data["shots"]) == 5 and all(same(shot, *truth) for shot, truth in zip(told(data), expected)), told(data)
    assert data["guessed"] is False and missing == ["第 2 個素材（沒找到它用在哪裡）"]
    assert [(clip["seconds"], clip["first"], clip["count"]) for clip in data["clips"]] == [(6, 0, 8), (6, 8, 8)]
    assert np.allclose(data["clips"][0]["used"], [[1, 2.5], [3.5, 4.5], [0, .5]], atol=.05)
    assert "secret" not in json.dumps([data, missing]) and str(tmp_path.name) not in json.dumps([data, missing])
    assert footage.read_film(film, files(takes, "one", "three", "two")) == (data, missing)


def test_a_clip_that_runs_on_is_one_shot(takes, tmp_path):
    film = write(tmp_path / "f.mp4", cut(takes, ("one", 1, 2, 1), ("one", 3, 2, 1)))
    assert [same(shot, 0, 4, 0, 1, 1) for shot in told(footage.read_film(film, files(takes, "one"))[0])] == [True]


@pytest.mark.parametrize("rate", [.25, 1.3, 4])
def test_uncommon_speeds(takes, tmp_path, rate):
    film = write(tmp_path / "f.mp4", cut(takes, ("three", 0, 1, 1), ("one", .5, 1.25, rate)))
    first, second = told(footage.read_film(film, files(takes, "one", "three"))[0])
    assert same(first, 0, 1, 0, 0, 1) and same(second, 1, 2.25, 1, .5, rate), second


@pytest.mark.parametrize("speed", [.75, 1.25, 2])
def test_a_calm_clip_with_a_burnt_in_title_is_told_at_its_true_speed(tmp_path, speed):
    """Slow steam over a still table; the title in the film makes every speed fit a little worse."""
    blocks = np.random.default_rng(3).integers(60, 200, (9, 16, 3), np.uint8)
    table = np.asarray(Image.fromarray(blocks).resize((W, H), Image.BICUBIC)).astype(float)
    y, x = np.mgrid[:H, :W]
    calm = np.stack([table + 45 * np.exp(-((x - W / 2 - .25 * W * np.sin(n / 40)) ** 2 + (y - H * (.8 - n / 400)) ** 2) / (.02 * W * W))[..., None] for n in range(240)]).clip(0, 255).astype(np.uint8)
    shown = calm[np.floor(48 + speed * np.arange(42) + .5).astype(int)].copy()
    shown[:, H * 4 // 5:H * 9 // 10, W // 4:W * 3 // 4] = 235
    other = scene(4, 1, shape=(H, W))
    shots = footage.read_film(write(tmp_path / "f.mp4", np.concatenate([shown, other])), [write(tmp_path / "c.mp4", calm)])[0]["shots"]
    assert len(shots) == 2, shots
    first = shots[0]
    assert first["clip"] == 0 and first["from"] == pytest.approx(2, abs=.1) and (first["rate"] == pytest.approx(speed, rel=.02) or first.get("about")), first


@pytest.mark.parametrize("change", ["doubled", "dropped"])
def test_one_frame_too_many_or_too_few_is_no_cut(tmp_path, change):
    clip = scene(1, 9)
    taken = clip[24:168:2]
    film = np.concatenate([taken[:36], taken[35:] if change == "doubled" else taken[37:]])
    (shot,) = footage.read_film(write(tmp_path / "f.mp4", film), [write(tmp_path / "c.mp4", clip)])[0]["shots"]
    assert shot["clip"] == 0 and shot["rate"] == pytest.approx(2, rel=.03) and shot["from"] == pytest.approx(1, abs=.1)


def test_every_frame_is_read_once_when_the_file_states_a_rough_average_rate(tmp_path):
    """The file says 24.4 pictures a second on average, but they come 1/24 s apart."""
    subprocess.run([footage.find_ffmpeg(), "-y", "-loglevel", "error", "-i", str(write(tmp_path / "a.mp4", scene(1, 2.5))), "-bf", "0", str(tmp_path / "made.mp4")], check=True)
    subprocess.run([footage.find_ffmpeg(), "-y", "-loglevel", "error", "-i", str(tmp_path / "made.mp4"), "-c", "copy", "-bsf:v", "setts=duration=1", str(tmp_path / "f.mp4")], check=True)
    assert " fps, 24 tbr" in footage.described(tmp_path / "f.mp4", "畫面") and "24 fps, 24 tbr" not in footage.described(tmp_path / "f.mp4", "畫面")
    data, _ = footage.read_film(tmp_path / "f.mp4")
    assert (data["film"]["frames"], data["film"]["fps"]) == (60, 24)


@pytest.mark.parametrize("number", [1, 3, 6, 8])
def test_a_take_at_an_odd_speed_is_one_shot(tmp_path, number):
    clip = ROOT / "examples" / "film" / f"clip{number}.mp4"
    subprocess.run([footage.find_ffmpeg(), "-y", "-loglevel", "error", "-i", str(clip), "-vf", "trim=1:6,setpts=(PTS-STARTPTS)/1.3,fps=24", "-an", "-pix_fmt", "yuv420p", str(tmp_path / "f.mp4")], check=True)
    (shot,) = footage.read_film(tmp_path / "f.mp4", [clip])[0]["shots"]
    assert shot["from"] == pytest.approx(1, abs=.1) and shot["rate"] == pytest.approx(1.3, rel=.02) and shot["about"] is True


def test_a_speed_that_cannot_be_told_is_marked(takes, tmp_path):
    odd = footage.read_film(write(tmp_path / "f.mp4", cut(takes, ("three", 0, 1, 1), ("one", .5, 1.25, 1.3))), files(takes, "one", "three"))[0]["shots"]
    assert [shot.get("about") for shot in odd] == [None, True]


def test_a_still_clip_plays_at_its_own_speed(takes, tmp_path):
    still = np.repeat(scene(8, .05), 96, 0)
    film = write(tmp_path / "f.mp4", np.concatenate([still[24:72], cut(takes, ("three", 1, 1, 1))]))
    first, second = told(footage.read_film(film, [write(tmp_path / "c.mp4", still), *files(takes, "three")])[0])
    assert first[:3] == (0, 2, 0) and first[4] == 1 and 0 <= first[3] <= 2 and same(second, 2, 3, 1, 1, 1)


@pytest.mark.parametrize("change", ["dissolve", "black"])
def test_soft_changes_are_one_cut_and_not_a_gap(takes, tmp_path, change):
    one, two, mix = cut(takes, ("one", 1, 2, 1)), cut(takes, ("two", 1, 2, 1)), np.linspace(0, 1, 14)[1:-1, None, None, None]
    if change == "dissolve":
        frames = np.concatenate([one[:36], (one[36:] * (1 - mix) + two[:12] * mix).astype(np.uint8), two[12:]])
    else:
        frames = np.concatenate([one[:36], (one[36:] * (1 - mix)).astype(np.uint8), (two[:12] * mix).astype(np.uint8), two[12:]])
    data, _ = footage.read_film(write(tmp_path / "f.mp4", frames), files(takes, "one", "two"))
    first, second = told(data)
    assert data["guessed"] is False and 1.5 < first[1] < 2.2 and first[2:] == (0, pytest.approx(1, abs=.05), 1) and second[2] == 1 and second[4] == 1


def test_a_frozen_picture_is_left_open(takes, tmp_path):
    frames = np.concatenate([cut(takes, ("one", 1, 1, 1)), np.repeat(takes["one"][1][48:49], 24, 0), cut(takes, ("two", 3, 1, 1))])
    first, frozen, last = told(footage.read_film(write(tmp_path / "f.mp4", frames), files(takes, "one", "two"))[0])
    assert first[2] == 0 and frozen[2] is None and 1 <= first[1] < 1.2 and same(last, 2, 3, 1, 3, 1)


def test_another_take_of_the_same_scene_is_not_claimed(takes, tmp_path):
    film = write(tmp_path / "f.mp4", cut(takes, ("two", 1, 1.5, 1), ("one", 2, 2, 1), ("three", 1, 1, 1)))
    data, missing = footage.read_film(film, files(takes, "two", "one-again"))
    assert same(told(data)[0], 0, 1.5, 0, 1, 1) and told(data)[1:] == [(1.5, 3.5, None, None, None), (3.5, 4.5, None, None, None)]
    assert data["guessed"] is True and missing == ["第 2 個素材（沒找到它用在哪裡）"]
    assert set(data["shots"][1]) == {"at", "end", "clip"}


def test_a_take_that_differs_only_in_small_movements_is_not_claimed(tmp_path):
    ours, other = scene(1, 5, disc=.06), scene(1, 5, take=1, disc=.06)
    film, clip = write(tmp_path / "f.mp4", ours[24:84]), [write(tmp_path / f"{n}.mp4", frames) for n, frames in enumerate((ours, other))]
    assert [shot["clip"] for shot in footage.read_film(film, clip[1:])[0]["shots"]] == [None]
    assert [same(shot, 0, 2.5, 0, 1, 1) for shot in told(footage.read_film(film, clip)[0])] == [True]


def test_a_darker_film_with_subtitles_and_another_frame_rate_still_matches(takes, tmp_path):
    frames = (cut(takes, ("one", 1, 2, 1), ("one", 4, 1.5, 1)) * .6 + 20).astype(np.uint8)
    frames[12:60, 78:86, 40:120][:, ::3, ::2] = 255
    film = write(tmp_path / "f.mp4", frames)
    faster = write(tmp_path / "c.mp4", scene(1, 6, fps=30), fps=30)
    first, second = told(footage.read_film(film, [faster])[0])
    assert same(first, 0, 2, 0, 1, 1) and same(second, 2, 3.5, 0, 4, 1)


def test_a_vertical_film_cropped_from_wide_clips(takes, tmp_path):
    film = write(tmp_path / "f.mp4", cut(takes, ("one", 1, 1.5, 1), ("three", 2, 1.5, 1))[:, :, 54:106])
    data, _ = footage.read_film(film, files(takes, "three", "one"))
    first, second = told(data)
    assert same(first, 0, 1.5, 0, 1, 1) and same(second, 1.5, 3, 1, 2, 1)
    assert (data["thumbs"]["w"], data["thumbs"]["h"]) == (92, 160)


def test_only_the_twelve_clips_used_longest_are_kept(tmp_path):
    parts = [scene(20 + n, .75 if n else .5) for n in range(13)]
    clips = [write(tmp_path / f"{n}.mp4", part) for n, part in enumerate(parts)]
    data, missing = footage.read_film(write(tmp_path / "f.mp4", np.concatenate(parts)), clips)
    assert [shot["clip"] for shot in data["shots"]] == [None, *range(12)] and len(data["clips"]) == 12
    assert missing == ["第 1 個素材（最多放 12 個，留下用得最久的）"] and data["thumbs"]["count"] == 96


@pytest.mark.parametrize("first, seconds, zoom", [(1, 2, 1.05), (3, 2, 1.03), (1, 1.5, 1.01)])
def test_a_second_that_cannot_be_told_from_its_neighbours_is_not_claimed(tmp_path, first, seconds, zoom):
    """The clip slowly moves in, so an enlarged shot looks like a later part of it."""
    blocks = np.random.default_rng(2).integers(20, 230, (18, 32, 3), np.uint8)
    wide, steam = np.asarray(Image.fromarray(blocks).resize((W, H), Image.BICUBIC)), scene(4, 8)

    def seen(at, extra=1):
        w, h = W / (1 + .013 * at) / extra, H / (1 + .013 * at) / extra
        picture = np.asarray(Image.fromarray(wide).resize((W // 2, H // 2), Image.BILINEAR, box=((W - w) / 2, (H - h) / 2, (W + w) / 2, (H + h) / 2))).copy()
        picture[25:65, 40:120] = steam[round(at * FPS)][25:65, 40:120]
        return picture
    clip = write(tmp_path / "c.mp4", np.stack([seen(n / FPS) for n in range(8 * FPS)]))
    for extra in (1, zoom):
        film = write(tmp_path / "f.mp4", np.stack([seen(first + n / FPS, extra) for n in range(round(seconds * FPS))]))
        shots = told(footage.read_film(film, [clip])[0])
        assert all(shot[2] is None or shot[3] == pytest.approx(first + shot[0], abs=.1) for shot in shots) if extra > 1 else [same(shot, 0, seconds, 0, first, 1) for shot in shots] == [True], shots


def test_a_clip_that_comes_to_rest_is_told_right_or_not_at_all(tmp_path):
    clip = ROOT / "examples" / "film" / "clip9.mp4"
    film = tmp_path / "f.mp4"
    subprocess.run([video.find_ffmpeg(), "-v", "error", "-ss", "3", "-t", "3", "-i", str(clip), "-vf", "setpts=PTS/2,fps=24", "-an", str(film)], check=True)
    (shot,) = told(footage.read_film(film, [clip])[0])
    assert shot[2] is None or same(shot, 0, 1.5, 0, 3, 2), shot


def test_what_the_film_covers_is_never_shown_from_the_clip(tmp_path, noisy):
    frames = noisy(scene(1, 6))
    covered = frames.copy()
    covered[:, 40:52, 70:94] = 128
    data, _ = footage.read_film(write(tmp_path / "f.mp4", covered[24:96]), [write(tmp_path / "c.mp4", frames)])
    thumbs = pictures(data["thumbs"])
    assert told(data)[0][2] == 0 and sum(detail(picture) > 3 for picture in thumbs) >= 3
    assert all(detail(picture[42:50, 74:90]) < 1.5 for picture in thumbs)


def test_a_film_whose_end_cannot_be_read_says_so(tmp_path):
    whole = write(tmp_path / "f.mp4", np.random.default_rng(1).integers(0, 255, (96, H // 2, W // 2, 3), np.uint8), after=["-movflags", "+faststart"])
    broken = tmp_path / "broken.mp4"
    broken.write_bytes(whole.read_bytes()[:whole.stat().st_size // 2])
    data, missing = footage.read_film(broken)
    assert data["film"]["seconds"] < 3 and len(missing) == 1 and "讀不到畫面" in missing[0] and footage.read_film(whole)[1] == []


def test_thumbs_are_clear_only_where_the_clip_was_used_and_not_hidden(tmp_path, noisy):
    frames = noisy(scene(1, 8))
    clip = write(tmp_path / "c.mp4", frames)
    film = write(tmp_path / "f.mp4", np.concatenate([frames[24:96], noisy(scene(2, 1))]))
    data, _ = footage.read_film(film, [clip], hide=[(1.2, 1.8)])
    thumbs = data["thumbs"]
    assert (thumbs["w"], thumbs["h"], thumbs["cols"], thumbs["rows"], thumbs["count"]) == (160, 90, 8, 1, 8)
    assert [detail(picture) > 3 for picture in pictures(thumbs)] == [False, True, False, True, False, False, False, False]
    assert [shot.get("hidden") for shot in data["shots"]] == [True, None]


def test_a_thumb_of_a_fast_shot_never_shows_the_next_shot(tmp_path):
    clip = scene(1, 10)
    red = np.zeros_like(clip[:24]) + np.uint8([255, 0, 0])
    film = write(tmp_path / "f.mp4", np.concatenate([clip[28:76:2], red]))
    data, _ = footage.read_film(film, [write(tmp_path / "c.mp4", clip)])
    assert data["shots"][0]["clip"] == 0 and data["shots"][0]["rate"] == pytest.approx(2, rel=.02)
    assert all(picture[..., 0].mean() < 200 for picture in pictures(data["thumbs"]))


def tune(seed, seconds):
    """Invented music: a plucked note every fifth of a second."""
    draw, t = np.random.default_rng(seed), np.arange(RATE) / RATE
    out = np.zeros(round(seconds * RATE) + RATE)
    for at in np.arange(0, seconds, .2):
        first = int(at * RATE)
        out[first:first + RATE] += np.exp(-6 * t) * np.sin(2 * np.pi * draw.choice([196, 220, 262, 330, 392, 523]) * draw.uniform(.98, 1.02) * t) * draw.uniform(.1, .25)
    return out[:-RATE]


def patter(seed, seconds):
    noise = np.random.default_rng(seed).normal(size=round(seconds * RATE))
    return np.convolve(noise, np.ones(20) / 20, "same") * .8


def heard(track, seconds):
    """The level per second of film, and the seconds where the track is not silent."""
    wave, at = np.array(track["wave"]), (np.arange(600) + .5) * seconds / 600
    return wave, at, at[wave > .02]


@pytest.fixture(scope="module")
def mixed(tmp_path_factory):
    """6 seconds of film: a tune that fades out from second 4, and from second 2 to 3.5 rain at 30 %, from its own second 1."""
    folder = tmp_path_factory.mktemp("mixed")
    music, rain = tune(1, 8), patter(2, 5)
    sound = music[:6 * RATE] * np.interp(np.arange(6 * RATE) / RATE, [0, 4, 6], [1, 1, 0])
    sound[2 * RATE:round(3.5 * RATE)] += .3 * rain[RATE:round(2.5 * RATE)]
    film = write(folder / "f.mp4", scene(1, 6), sound=sound)
    return film, write_wav(folder / "music.wav", music), write_wav(folder / "rain.wav", rain), write_wav(folder / "other.wav", tune(9, 7))


def test_a_quiet_sound_under_a_loud_one_is_found_where_it_lies(mixed):
    film, music, rain, other = mixed
    data, missing = footage.read_film(film, sounds=[rain, other, music])
    assert [(track["file"], len(track["wave"])) for track in data["tracks"]] == [(True, 600)] * 2 and missing == ["第 2 個聲音（沒聽到它用在哪裡）"]
    low, at, rained = heard(data["tracks"][0], 6)
    loud, _, played = heard(data["tracks"][1], 6)
    assert rained[0] == pytest.approx(2, abs=.1) and rained[-1] == pytest.approx(3.5, abs=.1) and len(rained) > 130
    assert played[0] < .1 and played[-1] > 5.5 and loud.max() == 1 and .05 < low.max() < .6
    assert loud[(at > 5) & (at < 5.4)].mean() < .5 * loud[(at > 3) & (at < 4)].mean()
    assert low[(at > 2.1) & (at < 3.4)].mean() / loud[(at > 2.1) & (at < 3.4)].mean() == pytest.approx(
        .3 * patter(2, 5)[RATE:RATE * 5 // 2].std() / tune(1, 8)[2 * RATE:round(3.5 * RATE)].std(), rel=.25)


def test_a_sound_cut_in_two_and_moved_keeps_its_gap(mixed, tmp_path):
    music = tune(1, 8)
    sound = np.zeros(6 * RATE)
    sound[RATE:3 * RATE], sound[4 * RATE:6 * RATE] = music[2 * RATE:4 * RATE], .5 * music[5 * RATE:7 * RATE]
    data, missing = footage.read_film(write(tmp_path / "f.mp4", scene(1, 6), sound=sound), sounds=[mixed[1]])
    wave, at, played = heard(data["tracks"][0], 6)
    assert missing == [] and not wave[(at < .9) | (at > 3.1) & (at < 3.9)].any() and played[0] == pytest.approx(1, abs=.1)
    assert wave[at > 4.1].mean() < .7 * wave[(at > 1.1) & (at < 2.9)].mean()


@pytest.mark.parametrize("sounds, missing", [((), []), ((3,), ["第 1 個聲音（沒聽到它用在哪裡）"])])
def test_without_a_found_sound_the_films_own_one_is_shown(mixed, sounds, missing):
    data, named = footage.read_film(mixed[0], sounds=[mixed[n] for n in sounds])
    (track,) = data["tracks"]
    wave, at, played = heard(track, 6)
    assert track["file"] is False and named == missing and wave.max() == 1 and wave[at > 5.8].max() < .2 and len(played) > 500


@pytest.mark.parametrize("every, slip, told", [(.5, 0, True), (.6, 0, True), (.5, .2, False)])
def test_cuts_are_said_to_lie_on_accents_only_when_they_do(tmp_path, every, slip, told):
    """Twelve cuts on a drum that beats every `every` seconds, or all of them beside it."""
    at = np.arange(0, 14 * every, 1 / RATE) % every
    drum = .7 * np.exp(-at * 25) * np.sin(2 * np.pi * 180 * at)
    cuts = [round(FPS * (n * every + slip)) / FPS for n in range(1, 13)]
    frames = np.concatenate([scene(20 + n, end - start) for n, (start, end) in enumerate(zip([0, *cuts], [*cuts, 14 * every]))])
    data, _ = footage.read_film(write(tmp_path / "f.mp4", frames, sound=drum))
    assert [shot["at"] for shot in data["shots"]][1:] == pytest.approx(cuts, abs=.03) and data["beats"] == ([shot["at"] for shot in data["shots"]][1:] if told else [])


MANY = [n * 2.5 for n in range(1, 2800)]


@pytest.mark.parametrize("seconds, on, beside", [(7200, MANY, []), (7200, [], [at + .2 for at in MANY]), (20, [1, 2, 3.5, 5, 6, 8, 9.5, 11, 13, 15], [4.2, 12.3]), (20, [], [2, 7.3])],
                         ids=["a long film", "a long film beside the beat", "two of twelve beside", "one of two by chance"])
def test_only_the_cuts_on_an_accent_are_told_and_only_when_chance_is_ruled_out(monkeypatch, seconds, on, beside):
    wave = np.exp(-(np.arange(0, seconds, 1 / footage.HEARING) % .5) * 25)
    monkeypatch.setattr(footage, "waveform", lambda name: wave)
    assert footage.beats_of(types.SimpleNamespace(name="", sounds=True, seconds=seconds), [{"at": at} for at in sorted([0, *on, *beside])]) == on


@pytest.mark.parametrize("sound", [None, np.zeros(4 * RATE), .3 * np.sin(np.arange(4 * RATE) / 20)])
def test_no_accent_is_told_without_one(tmp_path, sound):
    frames = np.concatenate([scene(40 + n, 1) for n in range(4)])
    data, _ = footage.read_film(write(tmp_path / "f.mp4", frames, sound=sound))
    assert len(data["shots"]) == 4 and data["beats"] == []


def test_a_silent_sound_track_is_no_track(tmp_path, mixed):
    film = write(tmp_path / "f.mp4", scene(1, 2), sound=np.zeros(2 * RATE))
    assert footage.read_film(film)[0]["tracks"] == []
    data, missing = footage.read_film(film, sounds=[mixed[1]])
    assert data["tracks"] == [] and missing == ["第 1 個聲音（沒聽到它用在哪裡）"]


@pytest.mark.parametrize("voice, lanes", [(.8, [True, False]), (.02, [True])])
def test_what_no_given_sound_explains_is_shown_as_the_films_own(mixed, tmp_path, voice, lanes):
    sound, spoken = .5 * tune(1, 8)[:6 * RATE], voice * patter(7, 2)
    sound[3 * RATE:5 * RATE] += spoken
    data, missing = footage.read_film(write(tmp_path / "f.mp4", scene(1, 6), sound=sound), sounds=[mixed[1]])
    assert [track["file"] for track in data["tracks"]] == lanes and missing == []
    if len(lanes) == 2:
        wave, at, _ = heard(data["tracks"][1], 6)
        assert wave[(at > 3.1) & (at < 4.9)].min() > .3 and wave[(at < 2.9) | (at > 5.1)].max() < .1


def test_two_tunes_one_after_the_other_do_not_reach_into_each_other(tmp_path):
    first, second = tune(3, 12), tune(4, 14)
    sound = np.concatenate([first[:8 * RATE], second[3 * RATE:11 * RATE]])
    film = write(tmp_path / "f.mp4", scene(1, 16), sound=sound)
    data, missing = footage.read_film(film, sounds=[write_wav(tmp_path / "a.wav", first), write_wav(tmp_path / "b.wav", second)])
    (one, at, _), (two, _, _) = (heard(track, 16) for track in data["tracks"])
    assert missing == [] and one[at < 7.5].mean() > .25 and two[at > 8.5].mean() > .25
    assert one[at > 8.5].mean() < .2 * one[at < 7.5].mean() and two[at < 7.5].mean() < .2 * two[at > 8.5].mean()


@pytest.mark.parametrize("length, make", [(2, tune), (3, patter), (4, tune), (6, tune)])
def test_a_loop_is_heard_wherever_it_plays(tmp_path, length, make):
    loop = make(5, length)
    sound = np.tile(loop, 9)[:16 * RATE]
    data, missing = footage.read_film(write(tmp_path / "f.mp4", scene(1, 16), sound=sound), sounds=[write_wav(tmp_path / "loop.wav", loop)])
    wave, at, _ = heard(data["tracks"][0], 16)
    truth = [sound[int(n * RATE):int((n + 1) * RATE)].std() for n in range(16)]
    levels = [wave[(at > n) & (at < n + 1)].mean() for n in range(16)]
    assert missing == [] and np.allclose(np.array(levels) / max(levels), np.array(truth) / max(truth), atol=.2), levels
