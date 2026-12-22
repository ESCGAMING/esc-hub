# Récupère les données Fortnite pour le site ESC -> cache/fortnite.json
# Sources : fortnite-api.com (API de fans, boutique, actus, carte, cosmétiques) et burnaviour.dev (positions des coffres, lues dans les fichiers du jeu).
import base64, collections, datetime, html, json, os, re, sys, time, urllib.request

B = os.path.dirname(os.path.abspath(__file__))
# IPv4 d'abord : quand l'IPv6 de la box ne répond pas, Python attendait 60 s à chaque requête
import socket
_gai = socket.getaddrinfo
socket.getaddrinfo = lambda *a, **k: sorted(_gai(*a, **k), key=lambda x: x[0] != socket.AF_INET)
C = os.path.join(B, "cache")
OUT = os.path.join(C, "fortnite.json")
HIST = os.path.join(C, "fn_shophist.json")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
API = "https://fortnite-api.com"

def get(url, js=True):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json" if js else "text/html"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read().decode("utf-8")
    return json.loads(raw) if js else raw

def val(o, k="value"):
    return (o or {}).get(k)

def trim_item(it):
    return {"id": it["id"], "n": it.get("name") or "", "d": it.get("description") or "", "t": val(it.get("type")), "tl": val(it.get("type"), "displayValue"),
            "r": val(it.get("rarity")), "rl": val(it.get("rarity"), "displayValue"), "s": val(it.get("set")), "sr": (it.get("series") or {}).get("value"),
            "img": (it.get("images") or {}).get("icon") or (it.get("images") or {}).get("smallIcon"),
            "ch": (it.get("introduction") or {}).get("chapter"), "se": (it.get("introduction") or {}).get("season"), "a": (it.get("added") or "")[:10]}

def shop():
    d = get(API + "/v2/shop?language=fr")["data"]
    out = []
    for e in d.get("entries") or []:
        its = e.get("brItems") or []
        cars = e.get("cars") or []
        tracks = e.get("tracks") or []
        if not (its or cars or tracks):
            continue
        b = e.get("bundle") or {}
        lay = e.get("layout") or {}
        nda = e.get("newDisplayAsset") or {}
        rimg = None
        rl = nda.get("renderImages") or []
        # image classique Battle Royale en priorité (pas la version LEGO "Juno" ni "DelMar")
        for m in [x for x in rl if x.get("productTag") == "Product.BR"] + rl:
            if m.get("image"):
                rimg = m["image"]; break
        o = {"o": e.get("offerId"), "p": e.get("finalPrice"), "rp": e.get("regularPrice"), "in": e.get("inDate"), "out": e.get("outDate"),
             "sec": lay.get("name") or "", "si": lay.get("index", 99), "bn": b.get("name"), "bimg": b.get("image"), "img": rimg,
             "items": [trim_item(i) for i in its]}
        if cars:
            o["cars"] = [{"id": c.get("id"), "n": c.get("name"), "img": (c.get("images") or {}).get("large") or (c.get("images") or {}).get("small"), "r": val(c.get("rarity")), "tl": val(c.get("type"), "displayValue")} for c in cars]
        if tracks:
            o["tracks"] = [{"id": t.get("id"), "n": t.get("title"), "ar": t.get("artist"), "img": t.get("albumArt")} for t in tracks]
        out.append(o)
    # noms anglais, pour la page anglaise de la boutique
    try:
        en = {e.get("offerId"): e for e in get(API + "/v2/shop?language=en")["data"].get("entries") or []}
        for o in out:
            e = en.get(o["o"]) or {}; i = (e.get("brItems") or [{}])[0]
            n = (e.get("bundle") or {}).get("name") or i.get("name")
            if n: o["en"] = [n, (e.get("layout") or {}).get("name") or ""]
    except Exception as x:
        print("noms anglais de la boutique :", repr(x)[:120])
    return {"date": d.get("date"), "vb": d.get("vbuckIcon"), "entries": out}

def news():
    d = get(API + "/v2/news?language=fr")["data"]
    br = d.get("br") or {}
    return [{"t": m.get("title"), "b": m.get("body"), "img": m.get("image")} for m in br.get("motds") or []][:12]

def mapinfo():
    fr = get(API + "/v1/map?language=fr")["data"]
    en = get(API + "/v1/map?language=en")["data"]
    enn = {p["id"]: p["name"] for p in en.get("pois") or []}
    pois = [{"id": p["id"], "n": p["name"], "en": enn.get(p["id"]), "x": round(p["location"]["x"]), "y": round(p["location"]["y"]), "named": "UnNamed" not in p["id"]} for p in fr.get("pois") or []]
    return {"img": fr["images"], "pois": pois}

def cosmetics():
    d = get(API + "/v2/cosmetics/br?language=fr")["data"]
    out = []
    for it in d:
        out.append([it["id"], it.get("name") or "", val(it.get("type")) or "", val(it.get("rarity")) or "", val(it.get("set")) or "",
                    (it.get("added") or "")[:10], (it.get("introduction") or {}).get("chapter") or "", (it.get("introduction") or {}).get("season") or "",
                    1 if (it.get("images") or {}).get("smallIcon") else 0, (it.get("series") or {}).get("value") or ""])
    return out

def cos_en():
    # noms anglais (seulement ceux qui changent), pour la version anglaise du site
    d = get(API + "/v2/cosmetics/br?language=en")["data"]
    return {i["id"]: i["name"] for i in d if i.get("name")}

def newest():
    d = get(API + "/v2/cosmetics/new?language=fr")["data"]
    items = (d.get("items") or {}).get("br") or []
    return {"date": d.get("date"), "build": d.get("build"), "items": [trim_item(i) for i in items]}

def chests(pois):
    h = get("https://burnaviour.dev/map/", js=False)
    m = re.search(r'<script type="application/json" id="map-data">(.*?)</script>', h, re.S)
    j = json.loads(m.group(1))
    # calage : coordonnées normalisées de burnaviour -> coordonnées du jeu, via les lieux nommés (noms anglais uniques)
    pl = {p["name"].lower(): p["at"] for p in j.get("places") or []}
    cnt = collections.Counter(p["en"] for p in pois)
    P = [(p["x"], p["y"], *pl[p["en"].lower()]) for p in pois if p.get("en") and cnt[p["en"]] == 1 and p["en"].lower() in pl]
    def fit(xs, ys):
        n = len(xs); mx = sum(xs) / n; my = sum(ys) / n
        a = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
        return a, my - a * mx, max(abs(a * x + my - a * mx - y) for x, y in zip(xs, ys))
    if len(P) < 6:
        raise RuntimeError("calage impossible (%d lieux communs)" % len(P))
    au, bu, eu = fit([p[0] for p in P], [p[2] for p in P])
    av, bv, ev = fit([p[1] for p in P], [p[3] for p in P])
    if max(eu, ev) > 0.01:
        raise RuntimeError("calage imprécis (%.4f / %.4f)" % (eu, ev))
    tw = lambda u, v: [round(u, 4), round(v, 4)]
    for p in pois:
        p["u"] = round(au * p["x"] + bu, 4); p["v"] = round(av * p["y"] + bv, 4)
    keep = ["chests", "rare-chests", "locked-chests", "loot-clams", "buried-chests", "ammo", "vaults", "vending", "loot-cannons", "slurp", "shield-potions",
            "produce", "launch-pads", "ziplines", "cars", "sports-cars", "boats", "reboot", "extraction", "fishing-spots", "campfires", "gas", "hiding"]
    mk = {}
    for k in keep:
        L = (j.get("markers") or {}).get(k) or []
        if L:
            mk[k] = [tw(m[0], m[1]) + ([1] if len(m) > 2 and m[2] else []) for m in L]
    npcs = [{"n": n.get("name"), "k": n.get("kind"), "at": tw(*n["at"])} for n in j.get("npcs") or []]
    places = [{"n": p["name"], "k": p.get("kind"), "at": tw(*p["at"])} for p in j.get("places") or []]
    return {"build": j.get("build"), "updated": j.get("updated"), "fit": [len(P), round(max(eu, ev), 5)], "markers": mk, "npcs": npcs, "places": places}


# ---------- armes, objets, boss, PNJ (burnaviour.dev, lus dans les fichiers du jeu) ----------
BV = "https://burnaviour.dev"
IMGC = os.path.join(C, "fnimg")

def _attr(tag, name):
    m = re.search(r'\b' + name + r'="([^"]*)"', tag)
    return html.unescape(m.group(1)) if m else None

def _txt(x):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x))).strip()

def _img(path, cache):
    """télécharge une petite image /loot/... et la garde en data: URI (le site marche sans burnaviour)"""
    if not path:
        return None
    if path in cache:
        return cache[path]
    os.makedirs(IMGC, exist_ok=True)
    fn = os.path.join(IMGC, re.sub(r"[^A-Za-z0-9_.-]", "_", path.strip("/")))
    if not os.path.exists(fn):
        try:
            req = urllib.request.Request(BV + path, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                open(fn, "wb").write(r.read())
            time.sleep(0.15)
        except Exception:
            cache[path] = None
            return None
    ext = "webp" if fn.endswith(".webp") else "png"
    cache[path] = "data:image/" + ext + ";base64," + base64.b64encode(open(fn, "rb").read()).decode()
    return cache[path]

def _cards(page):
    out = []
    for m in re.finditer(r'<li class="card ([^"]*)"([^>]*)>(.*?)</li>\s*(?=<li class="card|</ul>)', page, re.S):
        cls, attrs, body = m.group(1), m.group(2), m.group(3)
        img = re.search(r'<img src="([^"]+)"', body)
        h3 = re.search(r"<h3[^>]*>(.*?)</h3>", body, re.S)
        out.append({"cls": cls, "a": attrs, "body": body, "img": img.group(1) if img else None, "n": _txt(h3.group(1)) if h3 else ""})
    return out

def _page(path):
    return re.sub(r' data-astro-cid-\w+', '', get(BV + path, js=False))

def loot():
    ic = {}
    lp = _page("/loot-pool/")
    aw = _page("/all-weapons/")
    ver = re.search(r"Fortnite (\d+\.\d+)", lp)
    W = {}
    for c in _cards(lp):
        a = c["a"]
        wid = _attr(a, "id") or c["n"].lower().replace(" ", "-")
        W[wid] = {"id": wid, "n": c["n"], "c": _attr(a, "data-cls"), "r": (re.search(r"r-(\w+)", c["cls"]) or [None, None])[1],
                  "odds": json.loads(_attr(a, "data-odds") or "{}"), "rodds": json.loads(_attr(a, "data-rodds") or "{}"),
                  "boss": _attr(a, "data-boss") == "1", "v": json.loads(_attr(a, "data-variants") or "[]"),
                  "hot": "Hotfixed" in c["body"], "pool": 1, "img": _img(c["img"], ic)}
    for c in _cards(aw):
        a = c["a"]
        wid = _attr(a, "id")
        if not wid:
            continue
        last = re.search(r"last seen (\d+\.\d+)", _txt(c["body"]))
        if wid in W:
            continue
        W[wid] = {"id": wid, "n": c["n"], "c": _attr(a, "data-cls"), "r": (re.search(r"r-(\w+)", c["cls"]) or [None, None])[1],
                  "v": json.loads(_attr(a, "data-variants") or "[]"), "pool": 1 if _attr(a, "data-pool") == "1" else 0,
                  "last": last.group(1) if last else None, "img": _img(c["img"], ic)}
    # soins et objets
    items = []
    sec = lp.find("Heals and items")
    if sec > 0:
        ul = lp[sec:lp.find("</ul>", sec)]
        for m in re.finditer(r'<li class="r-(\w+)"[^>]*>\s*<img src="([^"]+)".*?<b>(.*?)</b>\s*<span class="meta"[^>]*>(.*?)</span>', ul, re.S):
            meta = _txt(m.group(4))
            ch = re.search(r"Chests ([\d.]+)%", meta); fl = re.search(r"Floor ([\d.]+)%", meta)
            items.append({"n": _txt(m.group(3)), "r": m.group(1), "ch": float(ch.group(1)) if ch else None, "fl": float(fl.group(1)) if fl else None, "img": _img(m.group(2), ic)})
    # boss
    bosses = []
    bp = _page("/bosses/")
    for m in re.finditer(r'<li id="([^"]+)" class="r-(\w+)"[^>]*><div class="head"[^>]*>(.*?)</div></div>\s*<ul class="drops"[^>]*>(.*?)</ul>', bp, re.S):
        head = m.group(3)
        img = re.search(r'<img[^>]*src="([^"]+)"', head)
        name = re.search(r"<h2[^>]*>(.*?)</h2>", head, re.S)
        where = re.search(r'class="where"[^>]*>(.*?)</p>', head, re.S)
        drops = []
        for d in re.finditer(r'<li class="r-(\w+)"[^>]*><img src="([^"]+)".*?<b>(.*?)</b>\s*<span class="meta"[^>]*>(.*?)</span>', m.group(4), re.S):
            pc = re.search(r"([\d.]+)%", _txt(d.group(4)))
            drops.append({"n": _txt(d.group(3)), "r": d.group(1), "p": float(pc.group(1)) if pc else None, "img": _img(d.group(2), ic)})
        bosses.append({"id": m.group(1), "n": _txt(name.group(1)) if name else m.group(1), "r": m.group(2), "img": _img(img.group(1), ic) if img else None,
                       "where": _txt(where.group(1)) if where else "", "drops": drops})
    # PNJ (portraits)
    npcs = []
    np_ = _page("/npcs/")
    for m in re.finditer(r'<li id="([^"]+)"[^>]*><img[^>]*src="(/map/npcs/[^"]+)"[^>]*>.*?<h3[^>]*>(.*?)</h3>', np_, re.S):
        npcs.append({"id": m.group(1), "n": _txt(m.group(3)), "img": _img(m.group(2), ic)})
    if not W:
        raise RuntimeError("aucune arme lue")
    return {"ver": ver.group(1) if ver else None, "weapons": list(W.values()), "items": items, "bosses": bosses, "npcs": npcs}

def main():
    res = {"at": int(time.time() * 1000)}
    errs = []
    for k, f in (("shop", shop), ("news", news), ("map", mapinfo), ("new", newest), ("cos", cosmetics), ("cen", cos_en)):
        try:
            res[k] = f()
            time.sleep(0.3)
        except Exception as e:
            errs.append(f"{k}: {e}")
    if "map" in res:
        try:
            res["chests"] = chests(res["map"]["pois"])
        except Exception as e:
            errs.append(f"coffres: {e}")
    try:
        res["loot"] = loot()
    except Exception as e:
        errs.append(f"armes: {e}")
    old = {}
    if os.path.exists(OUT):
        try:
            old = json.load(open(OUT, encoding="utf-8"))
        except Exception:
            old = {}
    for k in ("shop", "news", "map", "new", "cos", "cen", "chests", "loot"):
        if k not in res and k in old:
            res[k] = old[k]  # garde l'ancienne copie si une source ne répond pas
    if res.get("cen") and res.get("cos"):
        fr = {c[0]: c[1] for c in res["cos"]}
        res["cen"] = {k: v for k, v in res["cen"].items() if k in fr and fr[k] != v}
    # historique de la boutique (relevé par ESC à chaque mise à jour)
    hist = {}
    if os.path.exists(HIST):
        try:
            hist = json.load(open(HIST, encoding="utf-8"))
        except Exception:
            hist = {}
    if "shop" in res and res["shop"].get("date"):
        day = res["shop"]["date"][:10]
        for e in res["shop"]["entries"]:
            for i in e["items"]:
                L = hist.setdefault(i["id"], [])
                if day not in L:
                    L.append(day)
                    L.sort()
        json.dump(hist, open(HIST, "w", encoding="utf-8"), separators=(",", ":"))
    res["hist"] = hist
    res["errs"] = errs
    os.makedirs(C, exist_ok=True)
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("fortnite:", "boutique", len(res.get("shop", {}).get("entries", [])), "| cosmétiques", len(res.get("cos", [])),
          "| coffres", len(res.get("chests", {}).get("markers", {}).get("chests", [])), "| armes", len(res.get("loot", {}).get("weapons", [])), "| erreurs", errs or "aucune")
    return 0 if "shop" in res else 1

if __name__ == "__main__":
    sys.exit(main())
