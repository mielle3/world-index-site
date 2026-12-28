"""Fetch Bank of Korea ECOS series. Key comes only from env ECOS_API_KEY (GitHub Secret).

python tools/ecos_fetch.py   # fetch series in config/ecos.json -> data/ecos/<id>.csv
"""
import csv, datetime as dt, json, os, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = os.environ.get("ECOS_API_KEY", "").strip()
BASE = "https://ecos.bok.or.kr/api"
OUT = os.path.join(ROOT, "data", "ecos")


def call(path):
    with urllib.request.urlopen(f"{BASE}/{path}", timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def period_now(cycle):
    t = dt.date.today()
    return {"D": t.strftime("%Y%m%d"), "M": t.strftime("%Y%m"), "Q": f"{t.year}Q4", "A": str(t.year)}[cycle]


def fetch(s):
    rows, start = [], 1
    while True:
        j = call(f"StatisticSearch/{KEY}/json/kr/{start}/{start + 999}/{s['stat']}/{s['cycle']}/{s['from']}/{period_now(s['cycle'])}/{s['item']}")
        if "StatisticSearch" not in j:
            raise RuntimeError(json.dumps(j, ensure_ascii=False)[:300])
        part = j["StatisticSearch"]["row"]
        rows += part
        if len(rows) >= j["StatisticSearch"]["list_total_count"]:
            break
        start += 1000
    with open(os.path.join(OUT, f"{s['id']}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["period", "value", "unit", "item_name"])
        for r in rows:
            w.writerow([r["TIME"], r["DATA_VALUE"], r.get("UNIT_NAME", ""), r.get("ITEM_NAME1", "")])
    return len(rows), rows[-1]["TIME"] if rows else None


if __name__ == "__main__":
    if not KEY:
        sys.exit("ECOS_API_KEY is not set")
    os.makedirs(OUT, exist_ok=True)
    cfg = json.load(open(os.path.join(ROOT, "config", "ecos.json"), encoding="utf-8"))
    log = {}
    for s in cfg["series"]:
        try:
            n, last = fetch(s); log[s["id"]] = {"ok": True, "rows": n, "last": last}
        except Exception as e:
            log[s["id"]] = {"ok": False, "error": str(e).replace(KEY, "***")[:300]}
    log["_fetched_utc"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    json.dump(log, open(os.path.join(OUT, "_fetch_meta.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(log, ensure_ascii=False))
    bad = [k for k, v in log.items() if isinstance(v, dict) and not v["ok"]]
    if bad:
        sys.exit("failed: " + ", ".join(bad))
