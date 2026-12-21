# Récupère la liste des serveurs ROB RUN (source : metaforge.app, liste non officielle) dans cache/servers.json
import json, os, sys, time, urllib.request

B = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(B, "cache", "servers.json")
API = "https://metaforge.app/api/rob-run/servers?page={p}&sort=game&desc=1&region={r}&locale=fr&type={t}"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def main():
    res = {"at": None, "src": "metaforge.app", "regions": {}}
    for reg in ("eu", "na"):
        R = None; seen = {}
        for typ in ("first-timers", "veterans"):
            p, pages = 1, 1
            while p <= pages and p <= 60:
                j = get(API.format(p=p, r=reg, t=typ))
                pages = j.get("pages") or 1
                R = R or j.get("region") or {}
                res["at"] = max(res["at"] or 0, j.get("updatedAt") or 0)
                res["maint"] = j.get("maintenance")
                for s in j.get("servers") or []:
                    seen[s["id"]] = {"id": s["id"], "n": s.get("name") or "", "o": s.get("occupancy"), "s": s.get("startTs"),
                                     "sc": 1 if s.get("scheduled") else 0, "t": "v" if typ == "veterans" else "d", "full": s.get("fullAt")}
                p += 1
                time.sleep(0.4)
        res["regions"][reg] = {"name": R.get("name"), "next": R.get("nextScheduledTs"), "fetched": R.get("fetchedAt"),
                               "list": sorted(seen.values(), key=lambda x: -(x["s"] or 0)),
                               "closed": [{"id": c["id"], "n": c.get("name"), "s": c.get("startTs"), "e": c.get("lastSeen")} for c in (R.get("closed") or [])][:30]}
        print(f"{reg}: {len(seen)} serveurs")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("ok", OUT)

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("Liste des serveurs non récupérée :", e)
        sys.exit(1)
