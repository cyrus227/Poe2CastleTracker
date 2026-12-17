#!/usr/bin/env python3
"""PoE 2 Conquerors of Wraeclast castle tracker（原型）。

零第三方依賴，Python 3 stdlib。
用法：
  python3 tracker.py fetch [--force] [--interval-minutes 5]
  python3 tracker.py build
  python3 tracker.py fetch-and-build [--force]
  python3 tracker.py watch [--interval-minutes 5]   # 間隔下限 5 分鐘
"""
import argparse
import json
import sys
import time
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SNAPSHOT_DIR = ROOT / "snapshots"
DATA_JSON = ROOT / "data.json"
DATA_JS = ROOT / "data.js"
ENDPOINT = "https://web.poecdn.com/api/endgame-castles/Conquerors%20of%20Wraeclast"
MIN_INTERVAL_MINUTES = 5
USER_AGENT = "poe2-castle-tracker-prototype/0.1 (local snapshot tool)"


def utcnow():
    return datetime.now(timezone.utc)


def parse_castles(payload):
    """驗證並回傳城堡清單。欄位以 2026-12-17 實測 schema 為準。"""
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise ValueError("回應格式不符：缺少 data 陣列")
    required = {"index", "block_x", "block_y", "captured", "faction",
                "relative_strength", "commanders",
                "adjacent_castle_indices", "flags"}
    castles = []
    for item in payload["data"]:
        missing = required - set(item)
        if missing:
            raise ValueError(f"城堡 {item.get('index')} 缺少欄位：{sorted(missing)}")
        castles.append(item)
    return castles


def faction_stats(castles):
    total = len(castles)
    counts = Counter(c["faction"] for c in castles)
    return [
        {"faction": name, "castles": n,
         "percent": round(n * 100 / total, 1) if total else 0.0}
        for name, n in counts.most_common()
    ]


def flagged(castles, needle):
    return [c for c in castles
            if any(needle in key.lower() and value
                   for key, value in (c.get("flags") or {}).items())]


def diff_snapshots(old_castles, new_castles):
    """比對前後快照，回傳易主事件（faction 改變）。"""
    old_by_index = {c["index"]: c for c in old_castles}
    events = []
    for new in new_castles:
        old = old_by_index.get(new["index"])
        if old and old["faction"] != new["faction"]:
            events.append({
                "castle": new["index"],
                "from_faction": old["faction"],
                "to_faction": new["faction"],
                "captured": new["captured"],
            })
    return sorted(events, key=lambda e: e["captured"], reverse=True)


def cumulative_changes(snapshot_castles):
    """逐對比對相鄰快照，累積全部易主事件（去重、最近優先）。"""
    seen, events = set(), []
    for old, new in zip(snapshot_castles, snapshot_castles[1:]):
        for e in diff_snapshots(old, new):
            key = (e["castle"], e["captured"], e["to_faction"])
            if key not in seen:
                seen.add(key)
                events.append(e)
    return sorted(events, key=lambda e: e["captured"], reverse=True)


def faction_history(records):
    """每份快照一列勢力城堡數，供趨勢顯示。"""
    history = []
    for record in records:
        castles = parse_castles(record)
        counts = Counter(c["faction"] for c in castles)
        history.append({
            "time": record.get("meta", {}).get("last_update") or record.get("fetched_at"),
            "total": len(castles),
            "counts": dict(counts),
        })
    return history


def recent_captures(castles, limit=15):
    """依 captured 時間排序的最近佔領（單一快照即可得）。"""
    ordered = sorted(castles, key=lambda c: c["captured"], reverse=True)
    return [{"castle": c["index"], "faction": c["faction"],
             "captured": c["captured"]} for c in ordered[:limit]]


def snapshot_files():
    if not SNAPSHOT_DIR.exists():
        return []
    return sorted(SNAPSHOT_DIR.glob("snapshot-*.json"))


def snapshot_stamp_age_seconds(path, now=None):
    """以檔名 UTC 時間戳計快照年齡；解析失敗回 None。"""
    try:
        stamp = datetime.strptime(Path(path).stem, "snapshot-%Y%m%dT%H%M%SZ")
    except ValueError:
        return None
    stamp = stamp.replace(tzinfo=timezone.utc).timestamp()
    return (time.time() if now is None else now) - stamp


def latest_snapshot_age_seconds():
    files = snapshot_files()
    if not files:
        return None
    age = snapshot_stamp_age_seconds(files[-1])
    return age if age is not None else time.time() - files[-1].stat().st_mtime


def fetch(force=False, interval_minutes=MIN_INTERVAL_MINUTES):
    interval = max(interval_minutes, MIN_INTERVAL_MINUTES) * 60
    age = latest_snapshot_age_seconds()
    if not force and age is not None and age < interval:
        print(f"快取有效（最新快照 {int(age)} 秒前，間隔 {interval // 60} 分鐘），略過抓取。--force 可強制。")
        return None
    req = urllib.request.Request(ENDPOINT, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    # 存檔前剝除 account：快照可安全提交到公開 repo，程式亦不使用該欄位。
    castles = [{k: v for k, v in c.items() if k != "account"}
               for c in parse_castles(payload)]
    SNAPSHOT_DIR.mkdir(exist_ok=True)
    stamp = utcnow().strftime("%Y%m%dT%H%M%SZ")
    path = SNAPSHOT_DIR / f"snapshot-{stamp}.json"
    record = {"fetched_at": utcnow().isoformat(),
              "meta": payload.get("meta", {}), "data": castles}
    path.write_text(json.dumps(record, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    print(f"已存快照 {path.name}（{len(castles)} 座城堡，meta.last_update={record['meta'].get('last_update')}）")
    return path


def load_snapshot(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def build():
    files = snapshot_files()
    if not files:
        print("尚無快照，先執行 fetch。", file=sys.stderr)
        return 1
    records = [load_snapshot(f) for f in files]
    latest = records[-1]
    castles = parse_castles(latest)
    all_castles = [parse_castles(r) for r in records]
    events = cumulative_changes(all_castles)
    latest_events = (diff_snapshots(all_castles[-2], castles)
                     if len(all_castles) >= 2 else [])
    # data.json 不含帳號名（只留本機快照），避免公開頁面外洩不必要資料。
    public_castles = [{k: v for k, v in c.items() if k != "account"}
                      for c in castles]
    data = {
        "generated_at": utcnow().isoformat(),
        "source_last_update": latest.get("meta", {}).get("last_update"),
        "snapshot_count": len(files),
        "total_castles": len(castles),
        "faction_stats": faction_stats(castles),
        "recent_captures": recent_captures(castles),
        "ownership_changes": events,
        "latest_changes": latest_events,
        "faction_history": faction_history(records),
        "under_attack": [{"castle": c["index"], "faction": c["faction"]}
                         for c in flagged(castles, "underattack")],
        "blood_moon": [{"castle": c["index"], "faction": c["faction"]}
                       for c in flagged(castles, "blood")],
        "castles": public_castles,
    }
    DATA_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                         encoding="utf-8")
    # data.js 讓 index.html 以 file:// 直接開啟也能載入（fetch 會被瀏覽器擋）。
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    DATA_JS.write_text(f"window.CASTLE_DATA = {payload};\n", encoding="utf-8")
    stats = "、".join(f"{s['faction']} {s['castles']}（{s['percent']}%）"
                      for s in data["faction_stats"])
    print(f"data.json 已產生：{stats}；累積易主 {len(events)}（最新一份 {len(latest_events)}）；"
          f"under attack {len(data['under_attack'])}；blood moon {len(data['blood_moon'])}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("fetch", "fetch-and-build", "watch"):
        p = sub.add_parser(name)
        p.add_argument("--force", action="store_true")
        p.add_argument("--interval-minutes", type=float,
                       default=MIN_INTERVAL_MINUTES)
    sub.add_parser("build")
    args = parser.parse_args(argv)

    if args.command == "fetch":
        fetch(args.force, args.interval_minutes)
        return 0
    if args.command == "build":
        return build()
    if args.command == "fetch-and-build":
        fetch(args.force, args.interval_minutes)
        return build()
    if args.command == "watch":
        interval = max(args.interval_minutes, MIN_INTERVAL_MINUTES)
        print(f"watch 模式：每 {interval:g} 分鐘抓取（下限 {MIN_INTERVAL_MINUTES} 分鐘），Ctrl+C 結束。")
        try:
            while True:
                fetch(force=True, interval_minutes=interval)
                build()
                time.sleep(interval * 60)
        except KeyboardInterrupt:
            print("已結束。")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
