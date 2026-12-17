#!/usr/bin/env python3
"""Hong Kong class-drop analysis, 2026/27 season to 2026-12-16.

Definition used in the report:
- A class-drop event is a start in Class 2-5 (Class 4 conditional = Class 4)
  whose class is lower than the horse's previous start in the same season.
- Season-first starts are excluded because there is no in-season previous start.
- The following window is the drop start plus the next two actual starts,
  truncated at 2026-12-16.
- "Placed" means finishing in the first three.

Input: daily HKJC result CSVs (results_YYYY-MM-DD.csv) in a directory.
Default input is ../tianxi-racing/data/2026 relative to this file.
Outputs are written to ./data/.
"""
import argparse
import collections
import csv
import glob
import os
import re
import statistics
from fractions import Fraction

SEASON_START = "2026-09-06"
CUTOFF = "2026-12-16"
CLASS_MAP = {
    "第二班": 2,
    "第三班": 3,
    "第四班": 4,
    "第四班（條件限制）": 4,
    "第五班": 5,
}


def parse_place(value):
    match = re.match(r"(\d+)", value.strip())
    return int(match.group(1)) if match else None


def parse_lbw(value):
    text = value.strip().lstrip("-")
    small = {"": 0.0, "鼻位": 0.05, "短馬頭位": 0.1, "頭位": 0.2,
              "頸位": 0.25, "多個馬位": 30.0}
    if text in small:
        return small[text]
    return sum(float(Fraction(p)) if "/" in p else float(p)
               for p in text.split("-") if p)


def load_rows(input_dir):
    rows = []
    for path in sorted(glob.glob(os.path.join(input_dir, "results_2026-*.csv"))):
        with open(path, encoding="utf-8-sig") as handle:
            rows.extend(csv.DictReader(handle))
    rows = [r for r in rows
            if parse_place(r["place"]) is not None
            or r["place"].strip() in ("DNF", "PU")]
    for row in rows:
        row["_class"] = CLASS_MAP.get(row["race_class"])
        row["_place"] = parse_place(row["place"])
        row["_lbw"] = parse_lbw(row["lbw"])
        try:
            row["_odds"] = float(row["win_odds"])
        except (TypeError, ValueError):
            row["_odds"] = None
    rows.sort(key=lambda r: (r["date"], int(r["race_no"])))
    return rows


def find_events(rows):
    by_horse = collections.defaultdict(list)
    for row in rows:
        by_horse[row["horse_name"]].append(row)
    events = []
    for horse, starts in by_horse.items():
        for i, row in enumerate(starts):
            if i == 0 or not (SEASON_START <= row["date"] <= CUTOFF):
                continue
            prev = starts[i - 1]
            if prev["date"] < SEASON_START:
                continue
            if row["_class"] and prev["_class"] and row["_class"] > prev["_class"]:
                window = [x for x in starts[i:i + 3] if x["date"] <= CUTOFF]
                events.append({"horse": horse, "pre": prev,
                               "event": row, "window": window})
    events.sort(key=lambda e: (e["event"]["date"], int(e["event"]["race_no"])))
    return events


def summarise(events):
    starts = [x for e in events for x in e["window"]]
    wins = sum(x["_place"] == 1 for x in starts)
    placed = sum(x["_place"] is not None and x["_place"] <= 3 for x in starts)
    return {
        "events": len(events),
        "starts_first_3": len(starts),
        "wins": wins,
        "win_rate_pct": round(wins / len(starts) * 100, 1) if starts else "",
        "placed_top3": placed,
        "place_rate_pct": round(placed / len(starts) * 100, 1) if starts else "",
    }


def write_csv(path, fieldnames, records):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "..", "tianxi-racing", "data", "2026"))
    args = parser.parse_args()
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    os.makedirs(out_dir, exist_ok=True)

    events = find_events(load_rows(args.input_dir))

    event_records = []
    for e in events:
        pre, event, window = e["pre"], e["event"], e["window"]
        record = {
            "horse": e["horse"],
            "trainer_at_drop": event["trainer"],
            "pre_date": pre["date"],
            "pre_class": pre["_class"],
            "pre_place": pre["_place"],
            "pre_lbw_lengths": pre["_lbw"],
            "pre_top5_or_lbw_lt5": int(pre["_place"] <= 5 or pre["_lbw"] < 5),
            "drop_date": event["date"],
            "drop_race_no": event["race_no"],
            "drop_to_class": event["_class"],
            "starts_observed_in_first_3": len(window),
        }
        for k in range(3):
            start = window[k] if len(window) > k else None
            record[f"start{k + 1}_date"] = start["date"] if start else ""
            record[f"start{k + 1}_class"] = start["race_class"] if start else ""
            record[f"start{k + 1}_place"] = start["_place"] if start else ""
            record[f"start{k + 1}_win_odds"] = start["_odds"] if start else ""
        event_records.append(record)
    write_csv(os.path.join(out_dir, "class_drop_events.csv"),
              list(event_records[0]), event_records)

    by_trainer = collections.defaultdict(list)
    for e in events:
        by_trainer[e["event"]["trainer"]].append(e)
    trainer_records = [{"trainer": trainer, **summarise(es)}
                       for trainer, es in by_trainer.items()]
    trainer_records.sort(key=lambda r: (-r["events"], r["trainer"]))
    write_csv(os.path.join(out_dir, "trainer_summary.csv"),
              list(trainer_records[0]), trainer_records)

    groups = {
        "pre_top5_or_lbw_lt5": [e for e in events
                                if e["pre"]["_place"] <= 5 or e["pre"]["_lbw"] < 5],
        "neither": [e for e in events
                    if not (e["pre"]["_place"] <= 5 or e["pre"]["_lbw"] < 5)],
        "pre_top5": [e for e in events if e["pre"]["_place"] <= 5],
        "pre_6th_or_worse_but_lbw_lt5": [e for e in events
                                         if e["pre"]["_place"] > 5 and e["pre"]["_lbw"] < 5],
        "pre_lbw_gte8": [e for e in events if e["pre"]["_lbw"] >= 8],
        "all": events,
    }
    condition_records = []
    for name, es in groups.items():
        record = {"group": name, **summarise(es)}
        for k in range(3):
            starts = [e["window"][k] for e in es if len(e["window"]) > k]
            wins = sum(x["_place"] == 1 for x in starts)
            placed = sum(x["_place"] is not None and x["_place"] <= 3 for x in starts)
            record[f"start{k + 1}_starts"] = len(starts)
            record[f"start{k + 1}_win_rate_pct"] = (
                round(wins / len(starts) * 100, 1) if starts else "")
            record[f"start{k + 1}_place_rate_pct"] = (
                round(placed / len(starts) * 100, 1) if starts else "")
        odds = [e["event"]["_odds"] for e in es if e["event"]["_odds"]]
        record["drop_start_median_win_odds"] = (
            round(statistics.median(odds), 1) if odds else "")
        condition_records.append(record)
    write_csv(os.path.join(out_dir, "pre_form_condition_summary.csv"),
              list(condition_records[0]), condition_records)

    print(f"{len(events)} class-drop events written to {out_dir}")


if __name__ == "__main__":
    main()
