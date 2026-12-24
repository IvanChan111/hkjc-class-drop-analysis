#!/usr/bin/env python3
"""建立馬主關係圖譜原型資料庫 owner_graph.db（節點＋邊模型）。
種子資料來源：~/memory/topics/horse-racing-analysis.md 已核實陣營（2026-12-20／23核對）。
未核實關係 verified=0，查詢預設唔當事實。"""
import os, sqlite3

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "owner_graph.db")
if os.path.exists(DB):
    os.remove(DB)
con = sqlite3.connect(DB)
cur = con.cursor()
cur.executescript("""
CREATE TABLE nodes(id INTEGER PRIMARY KEY, type TEXT NOT NULL, name TEXT NOT NULL,
                   notes TEXT, UNIQUE(type,name));
CREATE TABLE edges(src_id INTEGER NOT NULL REFERENCES nodes(id),
                   dst_id INTEGER NOT NULL REFERENCES nodes(id),
                   relation TEXT NOT NULL, verified INTEGER NOT NULL DEFAULT 1,
                   source TEXT, note TEXT,
                   UNIQUE(src_id,dst_id,relation));
CREATE TABLE wins(horse_name TEXT NOT NULL, date TEXT NOT NULL, venue TEXT, race_no INTEGER,
                  UNIQUE(horse_name,date,race_no));
""")

def node(type_, name, notes=None):
    cur.execute("INSERT OR IGNORE INTO nodes(type,name,notes) VALUES(?,?,?)", (type_, name, notes))
    return cur.execute("SELECT id FROM nodes WHERE type=? AND name=?", (type_, name)).fetchone()[0]

def edge(src, dst, relation, verified=1, source=None, note=None):
    cur.execute("INSERT OR IGNORE INTO edges VALUES(?,?,?,?,?,?)",
                (src, dst, relation, verified, source, note))

S1220 = "2026-12-20列同主馬時核對（on.cc／星島馬經），記錄於memory/topics/horse-racing-analysis.md"
S1223 = "2026-12-23核對（維基／星島馬經），記錄於memory/topics/horse-racing-analysis.md"

# ---- 陣營 ----
camps = {n: node("camp", n) for n in
         ["錶系", "開心系", "正本系", "老撾系", "精算系", "包裝系", "美麗系", "先生系"]}

def person(name, camp=None, source=S1220):
    p = node("person", name)
    if camp: edge(p, camps[camp], "belongs_to_camp", 1, source)
    return p

def syndicate(name, camp=None, source=S1220, verified=1, note=None):
    s = node("syndicate", name)
    if camp: edge(s, camps[camp], "belongs_to_camp", verified, source, note)
    return s

def horse(name, owner_id, camp=None, source=S1220, verified=1, note=None):
    h = node("horse", name)
    edge(owner_id, h, "owns", verified, source, note)
    if camp: edge(h, camps[camp], "belongs_to_camp", verified, source, note)
    return h

# ---- 錶系（楊建文家族）----
ywm = person("楊建文", "錶系"); wife = person("林惠英", "錶系")
edge(ywm, wife, "spouse", 1, S1220)
kids = {}
for k in ["楊潔明", "楊潔怡", "楊俊建", "楊俊光"]:
    kids[k] = person(k, "錶系")
    edge(ywm, kids[k], "parent_of", 1, S1220); edge(wife, kids[k], "parent_of", 1, S1220)
for a, b in [("楊潔明","楊潔怡"),("楊潔明","楊俊建"),("楊潔明","楊俊光"),
             ("楊潔怡","楊俊建"),("楊潔怡","楊俊光"),("楊俊建","楊俊光")]:
    edge(kids[a], kids[b], "sibling", 1, S1220)
horse("星系之錶", wife, "錶系"); horse("錶之無限", wife, "錶系")
horse("錶之極光", kids["楊潔明"], "錶系"); horse("錶之無敵", kids["楊潔怡"], "錶系")
horse("錶之翠河", kids["楊俊建"], "錶系")
horse("錶之光速", kids["楊俊光"], "錶系"); horse("手機錶能", kids["楊俊光"], "錶系")
# 錶之團體：命名屬錶系但主理人未核實 -> 未核實邊
biao_syn = syndicate("錶之團體", "錶系", "2026-12-24 26/12掃描", verified=0,
                     note="主理人未核實，只屬命名關聯")
horse("錶之萬里", biao_syn, "錶系", "2026-12-24 26/12掃描", verified=0,
      note="經錶之團體歸錶系，未核實")

# ---- 開心系（陳璟瓏、陳俊文父子）----
ckl = person("陳璟瓏", "開心系"); ccw = person("陳俊文", "開心系")
edge(ckl, ccw, "parent_of", 1, S1220)
horse("開心三多", ccw, "開心系"); horse("開心鑽寶", ckl, "開心系")
happy_syn = syndicate("開心團體", "開心系"); horse("開心進駒", happy_syn, "開心系")
# 未核實：開心波團體經理人未核實
hb = syndicate("開心波團體", "開心系", "2026-12-20掃描", verified=0, note="經理人未核實")
horse("精英波", hb, "開心系", "2026-12-20掃描", verified=0, note="經開心波團體歸開心系，未核實")

# ---- 正本系（梁柏濤主理）----
lpt = person("梁柏濤", "正本系")
for syn_name, hs in [("好時代團體", ["正本善心", "正本唐心", "正本無敵"]),
                     ("美好時代團體", ["正本良心", "正本巨星"])]:
    s = syndicate(syn_name, "正本系")
    edge(lpt, s, "manages", 1, S1220, "團體主理人")
    for h in hs: horse(h, s, "正本系")

# ---- 老撾系（鄭強輝一家）----
ckf = person("鄭強輝", "老撾系"); cs = person("鄭家星", "老撾系"); km = person("鄭凱敏", "老撾系")
edge(ckf, cs, "parent_of", 1, S1220); edge(ckf, km, "parent_of", 1, S1220)
edge(cs, km, "sibling", 1, S1220)
horse("佛亮老撾", cs, "老撾系"); horse("快樂老撾", km, "老撾系")

# ---- 精算系（龐維寧）----
pwn = person("龐維寧", "精算系", S1223)
horse("精算無雙", pwn, "精算系", S1223)
js_syn = syndicate("精算團體", "精算系", S1223)
horse("精算特殊", js_syn, "精算系", S1223)

# ---- 包裝系（李運強家族）----
lyk = person("李運強", "包裝系", S1223); lww = person("李黃惠娟", "包裝系", S1223)
edge(lyk, lww, "spouse", 1, S1223)
lmb = person("李文斌", "包裝系", S1223)
edge(lyk, lmb, "parent_of", 1, S1223)
horse("包裝戰仕", lmb, "包裝系", S1223)
horse("包裝明將", lyk, "包裝系", S1223); horse("包裝明將", lww, "包裝系", S1223)
hh_syn = syndicate("開心開心團體", "包裝系", S1223, note="李家成員參與")
horse("包裝福星", hh_syn, "包裝系", S1223); horse("包裝無雙", hh_syn, "包裝系", S1223)

# ---- 美麗系（郭少明家族）----
ksm = person("郭少明", "美麗系", S1223)
for syn_name, hs in [("美麗賽馬團體", ["一起美麗"]),
                     ("一定美麗團體", ["一世美麗", "一定美麗", "美麗一定"]),
                     ("美麗一族團體", ["美麗大獎", "同樣美麗"])]:
    s = syndicate(syn_name, "美麗系", S1223, note="核心成員為郭家成員")
    edge(ksm, s, "member_of", 1, S1223, "郭家陣營")
    for h in hs: horse(h, s, "美麗系", S1223)

# ---- 先生系（史立德、史昊洺父子）----
sld = person("史立德", "先生系", S1223); shm = person("史昊洺", "先生系", S1223)
edge(sld, shm, "parent_of", 1, S1223)
horse("堅先生", sld, "先生系", S1223); horse("醒先生", shm, "先生系", S1223)
horse("駿先生", shm, "先生系", S1223)

# ---- 練馬師節點示範（部署角度預留）----
for t in ["文家良", "蔡約翰", "沈集成", "桂福特", "姚本輝", "甘敏斯"]:
    node("trainer", t)

# ---- 近30日贏馬（示範查詢用，來源：賽果核對）----
for w in [("手機錶能", "2026-12-06", "沙田", 8),
          ("一世美麗", "2026-12-20", "沙田", 8),
          ("包裝戰仕", "2026-11-29", "沙田", 7),
          ("精算無雙", "2026-12-20", "沙田", 1),
          ("堅先生", "2026-12-20", "沙田", 11)]:
    cur.execute("INSERT OR IGNORE INTO wins VALUES(?,?,?,?)", w)

con.commit()
for tbl in ["nodes", "edges", "wins"]:
    print(tbl, cur.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
print("nodes by type:", cur.execute(
    "SELECT type,COUNT(*) FROM nodes GROUP BY type").fetchall())
print("unverified edges:", cur.execute(
    "SELECT COUNT(*) FROM edges WHERE verified=0").fetchone()[0])
con.close()
print("written:", DB)
