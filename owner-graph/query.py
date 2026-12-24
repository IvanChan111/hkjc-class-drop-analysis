#!/usr/bin/env python3
"""馬主關係圖譜查詢示範。
用法：python3 query.py            # 跑 26/12/2026 沙田示範
核心函數：group_runners(runners) 分三層同主；camp_wins_30d(horse, race_date) 近30日陣營贏馬。
只行 verified=1 嘅邊；未核實邊另外列出，唔當事實。"""
import os, sqlite3
from collections import defaultdict
from datetime import date, timedelta

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "owner_graph.db")
con = sqlite3.connect(DB); con.row_factory = sqlite3.Row

def node_by_name(name):
    return con.execute("SELECT * FROM nodes WHERE name=? ORDER BY "
                       "CASE type WHEN 'person' THEN 0 WHEN 'syndicate' THEN 1 ELSE 2 END",
                       (name,)).fetchone()

def camps_of_owner(owner_name, verified_only=True):
    """馬主所屬陣營（經 belongs_to_camp 邊）。"""
    n = node_by_name(owner_name)
    if not n: return []
    q = ("SELECT dst.name camp, e.verified FROM edges e JOIN nodes dst ON dst.id=e.dst_id "
         "WHERE e.src_id=? AND e.relation='belongs_to_camp'")
    return [(r["camp"], r["verified"]) for r in con.execute(q, (n["id"],))
            if r["verified"] or not verified_only]

def managers_of(owner_name):
    n = node_by_name(owner_name)
    if not n: return []
    return [r["name"] for r in con.execute(
        "SELECT src.name FROM edges e JOIN nodes src ON src.id=e.src_id "
        "WHERE e.dst_id=? AND e.relation='manages' AND e.verified=1", (n["id"],))]

def camp_horses(camp):
    """陣營內全部馬（馬匹直接 belongs_to_camp，verified=1）。"""
    return [r["name"] for r in con.execute(
        "SELECT src.name FROM edges e JOIN nodes src ON src.id=e.src_id "
        "JOIN nodes dst ON dst.id=e.dst_id WHERE dst.type='camp' AND dst.name=? "
        "AND e.relation='belongs_to_camp' AND src.type='horse' AND e.verified=1", (camp,))]

def camp_wins_30d(horse_name, owner_name, race_date):
    """出賽馬所屬已核實陣營，賽日前30日內（不含賽日）其他馬嘅頭馬。"""
    race_date = date.fromisoformat(race_date)
    lo = race_date - timedelta(days=30)
    out = []
    for camp, verified in camps_of_owner(owner_name, verified_only=False):
        for h in camp_horses(camp):
            if h == horse_name: continue
            for w in con.execute("SELECT * FROM wins WHERE horse_name=?", (h,)):
                d = date.fromisoformat(w["date"])
                if lo <= d < race_date:
                    out.append({"camp": camp, "camp_verified": bool(verified),
                                "winner": h, "date": w["date"],
                                "venue": w["venue"], "race_no": w["race_no"]})
    return out

def group_runners(runners):
    """runners: [{race,no,name,owner}] -> 三層分組。"""
    direct, manager, family = defaultdict(list), defaultdict(list), defaultdict(list)
    for r in runners:
        direct[r["owner"]].append(r)
        for m in managers_of(r["owner"]): manager[m].append(r)
        for camp, verified in camps_of_owner(r["owner"], verified_only=False):
            family[camp].append({**r, "camp_verified": verified})
    keep = lambda d: {k: v for k, v in d.items() if len(v) >= 2}
    return keep(direct), keep(manager), keep(family)

def fmt(r): return f"第{r['race']}場{r['no']}號「{r['name']}」（{r['owner']}）"

if __name__ == "__main__":
    # 26/12/2026 沙田示範名單（節錄自當日掃描：陣營馬＋直接同主例子）
    runners = [
        {"race": 1, "no": 6,  "name": "錶之無限", "owner": "林惠英"},
        {"race": 5, "no": 4,  "name": "錶之萬里", "owner": "錶之團體"},
        {"race": 11, "no": 9, "name": "開心鑽寶", "owner": "陳璟瓏"},
        {"race": 11, "no": 13, "name": "美麗大獎", "owner": "美麗一族團體"},
        {"race": 11, "no": "後備1", "name": "包裝明將", "owner": "李運強"},
        {"race": 3, "no": 3, "name": "勇謀神駒", "owner": "余潤興"},
        {"race": 3, "no": 6, "name": "勇霸神駒", "owner": "余潤興"},
        {"race": 5, "no": 3, "name": "祥勝將鋒", "owner": "陳永鴻"},
        {"race": 8, "no": 14, "name": "祥勝鷹駒", "owner": "陳永鴻"},
    ]
    direct, manager, family = group_runners(runners)
    print("=== 26/12/2026 沙田（節錄名單）三層同主分組 ===")
    print("[直接同主]")
    for k, v in direct.items(): print(" ", k, "、".join(fmt(r) for r in v))
    print("[團體主理人相同]", manager or "（節錄名單內冇）")
    print("[家庭陣營]")
    for k, v in family.items():
        print(" ", k, "、".join(fmt(r) + ("" if r["camp_verified"] else "【未核實】") for r in v))
    print("\n=== 同主／同系近30日贏馬提示（賽日2026-12-26，窗口11-26至12-25）===")
    for r in runners:
        hits = camp_wins_30d(r["name"], r["owner"], "2026-12-26")
        for h in hits:
            tag = "" if h["camp_verified"] else "【未核實陣營歸屬】"
            print(f"  {fmt(r)} — {h['camp']}{tag}：同系「{h['winner']}」"
                  f"{h['date']} {h['venue']}第{h['race_no']}場贏")
