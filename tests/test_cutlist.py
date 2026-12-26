"""The projects here are CapCut drafts built from the draft format."""
import json
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).parent.parent / "skills" / "ez-showtime"
sys.path.insert(0, str(ROOT / "scripts"))
from readers import footage  # noqa: E402
from readers.cutlist import Refused, read_project  # noqa: E402
from test_footage import RATE, pictures, scene, write, write_wav  # noqa: E402

def item(at, end, file="", start=0., rate=1., length=60., **more):
    """A clip on a track: where it lies, the file, the second of the file it starts with, its speed, how long the file is.

    `size`, `wide`, `at_point`, `turn` and `alpha` describe how the picture is placed.
    """
    return {"at": at, "end": end, "file": str(file), "from": start, "rate": rate, "length": length, "back": False, "off": False, "words": "",
            "size": 1., "at_point": (0, 0), "turn": 0, "alpha": 1, "wide": None, "told": True, "curve": None, **more}


def draft(path, video, audio=(), texts=()):
    """A CapCut draft: every segment names a material by its id; times are in microseconds."""
    micro, materials, tracks = lambda second: round(second * 1e6), {"videos": [], "audios": [], "texts": [], "speeds": []}, []

    def segment(kind, one, material):
        materials[kind].append({"id": f"m{sum(map(len, materials.values()))}", **material})
        source = None if kind == "texts" else {"start": micro(one["from"]), "duration": micro((one["end"] - one["at"]) * one["rate"])}
        speed = {"id": f"s{len(materials['speeds'])}", "type": "speed", "speed": one["rate"], "curve_speed": {"speed_points": one["curve"]} if one["curve"] else None}
        sizes, (x, y), named = one["size"] if isinstance(one["size"], list) else [one["size"]], one["at_point"], materials[kind][-1]["id"]
        materials["speeds"].append(speed)
        scale = {"x": sizes[0] if one["wide"] is None else one["wide"], "y": sizes[0]}
        clip = {"scale": scale, "transform": {"x": x, "y": y}, "rotation": one["turn"], "alpha": one["alpha"]} if one["told"] else {}
        return {"material_id": named, "extra_material_refs": [speed["id"]], "common_keyframes": [{"property_type": "KFTypeScaleX", "keyframe_list": [{"values": [size]} for size in sizes]}] if len(sizes) > 1 else [], "target_timerange": {"start": micro(one["at"]), "duration": micro(one["end"] - one["at"])}, "source_timerange": source,
                "speed": one["rate"], "reverse": one["back"], "visible": not one["off"], "clip": clip}
    for number, items in enumerate(video):
        tracks.append({"type": "video", "flag": 0 if number == 0 else 2, "segments": [
            segment("videos", one, {"path": one["file"], "type": "photo" if one["file"].endswith(".png") else "video", "duration": micro(one["length"]), "material_name": "secret-name"}) for one in items]})
    for items in audio:
        tracks.append({"type": "audio", "flag": 0, "segments": [segment("audios", one, {"path": one["file"], "duration": micro(one["length"]), "name": "secret-sound"}) for one in items]})
    for items in texts:
        tracks.append({"type": "text", "flag": 1, "segments": [segment("texts", one, {"content": json.dumps({"styles": [], "text": one["words"]})}) for one in items]})
    end = max((one["end"] for track in (*video, *audio) for one in track), default=0)
    path.write_text(json.dumps({"id": "x", "fps": 30.0, "duration": micro(end), "canvas_config": {"width": 1280, "height": 720}, "materials": materials, "tracks": tracks}), encoding="utf-8")
    return path


def told(cuts):
    return [(round(shot["at"], 2), round(shot["end"], 2), shot["clip"], shot["clip"] is not None and round(shot["from"], 2), shot["clip"] is not None and round(shot["rate"], 2)) for shot in cuts["shots"]]


def test_cuts_in_points_speeds_and_files_are_the_projects_own(tmp_path):
    here = tmp_path / "one.mp4"
    here.write_bytes(b"x")
    cuts = read_project(draft(tmp_path / "draft_content.json", [[item(0, 2, here, 5), item(2, 3.5, "C:/gone/two.mp4", 4, 2), item(3.5, 6, here, 1, .5)]]), 6)
    assert told(cuts) == [(0, 2, 0, 5, 1), (2, 3.5, 1, 4, 2), (3.5, 6, 0, 1, .5)]
    assert [(clip["file"], clip["seconds"]) for clip in cuts["clips"]] == [(here, 60), (None, 60)] and cuts["lost"] == 1 and cuts["lanes"] == 1


def test_the_topmost_moving_picture_is_the_shot_and_titles_over_it_are_not(tmp_path):
    lower = [item(0, 6, "a.mp4", 10)]
    upper = [item(2, 3, "b.mp4", 7), item(4, 5, "c.mp4", off=True)]
    cuts = read_project(draft(tmp_path / "draft_content.json", [lower, upper, [item(0, 6, "C:/logo.png")]]), 6)
    assert told(cuts) == [(0, 2, 0, 10, 1), (2, 3, 1, 7, 1), (3, 6, 0, 13, 1)] and [shot["lane"] for shot in cuts["shots"]] == [0, 1, 0]
    assert cuts["lanes"] == 3 and cuts["extras"] == [{"at": 0, "end": 6, "lane": 2}]


@pytest.mark.parametrize("size", [.25, .6, .85])
def test_a_small_picture_in_a_picture_is_no_cut(tmp_path, size):
    cuts = read_project(draft(tmp_path / "draft_content.json", [[item(0, 4, "a.mp4")], [item(1, 2, "b.mp4", size=size)]]), 4)
    assert told(cuts) == [(0, 4, 0, 0, 1)] and cuts["extras"] == [{"at": 1, "end": 2, "lane": 1}]


@pytest.mark.parametrize("size", [.95, 1.8, [1, .3]])
def test_a_picture_that_fills_the_frame_once_is_a_cut(tmp_path, size):
    cuts = read_project(draft(tmp_path / "draft_content.json", [[item(0, 4, "a.mp4")], [item(1, 2, "b.mp4", size=size)]]), 4)
    assert [shot["lane"] for shot in cuts["shots"]] == [0, 1, 0] and cuts["extras"] == []


def test_generated_pictures_are_no_shot_of_a_file_and_no_missing_file(tmp_path):
    """An adjustment layer over everything, a colour matte between two clips."""
    main = [item(0, 2, "a.mp4", 1), item(2, 3, ""), item(3, 5, "b.mp4", 4)]
    cuts = read_project(draft(tmp_path / "draft_content.json", [main, [item(0, 5, "")]]), 5)
    assert told(cuts) == [(0, 2, 0, 1, 1), (2, 3, None, False, False), (3, 5, 1, 4, 1)] and cuts["lost"] == 2 and [shot["lane"] for shot in cuts["shots"]] == [0, 0, 0]


def test_the_main_track_lies_below_the_others_whatever_its_place_in_the_file(tmp_path):
    path = draft(tmp_path / "draft_content.json", [[item(0, 4, "a.mp4")], [item(1, 2, "b.mp4")]])
    held = json.loads(path.read_text(encoding="utf-8"))
    held["tracks"].reverse()
    path.write_text(json.dumps(held), encoding="utf-8")
    assert [(shot["at"], shot["lane"]) for shot in read_project(path, 4)["shots"]] == [(0, 0), (1, 1), (2, 0)]


def test_a_track_with_only_hidden_clips_is_not_shown(tmp_path):
    path = draft(tmp_path / "draft_content.json", [[item(0, 4, "a.mp4")], [item(1, 2, "b.mp4", off=True), item(2, 3, "c.mp4", off=True)]])
    assert told(read_project(path, 4)) == [(0, 4, 0, 0, 1)]


def test_a_reversed_shot_and_a_gap(tmp_path):
    cuts = read_project(draft(tmp_path / "draft_content.json", [[item(0, 2, "a.mp4", 5, back=True), item(3, 4, "a.mp4", 1)], [item(0, .5, "b.mp4")]]), 4)
    assert told(cuts) == [(0, .5, 0, 0, 1), (.5, 2, 1, 5, 1), (2, 3, None, False, False), (3, 4, 1, 1, 1)]
    assert [shot.get("back") for shot in cuts["shots"]] == [None, True, None, None]


def test_a_photo_is_a_clip_as_long_as_it_is_shown(tmp_path):
    cuts = read_project(draft(tmp_path / "draft_content.json", [[item(0, 3, "a.png", 3599.996, length=43200), item(3, 5, "b.mp4"), item(5, 6, "a.png", 3599.996, length=43200)]]), 6)
    assert told(cuts) == [(0, 3, 0, 0, 1), (3, 5, 1, 0, 1), (5, 6, 0, 0, 1)] and cuts["clips"][0]["seconds"] == 3


def test_a_changing_speed_is_only_about_right(tmp_path):
    """Two seconds shown of a clip that runs through four of its own, unevenly; the next one at an even speed."""
    curve = [{"x": 0, "y": 5}, {"x": 1, "y": .5}]
    cuts = read_project(draft(tmp_path / "draft_content.json", [[item(0, 2, "a.mp4", 5, 2, curve=curve), item(2, 4, "a.mp4", 1, 2)]]), 4)
    assert told(cuts) == [(0, 2, 0, 5, 2), (2, 4, 0, 1, 2)] and [shot.get("about") for shot in cuts["shots"]] == [True, None]


def test_a_changing_speed_that_runs_backwards(tmp_path):
    cuts = read_project(draft(tmp_path / "draft_content.json", [[item(0, 2, "a.mp4", 5, 2, back=True, curve=[{"x": 0, "y": .5}, {"x": 1, "y": 5}])]]), 2)
    assert told(cuts) == [(0, 2, 0, 5, 2)] and cuts["shots"][0]["back"] and cuts["shots"][0]["about"]


def test_how_a_picture_is_placed_is_the_projects_own(tmp_path):
    items = [item(0, 1, "a.mp4"), item(1, 2, "a.mp4", size=1.8, at_point=(.5, -.25), turn=15, alpha=.6), item(2, 3, "a.mp4", size=[1, 1.5])]
    plain, placed, moving = (shot["place"] for shot in read_project(draft(tmp_path / "draft_content.json", [items]), 3)["shots"])
    assert plain == {"scale": 100, "at": [0, 0], "turn": 0, "alpha": 100}
    assert placed == {"scale": 180, "at": [.5, -.25], "turn": 15, "alpha": 60}
    assert moving["scale"] == "varies" and moving["turn"] == 0


def test_a_scale_of_its_own_for_the_width_counts(tmp_path):
    cuts = read_project(draft(tmp_path / "draft_content.json", [[item(0, 4, "a.mp4", size=.5, wide=.8)], [item(1, 2, "b.mp4", size=.5, wide=.95), item(2, 3, "b.mp4", size=.5, wide=.8)]]), 4)
    assert cuts["shots"][0]["place"]["scale"] == [80, 50] and [shot["lane"] for shot in cuts["shots"]] == [0, 1, 0]


def test_what_the_project_does_not_state_about_the_place_is_left_out(tmp_path):
    assert read_project(draft(tmp_path / "draft_content.json", [[item(0, 1, "a.mp4", told=False)]]), 1)["shots"][0]["place"] == {}


def test_a_draft_with_a_gap_at_the_end_can_fit_the_film(tmp_path):
    project = draft(tmp_path / "draft_content.json", [[item(0, 5, "b.mp4", 2), item(5, 9)]])
    cuts = read_project(project, 9.2)
    assert told(cuts) == [(0, 5, 0, 2, 1), (5, 9.2, None, False, False)]


def test_sounds_are_the_files_that_are_not_the_clips_own(tmp_path):
    clip, music, voice = (tmp_path / one for one in ("a.mp4", "m.wav", "v.wav"))
    for one in (clip, music, voice):
        one.write_bytes(b"x")
    cuts = read_project(draft(tmp_path / "draft_content.json", [[item(0, 9, clip)]], [[item(0, 9, clip)], [item(3, 4, voice), item(5, 6, "gone.wav")], [item(0, 9, music)]]), 9)
    assert cuts["sounds"] == [music, voice] and cuts["lost"] == 1


def test_texts_are_read_without_adding_an_overlay(tmp_path):
    lines = [item(0, 2, words="早安"), item(2, 4, words="第二句")]
    cuts = read_project(draft(tmp_path / "draft_content.json", [[item(0, 4, "a.mp4")]], texts=[lines]), 4)
    assert cuts["texts"] == [(0, 2, "早安"), (2, 4, "第二句")] and cuts["extras"] == []


def test_a_draft_folder_and_files_beside_the_draft(tmp_path):
    (tmp_path / "Resources").mkdir()
    (tmp_path / "Resources" / "a.mp4").write_bytes(b"x")
    draft(tmp_path / "draft_info.json", [[item(0, 4, "##_draftpath_placeholder_0E685133-18CE_##/Resources/a.mp4")]])
    assert read_project(tmp_path, 4)["clips"][0]["file"] == tmp_path / "Resources" / "a.mp4"


@pytest.mark.parametrize("seconds, told", [(20, "20.00 秒"), (12.25, "12.25 秒"), (7, "7.00 秒"), (11.75, "11.75 秒")])
def test_a_length_that_does_not_fit_is_refused_with_both_lengths(tmp_path, seconds, told):
    path = draft(tmp_path / "draft_content.json", [[item(0, 12, "a.mp4")]])
    with pytest.raises(Refused, match=f"12.00 秒.*{told}"):
        read_project(path, seconds)
    assert len(read_project(path, 12.19)["shots"]) == 1


def test_a_cut_verdict_can_refuse_a_draft_of_the_right_length(tmp_path):
    path = draft(tmp_path / "draft_content.json", [[item(0, 2, "a.mp4"), item(2, 4, "b.mp4")]])
    with pytest.raises(Refused, match="1 個剪接點和畫面不合"):
        read_project(path, 4, judge=lambda cuts: False)


def test_an_hour_long_film_is_measured_as_strictly_as_a_short_one(tmp_path):
    with pytest.raises(Refused, match="對不起來"):
        read_project(draft(tmp_path / "draft_content.json", [[item(0, 3565, "a.mp4", length=4000)]]), 3600)


@pytest.mark.parametrize("name, content, reason", [
    ("draft_content.json", b"kX3/9fQ2zzTq0m5aE1==", "加密"), ("draft_content.json", bytes(range(128, 256)) * 4, "加密"), ("draft_content.json", b'{"tracks": [', "讀不出來"),
    pytest.param("draft_content.json", b'{"a":' + b"[" * 200000, "讀不出來", id="nested very deep"), ("draft_content.json", b'{"hello": 1}', "讀不出來"), ("draft_content.json", b"", "讀不出來"),
    ("a.veg", b"x", "看不懂這種剪輯檔"), ("film.mp4", b"x", "看不懂這種剪輯檔")])
def test_what_cannot_be_read_is_refused_with_the_reason(tmp_path, name, content, reason):
    (tmp_path / name).write_bytes(content)
    with pytest.raises(Refused, match=reason):
        read_project(tmp_path / name, 5)


def test_a_missing_project_and_a_folder_without_a_draft_are_refused(tmp_path):
    for path in (tmp_path / "draft_content.json", tmp_path):
        with pytest.raises(Refused, match="找不到"):
            read_project(path, 5)


def test_a_draft_without_a_timeline_is_refused(tmp_path):
    with pytest.raises(Refused, match="沒有時間軸"):
        read_project(draft(tmp_path / "draft_content.json", []), 5)


def test_an_unsupported_editing_file_is_refused_with_supported_drafts(tmp_path):
    path = tmp_path / "old.project"
    path.write_bytes(b"an unsupported editing file")
    with pytest.raises(Refused, match=r"看不懂這種剪輯檔.*剪映／CapCut.*draft_content\.json"):
        read_project(path, 5)


FILM = ROOT / "examples" / "film"
EDIT = json.loads((pathlib.Path(__file__).parent / "shown" / "cafe.json").read_text(encoding="utf-8"))


def cafe(folder, sounds=True, words=("天剛亮", "電話 0912-345-678")):
    """The project of the example film: its real edit, its clips and music at their places, one clip whose file is gone."""
    pictures = [item(at, end, FILM / f"clip{clip}.mp4" if clip != 9 else "C:/secret-folder/clip9.mp4", start, rate, 10) for at, end, clip, start, rate in EDIT]
    heard = [[item(0, 27, FILM / "music.m4a", length=30)], [item(14, 20, FILM / "rain.m4a", length=8)]] if sounds else []
    lines = [item(1, 2, words=words[0]), item(3, 5, words=words[1])]
    return draft(folder / "draft_content.json", [pictures], heard, [lines])


def test_a_film_with_its_project_is_told_by_the_project(tmp_path):
    data, missing = footage.read_film(FILM / "cafe.mp4", project=cafe(tmp_path))
    assert data["guessed"] is False and data["film"]["frames"] == 648
    order = list(dict.fromkeys(clip for _, _, clip, *_ in EDIT))
    assert [(shot["at"], shot["end"], order[shot["clip"]], shot["from"], shot["rate"]) for shot in data["shots"]] == [pytest.approx(tuple(one)) for one in EDIT]
    assert [clip.get("offline", False) for clip in data["clips"]] == [clip == 9 for clip in order] and {clip["seconds"] for clip in data["clips"]} == {10}
    assert [(one["at"], one["text"]) for one in data["subtitles"]] == [(1, "天剛亮"), (3, "電話 ••••••••••••")] and data["shots"][1]["hidden"]
    assert [track["file"] for track in data["tracks"]] == [True, True]
    assert missing == ["剪輯檔用到的 1 個檔案（在它記的位置找不到或打不開；畫面改用成品影片裡的）"]
    page = json.dumps(data, ensure_ascii=False)
    assert not any(word in page for word in ("secret", "clip9", ".mp4", "music", "0912", str(FILM.name) + "/"))


def edited(folder, edit):
    """A draft from a list of (start, end, clip, second, speed)."""
    return draft(folder / "draft_content.json", [[item(at, end, f"C:/gone/clip{clip}.mp4", start, rate) for at, end, clip, start, rate in edit]])


def moved(edit, by):
    """The same edit with every cut later by some seconds, the film as long as before."""
    return [(at + by if at else 0, 27 if end == 27 else end + by, *rest) for at, end, *rest in edit]


@pytest.mark.parametrize("edit", [moved(EDIT, .5), moved(EDIT, -.9), [(at * 1.8, (at + 1) * 1.8, at % 9, 0, 1) for at in range(15)]], ids=["later", "earlier", "another"])
def test_a_project_whose_cuts_are_not_the_films_is_refused_with_the_reason(tmp_path, edit):
    with pytest.raises(Refused, match="剪接點.*和畫面不合"):
        footage.read_film(FILM / "cafe.mp4", project=edited(tmp_path, edit))


def test_a_film_with_a_frame_too_many_and_a_black_end_still_fits_its_project(tmp_path):
    cut, frames = [(0, 2, 1, 0, 1), (2, 3.5, 2, 0, 1), (3.5, 6, 3, 0, 1)], np.concatenate([scene(n, end - at) for n, (at, end, *_) in enumerate([(0, 2), (2, 3.5), (3.5, 6)])])
    project = edited(tmp_path, cut)
    for name, film in (("first", np.concatenate([frames[:1], frames])), ("last", np.concatenate([frames, frames[-1:]])), ("black", np.concatenate([frames, np.zeros_like(frames[:4])]))):
        data, _ = footage.read_film(write(tmp_path / f"{name}.mp4", film), project=project)
        assert [shot["at"] for shot in data["shots"]] == [0, 2, 3.5], name


def test_soft_changes_agree_with_a_project_and_a_single_take_does_not(tmp_path):
    first, second = scene(1, 5), scene(2, 5)
    part = np.clip((np.arange(120) - 48) / 24, 0, 1)[:, None, None, None]
    project = edited(tmp_path, [(0, 2.5, 1, 0, 1), (2.5, 5, 2, 0, 1)])
    data, _ = footage.read_film(write(tmp_path / "soft.mp4", (first * (1 - part) + second * part).astype(np.uint8)), project=project)
    assert [shot["at"] for shot in data["shots"]] == [0, 2.5]
    with pytest.raises(Refused, match="和畫面不合"):
        footage.read_film(write(tmp_path / "take.mp4", first), project=project)


def test_one_take_split_without_a_visible_cut_fits(tmp_path):
    project = edited(tmp_path, [(0, 1, 1, 0, 1), (1, 3, 1, 1, 1)])
    assert len(footage.read_film(write(tmp_path / "take.mp4", scene(1, 3)), project=project)[0]["shots"]) == 2


def test_what_is_too_much_for_the_window_is_counted(tmp_path):
    """Seventeen clips of a project, of which twelve have a place, and five sounds, of which four have."""
    path = edited(tmp_path, [(at, end, n, 0, 1) for n, (at, end, *_) in enumerate(EDIT)])
    data, missing = footage.read_film(FILM / "cafe.mp4", project=path)
    assert len(data["clips"]) == 12 and any("另外 5 個素材" in line for line in missing)
    sounds = [write_wav(tmp_path / f"{n}.wav", np.random.default_rng(n).normal(0, .1, 3 * RATE)) for n in range(5)]
    film = write(tmp_path / "f.mp4", scene(1, 3), sound=np.random.default_rng(9).normal(0, .1, 3 * RATE))
    _, missing = footage.read_film(film, project=draft(tmp_path / "draft_info.json", [[item(0, 3, "a.mp4")]], [[item(0, 3 - n / 10, sound)] for n, sound in enumerate(sounds)]))
    assert any("另外 1 個聲音檔" in line for line in missing) and "第 4 個聲音（沒聽到它用在哪裡）" in missing and not any("第 5 個" in line for line in missing)


def test_a_reversed_shot_shows_its_thumbs_from_the_right_moment(tmp_path):
    frames = np.repeat(np.linspace(20, 235, 48).astype(np.uint8), 45 * 80 * 3).reshape(48, 45, 80, 3)
    film = write(tmp_path / "f.mp4", frames)
    data, _ = footage.read_film(film, project=draft(tmp_path / "draft_content.json", [[item(0, 2, "gone.mp4", 0, back=True, length=2)]]))
    light = [picture.mean() for picture in pictures(data["thumbs"])]
    assert len(light) == 8 and light == sorted(light, reverse=True) and light[0] > 200 and light[-1] < 60


def test_a_file_the_project_names_that_cannot_be_opened_is_counted_and_never_named(tmp_path):
    (tmp_path / "secret-notes.mp4").write_bytes(b"no film")
    (tmp_path / "secret-sound.wav").write_bytes(b"no sound")
    path = draft(tmp_path / "draft_content.json", [[item(0, 27, tmp_path / "secret-notes.mp4")]], [[item(0, 27, tmp_path / "secret-sound.wav")]])
    data, missing = footage.read_film(FILM / "cafe.mp4", project=path)
    assert "2 個檔案" in missing[0] and "secret" not in str(missing) + json.dumps(data) and data["clips"][0]["offline"] and [track["file"] for track in data["tracks"]] == [False]


def test_a_clip_that_breaks_off_while_it_is_read_is_refused_without_its_path(tmp_path, monkeypatch):
    def broken(name, *_, **__):
        raise Refused(f"讀到一半讀不出來：{name}")
    clip = footage.Named({"file": FILM / "clip1.mp4", "seconds": 10}, footage.Moving(FILM / "cafe.mp4"))
    monkeypatch.setattr(footage, "pieces", broken)
    with pytest.raises(Refused, match="一個素材") as why:
        list(clip.chosen([3], 8, 8))
    assert "clip1" not in str(why.value)


@pytest.mark.parametrize("name", ["draft_content.json", "draft_info.json"])
def test_a_project_in_place_of_the_film_is_refused_with_what_to_do(tmp_path, name):
    (tmp_path / name).write_bytes(b"x")
    with pytest.raises(Refused, match="匯出.*--project"):
        footage.read_film(tmp_path / name)
