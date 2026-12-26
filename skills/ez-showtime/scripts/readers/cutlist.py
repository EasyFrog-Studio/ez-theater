"""Read how a film was cut from the project of the program that cut it.

read_project(path, seconds, room, judge) -> the sequence that fits a film of this length: its shots, clips, sounds, texts and tracks

Knows the draft of CapCut or JianYing (draft_content.json or draft_info.json, or their folder).
Paths are only used to open the files; the caller never passes them on.
"""
import json
import pathlib
import re

MICRO = 1000000
DRAFTS = ("draft_content.json", "draft_info.json")
STILLS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".heic", ".psd", ".ai", ".svg"}
SMALLEST, WHOLE = .02, .9
VARIES = "varies"


class Refused(Exception):
    """A file cannot be used; the message says what to do."""


def is_project(path):
    path = pathlib.Path(path)
    return path.name in DRAFTS or path.is_dir()


def stated(**settings):
    """Settings by name: their value, VARIES where it changes during the clip, nothing where the project states none."""
    return {name: values[0] if all(one == values[0] for one in values) else VARIES for name, values in settings.items() if values}


def is_still(file):
    return not file or pathlib.PurePath(file).suffix.lower() in STILLS


def draft_sequence(draft, folder):
    materials = {one["id"]: one for kind in ("videos", "audios", "texts") for one in draft["materials"].get(kind, ())}
    ramps = {one["id"] for one in draft["materials"].get("speeds") or () if one.get("curve_speed")}
    out = {"video": [], "audio": [], "texts": []}
    # The main track comes first whatever its place in the file; the others lie above it in their order.
    for track in sorted(draft["tracks"], key=lambda one: (one["type"] != "video", one.get("flag", 0) != 0)):
        items = [draft_item(one, materials.get(one["material_id"], {}), folder, ramps) for one in track["segments"] if one.get("visible", True) and one.get("target_timerange")]
        if track["type"] == "text":
            out["texts"] += [(one["at"], one["end"], one["words"]) for one in items]
        elif track["type"] in out:
            out[track["type"]].append(items)
    return out


def draft_item(segment, material, folder, ramps):
    where, source = segment["target_timerange"], segment.get("source_timerange") or {"start": 0, "duration": 0}
    file, content = re.sub(r"^##_draftpath_placeholder[^/\\]*##", lambda _: str(folder), material.get("path") or ""), material.get("content") or ""
    words = json.loads(content).get("text", "") if content.startswith("{") else re.sub(r"<[^>]*>", "", content).strip("[]")
    clip = segment.get("clip") or {}
    size, turn, alpha, moved = clip.get("scale") or {"x": 1, "y": 1}, clip.get("rotation"), clip.get("alpha"), clip.get("transform")
    place = stated(scale=[size["x"] * 100 if size["x"] == size["y"] else [size["x"] * 100, size["y"] * 100]] if "scale" in clip else [], at=[[moved["x"], moved["y"]]] if moved else [],
                   turn=[] if turn is None else [turn], alpha=[] if alpha is None else [alpha * 100])
    largest = max(size["x"], size["y"])
    for keys in segment.get("common_keyframes") or ():
        kind, values = keys["property_type"].upper(), [value for one in keys["keyframe_list"] for value in one["values"]]
        name = next((name for word, name in (("SCALE", "scale"), ("POSITION", "at"), ("ROTATION", "turn"), ("ALPHA", "alpha")) if word in kind), None)
        if name and len(set(values)) > 1:
            place[name] = VARIES
        if name == "scale":
            largest = max(largest, *values)
    return {"at": where["start"] / MICRO, "end": (where["start"] + where["duration"]) / MICRO, "file": file, "from": source["start"] / MICRO, "rate": segment.get("speed") or 1., "about": not ramps.isdisjoint(segment.get("extra_material_refs") or ()), "place": place,
            "back": bool(segment.get("reverse")), "seconds": material.get("duration", 0) / MICRO, "still": material.get("type") == "photo" or is_still(file), "small": largest < WHOLE, "words": words}


def read_draft(path):
    given, path = path, pathlib.Path(path)
    broken = Refused(f"剪輯檔讀不出來：{given}，請用剪輯軟體打開它、另存一份再試一次")
    if path.is_dir():
        path = next((path / name for name in DRAFTS if (path / name).is_file()), path / DRAFTS[0])
    if not path.is_file():
        raise Refused(f"找不到剪輯檔：{given}，請給剪映／CapCut 的草稿資料夾或 JSON 草稿檔")
    if path.suffix.lower() != ".json":
        raise Refused(f"看不懂這種剪輯檔：{given}，可以給剪映／CapCut 的草稿資料夾（裡面有 draft_content.json 或 draft_info.json），也可以直接給這兩種 JSON 草稿檔")
    raw = path.read_bytes()
    if raw.strip() and not raw.removeprefix(b"\xef\xbb\xbf").lstrip().startswith(b"{"):
        raise Refused(f"這份草稿被加密了，讀不出來：{given}。新版剪映／CapCut 會加密草稿；請改給成品影片和素材（--clips），一樣能做")
    try:
        return draft_sequence(json.loads(raw.decode("utf-8-sig")), path.parent)
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError) as why:
        raise broken from why


def shown_by(tracks, seconds):
    """The item on top at every time, as [item or None, its track, start, end]; pictures that lie over another one do not cut the film."""
    cutting = [(lane, one) for lane, track in enumerate(tracks) for one in track if not (lane and (one["still"] or one["small"]))]
    edges = [0.]
    for at in sorted({at for _, one in cutting for at in (one["at"], one["end"])}):
        if edges[-1] + SMALLEST < at < seconds - SMALLEST:
            edges.append(at)
    out = []
    for a, b in zip(edges, [*edges[1:], seconds]):
        lane, top = next(((lane, one) for lane, one in reversed(cutting) if one["at"] <= (a + b) / 2 < one["end"]), (0, None))
        # What the film holds after the last clip still belongs to it.
        if top is None and out and b == seconds and b - a < 1:
            out[-1][3] = b
        elif out and out[-1][0] is top:
            out[-1][3] = b
        else:
            out.append([top, lane, a, b])
    return out


def joins(cuts):
    """Where one shot meets the next, and whether both come from the same file."""
    return [(b[2], bool(a[0] and b[0]) and a[0]["file"] == b[0]["file"] != "") for a, b in zip(cuts, cuts[1:])]


def read_project(path, seconds, room=.2, judge=lambda cuts: True):
    """`room` is the length tolerance. `judge(cuts)` returns whether the cuts match the film."""
    sequence = read_draft(path)
    length = max((one["end"] for track in (*sequence["video"], *sequence["audio"]) for one in track), default=0)
    if not length:
        raise Refused(f"剪輯檔裡沒有時間軸：{path}，請確認影片是在這個專案裡剪的")
    again = "請用同一份專案重新匯出整支影片，再兩個一起給"
    if not abs(length - seconds) <= room:
        raise Refused(f"剪輯檔和影片對不起來：最接近的時間軸長 {length:.2f} 秒，影片長 {seconds:.2f} 秒。{again}")
    cuts = shown_by(sequence["video"], seconds)
    if not judge(joins(cuts)):
        raise Refused(f"剪輯檔和影片對不起來：長度一樣，但專案裡的 {len(cuts) - 1} 個剪接點和畫面不合。{again}")
    files, clips, shots, lost = {}, [], [], set()

    def found(file):
        here = pathlib.Path(file)
        if here.is_file():
            return here
        lost.add(file)
        return None
    for one, lane, a, b in cuts:
        shot = {"at": a, "end": b, "clip": None, "lane": lane}
        if one and one["file"]:
            first = (0. if one["still"] else one["from"]) + (max(0, one["end"] - b) if one["back"] else a - one["at"]) * one["rate"]
            if one["file"] not in files:
                files[one["file"]] = len(clips)
                clips.append({"file": found(one["file"]), "seconds": 0. if one["still"] else one["seconds"]})
            clip = clips[files[one["file"]]]
            clip["seconds"] = max(clip["seconds"], first + (b - a) * one["rate"])
            shot |= {"clip": files[one["file"]], "from": first, "rate": one["rate"], "place": one["place"], **{key: True for key in ("back", "about") if one[key]}}
        shots.append(shot)
    heard = {}
    for one in (one for track in sequence["audio"] for one in track if one["file"] and one["file"] not in files):
        heard[one["file"]] = heard.get(one["file"], 0) + one["end"] - one["at"]
    sounds = [here for file in sorted(heard, key=heard.get, reverse=True) if (here := found(file))]
    extras = [{"at": one["at"], "end": min(one["end"], seconds), "lane": lane} for lane, track in enumerate(sequence["video"]) for one in track if lane and (one["still"] or one["small"]) and one["at"] < seconds]
    return {"shots": shots, "clips": clips, "sounds": sounds, "texts": sorted(one for one in sequence["texts"] if one[2]), "lanes": max(1, len(sequence["video"])),
            "extras": extras, "lost": len(lost)}
