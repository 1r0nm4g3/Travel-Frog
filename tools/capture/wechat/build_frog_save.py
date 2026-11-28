#!/usr/bin/env python3
r"""Convert local-only WeChat CDP captures to Amy22707/Travel-Frog Normal .frogsave.

Requires a real captured account snapshot. Will NOT invent inventory, clovers,
or identity data. Preserves exact photo layers and can combine multiple sessions.

Example (Windows PowerShell):
  python build_frog_save.py --captures 'C:\Users\YOUR_NAME\frog-capture\wechat-player-a-*-LOCAL_ONLY.jsonl' --out 'C:\Users\YOUR_NAME\frog-capture\player-a.frogsave'

Optional:
  --photos 'C:\Users\YOUR_NAME\frog-capture\player-a-album-full-250-PHOTO-DATA-ONLY.json'

Files can contain sensitive account information. Keep the raw captures and save local.
"""

from __future__ import annotations

import argparse
import copy
import glob
import json
import sys
import time
import zipfile
from pathlib import Path

# Repository contract: desktop/saves.py, server/server.py (Nov 2026).
REQUIRED = {
    "client.load_role": dict,
    "item.load_items": dict,
    "clover.load_clovers": list,
}
# Other commands are allowed through only when received as direct server pushes.
# These response-only commands have known compatible save data shapes.
RESPONSE_CAN_BE_PUSH = {
    "client.load_role", "item.load_items", "clover.load_clovers",
    "album.load_all", "task.load", "furniture.load_furniture",
    "item.load_handbook", "client.load_events", "encyclopedia.load",
    "encytravel.load", "visit.load", "story.load", "mail.load",
}
# Known upstream game-state and album commands; exclude login and unrelated traffic.
STATE_COMMANDS = {
    "easteregg.load",
    "client.load_role",
    "clover.load_clovers",
    "client.load_decorate",
    "item.load_items",
    "pray.load_grays",
    "task.load",
    "task.load_list",
    "guest.load_drawing",
    "item.load_shop_info",
    "mail.load",
    "client.load_events",
    "album.load_new",
    "item.load_handbook",
    "encytravel.load",
    "encyclopedia.load",
    "album.load_all",
    "guest.load",
    "greetcard.load",
    "share.load",
    "cooking.load_cooking",
    "lottery.load",
    "wishingpool.load",
    "furniture.load_furniture",
    "furniture.load_tumbler",
    "furniture.load_compost",
    "furniture.load_pocket",
    "furniture.load_flowerpot",
    "animpicture.load",
    "story.load",
    "visit.load",
    "travel.load_note",
    "calendar.load",
    "calendar.load_note",
    "annual.load",
    "travel.load_gift",
    "album.load_recover",
    "museum.load",
    "mail.load_mails",
    "album.load",
    "album.load_by_id_list",
}
PRIVATE_KEYS = {"token", "ptoken", "game_token", "access_token", "refresh_token",
                "session_key", "password", "authorization", "cookie"}

def without_secrets(value):
    if isinstance(value, dict):
        return {k: without_secrets(v) for k, v in value.items()
                if k.lower() not in PRIVATE_KEYS}
    if isinstance(value, list):
        return [without_secrets(v) for v in value]
    return value

EARLY_PUSH_CMDS = {"easteregg.load"}
HISTORY_MARKERS = (
    "stage6c1_migrated", "stage6f1_lottery_phase171_migrated",
    "stage6f2_lottery_extra_mail_repaired", "stage6g_calendar_sep2026_calibrated",
    "stage6h_album_full_rescued",
)


def arguments():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--captures", nargs="+", required=True, metavar="FILE_OR_GLOB",
                   help="One or more raw CDP .jsonl files; quote globs in PowerShell")
    p.add_argument("--photos", type=Path, help="Optional previously recovered photo-only JSON")
    p.add_argument("--out", type=Path, required=True, help="Target .frogsave path")
    return p.parse_args()


def expand_patterns(patterns):
    paths = []
    for pattern in patterns:
        matches = sorted(glob.glob(pattern))
        if not matches and Path(pattern).is_file():
            matches = [pattern]
        paths.extend(Path(p) for p in matches if Path(p).is_file())
    return sorted(set(paths), key=lambda p: (p.name, str(p)))


def json_object(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (ValueError, TypeError):
            return None
    return value if isinstance(value, dict) else None


def recursive_pictures(value, dest):
    """Retain official photo layer records, but never collect unrelated fields."""
    if isinstance(value, dict):
        if {"id", "pic_id", "layers"}.issubset(value) and isinstance(value["layers"], list):
            try:
                iid, pid = int(value["id"]), int(value["pic_id"])
            except (TypeError, ValueError):
                pass
            else:
                if iid >= 0 and pid >= 0:
                    dest[str(iid)] = {
                        "id": iid, "pic_id": pid,
                        "layers": copy.deepcopy(value["layers"]),
                        **({"for_ads": bool(value["for_ads"])} if "for_ads" in value else {}),
                    }
                return
        for v in value.values():
            recursive_pictures(v, dest)
    elif isinstance(value, list):
        for v in value:
            recursive_pictures(v, dest)


def collect_file(filepath, latest, responses, pictures, counts):
    # session IDs can restart at 1 on every new game connection/capture,
    # so avoid leaking associations across files.
    requests = {}
    rows = []
    with filepath.open(encoding="utf-8-sig") as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"{filepath.name}, line {number}: {e}") from e
            if not isinstance(row, dict):
                continue
            msg = json_object(row.get("message", row.get("payloadData")))
            if msg is not None and row.get("kind") in {"send", "recv"}:
                rows.append((row["kind"], str(row.get("requestId", "")), msg))
                counts["protocol_messages"] += 1

    # Interpret requests and replies in observed order. Session IDs can be reused.
    for kind, socket_id, msg in rows:
        session = msg.get("session")
        key = (socket_id, session) if isinstance(session, int) else None
        if kind == "send":
            if key is not None and isinstance(msg.get("cmd"), str):
                requests.pop(key, None)
                if msg["cmd"] in STATE_COMMANDS:
                    requests[key] = msg["cmd"]
            continue
        cmd = msg.get("cmd")
        data = without_secrets(msg.get("data"))
        if isinstance(cmd, str) and cmd in STATE_COMMANDS and "data" in msg:
            recursive_pictures(data, pictures)
            latest[cmd] = {"cmd": cmd, "data": copy.deepcopy(data)}
            counts["server_pushes"] += 1
        elif not isinstance(cmd, str) and key is not None:
            cmd = requests.pop(key, None)
            if cmd in STATE_COMMANDS and "data" in msg:
                recursive_pictures(data, pictures)
                if cmd in RESPONSE_CAN_BE_PUSH:
                    responses[cmd] = copy.deepcopy(data)
                    counts["state_responses"] += 1
    counts["files"] += 1


def main():
    args = arguments()
    if args.out.suffix.lower() != ".frogsave":
        raise SystemExit("--out must end in .frogsave")
    if args.out.exists():
        raise SystemExit(f"Refusing to overwrite an existing file: {args.out}")

    files = expand_patterns(args.captures)
    if not files:
        raise SystemExit("No capture files found. Check --captures path or glob.")

    latest, responses, pictures = {}, {}, {}
    counts = {"files": 0, "protocol_messages": 0, "server_pushes": 0, "state_responses": 0}
    # Older recovered photo archives first, then the latest captured frames win.
    # Never substitute album records for actual inventory/role/resource pushes.
    if args.photos:
        supplied = json.loads(args.photos.read_text(encoding="utf-8-sig"))
        if isinstance(supplied, dict):
            recursive_pictures(without_secrets(supplied), pictures)
        else:
            raise SystemExit("--photos must contain a JSON object keyed by photo instance ID")
    for file in files:
        collect_file(file, latest, responses, pictures, counts)

    # Promote known state responses only if a matching direct server push was absent.
    for cmd, data in responses.items():
        latest.setdefault(cmd, {"cmd": cmd, "data": data})

    missing = [cmd for cmd, typ in REQUIRED.items()
               if cmd not in latest or not isinstance(latest[cmd].get("data"), typ)]
    role = latest.get("client.load_role", {}).get("data")
    if not missing and (not isinstance(role.get("frog"), dict) or not isinstance(role.get("res"), dict)):
        missing.append("client.load_role.frog/res")

    output_dir = args.out.parent
    output_dir.mkdir(parents=True, exist_ok=True)
    photo_index = output_dir / f"{args.out.stem}-merged-photos-PHOTO-DATA-ONLY.json"
    if photo_index.exists():
        raise SystemExit(f"Refusing to overwrite photo backup: {photo_index}; choose a new --out name.")
    temp_photos = photo_index.with_suffix(".json.tmp")
    temp_photos.write_text(json.dumps(pictures, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp_photos.replace(photo_index)

    print(f"Capture files:      {counts['files']}")
    print(f"Protocol messages:  {counts['protocol_messages']}")
    print(f"Direct server pushes: {counts['server_pushes']}")
    print(f"Known state responses: {counts['state_responses']}")
    print(f"Exact photo records: {len(pictures)}")
    print(f"Available state modules: {len(latest)}")
    print(f"State module names: {', '.join(sorted(latest)) or '(none)'}")
    print(f"Photo-only backup: {photo_index}")

    if missing:
        print("\nNOT READY to create an importable account .frogsave.")
        print("Still missing: " + ", ".join(missing))
        print("Your exact photo records are preserved. Capture the initial login/server-sync messages and rerun.")
        return 2

    # Amy's importer only checks three core modules. To avoid misrepresenting a
    # tiny partial capture as a full preserved account, also require evidence
    # of the initial sync spanning many different game subsystems.
    if len(latest) < 15:
        print("\nNOT READY for a comprehensive .frogsave: fewer than 15 state modules were captured.")
        print("Capture the initial login sync (full server pushes), then rerun.")
        return 3

    # Preserve the real album index if present. If missing, reconstruct only from
    # actual preserved photo instance IDs; warn because this may be incomplete.
    album = latest.get("album.load_all", {}).get("data")
    album_is_original = isinstance(album, dict) and isinstance(album.get("id_list"), list)
    if not album_is_original:
        index = [{"id": v["id"], "pic_id": v["pic_id"]} for v in pictures.values()]
        index.sort(key=lambda p: p["id"], reverse=True)
        latest["album.load_all"] = {"cmd": "album.load_all", "data": {"id_list": index}}
        print("WARNING: original album.load_all not captured; album index assembled from recovered photos only.")
        print("         Other owned photos may be missing. Save is partial with respect to album coverage.")

    indexed = {}
    for rec in latest["album.load_all"]["data"].get("id_list", []):
        if isinstance(rec, dict) and "id" in rec and "pic_id" in rec:
            try:
                indexed[str(int(rec["id"]))] = int(rec["pic_id"])
            except (TypeError, ValueError):
                pass
    matching_photos = {iid: pic for iid, pic in pictures.items()
                       if indexed.get(iid) == pic["pic_id"]}
    differing = len(pictures) - len(matching_photos)
    if differing:
        print(f"WARNING: {differing} photo records are not in current album index or have a different pic_id; excluded.")

    if isinstance(role.get("misc"), dict) and not album_is_original:
        # Do not overwrite a real server-supplied picture_cnt.
        role["misc"].setdefault("picture_cnt", len(indexed))

    state = {
        "format_version": 18,
        "created_at": int(time.time()),
        "responses": {},  # avoid persisting possibly sensitive request/hello/login payloads
        "early_pushes": [latest[k] for k in latest if k in EARLY_PUSH_CMDS],
        "sync_pushes": [latest[k] for k in latest if k not in EARLY_PUSH_CMDS],
        "offline_meta": {"portable_save": True, "album_full": matching_photos,
                         **{k: True for k in HISTORY_MARKERS}},
    }

    manifest = {"format": "travel-frog-save", "version": 1,
                "edition": "normal", "exported_at": int(time.time())}

    temp = args.out.with_suffix(args.out.suffix + ".tmp")
    try:
        with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False))
            z.writestr("state.json", json.dumps(state, ensure_ascii=False))
        with zipfile.ZipFile(temp) as z:
            assert z.testzip() is None
            assert json.loads(z.read("manifest.json"))["edition"] == "normal"
            assert len(json.loads(z.read("state.json"))["offline_meta"]["album_full"]) == len(matching_photos)
        temp.replace(args.out)
    finally:
        if temp.exists():
            temp.unlink()
    print(f"\nCREATED: {args.out}")
    print(f"Original photo layers included: {len(matching_photos)} / {len(indexed)} indexed photos")
    if len(matching_photos) != len(indexed):
        print("WARNING: some indexed photos lack exact captured layers; verify the album.")
    print("Import into Amy's NORMAL edition only. Keep this save private.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, TypeError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
