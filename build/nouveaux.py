# Récupère les données de GTA 6, Roblox, ARC Raiders, Overwatch et Deadlock pour le site ESC (cache/jeux_<jeu>.json).
# Sources :
#   GTA 6       : gta.fandom.com (wiki de fans, textes sous licence CC BY-SA)
#   Roblox      : classements publics de roblox.com
#   ARC Raiders : metaforge.app/arc-raiders (API publique, lien vers metaforge.app obligatoire)
#   Overwatch   : overfast-api.tekrop.fr (données du site officiel de Blizzard)
#   Deadlock    : deadlock-api.com (statistiques de la communauté)
import datetime
import html, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

B = os.path.dirname(os.path.abspath(__file__))
# IPv4 d'abord : quand l'IPv6 de la box ne répond pas, Python attendait 60 s à chaque requête
import socket
_gai = socket.getaddrinfo
socket.getaddrinfo = lambda *a, **k: sorted(_gai(*a, **k), key=lambda x: x[0] != socket.AF_INET)
C = os.path.join(B, "cache")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

def js(url, essais=3):
    for i in range(essais):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"}), timeout=40) as r:
                return json.load(r)
        except Exception as x:
            # page absente ou demande refusée : inutile de réessayer
            if i == essais - 1 or getattr(x, "code", 0) in (400, 404, 422):
                raise
            time.sleep(3 + 5 * i)

def brut(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=40) as r: return r.read()

def ancien(k):
    try:
        return json.load(open(os.path.join(C, f"jeux_{k}.json"), encoding="utf-8"))
    except Exception:
        return {}

# ---------------- GTA 6 ----------------
def wiki(**p):
    p.update(format="json", formatversion=2)
    return js("https://gta.fandom.com/api.php?" + urllib.parse.urlencode(p))

def w_cat(c):
    o, p = [], dict(action="query", list="categorymembers", cmtitle="Category:" + c, cmlimit=500, cmtype="page")
    while True:
        r = wiki(**p); o += [x["title"] for x in r["query"]["categorymembers"] if x["ns"] == 0]
        if "continue" not in r:
            return o
        p.update(r["continue"])

def w_text(T):
    o = {}
    for i in range(0, len(T), 50):
        p = dict(action="query", titles="|".join(T[i:i+50]), prop="revisions", rvprop="content", rvslots="main", redirects=1)
        while True:  # le wiki coupe les réponses trop longues
            j = wiki(**p); time.sleep(0.2)
            for q in j["query"]["pages"]:
                if "revisions" in q:
                    o[q["title"]] = q["revisions"][0]["slots"]["main"]["content"]
            if "continue" not in j:
                break
            p.update(j["continue"])
    return o

def w_clean(x):
    x = re.sub(r"<!--.*?-->|<ref[^>/]*/>|<ref.*?</ref>|<!--.*", "", x or "", flags=re.S)
    x = re.sub(r"\{\{(?:VI|VI\}\}|Grand Theft Auto VI)\}\}", "GTA VI", x)
    x = re.sub(r"\[\[(?:File|Image):[^\]]*\]\]", "", x)
    x = re.sub(r"\[\[:?(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", x)
    for _ in range(4):
        x = re.sub(r"\{\{[Ss]mall\|([^{}]*)\}\}", r"\1", x)
        x = re.sub(r"\{\{(?:Country|WP)\|([^{}|]*)[^{}]*\}\}", r"\1", x)
        x = re.sub(r"\{\{[^{}]*\}\}", "", x)
    x = re.sub(r"<[^>]+>|'{2,}", "", x)
    return html.unescape(re.sub(r"\s+", " ", x)).strip(" *,;")

OLD = re.compile(r"\bGTA ?(?:V\b(?!I)|Online|IV|III|2|1|Vice|San|Adv|Lib|Chin)|EFLC|TLAD|TBOGT|\bHD Universe|3D Universe|\{\{(?:V|O|VO|IV|EFLC|CW|SA|VC|III)\}\}")
def w_box(t):
    """champs de la fiche ; une valeur propre à un ancien GTA est écartée"""
    m = re.search(r"\{\{/?Infobox(?:[ _]|\s*\||\s*\}\})", t, re.I)
    if not m:
        return None
    d, i = 0, m.start()
    while i < len(t):
        if t[i:i+2] == "{{": d += 1; i += 2
        elif t[i:i+2] == "}}":
            d -= 1; i += 2
            if d == 0: break
        else: i += 1
    b, R, depth, cur = t[m.start()+2:i-2], [], 0, ""
    for ch in re.split(r"(\{\{|\}\}|\[\[|\]\]|\|)", b):
        if ch in ("{{", "[["): depth += 1
        elif ch in ("}}", "]]"): depth -= 1
        if ch == "|" and depth == 0: R.append(cur); cur = ""
        else: cur += ch
    R.append(cur); F = {}
    for r in R[1:]:
        if "=" in r:
            k, v = r.split("=", 1); F[k.strip().lower()] = v.strip()
    return F

def w_vi(F, k, seul):
    v = re.sub(r"<!--.*?-->|<ref[^>/]*/>|<ref.*?</ref>", "", F.get(k) or "", flags=re.S)
    out = []
    for s in re.split(r"<br\s*/?>|\n\*?|(?<=\}\})(?=\[\[)", v):
        if not s.strip(): continue
        vi = re.search(r"GTA ?VI|\{\{VI\}\}", s)
        if OLD.search(s) and not vi: continue
        c = re.sub(r"\(?\s*GTA ?VI\s*\)?|\(\s*\)", "", w_clean(s)).strip(" ,;")
        if c and c not in out and not re.search(r"[{}|\[\]]", c): out.append(c)
    return ", ".join(out)[:90]

def w_img(F):
    n = 1
    lab = {k: v for k, v in F.items() if k.startswith("image_label")}
    for k, v in lab.items():
        if re.sub(r"\W", "", v).upper() in ("VI", "GTAVI"):
            s = k.replace("image_label", "")
            for a in ("front_image", "image"):
                if F.get(a + s): return F[a + s]
    seul = not re.search(r"\b(?:V|O|IV|EFLC|SA|VC|III|CW|LCS|VCS)\s*=", F.get("games") or "")
    if seul or any("GTAVI" in (F.get(a) or "").replace(" ", "") for a in ("front_image", "image")):
        return F.get("front_image") or F.get("image") or ""
    return ""

def gta():
    cats = {"cars": "Vehicles in GTA VI", "guns": "Weapons in GTA VI", "chars": "Characters in GTA VI", "anim": "Animals in GTA VI"}
    REG = {"Vice City": "Locations in GTA VI in Vice City", "Vice Beach": "Locations in GTA VI in Vice Beach", "Vice-Dale County": "Locations in GTA VI in Vice-Dale County", "Kelly County": "Locations in GTA VI in Kelly County",
           "Leonard County": "Locations in GTA VI in Leonard County", "Mariana County": "Locations in GTA VI in Mariana County", "Ambrosia County": "Locations in GTA VI in Ambrosia County", "Leonida": "Locations in GTA VI in Leonida"}
    L = {k: w_cat(c) for k, c in cats.items()}
    L["places"], reg = [], {}
    for r, c in REG.items():
        for t in w_cat(c):
            if t not in reg: reg[t] = r; L["places"].append(t)
    T = w_text(list(dict.fromkeys(sum(L.values(), []))) + ["Missions in Grand Theft Auto VI"])
    sub = [t + "/infobox" for t, x in T.items() if re.search(r"\{\{/infobox", x, re.I)]
    SB = w_text(sub) if sub else {}  # quelques personnages ont leur fiche sur une sous-page
    miss = T.pop("Missions in Grand Theft Auto VI", "")
    out, files = {}, {}
    KEEP = {"cars": ("type", "manufacturer", "make_year", "body_style", "capacity"), "guns": ("type", "manufacturer", "caliber", "firemode", "capacity"), "chars": ("occupation", "affiliations", "home", "voice"),
            "anim": ("type", "species", "locations"), "places": ("type", "location")}
    for k, ks in KEEP.items():
        o = []; vus = set()
        for t in L[k]:
            x = T.get(t)
            if not x or re.match(r"(Unnamed|List of|Animals in|Vehicles in|Weapons in|Characters in)", t): continue
            F = w_box(x)
            if F is None: continue
            if t + "/infobox" in SB: F = {**(w_box(SB[t + "/infobox"]) or {}), **{a: b for a, b in F.items() if b}}
            if not re.search(r"[A-Za-z]", F.get("name") or "") or "PAGENAME" in F["name"] or "{{{" in F["name"]: F["name"] = ""
            n = w_clean(F.get("name") or "") or re.sub(r" \((?:GTA VI|HD Universe|Grand Theft Auto VI)\)", "", t)
            n = re.sub(r" \((?:GTA VI|HD Universe|Grand Theft Auto VI)\)", "", n)
            if n.lower() in vus: continue
            vus.add(n.lower())
            e = {"n": n, "u": t.replace(" ", "_")}
            for f in ks:
                v = w_vi(F, f, True)
                if v: e[f[:4]] = v
            im = re.sub(r"^(File|Image):", "", re.split(r"\n|<|\|", re.sub(r"<!--.*?-->|<gallery[^>]*>", "", w_img(F), flags=re.S).strip().strip("[]"))[0].strip()).replace("_", " ").strip()
            if re.search(r"\.(png|jpe?g|webp|gif)$", im, re.I): files.setdefault(im[0].upper() + im[1:], []).append(e)
            if k == "cars" and not re.search(r"\b(?:V|O|IV|SA|VC|III)\s*=", F.get("games") or ""): e["new"] = 1
            if k == "places": e["reg"] = reg[t]
            o.append(e)
        out[k] = sorted(o, key=lambda e: re.sub(r"\W", "", e["n"]).lower())
    N = list(files)
    for i in range(0, len(N), 50):
        q = wiki(action="query", titles="|".join("File:" + f for f in N[i:i+50]), prop="imageinfo", iiprop="url", iiurlwidth=420)["query"]
        back = {y["to"]: y["from"] for y in q.get("normalized", [])}
        for p in q["pages"]:
            ii = (p.get("imageinfo") or [{}])[0]; f = p["title"][5:]
            for e in files.get(f) or files.get(back.get(p["title"], "")[5:], []):
                if ii.get("thumburl") or ii.get("url"): e["img"] = ii.get("thumburl") or ii["url"]
        time.sleep(0.3)
    M, ch = [], None
    for ln in re.split(r"\n(?=={2,}|\|-)", miss):
        h = re.match(r"(={2,})\s*(.*?)\s*=+", ln)
        if h: ch = w_clean(h[2]); continue
        ti = re.search(r"'''(.*?)'''\s*\n?(?:'''(.*?)''')?", ln, re.S)
        if ch and ti and ln.startswith("|-"):
            n = w_clean(ti[1] + " " + (ti[2] or "")); de = w_clean(re.split(r"\n\|\}", ln)[0].split("\n|")[-1])
            if n: M.append({"n": n, "c": ch, "d": de, "u": (re.search(r"\[\[([^|\]]+)", ti[1]) or [0, n])[1].replace(" ", "_")})
    if len(out["cars"]) < 100 or len(M) < 30: raise ValueError(f"wiki GTA illisible ({len(out['cars'])} véhicules, {len(M)} missions)")
    out["miss"] = M
    # noms à remettre propres
    for e in out["chars"]:
        if e["u"] == "Lucia_Caminos": e["n"] = "Lucia Caminos"
    out["anim"] = [e for e in out["anim"] if e.get("type")]  # le reste : des animaux uniques, liés à l'histoire
    for e in out["places"]:
        if "vicebeaches" in e["n"] or e["n"] == "PortViceCity": e["n"] = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", re.sub(r"[ _]*\(.*", "", e["u"]).replace("_", " "))
    return out

# ---------------- Roblox ----------------
def roblox():
    A = "https://apis.roblox.com/explore-api/v1/get-sort-content?sessionId=esc&sortId="
    S = {"top": "top-playing-now", "tend": "top-trending", "new": "up-and-coming", "potes": "fun-with-friends", "fid": "top-revisited", "arg": "top-earning"}
    J, L = {}, {}
    for k, s in S.items():
        try: G = js(A + s)["games"]
        except Exception as e: print("roblox", s, e); continue
        L[k] = [g["universeId"] for g in G]
        for g in G:
            J[g["universeId"]] = {"id": g["universeId"], "p": g["rootPlaceId"], "n": re.sub(r"\s+", " ", g["name"]).strip(), "j": g["playerCount"], "g": g.get("genreL1") or "", "up": g["totalUpVotes"], "dn": g["totalDownVotes"], "age": g.get("minimumAge") or 0}
    if "top" not in L: raise ValueError("classement Roblox vide")
    I = list(J)
    for i in range(0, len(I), 50):
        ids = ",".join(map(str, I[i:i+50]))
        for d in js("https://games.roblox.com/v1/games?universeIds=" + ids)["data"]:
            J[d["id"]].update(v=d["visits"], mx=d["maxPlayers"], f=d["favoritedCount"], cr=(d.get("creator") or {}).get("name"), maj=(d.get("updated") or "")[:10], ne=(d.get("created") or "")[:10])
        for d in js(f"https://thumbnails.roblox.com/v1/games/icons?universeIds={ids}&size=256x256&format=Webp&returnPolicy=PlaceHolder")["data"]:
            if d.get("imageUrl"): J[d["targetId"]]["img"] = d["imageUrl"]
        time.sleep(0.5)
    # historique des joueurs : un point par heure, 7 jours au plus, pour les jeux du classement
    h = {int(k): v for k, v in (ancien("rb").get("hist") or {}).items()}; now = int(time.time() // 3600)
    for i in I: h[i] = [x for x in h.get(i, []) if now - 168 <= x[0] < now] + [[now, J[i]["j"]]]
    ev = []
    try: ev = rb_evenements(list(dict.fromkeys(L["top"] + L.get("tend", []))))
    except Exception as e: print("événements roblox :", repr(e)[:120])
    return {"games": list(J.values()), "l": L, "hist": {i: v for i, v in h.items() if i in J}, "ev": ev}

def rb_images(chemin, ids, taille):
    out = {}
    for i in range(0, len(ids), 100):
        try:
            for d in js(f"https://thumbnails.roblox.com/v1/{chemin}=" + ",".join(map(str, ids[i:i+100])) + f"&size={taille}&format=Webp")["data"]:
                if d.get("imageUrl"): out[d["targetId"]] = d["imageUrl"]
        except Exception as e: print("images roblox :", repr(e)[:100])
        time.sleep(0.3)
    return out

def rb_evenements(I):
    """événements annoncés par les créateurs, en cours ou à venir"""
    depuis = time.strftime("%Y-%m-%dT%H:00:00Z", time.gmtime()); ms = lambda s: int(datetime.datetime.fromisoformat(s.split("+")[0].split(".")[0].rstrip("Z") + "+00:00").timestamp() * 1000)
    def un(i):
        try: return [(i, e) for e in js(f"https://apis.roblox.com/virtual-events/v1/universes/{i}/virtual-events?limit=100&fromUtc={depuis}")["data"]]
        except Exception: return []
    with ThreadPoolExecutor(4) as ex: E = [x for r in ex.map(un, I) for x in r]
    O, now = [], time.time() * 1000
    for i, e in E:
        a, z = ms(e["eventTime"]["startUtc"]), ms(e["eventTime"]["endUtc"])
        if z <= now or a > now + 90 * 864e5 or e.get("eventStatus") != "active" or e.get("eventVisibility", "public") != "public": continue
        O.append({"g": i, "id": e["id"], "n": re.sub(r"\s+", " ", e.get("displayTitle") or e["title"]).strip(), "d": re.sub(r"\s+", " ", e.get("displayDescription") or "").strip()[:220], "s": a, "e": z, "c": ((e.get("eventCategories") or [{}])[0]).get("category") or "", "m": ((e.get("thumbnails") or [{}])[0]).get("mediaId")})
    M = rb_images("assets?assetIds", [x["m"] for x in O if x["m"]], "768x432")
    for x in O:
        m = x.pop("m")
        if M.get(m): x["img"] = M[m]
    return O

def rb_badges():
    """badges des jeux les plus joués, avec la part des joueurs qui les gagnent"""
    d = ancien("rb"); I = list(dict.fromkeys(d["l"]["top"] + d["l"].get("fid", [])))
    def un(i):
        try: return i, [b for b in js(f"https://badges.roblox.com/v1/universes/{i}/badges?limit=100&sortOrder=Asc")["data"] if b.get("enabled")]
        except Exception: return i, []
    with ThreadPoolExecutor(3) as ex: R = [(i, L) for i, L in ex.map(un, I) if L]
    if len(R) < 20: raise ValueError("badges Roblox illisibles")
    M = rb_images("badges/icons?badgeIds", [b["id"] for _, L in R for b in L], "150x150"); c = lambda s, n: re.sub(r"\s+", " ", s or "").strip()[:n]
    return {"b": {i: [[b["id"], c(b.get("displayName") or b["name"], 80), c(b.get("displayDescription"), 160), round(100 * (b["statistics"].get("winRatePercentage") or 0), 2), b["statistics"].get("awardedCount") or 0, M.get(b["id"], "")] for b in L] for i, L in R}}

# ---------------- ARC Raiders ----------------
MF = "https://metaforge.app/api/arc-raiders/"
def arc():
    I, p = [], 1
    while True:
        r = js(f"{MF}items?limit=100&page={p}&includeComponents=true")
        for x in r["data"]:
            if x["item_type"] in ("Cosmetic", "Outfits", "Cosmetics") or x.get("cosmetic"): continue
            st = {k: v for k, v in (x.get("stat_block") or {}).items() if v not in (0, None, "", "0")}
            I.append({"id": x["id"], "n": x["name"], "d": x.get("description") or "", "t": x.get("item_type") or "", "r": x.get("rarity") or "", "v": x.get("value") or 0, "img": x.get("icon"), "w": x.get("workbench"), "la": x.get("loot_area"), "st": st}); y = I[-1]; rel = x.get("relationships") or {}
            R = [z for z in rel.get("recipes") or [] if z.get("ingredients")]
            if R: y["rc"] = [R[0].get("outputQuantity") or 1, R[0].get("station") or "", [[g["item"]["id"], g["quantity"]] for g in R[0]["ingredients"] if g.get("item")]]
            z = [[g["item"]["id"], g["quantity"]] for g in rel.get("recycling") or [] if g.get("item")] or [[g["component"]["id"], g["quantity"]] for g in x.get("recycle_components") or [] if g.get("component")]
            if z: y["ry"] = z
            z = [g["mod"]["id"] for g in x.get("mods") or [] if g.get("mod")]
            if z: y["mo"] = z
        if not r["pagination"]["hasNextPage"]: break
        p += 1; time.sleep(3.3)  # 20 requêtes par minute au plus
    time.sleep(3.3); Q = []; p = 1
    it = lambda L: [[y["item"]["name"], y["quantity"], y["item"].get("icon")] for y in L or [] if y.get("item")]
    while True:
        r = js(f"{MF}quests?limit=100&page={p}")
        for x in r["data"]:
            Q.append({"id": x["id"], "n": x["name"], "o": [o if isinstance(o, str) else o.get("text", "") for o in x.get("objectives") or []], "t": x.get("trader_name") or "", "img": x.get("image"), "need": it(x.get("required_items")), "rew": it(x.get("rewards")), "pre": [y.get("name") or y.get("id") if isinstance(y, dict) else y for y in ((x.get("manifest") or {}).get("prerequisites") or [])], "y": (x.get("position") or {}).get("y") or 0})
        if not r["pagination"]["hasNextPage"]: break
        p += 1; time.sleep(3.3)
    time.sleep(3.3); A = [{"n": x["name"], "d": x.get("description") or "", "img": x.get("image") or x.get("icon"), "lo": [g["item_id"] for g in x.get("loot") or []]} for x in js(MF + "arcs?limit=100&includeLoot=true")["data"]]
    time.sleep(3.3); T = {k: [[x["id"], x["trader_price"]] for x in v] for k, v in js(MF + "traders")["data"].items() if isinstance(v, list)}
    if len(I) < 200: raise ValueError("objets ARC Raiders illisibles")
    return {"items": I, "quests": Q, "arcs": A, "trade": T}

def arc_ev():
    r = js(MF + "events-schedule")
    return {"ev": [[e["name"], e["map"], e["startTime"], e["endTime"], e.get("icon")] for e in r["data"]], "sync": r.get("cachedAt")}

# ---------------- Overwatch ----------------
OW = "https://overfast-api.tekrop.fr/"
def overwatch():
    H = js(OW + "heroes?locale=fr-fr"); S = OW + "heroes/stats?platform=pc&gamemode=competitive&region=europe"
    def det(h):
        d = js(f"{OW}heroes/{h['key']}?locale=fr-fr"); hp = d.get("hitpoints") or {}
        P = lambda L: [[x["name"], x["description"], x.get("icon")] for x in L or []]
        return {"id": h["key"], "n": d["name"], "r": d["role"], "img": h["portrait"], "bg": ((d.get("backgrounds") or [{}])[0]).get("url"), "d": d.get("description"), "loc": d.get("location"), "age": d.get("age"), "hp": [hp.get("health"), hp.get("armor"), hp.get("shields"), hp.get("total")],
                "ab": P(d.get("abilities")), "mi": P((d.get("perks") or {}).get("minor")), "ma": P((d.get("perks") or {}).get("major"))}
    st = lambda u: {x["hero"]: [x["pickrate"], x["winrate"], x.get("banrate")] for x in js(u)}
    with ThreadPoolExecutor(3) as ex: D = list(ex.map(det, H))
    R = {"all": st(S)}
    for t in "bronze silver gold platinum emerald diamond master grandmaster".split():
        try: R[t] = st(S + "&competitive_division=" + t)
        except Exception as e: print("overwatch", t, e)
    M = []
    def mp(m):
        o = {"id": m["key"], "n": m["name"], "img": m["screenshot"], "g": m["gamemodes"][0], "loc": m.get("location")}
        try: o["s"] = {k: v[:2] for k, v in st(S + "&map=" + m["key"]).items()}
        except Exception: pass  # carte pas dans la rotation classée
        return o
    with ThreadPoolExecutor(3) as ex: M = list(ex.map(mp, [m for m in js(OW + "maps") if m["gamemodes"] and m["gamemodes"][0] in ("control", "escort", "hybrid", "push", "flashpoint", "clash")]))
    try: en = {h["key"]: h["name"] for h in js("https://overfast-api.tekrop.fr/heroes?locale=en-us")}
    except Exception: en = {}
    for h in D: h["en"] = en.get(h["id"], h["n"])
    # un relevé par jour (30 jours au plus) pour suivre l'évolution
    h = ancien("ow").get("hist") or {}; h[time.strftime("%Y-%m-%d")] = {k: v[:2] for k, v in (R.get("all") or {}).items()}
    return {"heroes": D, "rank": R, "maps": M, "hist": {k: h[k] for k in sorted(h)[-30:]}}

# ---------------- Deadlock ----------------
DL = "https://api.deadlock-api.com/v1/"
def d_txt(x):
    x = re.sub(r"<svg.*?</svg>", "", x or "", flags=re.S)
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>|\{[^}]*\}", " ", x))).replace(" ,", ",").replace(" .", ".").strip()
def deadlock():
    H = [h for h in js(DL + "assets/heroes?language=french&only_active=true") if h.get("player_selectable") and not h.get("disabled")]
    I = js(DL + "assets/items?language=french"); byc = {i["class_name"]: i for i in I}; byi = {i["id"]: i for i in I}
    hs = {x["hero_id"]: x for x in js(DL + "analytics/hero-stats")}; its = {x["item_id"]: x for x in js(DL + "analytics/item-stats")}
    ids = [h["id"] for h in H]; tot = sum(x["matches"] for x in hs.values()) / 12
    out = []
    for h in H:
        s, im = hs.get(h["id"]) or {}, h["images"]; n = s.get("matches") or 0
        pop = {}
        for k in ("early_game", "mid_game", "late_game"):
            L = sorted((h.get("popular_items") or {}).get(k) or [], key=lambda x: -x["pick_pct"])[:6]
            pop[k[:1]] = [[x["item_id"], round(x["pick_pct"], 1), round(x["winrate_pct"], 1)] for x in L if x["item_id"] in byi]
        ab = [byc[h["items"][f"signature{j}"]] for j in range(1, 5) if h["items"].get(f"signature{j}") in byc]
        de = h.get("description") or {}
        out.append({"id": h["id"], "n": h["name"], "img": im.get("icon_hero_card_webp") or im.get("icon_hero_card"), "sm": im.get("icon_image_small_webp") or im.get("icon_image_small"), "col": (h.get("colors") or {}).get("style_hex"), "t": h.get("tags") or [], "cx": h.get("complexity"), "gun": h.get("gun_tag"),
                    "role": d_txt(de.get("role")), "play": d_txt(de.get("playstyle")), "wr": round(100 * s["wins"] / n, 2) if n else None, "m": n, "pr": round(100 * n / tot, 1) if tot else None,
                    "kda": [round(s.get(f"total_{x}", 0) / n, 1) for x in ("kills", "deaths", "assists")] if n else None, "pop": pop,
                    "ab": [[a["name"], d_txt((a.get("description") or {}).get("desc") if isinstance(a.get("description"), dict) else a.get("description"))[:260], a.get("image_webp") or a.get("image")] for a in ab]})
    ct, sy = {}, {}
    for x in js(DL + "analytics/hero-counter-stats"):
        if x["matches_played"] >= 200: ct.setdefault(x["hero_id"], {})[x["enemy_hero_id"]] = round(100 * x["wins"] / x["matches_played"], 1)
    for x in js(DL + "analytics/hero-synergy-stats"):
        if x["matches_played"] >= 200:
            w = round(100 * x["wins"] / x["matches_played"], 1); sy.setdefault(x["hero_id1"], {})[x["hero_id2"]] = w; sy.setdefault(x["hero_id2"], {})[x["hero_id1"]] = w
    U = []
    for i in I:
        if i["type"] != "upgrade" or not i.get("shopable"): continue
        s = its.get(i["id"]) or {}; de = i.get("description"); de = de if isinstance(de, dict) else {"desc": de}
        P = []
        for sec in i.get("tooltip_sections") or []:
            for a in sec.get("section_attributes") or []:
                for k in (a.get("elevated_properties") or []) + (a.get("properties") or []) + (a.get("important_properties") or []):
                    q = (i.get("properties") or {}).get(k if isinstance(k, str) else k.get("important_property") or "") or {}
                    v = q.get("value")
                    if q.get("label") and v not in (None, "", 0, "0", "0.0"):
                        t = f"{q['label']} : {('+' if '{s:sign}' in str(q.get('prefix')) and not str(v).startswith('-') else '')}{re.sub(r'(m|s)$', '', str(v))}{q.get('postfix') or ''}"
                        if t not in P: P.append(t)
                if a.get("loc_string") and not de.get("desc"): de = {"desc": a["loc_string"]}
        U.append({"id": i["id"], "n": i["name"], "s": i["item_slot_type"], "t": i["item_tier"], "c": i.get("cost"), "img": i.get("shop_image_webp") or i.get("image_webp") or i.get("image"), "a": 1 if i.get("is_active_item") else 0, "d": d_txt(de.get("desc"))[:300], "p": P[:8],
                  "wr": round(100 * s["wins"] / s["matches"], 1) if s.get("matches") else None, "m": s.get("matches") or 0, "bt": round((s.get("avg_buy_time_s") or 0) / 60, 1)})
    if len(out) < 20 or len(U) < 80: raise ValueError("données Deadlock illisibles")
    try: en = {h["id"]: h["name"] for h in js(DL + "assets/heroes?language=english&only_active=true")}
    except Exception: en = {}
    for h in out: h["en"] = en.get(h["id"], h["n"])
    try: ei = {i["id"]: i["name"] for i in js(DL + "assets/items?language=english")}
    except Exception: ei = {}
    for i in U: i["en"] = ei.get(i["id"], i["n"])
    # ordre des compétences : les 14 premiers points, regroupés entre parties longues
    def ordre(h):
        sg = [byc[h["items"][f"signature{j}"]]["id"] for j in range(1, 5) if h["items"].get(f"signature{j}") in byc]
        try: L = js(f"{DL}analytics/ability-order-stats?hero_id={h['id']}&min_matches=300")
        except Exception: return h["id"], None
        g = {}
        for x in L:
            a = x["abilities"][:14]
            if len(a) == 14 and all(i in sg for i in a): v = g.setdefault("".join(str(sg.index(i)) for i in a), [0, 0]); v[0] += x["matches"]; v[1] += x["wins"]
        t = sum(v[0] for v in g.values())
        return h["id"], [[k, round(100 * v[0] / t, 1), round(100 * v[1] / v[0], 1)] for k, v in sorted(g.items(), key=lambda z: -z[1][0])[:3]] if t > 2000 else None
    with ThreadPoolExecutor(3) as ex: OR = dict(ex.map(ordre, H))
    for h in out:
        if OR.get(h["id"]): h["ord"] = OR[h["id"]]
    # cette semaine comparée à la précédente
    try:
        now = int(time.time()) // 3600 * 3600; w = 7 * 86400
        S7 = [{x["hero_id"]: x for x in js(f"{DL}analytics/hero-stats?min_unix_timestamp={a}&max_unix_timestamp={b}")} for a, b in ((now - w, now), (now - 2 * w, now - w))]
        T7 = [sum(x["matches"] for x in s.values()) / 12 for s in S7]
        for h in out:
            a, b = (s.get(h["id"]) for s in S7)
            if a and b and a["matches"] > 500 and b["matches"] > 500:
                h["ev"] = [round(100 * a["wins"] / a["matches"] - 100 * b["wins"] / b["matches"], 2), round(100 * a["matches"] / T7[0] - 100 * b["matches"] / T7[1], 1)]
    except Exception as e: print("évolution Deadlock :", repr(e)[:120])
    return {"heroes": out, "ct": {a: {b: w for b, w in v.items() if b in ids} for a, v in ct.items() if a in ids}, "sy": {a: {b: w for b, w in v.items() if b in ids} for a, v in sy.items() if a in ids}, "items": U}

# ---------------- Pokémon TCG Pocket (base ouverte, licence MIT) ----------------
def pocket():
    R = "https://cdn.jsdelivr.net/gh/flibustier/pokemon-tcg-pocket-database@main/dist/"
    with ThreadPoolExecutor(6) as ex: sets, fr, en, xt, ra, tx = ex.map(lambda f: js(R + f + ".json"), ["sets", "cards.fr", "cards", "cards.extra", "rarities", "pullRates"])
    cle = lambda c: (c["set"], c["number"]); E = {cle(c): c for c in en}; X = {cle(c): c for c in xt}; N = {E[cle(c)]["name"]: c["name"] for c in fr if cle(c) in E}
    img = {(c["set"], c["image"]) for c in fr}; C = []
    for c in fr:
        k = cle(c); x = X.get(k) or {}; e = E.get(k) or c
        # boosters de luxe : la version brillante d'une carte a la même image, numérotée _01_
        br = 1 if c["set"] in ("A4b", "B4b") and c["rarity"] in ("C", "U", "R") and "_01_" in c["image"] and (c["set"], c["image"].replace("_01_", "_00_")) in img else 0
        L = [c["set"], c["number"], c["name"], e["name"], c["rarity"], c.get("packs") or [], x.get("element"), x.get("type"), x.get("stage"), x.get("health"), x.get("retreatCost"), x.get("weakness"), x.get("evolvesFrom"), br]
        while L[-1] in (None, 0, ""): L.pop()
        C.append(L)
    fp = lambda p: N.get(p) or N.get(p + " ex") or N.get(p.replace("Dual Fusion ", "")) or N.get(p.replace("Dual Fusion ", "") + " ex") or p
    S = [{"k": s["code"], "d": s["releaseDate"], "n": s["name"].get("fr") or s["name"]["en"], "en": s["name"]["en"], "p": s.get("packs") or [], "pf": {p: re.sub(r"-ex$", "", fp(p)) for p in s.get("packs") or []}} for g in sets.values() for s in g]
    T = {k: [{"n": n, "a": t["appearance_rate"], "s": list(t["slots"].values())} for n, t in v.items()] for k, v in tx.items()}
    assert len(C) > 4000 and len(T) > 15, "données incomplètes"
    return {"c": C, "s": S, "r": ra, "t": T}

# ---------------- Helldivers 2 (API communautaire, codes de stratagèmes MIT) ----------------
def helldivers():
    A = "https://api.helldivers2.dev/api/v1/"; G = "https://raw.githubusercontent.com/k33bs/Helldivers-2-Stratagem-JSON-Generator/HEAD/"; I = "https://raw.githubusercontent.com/nvigneux/Helldivers-2-Stratagems-icons-svg/HEAD/"
    def api(u, l="fr-FR"):
        # l'API limite à 5 demandes par 10 secondes et demande un nom de programme
        for i in range(4):
            try:
                time.sleep(2.2)
                with urllib.request.urlopen(urllib.request.Request(A + u, headers={"User-Agent": "esc-fan-site", "X-Super-Client": "esc-fan-site", "X-Super-Contact": "none", "Accept-Language": l}), timeout=40) as r: return json.load(r)
            except Exception:
                if i == 3: raise
                time.sleep(11)
    def txt(u):
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=40) as r: return r.read().decode("utf-8")
    pl = api("planets"); t = int(time.time() * 1000); w = api("war"); ca = api("campaigns"); od = api("assignments"); fr = api("dispatches"); en = {d["id"]: d for d in api("dispatches", "en-US")}
    ms = lambda s: int(__import__("datetime").datetime.fromisoformat(re.sub(r"\.\d+", "", s).replace("Z", "+00:00")).timestamp() * 1000)
    def pc(p):
        e = p["event"]; s = p["position"]
        return [p["index"], p["name"], p["sector"], s["x"], s["y"], p["currentOwner"], p["statistics"]["playerCount"], p["health"], p["maxHealth"], p["regenPerSecond"], p["biome"]["name"], [h["name"] for h in p["hazards"] if h["name"] != "None"], p["waypoints"],
                e and {"id": e["id"], "f": e["faction"], "h": e["health"], "m": e["maxHealth"], "a": ms(e["startTime"]), "b": ms(e["endTime"])}, [[r["name"], r["health"], r["maxHealth"], r["players"], 1 if r["isAvailable"] else 0] for r in p.get("regions") or [] if r.get("name")]]
    # dépêches : le titre et un court extrait
    def ti(m):
        L = [re.sub(r"\s+", " ", x).strip() for x in re.sub(r"<[^>]+>", "", m or "").strip().split("\n") if x.strip()]
        if not L: return ""
        h = L[0][:80]; b = " ".join(L[1:]); return h.capitalize() + (" : " + (b if len(b) < 90 else b[:88].rsplit(" ", 1)[0] + "…") if b and len(h) < 60 else "")
    N = [{"d": d["published"], "t": ti(d["message"]), "te": ti((en.get(d["id"]) or d)["message"])} for d in sorted(fr, key=lambda d: d["published"], reverse=True)[:8] if ti(d["message"])]
    gen = txt(G + "generate.js"); sq = json.loads(txt(G + "sequences.json")); bl = lambda n: gen[gen.index("const " + n):].split("\n}" if n in ("NAME_MAP", "DEPT_MAP", "SHARED_ICONS") else "\n]", 1)[0]
    nm = {b.replace("\\'", "'"): a.replace("\\'", "'") for a, b in re.findall(r"^\s*['\"](.+?)['\"]:\s*['\"](.+?)['\"]", bl("NAME_MAP"), re.M)}; sh = dict(re.findall(r"'(.+?)':\s*'(.+?)'", bl("SHARED_ICONS"))); ob = set(re.findall(r"'(.+?)'", bl("OBJECTIVE_STRATAGEMS")))
    tree = {re.sub(r"[^a-z0-9]", "", x["path"].split("/")[-1][:-4].lower()): x["path"] for x in js("https://api.github.com/repos/nvigneux/Helldivers-2-Stratagems-icons-svg/git/trees/HEAD?recursive=1")["tree"] if x["path"].endswith(".svg")}
    def svg(x):
        # une seule ligne ; une image mal formée est écartée plutôt que d'apparaître cassée
        x = re.sub(r"\s+", " ", x).replace("> <", "><").strip()
        try: __import__("xml.etree.ElementTree").etree.ElementTree.fromstring(x)
        except Exception: return ""
        return x
    def st(n):
        s = sh.get(n, n); p = tree.get(re.sub(r"[^a-z0-9]", "", nm.get(s, s).lower())) or tree.get(re.sub(r"[^a-z0-9]", "", s.lower())); d = p.split("/")[0] if p else ""
        c = "Objectives" if n in ob else "Common" if d == "General Stratagems" or n == "Eagle Rearm" else "Offensive" if re.match(r"(Eagle|Orbital) ", n) else "Defense" if re.match(r"(A|E)/|MD-|FX-12", n) or re.search(r"Sentry|Mine|Emplacement|Battlement|Tower$", n) else "Supply"
        return {"n": n, "q": sq[n], "c": c, "d": "" if d == "General Stratagems" else d, "i": svg(txt(I + urllib.parse.quote(p))) if p else ""}
    with ThreadPoolExecutor(6) as ex: L = list(ex.map(st, sq))
    O = ["Common", "Offensive", "Supply", "Defense", "Objectives"]; L.sort(key=lambda s: O.index(s["c"]))
    assert len(pl) > 200 and len(L) > 90, "données incomplètes"
    sw = w["statistics"]
    return {"t": t, "p": [pc(p) for p in pl], "ca": [c["planet"]["index"] for c in ca], "w": {k: sw[k] for k in ("terminidKills", "automatonKills", "illuminateKills", "missionsWon", "deaths", "friendlies")}, "o": [{"b": a.get("briefing") or a.get("description") or a.get("title") or "", "e": ms(a["expiration"]) if a.get("expiration") else 0, "r": sum(x.get("amount") or 0 for x in (a.get("rewards") or [a.get("reward")]) if x)} for a in od], "n": N, "s": L}

# ---------------- Dead by Daylight (API publique dbd.tricky.lol, images Zawgalicious/DBDImages) ----------------
CACHE_DD = C_DOS = C
def dbd():
    A = "https://dbd.tricky.lol/api/"; R = "Zawgalicious/DBDImages"
    q = ["characters?locale=fr", "characters", "perks?locale=fr", "perks", "addons?locale=fr", "addons", "items?locale=fr", "items", "offerings?locale=fr", "offerings", "shrine", "versions"]
    with ThreadPoolExecutor(3) as ex: cf, ce, pf, pe, af, ae, jf, je, of, oe, sh, ve = ex.map(lambda u: js(A + u), q)
    sha = js(f"https://api.github.com/repos/{R}/commits?per_page=1")[0]["sha"]
    # images rangées par nom anglais ; réduites puis gardées en cache, car le dépôt est trop gros pour être servi directement
    import base64, difflib, io, unicodedata
    nz = lambda s: re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", s or "").lower().replace("&", "and"))
    T = {}
    for x in js(f"https://api.github.com/repos/{R}/git/trees/{sha}?recursive=1")["tree"]:
        if x["path"].endswith(".png") and x["path"].count("/") > 2: s = x["path"].split("/"); T.setdefault(s[1] + "/" + s[2], {})[(nz(s[3]) + "/" if s[1] == "addons" and s[2] == "killer" else "") + nz(s[-1][:-4])] = x["path"]
    cf_ = os.path.join(CACHE_DD, "jeux_ddimg.json"); IM = json.load(open(cf_, encoding="utf-8")) if os.path.exists(cf_) else {}; flou = []
    def im(en, dossiers, px, pre=""):
        en = {'William "Bill" Overbeck': "Bill Overbeck", "Detective Tapp": "David Tapp", "Lee Yun-jin": "Yun-Jin Lee", "Leon S. Kennedy": "Leon Scott Kennedy", "Aestri Yazar": "Aestri Baermar"}.get(en, en); k = nz(en); k2 = nz(re.sub(r"^The ", "", en))
        for d in dossiers:
            G = T.get(d) or {}; p = G.get(pre + k) or G.get(pre + k2)
            if not p:
                m = difflib.get_close_matches(pre + k2, [g for g in G if g.startswith(pre)], 1, .9)
                if m and re.sub(r"\D", "", m[0]) == re.sub(r"\D", "", pre + k2): p = G[m[0]]; flou.append((en, m[0]))
            if p: BES[p] = px; return p
        for d in dossiers:
            d = d if d.startswith(("perks", "characters")) else d.split("/")[0]; p = T2.get(d + "|" + k) or T2.get(d + "|" + k2)
            if p: BES[p] = px; return p
        return ""
    BES = {}
    # contenu récent absent du premier dépôt : deux autres dépôts d'images (licence MIT)
    R2, T2 = ["twodentz/dbd-randomiser", "flexeykinDev/dbd-perk-randomizer"], {}
    for r in R2:
        try:
            h = js(f"https://api.github.com/repos/{r}/commits?per_page=1")[0]["sha"]
            for x in js(f"https://api.github.com/repos/{r}/git/trees/{h}?recursive=1")["tree"]:
                m = re.search(r"/(perks/killer|perks/survivor|killers|survivors|loadout/addon|loadout/item|loadout/offering)/([^/]+)\.(?:png|webp)$", "/" + x["path"])
                if m: T2.setdefault({"killers": "characters/killer", "survivors": "characters/survivor", "loadout/addon": "addons"}.get(m[1], m[1].replace("loadout/item", "items").replace("loadout/offering", "offerings")) + "|" + nz(m[2]), f"@{r}@{h}@{x['path']}")
        except Exception as x: print("dbd, images de secours :", repr(x)[:120])
    # termes officiels relevés dans les textes français du jeu
    KW = {"haste": "Rapidité", "exhausted": "Épuisement", "broken": "Brisé", "exposed": "À découvert", "undetectable": "Indétectable", "oblivious": "Inconscient", "endurance": "Endurance", "hindered": "Entrave", "blindness": "Aveuglement", "elusive": "Insaisissable", "hemorrhage": "Hémorragie", "mangled": "Estropiement", "deepwound": "Blessure profonde"}
    KWE = {"deepwound": "Deep Wound"}
    def tx(x, en=0):
        t = x.get("description") or ""; tu = x.get("tunables") or {}
        def tun(m):
            v = tu.get(m[1].split(".")[-1].lower()) if isinstance(tu, dict) else None
            return "?" if v is None else "/".join(str(round(y, 2)).rstrip("0").rstrip(".").replace(".", ",") if isinstance(y, float) else str(y) for y in (v if isinstance(v, list) else [v]))
        t = re.sub(r"\{Tunable\.([^}]+)\}", tun, t); t = re.sub(r"\{Keyword\.(\w+)\}", lambda m: "<b>" + (KWE.get(m[1].lower(), m[1].capitalize()) if en else KW.get(m[1].lower(), m[1])) + "</b>", t); t = re.sub(r"\{Input\.UseItem\}", "the item button" if en else "le bouton d’objet", t); t = re.sub(r"\{[^}]*\}", "the ability button" if en else "le bouton de capacité", t)
        if en: t = re.sub(r"(?<=\d),(?=\d)", ".", t)
        t = re.sub(r"<(/?)i>", "", t); t = re.sub(r"<(?!/?(?:b|br|ul|li)>)[^>]*>", "", t); t = re.sub(r"(?:<br>\s*){3,}", "<br><br>", t)
        return re.sub(r"([.!?])(?=[A-ZÀÉÈÊ])", r"\1 ", t).strip().removeprefix("<br>")
    bon = lambda x: x.get("name") and "@#" not in x["name"]; ra = lambda x: x.get("rarity") if x.get("rarity") in ("common", "uncommon", "rare", "veryrare", "visceral") else "none"
    base = lambda k, x, en, *d: {"id": k, "n": x["name"].replace("\xa0", " "), "en": (en.get(k) or x)["name"], "i": im((en.get(k) or x)["name"], *d), "d": tx(x)}
    ici = {x["item"]: nz(re.sub(r"^The ", "", x["name"])) for x in ce.values() if x["role"] == "killer"}
    P = [{**base(k, x, pe, ["perks/" + x["role"]], 128), "r": x["role"], "c": str(x["character"]) if x["character"] is not None else "", "k": x["categories"] or [], "l": x["teachable"] or 0} for k, x in pf.items() if bon(x)]
    AD = {}; IT = []
    for k, x in af.items():
        if not bon(x): continue
        o = {**base(k, x, ae, *((["addons/killer"], 64, ici.get((x["parents"] or [""])[0], "?") + "/") if x["type"] == "poweraddon" else (["addons/survivor"], 128))), "ra": ra(x)}
        if x["type"] == "poweraddon":
            for p in x["parents"] or []: AD.setdefault(p, []).append(o)
        else: IT.append({**o, "t": "addon"})
    O = ["common", "uncommon", "rare", "veryrare", "visceral", "none"]
    C = []
    for k, x in cf.items():
        c = {"id": k, "n": x["name"], "en": (ce.get(k) or x)["name"], "i": im((ce.get(k) or x)["name"], ["characters/" + x["role"]], 220), "r": x["role"], "p": x["perks"] or [], "b": re.sub(r"<[^>]+>", "", (x["bio"] or "").split("<br>")[0])[:220]}
        if x["role"] == "killer":
            t = x["tunables"] or {}; w = jf.get(x["item"]) or {}
            c.update({"df": x["difficulty"], "h": x["height"], "sp": t.get("MaxWalkSpeed") or 0, "tr": t.get("TerrorRadius") or 0, "a": sorted(AD.get(x["item"], []), key=lambda a: O.index(a["ra"]))})
            if w.get("name"): c["w"] = {"n": w["name"], "en": (je.get(x["item"]) or w)["name"], "d": re.sub(r"^<b>POUVOIR[^<]*</b>(<br>)*", "", tx(w))}
        C.append(c)
    IT = [{**base(k, x, je, [g for g in T if g.startswith("items/")], 128), "ra": ra(x), "t": "item", "ty": x["item_type"] or ""} for k, x in jf.items() if x["type"] == "item" and bon(x) and x.get("description")] + IT
    OF = [{**base("o_" + k, x, {"o_" + a: b for a, b in oe.items()}, [g for g in T if g.startswith("offerings/")], 128), "ra": ra(x), "t": "offer"} for k, x in of.items() if bon(x) and not x.get("retired")]
    assert len(P) > 250 and len(C) > 80 and all(len(c.get("a", [1])) for c in C), "données incomplètes"
    def dl(p):
        from PIL import Image
        with urllib.request.urlopen(urllib.request.Request("https://raw.githubusercontent.com/" + (urllib.parse.quote("/".join(p[1:].split("@", 2))) if p[0] == "@" else f"{R}/{sha}/" + urllib.parse.quote(p)), headers={"User-Agent": UA}), timeout=40) as r: a = Image.open(io.BytesIO(r.read())).convert("RGBA")
        a.thumbnail((BES[p], BES[p]), Image.LANCZOS); b = io.BytesIO(); a.save(b, "WEBP", quality=66, alpha_quality=60, method=6); return "data:image/webp;base64," + base64.b64encode(b.getvalue()).decode()
    def un(p):
        try: return p, dl(p)
        except Exception: return p, ""
    with ThreadPoolExecutor(12) as ex: neuf = {p: u for p, u in ex.map(un, [p for p in BES if p not in IM]) if u}
    IM = {p: u for p, u in {**IM, **neuf}.items() if p in BES}
    if neuf: json.dump(IM, open(cf_, "w", encoding="utf-8"))
    for x in P + C + IT + OF + [a for c in C for a in c.get("a", [])]: x["i"] = IM.get(x["i"], "") if not x["i"].startswith("data:") else x["i"]
    # vrais textes anglais du jeu, dans un fichier à part lu seulement en anglais
    DE = {k: tx(x, 1) for D in (pe, ae, je) for k, x in D.items() if x.get("description")}; DE.update({"o_" + k: tx(x, 1) for k, x in oe.items()})
    gard = {x["id"] for x in P + IT + OF} | {a["id"] for c in C for a in c.get("a", [])}
    EN = {"d": {k: v for k, v in DE.items() if k in gard}, "b": {k: re.sub(r"<[^>]+>", "", (x["bio"] or "").split("<br>")[0])[:220] for k, x in ce.items()}, "w": {k: re.sub(r"^<b>POWER[^<]*</b>(<br>)*", "", DE.get(x["item"], "")) for k, x in ce.items() if x["role"] == "killer"}}
    json.dump(EN, open(os.path.join(C_DOS, "jeux_dden.json"), "w", encoding="utf-8"), ensure_ascii=False)
    if "-v" in sys.argv: print("approchées", flou, "sans image", [x["en"] for x in P + C if not x["i"]], len([1 for c in C for a in c.get("a", []) if not a["i"]]))
    return {"v": ve["perks"]["version"], "sh": {"e": sh["end"] * 1000, "p": [p["id"] for p in sh["perks"]]}, "p": P, "c": C, "it": IT, "of": OF}

# ---------------- Monster Hunter Wilds (API publique wilds.mhdb.io, textes du jeu ; emblèmes RoboMechE/MHWilds-Database, dessins d'objets CC BY-SA du wiki Monster Hunter via lazywalker/zukan-assets) ----------------
MH_T = ["great-sword", "long-sword", "sword-shield", "dual-blades", "hammer", "hunting-horn", "lance", "gunlance", "switch-axe", "charge-blade", "insect-glaive", "bow", "light-bowgun", "heavy-bowgun"]
def wilds():
    import base64, io
    A = "https://wilds.mhdb.io/"
    q = ["monsters", "items", "skills", "decorations", "charms", "armor/sets", "locations"] + ["weapons?q=" + urllib.parse.quote(json.dumps({"kind": k})) for k in MH_T]
    with ThreadPoolExecutor(3) as ex: R = list(ex.map(lambda u: js(A + u), [l + "/" + u for l in ("fr", "en") for u in q]))
    n = len(q); L = {"fr": R[:n], "en": R[n:]}
    prop = lambda s: re.sub(r"\s+", " ", (s or "").replace("\xa0", " ")).strip()
    def textes(r):
        mo, it, sk, de, ch, ar, lo = r[:7]; W = [w for x in r[7:] for w in x]
        return {"m": {m["id"]: [prop(m["name"]), prop(m["description"]), prop(m["features"]), prop(m["tips"])] + [{w["id"]: prop(w["condition"]) for w in m["weaknesses"] if w["condition"]}] for m in mo},
            "it": {i["id"]: prop(i["name"]) for i in it}, "l": {l["id"]: l["name"] for l in lo}, "w": {w["id"]: prop(w["name"]) for w in W}, "j": {d["id"]: prop(d["name"]) for d in de},
            "s": {s["id"]: [prop(s["name"]), prop(s["description"]), [[prop(k["name"]), prop(k["description"]), k["setPiecesRequired"] or 0, k["level"]] for k in s["ranks"]]] for s in sk},
            "a": {a["id"]: [prop(a["name"])] + [prop(p["name"]) for p in a["pieces"]] for a in ar}, "c": {k["id"]: prop(k["name"]) for c in ch for k in c["ranks"]}}
    TF, TE = textes(L["fr"]), textes(L["en"])
    mo, it, sk, de, ch, ar, lo = L["fr"][:7]; W = [w for x in L["fr"][7:] for w in x]
    assert len(mo) >= 30 and len(it) > 600 and len(W) > 1000 and len(ar) > 150 and all(len(x) > 50 for x in L["fr"][7:]), "données incomplètes"
    S_ = lambda x: [[k["skill"]["id"], k["level"]] for k in x or []]; Q = lambda x: [[k["item"]["id"], k["quantity"]] for k in x or []]
    G = ["slash", "blunt", "pierce", "fire", "water", "thunder", "ice", "dragon", "stun"]
    # images : emblèmes des monstres (réduits, gardés en cache) et dessins vectoriels des objets
    import xml.etree.ElementTree as ET
    GH = "https://raw.githubusercontent.com/"
    cf_ = os.path.join(C, "jeux_mhimg.json"); IM = json.load(open(cf_, encoding="utf-8")) if os.path.exists(cf_) else {}
    def lire(u):
        with urllib.request.urlopen(urllib.request.Request(GH + u, headers={"User-Agent": UA}), timeout=40) as r: return r.read()
    def svg(b):
        E = ET.fromstring(b); X = "{http://www.w3.org/2000/svg}"
        def net(e):
            for k in [k for k in e.attrib if "{" in k or k in ("version", "width", "height", "docname")]: del e.attrib[k]
            for k, v in e.attrib.items():
                if k in ("d", "transform", "gradientTransform", "viewBox"): e.attrib[k] = re.sub(r"-?\d*\.\d{3,}(?:e-?\d+)?", lambda m: f"{float(m[0]):.2f}".rstrip("0").rstrip(".") if k == "d" else f"{float(m[0]):.4g}", re.sub(r"\s+", " ", v))
                if k == "style": e.attrib[k] = ";".join(x for x in v.split(";") if re.match(r"\s*(fill|stroke|opacity|stop|display|filter|mix|clip|mask)", x) and "-inkscape" not in x)
            for c in list(e):
                if not str(c.tag).startswith(X) or c.tag == X + "metadata": e.remove(c)
                else: net(c)
            e.text = e.tail = None
        ET.register_namespace("", X[1:-1]); net(E); return "data:image/svg+xml," + urllib.parse.quote(ET.tostring(E, encoding="unicode"), safe=" =:/;,'()#".replace("#", ""))
    def dl(k):
        try:
            if k[0] == "s": return k, svg(lire(f"lazywalker/zukan-assets/HEAD/source/item-icons/{k[2:]}-white.svg"))
            from PIL import Image
            a = Image.open(io.BytesIO(lire(f"RoboMechE/MHWilds-Database/HEAD/monster/assets/icons/{urllib.parse.quote(k[2:])}_Icon.png"))).convert("RGBA")
            a = a.crop(a.getbbox()); a.thumbnail((360, 360), Image.LANCZOS); b = io.BytesIO(); a.save(b, "WEBP", quality=78, alpha_quality=75, method=6); return k, "data:image/webp;base64," + base64.b64encode(b.getvalue()).decode()
        except Exception as x:
            if "-v" in sys.argv: print(k, repr(x)[:120])
            return k, ""
    DES = {"certificate": "ticket", "powder": "medicine", "plant": "herb", "extract": "sac", "gem": "ball", "skull": "head", "medulla": "monster-part", "phial": "bottle", "fishing-rod": "bait", "curative": "medicine", "smoke": "smoke-bomb", "nut": "seed", "drug": "medicine", "honey": "nectar", "web": "spiderweb", "potion": "bottle",
        "capture-net": "net", "camping-kit": "box", "grill": "meat", "trap-tool": "trap", "poop": "dung", "cooking-cheese": "meat-edible", "cooking-mushroom": "mushroom-edible", "cooking-shellfish": "crab", "cooking-egg": "egg", "cooking-garlic": "herb-edible", "sprout": "herb"}
    MEME = {"slinger-ammo", "ore", "scale", "hide", "claw", "shell", "voucher", "meat", "bone", "mushroom", "tail", "seed", "bomb", "wing", "pill", "knife", "mantle", "coin", "armor-sphere", "bug", "plate", "egg", "trap", "barrel", "whetstone", "binoculars", "fish", "crystal"}
    des = lambda k: "s:" + (DES.get(k) or (k if k in MEME else "bullet" if k.startswith("ammo") else "question-mark"))
    en = {m["id"]: m["name"] for m in L["en"][0]}
    M = [{"id": m["id"], "en": en[m["id"]], "sp": m["species"], "hp": m["baseHealth"], "sz": [m["size"][k] for k in ("base", "mini", "silver", "gold")] if m.get("size") else 0, "lo": [l["id"] for l in m["locations"]],
        "w": [[w.get("element") or w.get("status") or w.get("effect"), w["level"], w["id"]] for w in m["weaknesses"]], "r": [w.get("element") or w.get("status") or w.get("effect") for w in m["resistances"]], "va": sorted({v["kind"] for v in m["variants"]}),
        "p": [[p["part"]] + [round(p["multipliers"][g] * 100) for g in G] + [p["health"] or 0, p["kinsectEssence"] or ""] for p in m["parts"]],
        "l": [[r["item"]["id"], [[k["kind"], 1 if k["rank"] == "high" else 0, k["quantity"], k["chance"], k["part"] or ""] for k in r["conditions"]]] for r in m["rewards"]],
        "i": "m:" + en[m["id"]].replace(" ", "_")} for m in mo]
    I = {i["id"]: [i["rarity"], des(i["icon"]["kind"]) if i.get("icon") else "", (i.get("icon") or {}).get("color") or "", i["value"]] for i in it}
    TY = ["s:" + k.replace("sword-shield", "sword-and-shield") for k in MH_T]; PI = ["s:" + k for k in ("helmet", "chestplate", "armguard", "waist", "leggings", "decoration", "charm")]
    def arme(w):
        k = w["crafting"] or {}; o = {"id": w["id"], "t": MH_T.index(w["kind"]), "ra": w["rarity"], "at": w["damage"]["display"], "rw": w["damage"]["raw"], "af": w["affinity"], "sl": w["slots"], "sk": S_(w["skills"]), "e": [[s.get("element") or s.get("status"), s["damage"]["display"], 1 if s["hidden"] else 0] for s in w["specials"]],
            "cr": Q(k.get("craftingMaterials")), "up": Q(k.get("upgradeMaterials")), "pr": (k.get("previous") or {}).get("id") or 0, "z": k.get("upgradeZennyCost") or k.get("craftingZennyCost") or 0}
        if w.get("sharpness"): o["sh"] = list(w["sharpness"].values())
        if w.get("defenseBonus"): o["df"] = w["defenseBonus"]
        return {x: v for x, v in o.items() if v not in (0, [], "") or x in ("id", "t")}
    AR = [{"id": a["id"], "sb": (a.get("setBonusSkill") or a.get("bonus") or {}).get("id") or 0, "gb": (a.get("groupBonusSkill") or a.get("groupBonus") or {}).get("id") or 0,
        "p": [[["head", "chest", "arms", "waist", "legs"].index(p["kind"]), p["defense"]["base"], p["defense"]["max"], [p["resistances"][e] for e in ("fire", "water", "thunder", "ice", "dragon")], p["slots"], [s for s in S_(p["skills"])], Q((p.get("crafting") or {}).get("materials"))] for p in a["pieces"]],
        "rk": 1 if a["pieces"][0]["rank"] == "high" else 0, "ra": max(p["rarity"] for p in a["pieces"])} for a in ar if a["pieces"]]
    d = {"m": M, "it": I, "w": [arme(w) for w in W], "a": AR, "c": [[k["id"], k["rarity"], S_(k["skills"]), Q((k.get("crafting") or {}).get("materials"))] for c in ch for k in c["ranks"]],
        "j": [[x["id"], x["slot"], x["rarity"], 1 if x["kind"] == "weapon" else 0, S_(x["skills"])] for x in de], "s": {s["id"]: s["kind"] for s in sk},
        "l": [{"id": l["id"], "z": l["zoneCount"], "c": len(l["camps"])} for l in lo],
        "T": TF}
    BES = {m["i"] for m in M} | {x[1] for x in I.values() if x[1]} | set(TY) | set(PI)
    with ThreadPoolExecutor(8) as ex: neuf = {k: u for k, u in ex.map(dl, [k for k in BES if k not in IM]) if u}
    IM = {k: u for k, u in {**IM, **neuf}.items() if k in BES}
    if neuf: json.dump(IM, open(cf_, "w", encoding="utf-8"))
    ics = sorted(k for k in IM if k[0] == "s"); d["ic"] = [IM[k] for k in ics]; num = lambda k: ics.index(k) if k in ics else -1
    for x in I.values(): x[1] = num(x[1])
    for m in M: m["i"] = IM.get(m["i"], "")
    d["t"], d["pi"] = [num(k) for k in TY], [num(k) for k in PI]
    json.dump(TE, open(os.path.join(C, "jeux_mhen.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    if "-v" in sys.argv: print("sans image", [m["en"] for m in M if not m["i"]], "objets", sum(x[1] < 0 for x in I.values()), "/", len(I), d["t"], d["pi"], "couleurs", sorted({x[2] for x in I.values()}))
    return d

# ---------------- Warframe (WFCD : api.warframestat.us, MIT ; état du monde officiel api.warframe.com) ----------------
def warframe_direct():
    """état du monde officiel, mis dans la même forme que l'API communautaire (qui a parfois une heure de retard)"""
    G = "https://raw.githubusercontent.com/WFCD/warframe-worldstate-data/HEAD/data/"
    with ThreadPoolExecutor(4) as ex: o, N, S, MT, F = ex.map(js, ["https://api.warframe.com/cdn/worldState.php"] + [G + x + ".json" for x in ("solNodes", "sortieData", "missionTypes", "factionsData")])
    ms = lambda x: int(x["$date"]["$numberLong"]); no = lambda k: (N.get(k) or {}).get("value") or k; ty = lambda k: (MT.get(k) or {}).get("value") or k; fa = lambda k: (F.get(k) or {}).get("value") or k
    T = ["", "Lith", "Meso", "Neo", "Axi", "Requiem", "Omnia"]; f = []
    for m in o["ActiveMissions"]:
        k = int(re.sub(r"\D", "", m["Modifier"]) or 0)
        if 0 < k < 7: f.append([T[k], no(m["Node"]), ty(m.get("MissionType")) if m.get("MissionType") else (N.get(m["Node"]) or {}).get("type", ""), (N.get(m["Node"]) or {}).get("enemy", ""), ms(m["Activation"]), ms(m["Expiry"]), 1 if m.get("Hard") else 0, 0])
    for m in o.get("VoidStorms", []):
        k = int(re.sub(r"\D", "", m["ActiveMissionTier"]) or 0)
        if 0 < k < 7: f.append([T[k], no(m["Node"]), (N.get(m["Node"]) or {}).get("type", ""), (N.get(m["Node"]) or {}).get("enemy", ""), ms(m["Activation"]), ms(m["Expiry"]), 0, 1])
    d = {"t": o["Time"] * 1000, "f": f}
    if o.get("Sorties"): s = o["Sorties"][0]; d["so"] = {"e": ms(s["Expiry"]), "v": [[no(v["node"]), ty(v["missionType"]), S["modifierTypes"].get(v["modifierType"], v["modifierType"])] for v in s["Variants"]]}
    if o.get("LiteSorties"): s = o["LiteSorties"][0]; d["ar"] = {"e": ms(s["Expiry"]), "b": {"SORTIE_BOSS_AMAR": "Archon Amar", "SORTIE_BOSS_BOREAL": "Archon Boreal", "SORTIE_BOSS_NIRA": "Archon Nira"}.get(s["Boss"], ""), "v": [[no(v["node"]), ty(v["missionType"]), ""] for v in s["Missions"]]}
    if o.get("VoidTraders"): s = o["VoidTraders"][0]; d["ba"] = {"a": ms(s["Activation"]), "e": ms(s["Expiry"]), "n": no(s["Node"])}
    c = next((x for x in o["SyndicateMissions"] if x["Tag"] == "CetusSyndicate"), None)
    if c: d["ce"] = ms(c["Expiry"])
    return d

def warframe():
    A = "https://api.warframestat.us/"; old = ancien("wa"); p = os.path.join(C, "jeux_wa.json"); frais = old.get("f") and time.time() * 1000 - (old.get("base") or 0) < 24 * 36e5 and old.get("rl") and os.path.exists(os.path.join(C, "jeux_waen.json"))
    try: live = warframe_direct()
    except Exception as x:
        live = old.get("live") or {}
        if "-v" in sys.argv: print("état officiel :", repr(x)[:150])
    def noms():   # noms français officiels des récompenses d'alerte et d'invasion
        try:
            f, e = [{x["uniqueName"]: x for x in js(A + f"items?language={l}&only=uniqueName,name,category")} for l in ("fr", "en")]; ok = re.compile(r"/(MiscItems|Research|Components|ShipDecos|Consumables|Restoratives|Gems|Plants|Items/Fish|Eidolon|Solaris|Deimos|Fusion\w*|Resources?)/"); r = {}
            for k, x in f.items():
                z = (x.get("name") or "").strip(); q = (e.get(k) or {}).get("name")
                if z and z != q and len(z) < 60 and x.get("category") in ("Misc", "Resources", "Gear") and ok.search(k): r[k.rsplit("/", 1)[-1]] = z.capitalize() if z.isupper() else z[0].upper() + z[1:]
            return r
        except Exception: return old.get("fr") or {}
    if frais:
        old["live"] = live; old.pop("at", None)
        if not old.get("fr"): old["fr"] = noms()
        return old
    with ThreadPoolExecutor(3) as ex: ff, fe, wf_, we, mf, me, wo = ex.map(lambda u: js(A + u), ["warframes?language=fr", "warframes", "weapons?language=fr", "weapons", "mods?language=fr", "mods", "pc"])
    rd = {}
    for pl, N in js("https://drops.warframestat.us/data/missionRewards.json")["missionRewards"].items():
        for no, v in N.items():
            if v.get("isEvent"): continue
            for ro, L in (v["rewards"].items() if isinstance(v["rewards"], dict) else [("", v["rewards"])]):
                for x in L:
                    m = re.match(r"((?:Lith|Meso|Neo|Axi|Requiem) \w+) Relic", x["itemName"])
                    if m: rd.setdefault(m[1], []).append([x["chance"], no, pl, v["gameMode"], ro])
    rd = {k: sorted(v, key=lambda x: -x[0])[:4] for k, v in rd.items()}; assert len(rd) > 20
    net = lambda s: re.sub(r"\s+", " ", re.sub(r"\|[A-Za-z_%0-9]+\|", "X", re.sub(r"<[^>]*>", "", (s or "").replace("\\n", " ")))).strip(); ix = lambda L: {x["uniqueName"]: x for x in L}
    fe, we, me = ix(fe), ix(we), ix(me); R = {}
    def drops(L):
        o = {}
        for d in L or []:
            m = re.match(r"(\w+ \w+) Relic", d["location"])
            if m and "undefined" not in m[1] and "(" not in d["location"]: o[m[1]] = 1 if d["chance"] > 20 else 2 if d["chance"] > 5 else 3  # le champ « rarity » de la source est faux : chances d'une relique intacte 25,33 / 11 / 2 %
        if o: return ["r", [[k, v] for k, v in sorted(o.items())]]
        return ["m", [[d["location"], round(d["chance"] or 0, 2)] for d in sorted(L or [], key=lambda d: -(d["chance"] or 0))[:4]]] if L else 0
    comp = lambda x: [[c["name"], c.get("itemCount") or 1, c.get("imageName") or "", 0 if "/Types/Items/" in c["uniqueName"] else drops(c.get("drops"))] for c in x.get("components") or [] if c.get("name")]
    num = lambda v, n=2: round(v, n) if isinstance(v, (int, float)) else 0
    ID = lambda x: x["uniqueName"].replace("/Lotus/", "")
    FR = [{"id": ID(x), "n": net(x["name"]), "i": x.get("imageName") or "", "ty": x["type"], "s": [x.get("health") or 0, x.get("shield") or 0, x.get("armor") or 0, x.get("power") or 0, num(x.get("sprintSpeed"))], "mr": x.get("masteryReq") or 0, "p": 1 if x.get("isPrime") else 0, "v": 1 if x.get("vaulted") else 0, "ab": [[net(a["name"]), a.get("imageName") or ""] for a in x["abilities"]], "c": comp(x), "y": (x.get("releaseDate") or "")[:4]} for x in ff if x.get("name") and x["type"] in ("Warframe", "Archwing", "Necramech")]
    WE = [{"id": ID(x), "n": net(x["name"]), "en": net((we.get(x["uniqueName"]) or x)["name"]), "i": x.get("imageName") or "", "ty": x.get("type") or "", "k": x.get("productCategory") or "", "mr": x.get("masteryReq") or 0, "d": num(x.get("totalDamage"), 1), "s": [num((x.get("criticalChance") or 0) * 100, 1), num(x.get("criticalMultiplier"), 1), num((x.get("procChance") or 0) * 100, 1), num(x.get("fireRate")), x.get("magazineSize") or 0, num(x.get("reloadTime")), x.get("disposition") or 0], "p": 1 if x.get("isPrime") else 0, "v": 1 if x.get("vaulted") else 0, "c": comp(x)} for x in wf_ if x.get("name") and x.get("masterable") and x.get("type") != "Zaw Component"]
    # contenu officiel des reliques : la source des pièces a plusieurs mois de retard, on remplace ses reliques
    PA, rl = {}, {}
    for g, L in ((0, FR), (1, WE)):
        for i, x in enumerate(L):
            for j, c in enumerate(x["c"]):
                if c[3] and c[3][0] == "r": c[3] = 0
                PA[(x.get("en") or x["n"]).lower() + " " + c[0].lower()] = (g, i, j)
    for r in js("https://drops.warframestat.us/data/relics.json")["relics"]:
        if r["state"] != "Intact" or not r.get("relicName"): continue
        k = r["tier"] + " " + r["relicName"]; rl[k] = []
        for x in r["rewards"]:
            q = 1 if x["chance"] > 20 else 2 if x["chance"] > 5 else 3; s = x["itemName"].lower(); z = PA.get(s) or PA.get(re.sub(" blueprint$", "", s))
            rl[k].append([*z, q] if z else [x["itemName"], q])
            if z:
                c = (FR, WE)[z[0]][z[1]]["c"][z[2]]
                if not c[3] or c[3][0] != "r": c[3] = ["r", []]
                c[3][1].append([k, q])
    assert len(rl) > 700
    MO, vu = [], set()
    # un même mod existe en version débutant et complète : on garde la complète
    for x in sorted(mf, key=lambda x: -(x.get("fusionLimit") or 0)):
        n = net(x.get("name")); e = me.get(x["uniqueName"]) or x; cle = (net(e.get("name")), x.get("type"), x.get("compatName"))
        if not n or cle in vu or re.search("/(Beginner|Intermediate)/", x["uniqueName"]) or not x.get("levelStats") or re.search("Riven|Focus|Transmutation|Tektolyst|Posture", x.get("type") or ""): continue
        vu.add(cle); MO.append({"id": ID(x), "n": n, "en": net(e.get("name")), "i": x.get("imageName") or "", "ty": (x.get("type") or "").replace(" Mod", ""), "k": x.get("compatName") or "", "po": x.get("polarity") or "", "ra": x.get("rarity") or "", "l": [x.get("baseDrain") or 0, x.get("fusionLimit") or 0], "st": [net(s) for s in x["levelStats"][-1].get("stats", [])], "dr": (drops(x.get("drops")) or [0, 0])[1]})
    assert len(FR) > 100 and len(WE) > 450 and len(MO) > 900, f"données incomplètes {len(FR)} {len(WE)} {len(MO)}"
    T = lambda L: {ID(x): [net(x.get("description")), net(x.get("passiveDescription"))] + [net(a.get("description")) for a in x.get("abilities") or []] for x in L if x.get("name")}
    json.dump({"f": T(fe.values()), "w": {ID(x): net(x.get("description")) for x in we.values()}}, open(os.path.join(C, "jeux_waen.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    iso = lambda s: int(__import__("datetime").datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() * 1000)
    return {"fr": noms(), "f": FR, "w": WE, "m": MO, "T": {"f": T(ff), "w": {ID(x): net(x.get("description")) for x in wf_ if x.get("name")}}, "rd": rd, "rl": rl, "live": live, "base": int(time.time() * 1000),
        "cy": {"va": [iso(wo["vallisCycle"]["expiry"]), 1 if wo["vallisCycle"]["isWarm"] else 0], "za": [iso(wo["zarimanCycle"]["expiry"]), 1 if wo["zarimanCycle"]["state"] == "corpus" else 0], "du": [iso(wo["duviriCycle"]["expiry"]), wo["duviriCycle"]["state"]], "ce": [iso(wo["cetusCycle"]["expiry"]), 1 if wo["cetusCycle"]["isDay"] else 0], "ea": [iso(wo["earthCycle"]["expiry"]), 1 if wo["earthCycle"]["isDay"] else 0]}}

# ---------------- Genshin Impact (genshin-db, MIT ; codes hoyo-codes.seria.moe ; calendrier api.ennead.cc) ----------------
def genshin():
    import gzip
    old = ancien("gi"); p = os.path.join(C, "jeux_gien.json"); frais = old.get("c") and time.time() * 1000 - (old.get("base") or 0) < 24 * 36e5 and os.path.exists(p)
    def direct(nom):
        r = {}
        try: a = [[x["code"].strip(), x.get("rewards") or "", 1] for x in js("https://hoyo-codes.seria.moe/codes?game=genshin")["codes"] if x.get("status") == "OK"]
        except Exception: a = []
        try: b = {x["code"].strip(): "; ".join(x.get("rewards") or []) for x in js("https://api.ennead.cc/mihoyo/genshin/codes")["active"]}
        except Exception: b = {}
        for x in a:
            if x[0] in b: x[2] = 2; x[1] = x[1] or b[x[0]]
        vus = {x[0] for x in a}; a += [[k, v, 1] for k, v in b.items() if k not in vus]
        lots = lambda s: [[m[1].strip(), int(m[2])] if (m := re.match(r"(.+?)\s*[*×x]\s*(\d+)$", z.strip())) else [z.strip(), 1] for z in s.split(";") if z.strip()]
        if a: r["co"] = [[c, [[nom.get(n.lower(), n), n, q] for n, q in lots(s)], k] for c, s, k in a if re.fullmatch(r"[A-Za-z0-9]{6,30}", c)]
        try:
            f, e = (js("https://api.ennead.cc/mihoyo/genshin/calendar?lang=" + l) for l in ("fr-fr", "en-us")); en = {(k, x.get("id"), x["start_time"]): x["name"] for k in ("events", "challenges") for x in e.get(k, [])}
            r["ev"] = [[x["name"], en.get((k, x.get("id"), x["start_time"]), x["name"]), x["start_time"] * 1000, x["end_time"] * 1000, 1 if k == "challenges" else 0] for k in ("events", "challenges") for x in f.get(k, []) if x.get("start_time") and x.get("end_time")]
            r["ba"] = [[x.get("version") or "", [[z["id"], z["name"], z["rarity"]] for z in x.get("characters") or []], [[z["id"], z["name"], z["rarity"]] for z in x.get("weapons") or []], x["start_time"] * 1000, x["end_time"] * 1000] for x in f.get("banners", []) if x.get("start_time")]
        except Exception as x:
            if "-v" in sys.argv: print("calendrier :", repr(x)[:120])
        r["t"] = int(time.time() * 1000); return r
    if frais:
        nw = direct(old.get("nom") or {}); old["live"] = {**(old.get("live") or {}), **nw}; old.pop("at", None); return old
    D_ = "https://raw.githubusercontent.com/theBowja/genshin-db-dist/main/data/gzips/"; K = "characters talents constellations weapons artifacts materials foods enemies".split()
    def lit(a): return json.loads(gzip.decompress(brut(D_ + a[0] + "-" + a[1] + ".min.json.gzip")))
    with ThreadPoolExecutor(6) as ex: R = dict(zip([(l, k) for l in ("french", "english") for k in K], ex.map(lit, [(l, k) for l in ("french", "english") for k in K])))
    F = {k: R["french", k]["data"]["French"][k] for k in K}; E = {k: R["english", k]["data"]["English"][k] for k in K}; IM = {k: R["french", k]["image"].get(k, {}) for k in K}; ST = {k: R["french", k]["stats"].get(k, {}) for k in ("characters", "talents", "weapons")}; CU = {k: R["french", k]["curve"][k] for k in ("characters", "weapons")}; VE = R["french", "characters"]["version"]["characters"]
    def net(s):
        s = re.sub(r"\{M#([^}]*)\}\{F#[^}]*\}|\{F#[^}]*\}\{M#([^}]*)\}", lambda m: m[1] or m[2] or "", s or ""); s = s.replace("{NON_BREAK_SPACE}", " ").replace("\\n", "\n")
        return re.sub(r"[ \t]+", " ", re.sub(r"<[^>]*>|\{/?[A-Z_]+[^}]*\}", "", s)).lstrip("#").strip()
    EL = ["ELEMENT_PYRO", "ELEMENT_HYDRO", "ELEMENT_ANEMO", "ELEMENT_ELECTRO", "ELEMENT_DENDRO", "ELEMENT_CRYO", "ELEMENT_GEO"]; WT = ["WEAPON_SWORD_ONE_HAND", "WEAPON_CLAYMORE", "WEAPON_POLE", "WEAPON_BOW", "WEAPON_CATALYST"]
    cost = lambda co, n0, n1, pre: [[[x["id"], x["count"]] for x in co.get(pre + str(i), [])] for i in range(n0, n1)]
    used = set(); T = {"f": {}, "e": {}}; ch = []
    def textes(G, k, kt):
        x, t, c = G["characters"][k], G["talents"][kt], G["constellations"][kt]; o = lambda z: [net(z["name"]), net(z.get("description"))]
        cb = [z for z in ("combat1", "combat2", "combatsp", "combat3") if t.get(z)]
        return {"n": net(x["name"]), "ti": net(x.get("title")), "d": net(x.get("description")), "s": x.get("substatText") or "", "rg": x.get("region") or x.get("affiliation") or "", "b": x.get("birthday") or "", "t": [o(t[z]) + [[net(l) if "{param" not in l else re.sub(r"\{NON_BREAK_SPACE\}", " ", re.sub(r"\{/?(LINK|F|M)[^}]*\}|<[^>]*>", "", l)) for l in (t[z].get("attributes") or {}).get("labels", [])]] for z in cb], "p": [o(t[z]) for z in ("passive1", "passive2", "passive3", "passive4") if t.get(z)], "k": [o(c["c" + str(i)]) for i in range(1, 7) if c.get("c" + str(i))]}
    TE = {"geo": 6, "electro": 3, "anemo": 2, "dendro": 4, "hydro": 1, "pyro": 0, "cryo": 5}
    for kt in F["talents"]:
        k, el = kt, None
        if kt not in F["characters"]:
            m = re.search(r"(geo|electro|anemo|dendro|hydro|pyro|cryo)$", re.sub(r"[^a-z]", "", E["talents"].get(kt, {}).get("name", "").lower())); k = "lumine"
            if not m or k not in F["characters"]: continue
            el = TE[m[1]]
        if k not in E["characters"] or kt not in F["constellations"] or kt not in E["talents"]: continue
        x, t, s = F["characters"][k], F["talents"][kt], ST["characters"].get(k); im, ti, ci = IM["characters"].get(k, {}), IM["talents"].get(kt, {}), IM["constellations"].get(kt, {}); id_ = str(x["id"]) + ("-" + str(el) if el is not None else "")
        if not s or (el is None and x["elementType"] not in EL): continue
        cu, pr = CU["characters"]["90"], s["promotion"][-1]; b90 = [round(s["base"][q] * cu[s["curve"][q]] + pr[q]) for q in ("hp", "attack", "defense")] + [round(pr.get("specialized") or 0, 4)]
        cb = [z for z in ("combat1", "combat2", "combatsp", "combat3") if t.get(z)]
        pm = [[[round(v, 4) for v in L[:13]] for L in (((ST["talents"].get(kt) or {}).get(z) or {}).get("param" + str(i)) or [] for i in range(1, 1 + max([int(q) for q in re.findall(r"param(\d+)", " ".join((t[z].get("attributes") or {}).get("labels", [])))] or [0])))] for z in cb]
        ca, ct = cost(x["costs"], 1, 7, "ascend"), cost(t.get("costs") or {}, 2, 11, "lvl"); used |= {i for L in ca + ct for i, _ in L}
        ch.append({"id": id_, "i": im.get("filename_icon", ""), "e": el if el is not None else EL.index(x["elementType"]), "w": WT.index(x["weaponType"]), "r": x["rarity"], "v": VE.get(k, ""), "s": b90, "sp": x.get("substatType") or "", "ca": ca, "ct": ct, "ti": [ti.get("filename_" + z, "") for z in cb], "pi": [ti.get("filename_" + z, "") for z in ("passive1", "passive2", "passive3", "passive4") if t.get(z)], "ki": [ci.get("filename_c" + str(i), "") for i in range(1, 7)], "pm": pm})
        for a, G in (("f", F), ("e", E)):
            z = textes(G, k, kt)
            if el is not None: z["n"] = net(G["talents"][kt]["name"])
            T[a].setdefault("c", {})[id_] = z
    we = []
    for k, x in F["weapons"].items():
        s = ST["weapons"].get(k)
        if not s or not x.get("costs") or k not in E["weapons"]: continue
        n = s["promotion"][-1]["maxlevel"]; cu = CU["weapons"][str(n)]; ca = cost(x["costs"], 1, 7, "ascend"); ca = [L for L in ca if L]; used |= {i for L in ca for i, _ in L}; q = (s["base"].get("specialized") or 0) * cu.get(s["curve"].get("specialized"), 0)
        we.append({"id": x["id"], "i": IM["weapons"].get(k, {}).get("filename_icon", ""), "w": WT.index(x["weaponType"]), "r": x["rarity"], "s": [n, round(s["base"]["attack"] * cu[s["curve"]["attack"]] + s["promotion"][-1]["attack"]), round(q, 4)], "sp": x.get("mainStatType") or "", "ca": ca})
        for a, G in (("f", F), ("e", E)):
            z = G["weapons"][k]; T[a].setdefault("w", {})[x["id"]] = [net(z["name"]), net(z.get("effectName")), net((z.get("r1") or {}).get("description")), net((z.get("r5") or {}).get("description")), z.get("mainStatText") or "", net(z.get("description"))]
    PI = ("flower", "plume", "sands", "goblet", "circlet"); ar = []
    for k, x in F["artifacts"].items():
        if k not in E["artifacts"]: continue
        im = IM["artifacts"].get(k, {}); ar.append({"id": x["id"], "r": max(x["rarityList"]), "i": [im.get("filename_" + q, "") for q in PI]})
        for a, G in (("f", F), ("e", E)): z = G["artifacts"][k]; T[a].setdefault("a", {})[x["id"]] = [net(z["name"]), net(z.get("effect1Pc") or z.get("effect2Pc")), net(z.get("effect4Pc")), [net((z.get(q) or {}).get("name")) for q in PI], 1 if z.get("effect1Pc") else 2]
    fo = []
    for k, x in F["foods"].items():
        if k not in E["foods"] or not x.get("ingredients"): continue
        used |= {i["id"] for i in x["ingredients"]}; fo.append({"id": x["id"], "i": IM["foods"].get(k, {}).get("filename_icon", ""), "r": x["rarity"], "g": [[i["id"], i["count"]] for i in x["ingredients"]]})
        for a, G in (("f", F), ("e", E)): z = G["foods"][k]; T[a].setdefault("o", {})[x["id"]] = [net(z["name"]), net(z.get("effect")), z.get("filterText") or ""]
    MI = {x["id"]: k for k, x in F["materials"].items()}; en = []; vus = set()
    for k, x in F["enemies"].items():
        if k not in E["enemies"] or x["id"] in vus or not x.get("name"): continue
        dr = [i["id"] for i in x.get("rewardPreview") or [] if i["id"] in MI and i["id"] not in (102, 105, 202)]; vus.add(x["id"]); used |= set(dr)
        en.append({"id": x["id"], "i": IM["enemies"].get(k, {}).get("filename_icon", ""), "k": {"COMMON": 0, "ELITE": 1, "BOSS": 2}.get(x.get("enemyType"), 0), "g": dr})
        for a, G in (("f", F), ("e", E)): z = G["enemies"][k]; T[a].setdefault("n", {})[x["id"]] = [net(z["name"]), z.get("categoryText") or ""]
    J = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]; ma = {}
    for i in used:
        k = MI.get(i)
        if not k or k not in E["materials"]: continue
        x = F["materials"][k]; ma[i] = [IM["materials"].get(k, {}).get("filename_icon", "UI_ItemIcon_" + str(i)), x.get("rarity") or 1, [J.index(d) for d in x.get("daysOfWeek") or []], x.get("sortRank") or 0]
        for a, G in (("f", F), ("e", E)): z = G["materials"][k]; T[a].setdefault("m", {})[i] = [net(z["name"]), z.get("typeText") or "", net(z.get("dropDomainName")), [net(q) for q in z.get("sources") or [] if "{0}" not in q][:4]]
    man = [i for i in used if i not in ma]; assert len(ch) > 120 and len(we) > 200 and len(ar) > 50 and len(ma) > 450 and len(man) < 10, f"incomplet {len(ch)} {len(we)} {len(ar)} {len(ma)} {man[:9]}"
    nom = {net(E[g][k]["name"]).lower(): net(x["name"]) for g in ("foods", "materials") for k, x in F[g].items() if k in E[g]}; nom["primogem"] = "Primo-gemmes"
    lv = direct(nom); util = {n.lower() for _, L, _ in lv.get("co", []) for _, n, _ in L}
    json.dump(T["e"], open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return {"c": ch, "w": we, "a": ar, "o": fo, "n": en, "m": ma, "T": T["f"], "live": {**(old.get("live") or {}), **lv}, "nom": {k: v for k, v in nom.items() if k in util or k in ("mora", "primogem", "hero's wit", "adventurer's experience", "mystic enhancement ore", "fine enhancement ore", "enhancement ore", "wanderer's advice")}, "base": int(time.time() * 1000)}

def rail():
    old = ancien("sr"); p = os.path.join(C, "jeux_sren.json"); frais = old.get("c") and time.time() * 1000 - (old.get("base") or 0) < 24 * 36e5 and os.path.exists(p)
    net_ = lambda s: re.sub(r"\s+", " ", s.replace("\\n", " ")).strip()
    MOTS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten".split())}
    def direct(nom):
        r = {}
        try: a = {x["code"].strip(): x.get("rewards") or "" for x in js("https://hoyo-codes.seria.moe/codes?game=hkrpg")["codes"] if x.get("status") == "OK"}
        except Exception: a = {}
        try: b = {x["code"].strip(): "; ".join(x.get("rewards") or []) for x in js("https://api.ennead.cc/mihoyo/starrail/codes")["active"]}
        except Exception: b = {}
        def lots(s):
            o = []
            for z in re.split(r"\s*;\s*|,\s+and\s+|,\s+|\s+and\s+", s.replace("’", "'").strip()):
                m = re.match(r"(.+?)\s*[x×*]\s*([\d,]+)$", z); q = None; n = z.strip()
                if m: n, q = m[1].strip(), int(m[2].replace(",", ""))
                elif (m := re.match(r"([\d,]+)(k?)\s+(.+)$", n)): n, q = m[3], int(m[1].replace(",", "")) * (1000 if m[2] else 1)
                elif (m := re.match(r"(\w+)\s+(.+)$", n)) and m[1].lower() in MOTS: n, q = m[2], MOTS[m[1].lower()]
                if not n or n.lower() == "free items": continue
                k = next((k for k in (n.lower(), n.lower().rstrip("s"), n.lower().replace("guides", "guide")) if k in nom), None); o.append([nom[k][0] if k else n, nom[k][1] if k else n, q])
            return o
        if a or b: r["co"] = [[c, lots(b.get(c) or "") or lots(a.get(c) or ""), (c in a) + (c in b)] for c in dict.fromkeys([*a, *b]) if re.fullmatch(r"[A-Za-z0-9]{6,30}", c)]
        try:
            f, e = (js("https://api.ennead.cc/mihoyo/starrail/calendar?lang=" + l) for l in ("fr", "en")); en = {(k, x.get("id"), x["start_time"]): x["name"] for k in ("events", "challenges") for x in e.get(k, [])}
            r["ev"] = [[net_(x["name"]), net_(en.get((k, x.get("id"), x["start_time"])) or x["name"]), x["start_time"] * 1000, x["end_time"] * 1000, 1 if k == "challenges" else 0] for k in ("events", "challenges") for x in f.get(k, []) if x.get("name") and x.get("start_time") and x.get("end_time")]
            L = lambda z: [[str(q["id"]), q["name"], int(q["rarity"])] for q in z or []]
            r["ba"] = [[x.get("version") or "", L(x.get("characters")), L(x.get("light_cones")), x["start_time"] * 1000, x["end_time"] * 1000] for x in f.get("banners", []) if x.get("start_time")]
        except Exception as x:
            if "-v" in sys.argv: print("calendrier :", repr(x)[:120])
        r["t"] = int(time.time() * 1000); return r
    if frais:
        nw = direct(old.get("nom") or {}); old["live"] = {**(old.get("live") or {}), **nw}; old.pop("at", None); return old
    B_ = "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/index_min/"; K = "characters character_ranks character_skills character_skill_trees character_promotions light_cones light_cone_ranks light_cone_promotions relic_sets items paths elements properties relic_main_affixes relic_sub_affixes achievements".split()
    with ThreadPoolExecutor(6) as ex: R = dict(zip([(l, k) for l in ("fr", "en") for k in K], ex.map(lambda a: json.loads(brut(B_ + a[0] + "/" + a[1] + ".json")), [(l, k) for l in ("fr", "en") for k in K])))
    F = {k: R["fr", k] for k in K}; E = {k: R["en", k] for k in K}; ver = json.loads(brut("https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/info.json"))["version"]
    YA = js("https://sr.yatta.moe/api/v2/en/avatar")["data"]["items"]; YR = {str(x["id"]): x["icon"] for x in js("https://sr.yatta.moe/api/v2/en/relic")["data"]["items"].values()}
    def net(s):
        s = re.sub(r"\{M#([^}]*)\}\{F#[^}]*\}|\{F#[^}]*\}\{M#([^}]*)\}", lambda m: m[1] or m[2] or "", s or "")
        return re.sub(r"[ \t]+", " ", re.sub(r"<[^>]*>|\{[^}]*\}", "", s.replace("\\n", "\n"))).strip()
    def met(s, pr, a):  # met les valeurs fixes dans le texte
        def g(m):
            i = int(m[1]) - 1
            if i >= len(pr): return "?"
            v = f"{pr[i] * (100 if m[3] else 1):.2f}".rstrip("0").rstrip("."); return (v.replace(".", ",") if a == "f" else v) + (m[3] or "")
        return net(re.sub(r"#(\d+)\[(i|f\d)\](%?)", g, s or ""))
    # présentation et faction : fiche de chaque personnage, la copie précédente sert si une fiche ne répond pas
    try: oe_ = json.load(open(p, encoding="utf-8"))
    except Exception: oe_ = {}
    def fiche(a):
        l, i = a; av = ((((old.get("T") if l == "fr" else oe_) or {}).get("c") or {}).get(i) or {})
        for _ in range(2):
            try: f = js(f"https://sr.yatta.moe/api/v2/{l}/avatar/{i}")["data"].get("fetter") or {}; return f.get("description") or av.get("d") or "", f.get("faction") or av.get("g") or ""
            except Exception: pass
        return av.get("d") or "", av.get("g") or ""
    qf = [(l, i) for l in ("fr", "en") for i in F["characters"]]
    with ThreadPoolExecutor(8) as ex: FI = dict(zip(qf, ex.map(fiche, qf)))
    cost = lambda L: [[int(m["id"]), m["num"]] for m in L]
    def cols(pm): return [c[0] if len(set(c)) == 1 else list(c) for c in ([round(x, 5) for x in c] for c in zip(*pm))] if pm else []
    PA, EL = list(F["paths"]), list(F["elements"]); TY = {"Normal": 0, "BPSkill": 1, "Ultra": 2, "Talent": 3, "Maze": 4, "ElationDamage": 5, "MemospriteSkill": 6, "MemospriteTalent": 7, "Assist": 8}
    T = {"f": {}, "e": {}}; used = set(); ch = []; noms = {}
    for i, x in F["characters"].items():
        y = E["characters"].get(i); pio = "NICKNAME" in x["name"]
        if not y or not x["skills"] or (pio and int(i) % 2 == 0): continue
        a2 = [s for s in x["skills"] if s == "1" + s[1:] and len(s) == 7 and s[1:].startswith(i)]; st = [t for t in x["skill_trees"] if len(t) == 8 and t[1:].startswith(i)]; am = bool(a2 and st)
        sk = a2 if am else x["skills"]; tr = st if am else x["skill_trees"]; rk = ["1" + r for r in x["ranks"]] if am and all("1" + r in F["character_ranks"] for r in x["ranks"]) else x["ranks"]
        SK = [s for s in sk if s in F["character_skills"] and s in E["character_skills"] and F["character_skills"][s]["type"] in TY and F["character_skills"][s]["desc"]]
        TR = [F["character_skill_trees"][t] for t in tr]; lv = [t for t in TR if t["max_level"] > 1]; un = [t for t in TR if t["max_level"] == 1]
        ct = [[TY[F["character_skills"][t["level_up_skills"][0]["id"]]["type"]], [cost(l["materials"]) for l in t["levels"]][1:]] for t in lv if t["level_up_skills"] and t["level_up_skills"][0]["id"] in F["character_skills"]]
        ct = [c for c in ct if any(c[1])]
        cx = {}
        for t in un:
            for m, n in cost(t["levels"][0]["materials"]) if t["levels"] else []: cx[m] = cx.get(m, 0) + n
        bo = {}
        for t in un:
            for q in (t["levels"][0]["properties"] if t["levels"] else []): bo[q["type"]] = round(bo.get(q["type"], 0) + q["value"], 5)
        pr = F["character_promotions"][i]; z = pr["values"][6]; s = [round(z[q]["base"] + 79 * z[q]["step"]) for q in ("hp", "atk", "def", "spd")]; ca = [cost(m) for m in pr["materials"][:6]]
        used |= {m for L in ca for m, _ in L} | {m for c in ct for L in c[1] for m, _ in L} | set(cx); ma = [t for t in un if t["desc"]]
        ch.append({"id": i, "p": PA.index(x["path"]), "e": EL.index(x["element"]), "r": x["rarity"], "v": (YA.get(i) or {}).get("release") or 0, "s": s, "n": x.get("max_sp") or 0, "ca": ca, "ct": ct, "cx": [[m, n] for m, n in cx.items()], "b": [[q, v] for q, v in bo.items()], "k": [[F["character_skills"][q]["icon"][11:-4], TY[F["character_skills"][q]["type"]], F["character_skills"][q]["max_level"], cols(F["character_skills"][q]["params"])] for q in SK], "mi": [t["icon"][5:-4] for t in ma], "ri": [F["character_ranks"][r]["icon"][11:-4] for r in rk], **({"am": 1} if am else {})})
        for a, G, pn in (("f", F, "Pionnier"), ("e", E, "Trailblazer")):
            g = G["characters"][i]; n = net(g["name"]) if not pio else pn + " · " + G["paths"][x["path"]]["name"]
            if (a, n) in noms: n += " · " + G["paths"][x["path"]]["name"]
            noms[a, n] = 1; S_ = G["character_skills"]
            T[a].setdefault("c", {})[i] = {"n": n, "d": net(FI["fr" if a == "f" else "en", i][0]), "g": net(FI["fr" if a == "f" else "en", i][1]), "k": [[net(S_[q]["name"]), net(S_[q]["type_text"]), net(S_[q]["effect_text"]), net(S_[q]["desc"])] for q in SK], "m": [[net(G["character_skill_trees"][t["id"]]["name"]), met(G["character_skill_trees"][t["id"]]["desc"], (t["params"] or [[]])[0], a)] for t in ma], "r": [[net(G["character_ranks"][r]["name"]), net(G["character_ranks"][r]["desc"])] for r in rk]}
    lc = []
    for i, x in F["light_cones"].items():
        if i not in E["light_cones"] or i not in F["light_cone_ranks"]: continue
        pr = F["light_cone_promotions"][i]; z = pr["values"][6]; ca = [cost(m) for m in pr["materials"][:6]]; used |= {m for L in ca for m, _ in L}
        lc.append({"id": i, "p": PA.index(x["path"]), "r": x["rarity"], "s": [round(z[q]["base"] + 79 * z[q]["step"]) for q in ("hp", "atk", "def")], "ca": ca, "pm": cols(F["light_cone_ranks"][i]["params"])})
        for a, G in (("f", F), ("e", E)): T[a].setdefault("l", {})[i] = [net(G["light_cones"][i]["name"]), net(G["light_cone_ranks"][i]["skill"]), net(G["light_cone_ranks"][i]["desc"])]
    re_ = []
    for i, x in F["relic_sets"].items():
        if i not in E["relic_sets"]: continue
        re_.append({"id": i, "i": YR.get(i, ""), "o": 1 if len(x["desc"]) == 1 else 0})
        for a, G in (("f", F), ("e", E)): T[a].setdefault("r", {})[i] = [net(G["relic_sets"][i]["name"])] + [net(q) for q in G["relic_sets"][i]["desc"]]
    ma = {}
    for m in used:
        x = F["items"][str(m)]; ma[m] = [x["rarity"], ["Virtual", "AvatarRank", "WeeklyMonsterDrop", "TracePath", "CommonMonsterDrop"].index(x["sub_type"])]
        for a, G in (("f", F), ("e", E)): q = G["items"][str(m)]; T[a].setdefault("m", {})[str(m)] = [net(q["name"]), [net(w) for w in q.get("come_from") or []][:5]]
    su = []
    for i, x in F["achievements"].items():
        if i not in E["achievements"] or not x["title"]: continue
        su.append([int(i), int(x["series_id"]), 1 if x["hide"] else 0])
        for a, G in (("f", F), ("e", E)): q = G["achievements"][i]; T[a].setdefault("h", {})[i] = [net(q["title"]), net(q["desc"]) + (" " + net(q["hide_desc"]) if q.get("hide_desc") else "")]
    # valeurs des reliques 5 étoiles : statistique principale au niveau 15 et tirages secondaires
    pc = {"1": "51", "2": "52", "3": "53", "4": "54", "5": "55", "6": "56"}; mp = [[[v["property"], round(v["base"] + 15 * v["step"], 5)] for v in F["relic_main_affixes"][g]["affixes"].values()] for g in pc.values()]
    sb = [[v["property"], round(v["base"], 6), round(v["step"], 6), v["step_num"]] for v in F["relic_sub_affixes"]["5"]["affixes"].values()]
    pro = {v["type"]: v["percent"] for v in F["properties"].values()}; vus = {q for L in mp for q, _ in L} | {q[0] for q in sb} | {q for c in ch for q, _ in c["b"]}
    for a, G in (("f", F), ("e", E)): T[a]["p"] = {v["type"]: net(v["name"]) for v in G["properties"].values() if v["type"] in vus}; T[a]["pa"] = [net(v["name"]) for v in G["paths"].values()]; T[a]["el"] = [net(v["name"]) for v in G["elements"].values()]
    assert len(ch) > 85 and len(lc) > 160 and len(re_) > 55 and len(ma) > 120 and len(su) > 1800 and len(sb) == 12, f"incomplet {len(ch)} {len(lc)} {len(re_)} {len(ma)} {len(su)}"
    nom = {net(E["items"][k]["name"]).lower(): [net(x["name"]), net(E["items"][k]["name"])] for k, x in reversed(list(F["items"].items())) if k in E["items"] and x["name"]}
    lv_ = direct(nom); util = {e.lower() for _, L, _ in lv_.get("co", []) for _, e, _ in L} | {"stellar jade", "credit", "credits", "traveler's guide", "adventure log", "refined aether", "condensed aether", "lost gold fragment", "fuel", "bottled soda", "star rail pass", "star rail special pass"}
    json.dump(T["e"], open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return {"ver": ver, "c": ch, "l": lc, "r": re_, "m": ma, "h": su, "mp": mp, "sb": sb, "pc": [k for k, v in pro.items() if v and k in vus], "pi": [v["icon"][5:-4] for v in F["paths"].values()], "ei": [v["icon"][5:-4] for v in F["elements"].values()], "ec": [v["color"] for v in F["elements"].values()], "T": T["f"], "live": {**(old.get("live") or {}), **lv_}, "nom": {k: v for k, v in nom.items() if k in util}, "base": int(time.time() * 1000)}

# ---------------- Teamfight Tactics : set en cours (noms, coûts et images Riot ; valeurs des fichiers du jeu publiées par MetaTFT) ----------------
TT_I = {"ad": "ad", "ap": "ap", "health": "hp", "armor": "ar", "mr": "mr", "as": "as", "critchance": "cc", "critdmg": "cd", "critdamage": "cd", "manaregen": "ma", "mana": "ma", "damageamp": "am", "omnivamp": "om", "dura": "du", "durability": "du", "coin": "po", "star": "st", "3star": "s3"}
def tt_txt(s, cv, av, en, et=False):
    """texte du jeu -> texte simple : ⟦valeur⟧ et {icône} ; et = valeurs par niveau d'étoile"""
    if not s: return ""
    def ico(x): return "".join("{" + TT_I[k] + "}" for k in (y.strip().lower().split(".")[-1] for y in (x or "").split(",")) if k in TT_I)
    def nb(v, f):
        f = (f or "").lower(); pc = ""
        if f in ("percent", "p"): v *= 100; pc = "%"
        elif f in ("percentminusone", "minus1"): v = (v - 1) * 100; pc = "%"
        elif f == "invertedpercent": v = (1 - v) * 100; pc = "%"
        t = f"{round(v, 2):g}" if abs(v) < 1e5 else str(round(v)); return (t if en else t.replace(".", ",")), pc
    def val(L, f):
        r = [nb(v, f) for v in L]; t = [x[0] for x in r]
        if len(set(t)) == 1: t = t[:1]
        return "⟦" + "/".join(t) + (r[0][1] if en or not r[0][1] else " %") + "⟧"
    def col(K, c):  # une colonne absente garde la valeur de la précédente
        P_ = [k for k in K if k <= c]; return K[max(P_)] if P_ else K[min(K)]
    def balise(m):
        g = lambda n: (re.search(n + r'\s*=\s*"([^"]*)"', m, re.I) or [0, None])[1]
        if m.startswith("<TFTCurveTable"):
            K = {a: b for a, b in (cv or {}).get(g("row") or "", [])}
            if not K: return "\x00"
            c = g("column")
            if et and not c: L = [col(K, i) for i in (1, 2, 3)]
            else:
                c = int(float(c or 1))
                if c not in K and col(K, c) == 0 and any(K.values()): return "\x00"  # colonne réellement absente du fichier
                L = [col(K, c)]
            return val(L, g("format")) + ico(g("icon"))
        if m.startswith("<TFTAttribute"):
            L = (av or {}).get(g("attributeID") or ""); return (val(L[:3], g("format")) + ico(g("icon"))) if L and None not in L[:3] else "\x00"
        if m.startswith("<img"): return ico(g("id"))
        return ""
    out, pile = [], []
    for t in re.split(r"(<[^<>]*>)", s):
        if t.startswith("</"): pile and pile.pop()
        elif t.startswith("<") and t.endswith(">") and len(t) > 2:
            if not t.endswith("/>") and not t.startswith(("<img", "<br")): pile.append('inactiveStyle="hide"' in t or 'activeStyle="hide"' in t); continue
            if not any(pile): out.append("\n" if t.startswith("<br") else balise(t))
        elif not any(pile): out.append(t)
    x = "".join(out).replace("\r", "").replace("\xa0", " ").replace("\u202f", " "); x = re.sub(r"\{(?!\w\w\})[^{}]*\}", "\x00", x); x = re.sub(r"\(\s*\x00\s*/[^()]*\)|\([^()\n]*: *\x00[^()\n]*\)", "", x)
    x = "\n".join(l for l in x.split("\n") if not ("\x00" in l and (len(re.sub(r"\{\w+\}|⟦[^⟧]*⟧", "", l)) < 70)))
    x = re.sub(r"[ \t]+", " ", re.sub(r"\.\s*\x00+(?=\n|$)", ".", x).replace("\x00", "X")); return re.sub(r"\n{3,}", "\n\n", re.sub(r" *\n *", "\n", x)).strip()

def tft():
    V = js("https://ddragon.leagueoflegends.com/api/versions.json")[0]; R = f"https://ddragon.leagueoflegends.com/cdn/{V}/data/fr_FR/tft-"
    with ThreadPoolExecutor(4) as ex: ch, it, au, tr = [x["data"] for x in ex.map(lambda k: js(R + k + ".json"), ["champion", "item", "augments", "trait"])]
    st = max(int(m) for k in tr for m in re.findall(r"(\d{2})(?:_|$)", k)) if tr else 0
    M = "https://data.metatft.com/lookups/TFTSet%d_latest_%s.json"
    with ThreadPoolExecutor(2) as ex: F, E = ex.map(lambda l: json.loads(brut(M % (st, l))), ["fr_fr", "en_us"])
    UF = {u["apiName"]: u for u in F["units"]}; UE = {u["apiName"]: u for u in E["units"]}
    assert set(ch) <= set(UF) and len(ch) > 55, "champions Riot absents : " + ", ".join(k for k in ch if k not in UF)[:100]
    assert not [k for k in ch if ch[k]["cost"] != UF[k]["cost"]], "coûts différents de Riot"
    im = lambda d, k: d[k]["image"]["full"] if k in d else ""
    TR = [t for t in F["traits"] if t["units"]]; ti = {t["apiName"]: i for i, t in enumerate(TR)}; te = {t["apiName"]: t for t in E["traits"]}; Tf, Te = {}, {}
    ro = sorted({UF[k]["role"] for k in ch if UF[k].get("role")}); c = []
    def comp(a, en):
        cv, av = a.get("curveValues") or a.get("_cv"), a.get("attributeValues"); return [a["name"] or "", tt_txt(a["desc"], cv, av, en, 1), [x for x in (tt_txt(f["desc"], cv, av, en, 1) for f in a.get("footer") or [] if f.get("show")) if "⟦" in x]]
    def unite(u, en):
        a = dict(u["ability"]); a["_cv"] = u.get("curveValues"); a.setdefault("curveValues", None)
        if not a.get("attributeValues"): a["attributeValues"] = u.get("attributeValues")
        L = (u.get("unlock") or {}).get("conditions") or []; k = "en_description" if en else "description"
        return [u["name"], *comp(a, en), " / ".join(tt_txt(x.get(k) or x.get("description"), x.get("curveValues"), None, en) for x in L)]
    for k in ch:
        u = UF[k]; s = u["stats"]; v = u.get("variantTraitApiNames") or []
        c.append({"id": k, "co": u["cost"], "p": u.get("poolCount") or 0, "t": [ti[x] for x in u["traitApiNames"] if x in ti], "r": ro.index(u["role"]) if u.get("role") else -1, "s": [s.get("hp"), s.get("damage"), s.get("attackSpeed"), s.get("range"), s.get("armor"), s.get("magicResist"), s.get("initialMana"), s.get("mana")], "lv": (u.get("unlock") or {}).get("levelRequired") or 0, "im": im(ch, k), "ic": ch[k]["image"].get("icon") or ""})
        Tf[k] = unite(u, 0); Te[k] = unite(UE[k], 1)
    t, tf, tn = [], {}, {}
    for x in TR:
        y = te[x["apiName"]]; ef = [e for e in x["effects"] if e["minUnits"]]
        t.append({"id": x["apiName"], "u": 1 if x["type"] == "unique" else 0, "e": [[e["minUnits"], e["style"]] for e in ef], "im": im(tr, x["apiName"])})
        for T, z, en in ((tf, x, 0), (tn, y, 1)):
            q = z.get("curveValues"); T[x["apiName"]] = [z["name"], tt_txt(z["desc"], q, z.get("attributeValues"), en), [re.sub(r"^\(?⟦?\d+⟧?(?:\{st\})?\)\s*|(?<=\n)\(?\d+\)\s*", "", tt_txt(e.get("desc"), q, None, en)) for e in z["effects"] if e["minUnits"]], tt_txt(z.get("postTierDesc"), q, None, en)]
    CO = [i for i in F["items"] if "_Component_" in i["apiName"]]; ci = {i["apiName"]: n for n, i in enumerate(CO)}; ie = E["items"]; I, If, Ie = [], {}, {}
    def cat(i):
        g = " ".join(i["tags"] or [])
        return "c" if i["apiName"] in ci else "e" if "_Emblem" in i["icon"] else "r" if "Radiant" in g else "a" if "Artifact" in g else "s" if len(i["composition"]) == 2 else "x" if "Consumable" not in g else ""
    en_ = {(i["icon"], tuple(i["composition"])): i for i in ie}
    for i in CO + [i for i in F["items"] if i["apiName"] not in ci]:
        k = i["apiName"] if i["apiName"] in it else "DA_" + i["icon"][2:]; g = cat(i)
        if not g or k not in it or k in If: continue
        j = en_[(i["icon"], tuple(i["composition"]))]; I.append({"id": k, "k": g, "c": sorted(ci[x] for x in i["composition"]) if len(i["composition"]) == 2 else [], "im": im(it, k), "un": 1 if i["unique"] else 0, "t": ti.get((i["associatedTraits"] or [""])[0], -1) if g == "e" else -1})
        for T, z, en in ((If, i, 0), (Ie, j, 1)): T[k] = [z["name"], tt_txt(z.get("statLine"), z.get("curveValues"), None, en), tt_txt(z["desc"], z.get("curveValues"), z.get("attributeValues"), en)]
    A, Af, Ae = [], {}, {}; ae = {a["apiName"]: a for a in E["augments"]}
    for a in F["augments"]:
        k = a["apiName"]
        if not a["name"] or not a["desc"] or k not in ae or k in Af: continue
        A.append({"id": k, "r": ["Silver", "Gold", "Prismatic"].index(a["rarity"]), "w": a["rounds"] or [], "g": a["manual_tags"] or [], "im": im(au, k)})
        for T, z, en in ((Af, a, 0), (Ae, ae[k], 1)): T[k] = [z["name"], tt_txt(z["desc"], z.get("curveValues"), z.get("attributeValues"), en)]
    n, nf, ne = [], {}, {}; ee = {a["apiName"]: a for a in E["encounters"]}
    for x in F["encounters"]:
        if x["name"] and x["desc"]:
            n.append(x["apiName"])
            for T, z, en in ((nf, x, 0), (ne, ee[x["apiName"]], 1)): T[x["apiName"]] = [z["name"], tt_txt(z["desc"], z.get("curveValues"), None, en)]
    assert len(t) > 25 and len(I) > 90 and len(A) > 200 and sum(1 for i in I if i["k"] == "s") >= 36, f"incomplet {len(t)} {len(I)} {len(A)}"
    json.dump({"c": Te, "t": tn, "i": Ie, "a": Ae, "n": ne, "r": [E["roles"][x] for x in ro]}, open(os.path.join(C, "jeux_tten.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    pa = re.search(r"rls-(\d+\.\d+)", F["_metadata"].get("release") or "")
    return {"v": V, "set": st, "nom": {19: "Prismatic Tour"}.get(st, ""), "pa": pa[1] if pa else "", "c": c, "t": t, "i": I, "a": A, "n": n, "T": {"c": Tf, "t": tf, "i": If, "a": Af, "n": nf, "r": [F["roles"][x] for x in ro]}}

# ---- Path of Exile 2 : données du jeu (repoe-fork, licence MIT) et prix (API économie publique de poe.ninja) ----
PE = "https://repoe-fork.github.io/poe2/"
PE_CL = ["Metadata/Characters/Str/StrFourb", "Metadata/Characters/Int/IntFourb", "Metadata/Characters/Dex/DexFour", "Metadata/Characters/Dex/DexFourb", "Metadata/Characters/Int/IntFour", "Metadata/Characters/StrDex/StrDexFourb", "Metadata/Characters/DexInt/DexIntFourb", "Metadata/Characters/StrInt/StrIntFourb", "Metadata/Characters/StrDex/StrDexFour", "Metadata/Characters/DexInt/DexIntFour"]
PE_K = ["Warrior", "Sorceress", "Ranger", "Huntress", "Witch", "Mercenary", "Monk", "Druid", "Duelist", "Shadow"]
PE_EQ = ["One Hand Sword", "Two Hand Sword", "Dagger", "TrapTool", "One Hand Mace", "Two Hand Mace", "Spear", "Warstaff", "Bow", "Crossbow", "Wand", "Staff", "Sceptre", "Talisman", "Quiver", "Focus", "Buckler", "Targe", "TowerShield", "CrestShield", "Helmet", "Body Armour", "Gloves", "Boots", "Ring", "Amulet", "Belt", "Jewel", "LifeFlask", "ManaFlask", "UtilityFlask"]

def pe_num(h, v):
    for x in h:
        if x == "negate": v = -v
        elif x.startswith("milliseconds_to_seconds"): v = v / 1000
        elif x.startswith("per_minute_to_per_second"): v = v / 60
        elif x.startswith("divide_by_ten"): v = v / 10
        elif x.startswith("divide_by_one_hundred"): v = v / 100
        elif x == "add_one": v = v + 1
        else: return None
    v = round(v, 2); return str(int(v) if v == int(v) else v)

def pe_stats(st, I, lang):
    """statistiques brutes -> phrases officielles ; renvoie (phrases, nombre non traduit)"""
    vus, out, rate = set(), [], 0
    for k in st:
        e = I.get(k)
        if not e: rate += 1; continue
        if id(e) in vus: continue
        vus.add(id(e)); val = [st.get(i, 0) or 0 for i in e["ids"]]; ok = 0
        for v in e.get(lang) or e.get("English") or []:
            bon = True
            for c, x in zip(v["condition"], val):
                d = (c.get("min") is None or x >= c["min"]) and (c.get("max") is None or x <= c["max"])
                if c.get("negated"): d = not d
                bon = bon and d
            if not bon: continue
            t = v["string"]; mal = 0
            for n, (f, h) in enumerate(zip(v["format"], v["index_handlers"])):
                if "{%d" % n not in t: continue
                y = pe_num(h, val[n])
                if y is None: mal = 1; break
                t = re.sub(r"\{%d(?::[^}]*)?\}" % n, lambda _: ("+" if f.startswith("+") and not y.startswith("-") else "") + y, t)
            if not mal: out.append(t); ok = 1
            break
        if not ok and any(val): rate += 1
    return out, rate

def pe_ch(L, f):
    return js(PE + ("French/" if L == "fr" else "") + f + ".min.json")

GGG = "https://raw.githubusercontent.com/grindinggear/poe2-skilltree-export/main/assets/"  # export officiel de Grinding Gear Games
def pe_art(asc):
    """portraits des classes et ascendances, réduits, gardés en cache"""
    p = os.path.join(C, "pe_art.json"); A = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else dict(ancien("pe").get("ar") or {})
    want = PE_K + [a["id"] for a in asc]
    if any(k not in A for k in want):
        try:
            import base64, io
            from PIL import Image
            for k in PE_K:
                if all(w in A for w in want if w.startswith(k)): continue
                F = js(GGG + f"background-{k.lower()}.json")["frames"]
                with urllib.request.urlopen(GGG + f"background-{k.lower()}.webp", timeout=90) as r: im = Image.open(io.BytesIO(r.read())).convert("RGBA")
                for w in want:
                    if not w.startswith(k): continue
                    f = F.get(f"class{k}:Class{w[len(k):] or 0}")
                    if not f: continue
                    f = f["frame"]; b = io.BytesIO(); im.crop((f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"])).resize((340, 340), Image.LANCZOS).save(b, "WEBP", quality=78); A[w] = "data:image/webp;base64," + base64.b64encode(b.getvalue()).decode()
            json.dump(A, open(p, "w", encoding="utf-8"))
        except Exception as e: print("  poe2 portraits :", repr(e)[:120])
    return {k: A[k] for k in want if k in A}

def poe2():
    F = ["characters", "ascendancies", "skill_gems", "skills", "base_items", "item_classes", "augments", "keywords", "uniques", "world_areas", "mods", "mods_by_base", "stat_translations/stat_descriptions", "stat_translations/passive_skill_stat_descriptions"]
    with ThreadPoolExecutor(5) as ex: R = list(ex.map(lambda a: pe_ch(*a), [(l, f) for l in ("fr", "en") for f in F]))
    N = len(F); fr = dict(zip(F, R[:N])); en = dict(zip(F, R[N:])); TR = js(PE + "passive_skill_trees/Default.min.json"); TF = js(PE + "French/passive_skill_trees/Default.min.json")
    art = lambda p: "" if not p or p.endswith("/.dds") else re.sub(r"^Art/|\.dds$", "", p)
    T = {"fr": {}, "en": {}}; LG = (("fr", fr, "French"), ("en", en, "English")); mal = lambda s: not s or "DNT" in s or s in ("Coming Soon", "WIP")
    IT = {}
    for l, d, _ in LG:
        I = {}
        for f in F[-2:]:
            for x in d[f]:
                for i in x["ids"]: I[i] = x
        IT[l] = I
    # --- classes et ascendances
    ch = {c["metadata_id"]: c for c in fr["characters"]}; che = {c["metadata_id"]: c for c in en["characters"]}; cl = []; asc = []
    for k, m in zip(PE_K, PE_CL):
        c = ch[m]; b = c["base_stats"]; cl.append({"k": k, "s": [b["strength"], b["dexterity"], b["intelligence"], b["life"], b["mana"]]})
        for l, D in (("fr", ch), ("en", che)): T[l].setdefault("c", {})[k] = [D[m]["name"], D[m]["description"]]
        for i in (1, 2, 3):
            a = en["ascendancies"].get(f"{k}{i}")
            if not a or a["disabled"] or mal(a["name"]): continue
            asc.append({"id": f"{k}{i}", "c": k})
            for l, d, _ in LG: T[l].setdefault("a", {})[f"{k}{i}"] = [d["ascendancies"][f"{k}{i}"]["name"], (d["ascendancies"][f"{k}{i}"]["flavour_text"] or "").replace("\r\n", " ")]
    # --- gemmes
    G, S_, noms = [], [], {}; g0 = en["skill_gems"]; sup = {}
    def sorti(x): return not mal(x["base_item"]["display_name"]) and (x.get("crafting_types") or x.get("is_lineage")) and x.get("icon_dds_file")
    ctn = []
    for k, x in g0.items():
        if not sorti(x): continue
        s = en["skills"].get((x["grants_skills"] or [""])[0]); sf = fr["skills"].get((x["grants_skills"] or [""])[0]); y = fr["skill_gems"].get(k)
        if not s or not sf or not y: continue
        for c in x.get("crafting_types") or []:
            if c not in ctn: ctn.append(c); T["en"].setdefault("ct", []).append(c); T["fr"].setdefault("ct", []).append(y["crafting_types"][x["crafting_types"].index(c)])
        w = x["requirement_weights"]; o = {"id": k.split("/")[-1], "co": x["color"], "ic": re.sub(r"^.*/$", "", art(x["icon_dds_file"])), "w": [w["strength"], w["dexterity"], w["intelligence"]], "ty": [ctn.index(c) for c in x.get("crafting_types") or []], "cl": x["crafting_level"], "tg": [t for t in x["tags"] if t not in ("strength", "dexterity", "intelligence", "grants_active_skill", "support")]}
        if x["gem_type"] == "support":
            if mal(x.get("support_text")) or "DNT" in x["support_text"]: continue
            if x.get("is_lineage") or not o["ic"]: o["ic"] = art(((en["base_items"].get(k) or {}).get("visual_identity") or {}).get("dds_file")) or o["ic"]  # image de la gemme elle-même
            o["li"] = 1 if x.get("is_lineage") else 0; o["mc"] = (s.get("static") or {}).get("cost_multiplier") or 100; o["rs"] = sum((q["static"].get("reservation_multiplier") or 0) for q in s["stat_sets"][:1])
            for l, d, _ in LG:
                q = d["skills"][x["grants_skills"][0]]; li = [t for z in q["stat_sets"] for t in (z["static"].get("stat_text") or {}).values()]
                T[l].setdefault("s", {})[o["id"]] = [d["skill_gems"][k]["base_item"]["display_name"], d["skill_gems"][k]["support_text"], li]
            sup[k] = o["id"]; S_.append(o); continue
        A = s["active_skill"]
        if not A["description"]: continue
        o["sp"] = 1 if x["gem_type"] == "spirit" else 0; o["rk"] = x.get("recommended_supports") or []; o["ct"] = s.get("cast_time") or 0; pl = s["per_level"]
        o["cost"] = [(pl.get(str(n)) or {}).get("costs") or {} for n in range(1, 21)]; cn = sorted({c for z in o["cost"] for c in z}); o["cost"] = {c: [z.get(c, 0) for z in o["cost"]] for c in cn}
        rs = [((pl.get(str(n)) or {}).get("reservations") or {}).get("spirit") for n in (1, 20)]; o["rv"] = rs[0] or ((s.get("static") or {}).get("reservations") or {}).get("spirit") or 0
        o["cd"] = (pl.get("1") or {}).get("cooldown") or (s.get("static") or {}).get("cooldown") or 0
        z0 = s["stat_sets"][0]["static"] if s["stat_sets"] else {}; o["cr"] = z0.get("crit_chance") or 0; o["dm"] = [(((s["stat_sets"][0]["per_level"].get(str(n)) or {}).get("damage_multiplier")) or z0.get("damage_multiplier") or 0) for n in (1, 20)] if s["stat_sets"] else [0, 0]
        o["wr"] = A.get("weapon_restrictions") or []; o["n"] = []; NU = []
        for l, d, _ in LG:
            q = d["skills"][x["grants_skills"][0]]; li = []; nu = []
            for z in q["stat_sets"]:
                P = [((z["per_level"].get(str(n)) or {}).get("stat_text") or {}) for n in range(1, 21)]; sec = []
                for kk in dict.fromkeys(a for p in P for a in p):
                    V = [p.get(kk) for p in P]; m = [re.sub(r"\d+(?:[.,]\d+)?", "#", v) if v else None for v in V]
                    if None not in m and len(set(m)) == 1 and "#" in m[0]: sec.append([m[0]]); nu.append([re.findall(r"\d+(?:[.,]\d+)?", v) for v in V])
                    elif V[-1]: sec.append(V[-1])
                sec += list((z["static"].get("stat_text") or {}).values()); lb = z.get("label"); li.append([(lb[1] if isinstance(lb, list) else lb) or "", sec])
            qs = [t for z in q["stat_sets"][:1] for t in [re.sub(r"\{[^}]*\}", "§", u["stat"]) for u in z["static"].get("quality_stats") or []]]
            T[l].setdefault("g", {})[o["id"]] = [d["skill_gems"][k]["base_item"]["display_name"], q["active_skill"]["description"], li, qs]; NU.append(nu)
        nb = lambda nu: [[[(lambda v: int(v) if v == int(v) else v)(float(y_.replace(",", "."))) for y_ in z] for z in nn] for nn in nu]
        o["n"] = nb(NU[1])
        if nb(NU[0]) != o["n"]: o["nf"] = nb(NU[0])  # ordre des nombres différent en français
        o["q"] = [[round(v / 1000 * 20, 2) for v in u["stats"].values()] for u in z0.get("quality_stats") or []]
        G.append(o)
    for o in G: o["rk"] = [sup[k] for k in o["rk"] if k in sup][:12]
    # --- runes et noyaux
    R_ = []; B, BF = en["base_items"], fr["base_items"]
    for k, x in en["augments"].items():
        b = B.get(k)
        if not b or mal(b["name"]) or b["release_state"] != "released" or not x["categories"]: continue
        i = k.split("/")[-1]; R_.append({"id": i, "t": x["type_id"], "l": x.get("required_level") or 0, "ic": art(b["visual_identity"]["dds_file"]), "c": list(x["categories"]), "li": x.get("limit") or ""})
        for l, d, _ in LG: T[l].setdefault("r", {})[i] = [d["base_items"][k]["name"], [[(lambda g_: g_ if isinstance(g_, str) else ", ".join(g_))(c.get("target") or q_), c.get("stat_text") or [], c.get("bonded_stat_text") or []] for q_, c in d["augments"][k]["categories"].items()], re.sub(r"\[[^|\]]*\|([^\]]*)\]", r"\1", d["augments"][k]["type_name"])]
    # --- bases et affixes
    E_, MI, mods = [], {}, []; Me, Mf = en["mods"], fr["mods"]; J = {}
    def mod(k):
        if k not in MI:
            m = Me[k]; MI[k] = len(mods); mods.append(m["required_level"])
            for l, d in (("en", Me), ("fr", Mf)): T[l].setdefault("m", []).append([d[k].get("text") or "", d[k].get("name") or ""])
        return MI[k]
    for k, b in B.items():
        if b["item_class"] not in PE_EQ or mal(b["name"]) or b["release_state"] != "released" or not b["tags"] or "not_for_sale" in b["tags"]: continue
        p = b["properties"]; r = b.get("requirements") or {}; rg = lambda v: v.get("min") if isinstance(v, dict) else v
        q = {a: rg(p[c]) for a, c in (("pm", "physical_damage_min"), ("px", "physical_damage_max"), ("at", "attack_time"), ("cr", "critical_strike_chance"), ("rg", "range"), ("ar", "armour"), ("ev", "evasion"), ("es", "energy_shield"), ("bl", "block"), ("ms", "movement_speed")) if p.get(c)}
        E_.append({"k": k, "id": k.split("/")[-1], "c": PE_EQ.index(b["item_class"]), "l": b["drop_level"], "rq": [r.get("level", 0), r.get("strength", 0), r.get("dexterity", 0), r.get("intelligence", 0)] if r else [0, 0, 0, 0], "p": q, "ic": art(b["visual_identity"]["dds_file"]), "im": [mod(i) for i in b["implicits"] if i in Me and i in Mf]})
        for l, d, _ in LG: T[l].setdefault("b", {})[k.split("/")[-1]] = d["base_items"][k]["name"]
    par = {b["k"]: n for n, b in enumerate(E_)}; AF = []
    for c in en["mods_by_base"].values():
        for v in c.values():
            z = [par[b] for b in v["bases"] if b in par]
            if not z: continue
            g = {}
            for ty in ("prefix", "suffix", "corrupted"):
                h = []
                for f, ms in (v["mods"].get(ty) or {}).items():
                    q = [mod(m) for m in sorted(ms, key=lambda m: -ms[m]) if m in Me and m in Mf and Me[m].get("text")]
                    if q: h.append(q)
                g[ty[0]] = h
            for b in z: E_[b]["a"] = len(AF)
            AF.append(g)
    cn = {}
    for l, d, _ in LG: T[l]["k"] = [d["item_classes"].get(c, {}).get("name") or c for c in PE_EQ]
    for b in E_: del b["k"]
    # --- zones de la campagne et cartes
    Z = []
    for k, w in en["world_areas"].items():
        g = re.match(r"G([1-6])_(\d.*|town)$", k); mp = w["act"] == 10 and k.startswith("Map") and "map" in w["tags"] and not re.search(r"Hideout|_NoBoss|Claimable|Intro", k)
        if not (g or mp) or mal(w["name"]): continue
        if any(z["n_"] == w["name"] and z["a"] == (int(g[1]) if g else 0) for z in Z): continue
        Z.append({"id": k, "a": int(g[1]) if g else 0, "l": w["area_level"], "w": 1 if w["has_waypoint"] else 0, "t": 1 if w["is_town"] else 0, "b": len(w["bosses"]), "c": [c for c in w["connections"] if c != k], "n_": w["name"]})
        for l, d, _ in LG: T[l].setdefault("z", {})[k] = d["world_areas"][k]["name"]
    zs = {z["id"] for z in Z}
    for z in Z: del z["n_"]; z["c"] = [c for c in z["c"] if c in zs]
    # --- lexique : seulement les mots cités
    for l, d, _ in LG: T[l]["w"] = {k: [w["term"], w["definition"]] for k, w in d["keywords"].items() if w["term"] and w["definition"] and not mal(w["term"]) and "DNT" not in w["definition"]}
    # --- arbre des talents : clés à part
    P = TR["passives"]; PF = TF["passives"]; ids = {a["id"]: n for n, a in enumerate(asc)}; X, tn = {}, {"fr": [], "en": []}; ix = {}; rate = 0; ico = []
    vois = {}
    for g in TR["groups"]:
        for y in g["passives"]:
            for c in y["connections"]: vois.setdefault(y["hash"], set()).add(c); vois.setdefault(c, set()).add(y["hash"])
    rac = [r for r in TR["roots"]]; rel = set(rac); q = list(rac)
    while q:
        for c in vois.get(q.pop(), ()):
            if c not in rel and not P[str(c)].get("ascendancy"): rel.add(c); q.append(c)
    nd, li, bonus = [], [], []
    def txt(h, l):
        p = (PF if l == "fr" else P)[str(h)]; t, m = pe_stats(p["stats"], IT[l], "French" if l == "fr" else "English")
        if p.get("granted_skill"):
            g = (fr if l == "fr" else en)["skill_gems"].get(p["granted_skill"])
            if g and not mal(g["base_item"]["display_name"]):
                q = (fr if l == "fr" else en)["skills"].get((g["grants_skills"] or [""])[0]) or {}; t = [("Donne l’aptitude : " if l == "fr" else "Grants Skill: ") + g["base_item"]["display_name"]] + ([q["active_skill"]["description"]] if (q.get("active_skill") or {}).get("description") else []) + t
        for a, b in (("skill_points", ("+{} point(s) de talent", "+{} Passive Skill Point(s)")), ("weapon_set_points", ("+{} points d’ensemble d’armes", "+{} Weapon Set Passive Points"))):
            if p.get(a): t.append((b[0] if l == "fr" else b[1]).format(p[a]))
        return [p["name"], "\n".join(t)], m
    import math
    for n, g in enumerate(TR["groups"]):
        for y in g["passives"]:
            h = y["hash"]; p = P[str(h)]; a = p.get("ascendancy")
            if a and a not in ids or not a and h not in rel or "DNT" in p["name"]:
                if not a and p["name"] and not p["is_jewel_socket"] and not mal(p["name"]) and p["id"].startswith("QuestFlag"): bonus.append(h)
                continue
            an = 2 * math.pi * y["position_clockwise"] / TR["skills_per_orbit"][y["radius"]]; r = TR["orbit_radii"][y["radius"]]
            ty = 9 if p["is_ascendancy_starting_node"] or h in rac else 4 if p["is_icon_only"] else 3 if p["is_keystone"] else 2 if p["is_notable"] else 5 if p["is_jewel_socket"] else 1
            i_ = art(p.get("icon")).replace("2DArt/SkillIcons/", "")
            if i_ not in ico: ico.append(i_)
            tx, m = txt(h, "fr"); te, m2 = txt(h, "en"); rate += m2
            if ty != 4 and (tx, te) not in [None]:
                c = json.dumps([tx, te]);
                if c not in ix: ix[c] = len(tn["fr"]); tn["fr"].append(tx); tn["en"].append(te)
            fl = (1 if p["is_multiple_choice"] else 0) + (2 if p["is_multiple_choice_option"] else 0) + (4 if p["is_free"] else 0)
            nd.append([h, round(g["x"] + r * math.sin(an)), round(g["y"] - r * math.cos(an)), ty, ico.index(i_), ix[c] if ty != 4 else -1, ids[a] if a else -1, fl]); X[h] = (n, y["radius"], round(g["x"]), round(g["y"]))
    for g in TR["groups"]:
        for y in g["passives"]:
            for c, s in zip(y["connections"], y["splines"]):
                a, b = y["hash"], c
                if a not in X or b not in X: continue
                m = X[a][:2] == X[b][:2] and s == 0; li.append([a, b, 0 if s in (0, 2147483647) else s, *([X[a][2], X[a][3]] if m and X[a][1] else [])])
    B2 = []
    for h in bonus:
        a, b = txt(h, "fr")[0], txt(h, "en")[0]
        if b[1]: B2.append([a, b])
    # racine de chaque classe : la racine reliée au départ de ses ascendances
    ro = {}
    for a in asc:
        st = next(h for h in X if P[str(h)].get("ascendancy") == a["id"] and P[str(h)]["is_ascendancy_starting_node"]); a["n"] = st; ro.setdefault(a["c"], next(c for c in vois[st] if c in rac))
    for c in cl: c["r"] = ro[c["k"]]
    # --- objets uniques : noms, images ; les effets viennent avec les prix
    U = []
    for k, x in en["uniques"].items():
        if x["is_alternate_art"] or mal(x["name"]) or any(u["id"] == x["id"] for u in U): continue
        U.append({"id": x["id"], "c": x["item_class"], "ic": art(x["visual_identity"]["dds_file"]), "f": fr["uniques"].get(k, x)["name"]})
    vu = {u["id"]: u for u in ancien("pe").get("u") or [] if "x" in u}  # images absentes de la source : vérifiées une seule fois
    def tst(u):
        o = vu.get(u["id"])
        if o and o["x"] in ("", u["ic"]) and (o["ic"] == u["ic"] or o.get("s") == u["ic"]): u["ic"], u["x"], u["s"] = o["ic"], o["x"], o.get("s", u["ic"]); return
        u["s"] = u["ic"]
        try: urllib.request.urlopen(urllib.request.Request(PE + "Art/" + urllib.parse.quote(u["ic"]) + ".webp", method="HEAD"), timeout=20).close(); u["x"] = u["ic"]
        except urllib.error.HTTPError as e:
            if e.code == 404: u["ic"] = u["x"] = ""
        except Exception: pass
    with ThreadPoolExecutor(6) as ex: list(ex.map(tst, U))
    for u in U:
        if u["ic"] == u["s"]: del u["s"]
    assert len(G) > 250 and len(S_) > 400 and len(E_) > 700 and len(nd) > 4500 and len(asc) >= 20 and len(R_) > 200 and rate < 60, f"incomplet {len(G)} {len(S_)} {len(E_)} {len(nd)} {len(asc)} {len(R_)} {rate}"
    W = lambda n, o: json.dump(o, open(os.path.join(C, f"jeux_{n}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    M = {l: {"m": T[l].pop("m"), "b": T[l].pop("b")} for l in ("fr", "en")}
    Q_, sz = {}, [1176, 1606]  # planche officielle des icônes de l'arbre : place de chaque icône
    try:
        sk = js(GGG + "skills.json"); sz = [sk["meta"]["size"]["w"], sk["meta"]["size"]["h"]]
        for k, v in sk["frames"].items():
            f = v["frame"]; k = re.sub(r"\.\w+$", "", k.split("SkillIcons/")[-1]).lower()
            if k not in Q_ or f["w"] > Q_[k][2]: Q_[k] = [f["x"], f["y"], f["w"], f["h"]]
    except Exception as e: print("  poe2 icônes :", repr(e)[:120])
    fr_ = [Q_.get(i.lower(), 0) for i in ico]
    W("peen", T["en"]); W("pet", {"n": nd, "l": li, "i": fr_, "sz": sz, "or": TR["orbit_radii"], "T": tn["fr"]}); W("peten", tn["en"]); W("pem", {"e": E_, "af": AF, "m": mods, "T": M["fr"]}); W("pemen", M["en"])
    ver = ""
    try: ver = re.search(r"(\d+(?:\.\d+)+)", js("https://api.github.com/repos/repoe-fork/poe2/commits?per_page=1")[0]["commit"]["message"])[1]
    except Exception: pass
    return {"v": ver, "c": cl, "a": asc, "g": G, "s": S_, "r": R_, "z": Z, "q": B2, "u": U, "ar": pe_art(asc), "eq": PE_EQ, "tx": rate, "T": T["fr"]}

PE_X = ["Currency", "Fragments", "Abyss", "UncutGems", "LineageSupportGems", "Essences", "SoulCores", "Idols", "Runes", "Ritual", "Expedition", "Delirium", "Breach", "Verisium", "Forgemarks"]
PE_S = ["UniqueWeapons", "UniqueArmours", "UniqueAccessories", "UniqueFlasks", "UniqueCharms", "UniqueJewels", "UniqueSanctumRelics", "UniqueTablets", "PrecursorTablets"]
def pe_tr(I_en, I_fr):
    """modèles anglais -> français pour traduire les effets des objets uniques"""
    n = r"\(?[+-]?\d[\d.,]*(?:-+\d[\d.,]*\)?)?"; D = {}
    for e in {id(x): x for x in I_en.values()}.values():
        f = I_fr.get(e["ids"][0])
        if not f or len(f.get("French") or []) != len(e.get("English") or []): continue
        for a, b in zip(e["English"], f["French"]):
            A = re.sub(r"\{(\d+)(?::[^}]*)?\}", r"{\1}", a["string"]); k = re.sub(r"\{\d+\}|\d[\d.,]*", "#", re.sub(r"[+]", "", A)); D.setdefault(k, (re.findall(r"\{\d+\}|\d[\d.,]*", A), re.sub(r"\{(\d+)(?::[^}]*)?\}", r"{\1}", b["string"])))
    def tr(s):
        V = re.findall(r"\([+-]?\d[\d.,]*-+\d[\d.,]*\)|\d[\d.,]*", s); k = re.sub(r"\([+-]?\d[\d.,]*-+\d[\d.,]*\)|\d[\d.,]*", "#", s.replace("+", "")); r = D.get(k)
        if not r or len(r[0]) != len(V): return None
        t = r[1]
        for a, v in zip(r[0], V):
            if a.startswith("{"): t = t.replace(a, ("+" if "+" + v in s and "+" + a not in t else "") + v)
        return None if re.search(r"\{\d+\}", t) else t
    return tr

def poe2_prix():
    A = "https://poe.ninja/poe2/api/economy/"; H = {"User-Agent": "esc-fan-site (hourly cache)"}
    def g(u):
        for i in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=40) as r: return json.loads(r.read())
            except Exception:
                if i == 2: raise
                time.sleep(3)
    lg = g(A + "leagues")[0]; L = urllib.parse.quote(lg["id"]); X, U, co = [], {}, None
    bf, be = pe_ch("fr", "base_items"), pe_ch("en", "base_items"); nf = {b["name"]: (bf[k]["name"], b["visual_identity"]["dds_file"]) for k, b in be.items() if k in bf}; de = {}
    for k, b in be.items():
        if (b["properties"].get("description")) and k in bf: de.setdefault(b["name"], [bf[k]["properties"].get("description") or "", b["properties"]["description"]])
    Ie, If = {}, {}
    for l, I in (("en", Ie), ("fr", If)):
        for x in pe_ch(l, "stat_translations/stat_descriptions"):
            for i in x["ids"]: I[i] = x
    tr = pe_tr(Ie, If); art = lambda p: re.sub(r"^Art/|\.dds$", "", p or ""); tot = tra = 0
    for n, t in enumerate(PE_X):
        d = g(f"{A}exchange/current/overview?league={L}&type={t}"); time.sleep(.6); co = co or d["core"]; I = {i["id"]: i for i in d["items"]}
        for y in d["lines"]:
            i = I.get(y["id"])
            if not i or not y.get("primaryValue"): continue
            f, ic = nf.get(i["name"], ("", "")); s = y.get("sparkline") or {}
            X.append([n, y["id"], i["name"], f, art(ic), y["primaryValue"], round(y.get("volumePrimaryValue") or 0, 1), s.get("totalChange") or 0, s.get("data") or [], *([de[i["name"]]] if i["name"] in de else [])])
    import difflib
    connus = {x["id"] for x in pe_ch("en", "uniques").values()}; SD = [(n, g(f"{A}stash/current/item/overview?league={L}&type={t}"), time.sleep(.6))[:2] for n, t in enumerate(PE_S)]
    vus = {y["name"] for _, d in SD for y in d["lines"]}; alias = {}
    for x in vus - connus:  # orthographe différente entre les deux sources
        m = difflib.get_close_matches(x, sorted(connus - vus), 1, .86)
        if m: alias[x] = m[0]
    for n, d in SD:
        for y in d["lines"]:
            if not y.get("primaryValue") or y.get("corrupted"): continue
            s = y.get("sparkLine") or {}; m = [re.sub(r"\r", "", z["text"]) for z in y.get("explicitModifiers") or []]; im = [z["text"] for z in y.get("implicitModifiers") or []]
            o = [y.get("baseType") or "", (nf.get(y.get("baseType")) or ("",))[0], y["primaryValue"], y.get("listingCount") or 0, s.get("totalChange") or 0, s.get("data") or [], y.get("levelRequired") or 0]
            e = U.setdefault(alias.get(y["name"], y["name"]), {"t": n, "v": []}); e["v"].append(o)
            if y["name"] in alias: e["en"] = y["name"]
            elif y["name"] not in connus: e["ic"] = y.get("icon") or ""; e["c"] = y.get("category") or ""
            if m and ("m" not in e or o[3] > e["_"]):
                e["_"] = o[3]; e["m"] = [im, m]; e["f"] = [[tr(z) or z for z in im], [tr(z) or z for z in m]]; e["n"] = sum(1 for z in m if not tr(z))
    for e in U.values():
        tot += len(e.get("m", [[], []])[1]); tra += e.pop("n", 0); e.pop("_", 0); e["v"].sort(key=lambda o: -o[3])
    assert len(X) > 300 and len(U) > 150 and co["rates"].get("exalted"), f"prix incomplets {len(X)} {len(U)}"
    print(f"  poe2 : {len(X)} monnaies, {len(U)} uniques, {tra}/{tot} effets non traduits")
    return {"lg": lg["name"], "p": co["primary"], "ra": co["rates"], "x": X, "u": U, "k": PE_X, "ks": PE_S}

# ---- Dota 2 : textes et valeurs officiels (dota2.com), statistiques (OpenDota) ----
DT = "https://www.dota2.com/datafeed/"
def dt_txt(s, V, amel=0):
    """remplace %clé% et {s:clé} par les vraies valeurs ; None si une clé manque"""
    s = re.sub(r"<br\s*/?>", "\n", s or ""); s = re.sub(r"<h1>(.*?)</h1>", r"⟦\1⟧\n", s, flags=re.S); s = re.sub(r"<[^>]+>", "", s); mal = []
    def g(m):
        k = m[1].lower(); v = V.get(k)
        if v is None and k.startswith("bonus_"): v = V.get(k[6:])
        if v is None: mal.append(k); return "…"
        if v == "0" and amel: return "…"  # valeur absente des données officielles
        return v
    s = re.sub(r"%([A-Za-z_]\w*)%", g, s); s = re.sub(r"\{s:(\w+)\}", g, s).replace("%%", "%")
    return re.sub(r"[ \t]*\n[ \t\n]*", "\n", s.replace("\\n", "\n")).strip(), len(mal)

def dt_val(L):
    L = [round(x, 2) for x in L or []]; L = [int(x) if x == int(x) else x for x in L]
    return L[:1] if len(set(L)) == 1 else L

def dt_bon(nom, z):
    """bonus affichés par l'objet (+$str, +$armor…), avec le niveau des objets améliorables"""
    n = int(nom[-1]) - 1 if nom[-1].isdigit() else 0; b = {}
    for s in z["special_values"]:
        m = re.fullmatch(r"\+\$(\w+)", s["heading_loc"]); v = s["values_float"]
        if m and v: b[m[1]] = round(b.get(m[1], 0) + v[min(n, len(v) - 1)], 2)
    return b

def dt_ab(a, bon, up=""):  # up : "values_scepter" ou "values_shard", valeurs avec l'amélioration
    V = {s["name"].lower(): " / ".join(str(x).replace("-", "") if 0 else str(x) for x in dt_val((s.get(up) if up and any(s.get(up) or []) else None) or s["values_float"])) for s in a["special_values"]}
    for k, f in (("abilitycooldown", "cooldowns"), ("abilitymanacost", "mana_costs"), ("abilitycastrange", "cast_ranges"), ("abilityduration", "durations"), ("abilitydamage", "damages"), ("abilitychanneltime", "channel_times")):
        if a.get(f): V.setdefault(k, " / ".join(str(x) for x in dt_val(a[f])))
    for k, v in bon.items(): V.setdefault(k, v)
    return V

def dota():
    P = [p for p in js(DT + "patchnoteslist?language=french")["patches"]]; pa = P[-1]["patch_number"]; o = ancien("dt")
    if o.get("v") == pa and o.get("t0", 0) > time.time() - 7 * 86400 and os.path.exists(os.path.join(C, "jeux_dten.json")): return o
    LG = (("fr", "french"), ("en", "english")); T = {}; R = {}
    def d(u, l):
        for i in range(4):
            try: return js(DT + u + ("&" if "?" in u else "?") + "language=" + l)
            except Exception:
                if i == 3: raise
                time.sleep(2 + 3 * i)
    H = {l: d("herolist", n)["result"]["data"]["heroes"] for l, n in LG}; IL = {l: d("itemlist", n)["result"]["data"]["itemabilities"] for l, n in LG}
    base = [i for i in IL["en"] if i["name"].startswith("item_") and not i["name"].startswith("item_recipe_") and i["name_loc"]]
    with ThreadPoolExecutor(5) as ex:
        for l, n in LG:
            R[l] = {h["id"]: h for h in ex.map(lambda i: d(f"herodata?hero_id={i}", n)["result"]["data"]["heroes"][0], [h["id"] for h in H["en"]])}
            R["i" + l] = {i["id"]: i for i in ex.map(lambda i: d(f"itemdata?item_id={i}", n)["result"]["data"]["items"][0], [i["id"] for i in base])}
    heros, mal = [], 0
    for hid, h in R["en"].items():
        o_ = {"id": hid, "k": h["name"].replace("npc_dota_hero_", ""), "a": h["primary_attr"], "cx": h["complexity"], "at": h["attack_capability"], "ro": h["role_levels"], "s": [h[x] for x in ("str_base", "str_gain", "agi_base", "agi_gain", "int_base", "int_gain", "damage_min", "damage_max", "attack_rate", "attack_range", "armor", "magic_resistance", "movement_speed", "max_health", "max_mana", "health_regen", "mana_regen", "turn_rate", "sight_range_day", "sight_range_night", "projectile_speed")], "ab": []}
        for l, _ in LG:
            z = R[l][hid]; bon = {}; tl = {}
            for a in z["abilities"]:
                for s in a["special_values"]:
                    for x in s["bonuses"]: tl.setdefault(x["name"], {}).setdefault("bonus_" + s["name"].lower(), str(dt_val([abs(x["value"])])[0]))
            A = []
            for a in z["abilities"]:
                V = dt_ab(a, bon); t, m = dt_txt(a["desc_loc"], V); mal += m if l == "en" else 0
                no = [x for x, y in (dt_txt(n, V) for n in a["notes_loc"]) if not y]; hd = [s for s in a["special_values"] if s["heading_loc"]]
                A.append([a["name_loc"], t, no, dt_txt(a["shard_loc"], dt_ab(a, bon, "values_shard"), 1)[0], dt_txt(a["scepter_loc"], dt_ab(a, bon, "values_scepter"), 1)[0], [re.sub(r"\s*:\s*$", "", s["heading_loc"].replace("\xa0", " ")) for s in hd]])
                if l == "en":
                    o_["ab"].append({"k": a["name"], "b": int(a["behavior"]), "dm": a["damage"], "im": a["immunity"], "di": a["dispellable"], "cd": dt_val(a["cooldowns"]), "mc": dt_val(a["mana_costs"]), "cr": dt_val(a["cast_ranges"]), "in": 1 if a["ability_is_innate"] else 0, "gc": 1 if a["ability_is_granted_by_scepter"] else 0, "gs": 1 if a["ability_is_granted_by_shard"] else 0, "ty": a["type"], "v": [[dt_val(s["values_float"]), 1 if s["is_percentage"] else 0] for s in hd]})
            tt = []
            for t in z["talents"]:
                V = {s["name"].lower(): str(dt_val([abs(x) for x in s["values_float"]])[0]) for s in t["special_values"] if s["values_float"]}; V.update(tl.get(t["name"], {})); tt.append(dt_txt(t["name_loc"], V)[0].replace("\xa0", " "))
            T.setdefault(l, {}).setdefault("h", {})[hid] = [z["name_loc"], z["npe_desc_loc"], re.sub(r"<[^>]+>", "", z["hype_loc"] or ""), tt, A]
        heros.append(o_)
    comp = {}
    for i in IL["en"]:
        if i["name"].startswith("item_recipe_") and i["recipes"]: comp["item_" + i["name"][12:]] = i["recipes"][0]["items"]
    objets = []; hors = {"stout_shield", "necronomicon", "necronomicon_2", "necronomicon_3", "wraith_pact", "tome_of_knowledge", "courier", "flying_courier", "trident", "tango_single", "cornucopia", "pocket_roshan", "royale_with_cheese"}  # retirés du jeu (notes de patch) mais encore dans les données
    for i in base:
        if i["name"][5:] in hors: continue
        z = R["ien"][i["id"]]; nt = i["neutral_item_tier"]; co = z.get("item_cost") or 0
        if co <= 0 and nt < 0 or not (z["desc_loc"] or any(s["heading_loc"] for s in z["special_values"]) or i["name"] in comp or co): continue
        objets.append({"id": i["id"], "k": i["name"][5:], "c": co, "nt": nt, "r": comp.get(i["name"], []), "cd": dt_val(z["cooldowns"]), "mc": dt_val(z["mana_costs"]), "v": [[dt_val(s["values_float"]), 1 if s["is_percentage"] else 0] for s in z["special_values"] if s["heading_loc"]], "b": dt_bon(i["name"], z)})
        for l, _ in LG:
            y = R["i" + l][i["id"]]; V = dt_ab(y, {}); T[l].setdefault("i", {})[i["id"]] = [y["name_loc"], dt_txt(y["desc_loc"], V)[0], [x for x, m in (dt_txt(n, V) for n in y["notes_loc"]) if not m], re.sub(r"<[^>]+>", "", y["lore_loc"] or ""), [re.sub(r"\s*:\s*$", "", s["heading_loc"].replace("\xa0", " ")) for s in y["special_values"] if s["heading_loc"]]]
    vu = {a["k"]: a["ni"] for h in o.get("h") or [] for a in h["ab"] if "ni" in a}
    def img(a):  # certaines capacités innées n'ont pas d'icône propre
        if a["k"] in vu: a["ni"] = vu[a["k"]]; return
        a["ni"] = 0
        try: urllib.request.urlopen(urllib.request.Request("https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/abilities/" + a["k"] + ".png", method="HEAD", headers={"User-Agent": "Mozilla/5.0"}), timeout=20).close()
        except urllib.error.HTTPError as e: a["ni"] = 1 if e.code == 404 else 0
        except Exception: pass
    with ThreadPoolExecutor(8) as ex: list(ex.map(img, [a for h in heros for a in h["ab"]]))
    ids = {i["id"] for i in objets}
    for i in objets: i["r"] = [x for x in i["r"] if x in ids]
    # --- quatre derniers patchs
    an = {}
    for l in ("fr", "en"): an[l] = {a["id"]: a["name_loc"] for a in d("abilitylist", dict(LG)[l])["result"]["data"]["itemabilities"]}; an[l].update({a["id"]: a["name_loc"] for a in IL[l] if a["name_loc"]})
    pat = []
    for p in P[::-1][:4]:
        x = {"v": p["patch_number"], "t": p["patch_timestamp"], "fr": [], "en": []}
        for l, n in LG:
            z = d("patchnotes?version=" + p["patch_number"], n); net = lambda L: [[y.get("indent_level", 1), re.sub(r"<[^>]+>", "", y["note"])] for y in L or [] if y.get("note") and y["note"].strip()]; q = x[l]
            for g in z.get("general_notes") or []: q.append(["g", 0, g.get("title") or "", net(g.get("generic"))])
            for g in (z.get("items") or []) + (z.get("neutral_items") or []): q.append(["i", g.get("ability_id"), an[l].get(g.get("ability_id"), ""), net(g.get("ability_notes"))])
            for g in z.get("heroes") or []:
                N = net(g.get("hero_notes")) + [[1, "Talent : " + y[1]] for y in net(g.get("talent_notes"))]
                for a in g.get("abilities") or []: N += [[1, an[l].get(a.get("ability_id"), "") + " : " + y[1] if y[0] < 2 else y[1]] for y in net(a.get("ability_notes"))]
                for s in g.get("subsections") or []:
                    N += [[1, (s.get("title") or "") + " : " + y[1]] for y in net(s.get("general_notes"))]
                    for a in s.get("abilities") or []: N += [[1, an[l].get(a.get("ability_id"), "") + " : " + y[1] if y[0] < 2 else y[1]] for y in net(a.get("ability_notes"))]
                q.append(["h", g["hero_id"], "", N])
            x[l] = [e for e in q if e[3]]
        pat.append(x)
    assert len(heros) > 120 and len(objets) > 200 and mal < 60, f"incomplet {len(heros)} {len(objets)} {mal}"
    for x in pat: T["fr"].setdefault("p", []).append(x.pop("fr")); T["en"].setdefault("p", []).append(x.pop("en"))
    json.dump(T["en"], open(os.path.join(C, "jeux_dten.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return {"v": pa, "t0": int(time.time()), "h": heros, "i": objets, "p": pat, "T": T["fr"]}

def dota_stats():
    A = "https://api.opendota.com/api/"; o = ancien("dts"); S = js(A + "heroStats"); time.sleep(1); M = js(A + "proMatches"); H = {}
    for h in S:
        H[h["id"]] = {"r": [[h.get(f"{n}_pick") or 0, h.get(f"{n}_win") or 0] for n in range(1, 9)], "t": [h.get("turbo_picks") or 0, h.get("turbo_wins") or 0], "p": [h.get("pro_pick") or 0, h.get("pro_win") or 0, h.get("pro_ban") or 0], "e": [h.get("pub_pick_trend") or [], h.get("pub_win_trend") or []], "as": h.get("base_attack_time") or 100}
    assert len(H) > 120 and sum(x["r"][3][0] for x in H.values()) > 10000, "statistiques incomplètes"
    I, ti = o.get("i") or {}, o.get("ti") or 0
    if ti < time.time() - 86400:  # objets achetés en parties pro : une fois par jour
        n = 0
        for k in H:
            try:
                z = js(A + f"heroes/{k}/itemPopularity"); q = [sorted(((int(a), b) for a, b in z[f].items()), key=lambda x: -x[1])[:8] for f in ("start_game_items", "early_game_items", "mid_game_items", "late_game_items")]
                I[str(k)] = q; n += 1
            except Exception: pass
            time.sleep(1.1)
        if n > 100: ti = int(time.time())
    m = [[x["match_id"], x["start_time"], x["duration"], x.get("radiant_name") or "?", x.get("dire_name") or "?", x["radiant_score"], x["dire_score"], 1 if x["radiant_win"] else 0, (x.get("league_name") or "").strip()] for x in M if x.get("radiant_name") and x.get("dire_name")]
    return {"h": H, "i": I, "ti": ti, "m": m[:80]}

# ---- Palworld (données : palstudio, GPL-3.0) ----
def pal_carte(url, zone):
    """dessine une carte en relief à partir des altitudes du jeu (aucune image du jeu n'est reprise)"""
    from PIL import Image, ImageFilter
    import io, base64
    N = 2048; H = [None] * N
    for ty in range(4):
        L = [Image.open(io.BytesIO(brut(f"{url}/2/{tx}/{ty}.png"))).convert("RGB").load() for tx in range(4)]
        for y in range(512): H[ty * 512 + y] = [p[0] * 512 + p[1] * 2 - 50000 for q in L for p in (q[x, y] for x in range(512))]
    mer = -2150 if zone == "m" else None
    lim = [(0, (212, 196, 142)), (500, (122, 160, 94)), (6500, (94, 136, 84)), (14500, (130, 122, 94)), (27000, (152, 146, 138)), (46000, (236, 240, 246))] if zone == "m" else [(-8000, (58, 74, 92)), (4000, (72, 110, 104)), (16000, (104, 138, 96)), (28000, (168, 156, 104)), (45000, (232, 222, 190))]
    pal = {}
    def col(h):
        k = h // 100
        if k not in pal:
            for (a, c), (b, e) in zip(lim, lim[1:]):
                if h < b: t = max(0, (h - a) / (b - a)); pal[k] = [c[i] + (e[i] - c[i]) * t for i in range(3)]; break
            else: pal[k] = lim[-1][1]
        return pal[k]
    im = Image.new("RGB", (N, N)); o = im.load(); mk = Image.new("L", (N, N)); m = mk.load()
    for y in range(N):
        r, u, v = H[y], H[max(0, y - 1)], H[min(N - 1, y + 1)]
        for x in range(N):
            h = r[x]
            if h == 0 or (mer is not None and h <= mer): continue
            s = max(.62, min(1.35, 1 - (r[min(N - 1, x + 1)] - r[max(0, x - 1)] + v[x] - u[x]) / 2600)); c = col(h - (mer or 0)); o[x, y] = (min(255, int(c[0] * s)), min(255, int(c[1] * s)), min(255, int(c[2] * s))); m[x, y] = 255
    mk = mk.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))  # retire les traits au bord des zones sans relief
    fond = Image.composite(Image.new("RGB", (N, N), (52, 122, 160)), Image.new("RGB", (N, N), (24, 58, 92)), mk.filter(ImageFilter.GaussianBlur(16))); fond.paste(im, (0, 0), mk)
    b = io.BytesIO(); fond.save(b, "WEBP", quality=82, method=6); return "data:image/webp;base64," + base64.b64encode(b.getvalue()).decode()

def palworld():
    sha = js("https://api.github.com/repos/oMaN-Rod/palstudio/commits/main")["sha"]; o = ancien("pw")
    if o.get("sha") == sha and all(os.path.exists(os.path.join(C, f"jeux_{x}.json")) for x in ("pwen", "pwo", "pwoen")): return o
    R = f"https://raw.githubusercontent.com/oMaN-Rod/palstudio/{sha}/"; IMG = {x["path"].split("/")[-1][:-5] for x in js(f"https://api.github.com/repos/oMaN-Rod/palstudio/git/trees/{sha}?recursive=1")["tree"] if "lib/assets/img/" in x["path"] and x["path"].endswith(".webp")}
    J = lambda f: js(R + "data/json/" + f + ".json"); F = "pals active_skills passive_skills items buildings technologies missions towers fast_travel_points relics elements work_suitability".split()
    P, B, SK, PA, IT, BU, TE, MI, EL = (J(x) for x in ("pals", "breeding", "active_skills", "passive_skills", "items", "buildings", "technologies", "missions", "elements")); SK = {k.replace("EPalWazaID::", ""): v for k, v in SK.items()}; TX = {l: {f: J(f"l10n/{l}/{f}") for f in F} for l in ("fr", "en")}; T = {"fr": {}, "en": {}}
    for l in TX: TX[l]["active_skills"] = {k.replace("EPalWazaID::", ""): v for k, v in TX[l]["active_skills"].items()}
    O = {"fr": {}, "en": {}}
    img = lambda n: (n or "").lower() if (n or "").lower() in IMG else ""; bas = {k.lower(): k for k in P}; ens = lambda D: list(D.values()) if isinstance(D, dict) else D
    def tx(l, f, k):
        z = TX[l][f].get(k) or TX["en"][f].get(k) or {}; n = lambda s: re.sub(r"<[^>]+>", "", s or "").replace("\r", "").strip(); return [n(z.get("localized_name")), n(z.get("description"))]
    seul = {u["child"] for u in B["unique_combos"]}; form = set(B["child_to_parents_formula"]); nb = {}; pals = []
    for k, b in sorted(B["pal_info"].items(), key=lambda x: (P[bas[x[0].lower()]]["pal_deck_index"], x[0].count("_"), x[0])):
        g = bas[k.lower()]; p = P[g]; i = p["pal_deck_index"]
        if i > 0: nb[i] = nb.get(i, 0) + 1
        pals.append({"id": k, "n": i, "sx": "" if i < 1 or nb[i] == 1 else chr(64 + nb[i]), "e": p["element_types"], "z": p["size"], "r": p["rarity"], "s": [p["scaling"][x] for x in ("hp", "attack", "defense")], "w": {a: v for a, v in p["work_suitability"].items() if v}, "nt": 1 if p["nocturnal"] else 0, "ft": p["food_amount"], "cr": b["combi_rank"], "f": 1 if k in form else 0, "ig": 1 if b["ignore_combi"] else 0, "m": p["male_probability"], "sk": sorted(([v, a] for a, v in p["skill_set"].items() if a in SK), key=lambda x: x[0]), "ps": [x for x in p["passive_skills"] if x in PA], "sp": [p["run_speed"], p["ride_sprint_speed"], p["transport_speed"]], "pr": p["price"], "st": p["stamina"], "c": 1 if k.lower() in IMG else 0})
        for l in T: T[l].setdefault("p", {})[k] = tx(l, "pals", g)
    # la règle de reproduction du site est comparée à la table complète du jeu
    cr = {p["id"]: p["cr"] for p in pals}; pool = sorted(cr[k] for k in form); par = {cr[k]: k for k in form}
    import bisect
    def enfant(a, b):
        m = (cr[a] + cr[b] + 1) // 2; i = bisect.bisect_left(pool, m); c = pool[max(0, i - 1):i + 1]; return par[min(c, key=lambda r: (abs(r - m), -r))]
    faux = sum(enfant(x["parent_a"], x["parent_b"]) != c for c, L in B["child_to_parents_formula"].items() for x in L); assert faux == 0 and len(par) == len(form), f"règle de reproduction : {faux} écarts"
    uniq = [[u["parent_a"], u["parent_b"], u["child"], (u["parent_a_gender"] or "")[:1], (u["parent_b_gender"] or "")[:1]] for u in B["unique_combos"]]
    used = {a for p in pals for _, a in p["sk"]}; sk = {}
    for k, v in SK.items():
        n = tx("fr", "active_skills", k)
        if k in used or (n[0] and v["power"] and "Unique" not in k): sk[k] = [v["element"], v["type"], v["power"], v["cool_time"]]; [T[l].setdefault("k", {}).__setitem__(k, tx(l, "active_skills", k)) for l in T]
    pa = {}
    for k, v in PA.items():
        if (v["add_pal"] or v["add_rare_pal"] or any(k in p["ps"] for p in pals)) and not v["disabled"]: pa[k] = [v["rank"], 1 if v["add_pal"] or v["add_rare_pal"] else 0, 1 if v["add_rare_pal"] and not v["add_pal"] else 0, sorted({e["type"] for e in v["effects"]})]; [T[l].setdefault("a", {}).__setitem__(k, tx(l, "passive_skills", k)) for l in T]
    for l in T: T[l]["e"] = {k: tx(l, "elements", k)[0] for k in EL}; T[l]["w"] = {k: tx(l, "work_suitability", k)[0] for k in P["Anubis"]["work_suitability"]}; T[l]["t"] = {k: tx(l, "towers", k)[0] for k in J("towers")}; T[l]["r"] = {k: tx(l, "relics", k) for k in TX["fr"]["relics"]}
    # --- carte : [type, x, y, zone, info…] en pixels sur 2048
    def pt(v):
        x, y = v.get("x"), v.get("y")
        if x is None: return None
        if x > 349400 or (347351 <= x and y < -476400): cm = 341797 / 2048; q = [(y + 818197) / cm, (689148.5 - x) / cm, 1]
        else: cm = 1448800 / 2048; q = [(y + 724400) / cm, (349400 - x) / cm, 0]
        return [round(q[0], 1), round(q[1], 1), q[2], round((y - 157935) / 459), round((x + 123930) / 459)] if 0 <= q[0] <= 2048 and 0 <= q[1] <= 2048 else None
    M = []; add = lambda t, v, *z: (lambda q: M.append([t, *q, *z]) if q else None)(pt(v)); ids = {p["id"].lower(): p["id"] for p in pals}
    for v in ens(J("bosses")):
        c = re.sub(r"(?i)^boss_", "", v.get("character_id") or v.get("pal") or "").lower()
        if c in ids and v["spawn_type"] in ("alpha", "boss", "predator"): add("x" if v["spawn_type"] == "predator" else "a", v, ids[c], v.get("level") or 0)
        elif v["spawn_type"] == "bounty": add("b", v, "", v.get("level") or 0)
    for k, v in J("towers").items(): add("t", v, k)
    for k, v in J("fast_travel_points").items():
        if "Tower" not in v["class"] or tx("fr", "fast_travel_points", k)[0]: add("f", v, k); [T[l].setdefault("f", {}).__setitem__(k, tx(l, "fast_travel_points", k)[0]) for l in T]
    for v in J("dungeons").values(): add("d", v)
    for v in J("effigies").values(): add("e", v)
    for v in ens(J("relics")):
        if v.get("relic_type") != "capture_power": add("r", v, v.get("relic_type") or "")
    for v in ens(J("kinship_peach")): add("p", v)
    for v in ens(J("camps")): add("c", v)
    mi = o.get("mi") or [pal_carte(R + "ps-ui/static/maps/dem/mainmap", "m"), pal_carte(R + "ps-ui/static/maps/dem/tree", "t")]
    mis = []
    for k, v in MI.items():
        n = tx("fr", "missions", k)
        if not n[0]: continue
        mis.append([k, 1 if v["quest_type"].endswith("Main") else 0, (v.get("rewards") or {}).get("exp") or 0, [[x["id"], x["count"]] for x in (v.get("rewards") or {}).get("items") or []]]); [O[l].setdefault("m", {}).__setitem__(k, tx(l, "missions", k)) for l in O]
    # --- objets, constructions, technologies
    it = []; vus = {}
    for k, v in sorted(IT.items(), key=lambda x: x[1]["sort_id"]):
        n = tx("fr", "items", k)
        if v["disabled"] or not n[0] or v["type_a"] in ("Blueprint", "None") or not img(v.get("icon")) or re.fullmatch(r"(?i)en.text|-", n[0]): continue
        cle = (n[0], v["type_b"], v["rarity"])
        if cle in vus: continue
        vus[cle] = 1; it.append([k, v["type_a"], v["type_b"], v["rarity"], v["weight"], v["price"], img(v.get("icon")), v.get("damage") or 0, v.get("defense") or 0, (v.get("dynamic") or {}).get("durability") or 0, v["max_stack_count"]]); [O[l].setdefault("i", {}).__setitem__(k, tx(l, "items", k)) for l in O]
    bu = []
    for k, v in BU.items():
        n = tx("fr", "buildings", k)
        if not n[0] or not v["materials"] or not img(v.get("icon")): continue
        bu.append([k, v["type_a"], v["rank"], [[x["id"], x["count"]] for x in v["materials"]], v["required_build_work_amount"], img(v.get("icon")), v["hp"], 1 if v["required_energy_type"] not in ("None", "") else 0]); [O[l].setdefault("b", {}).__setitem__(k, tx(l, "buildings", k)) for l in O]
    for k in {x[0] for b in bu for x in b[3]} | {x[0] for m in mis for x in m[3]}:  # matériaux cités
        if k in IT and k not in O["fr"]["i"]: [O[l]["i"].__setitem__(k, tx(l, "items", k)) for l in O]
    ico = {k: img(IT[k].get("icon")) for k in O["fr"]["i"] if k in IT}; te = []
    for k, v in TE.items():
        n = tx("fr", "technologies", k)
        if n[0]: te.append([k, v["level_cap"], v["cost"], 1 if v["is_boss_technology"] else 0, img(v.get("icon"))]); [O[l].setdefault("t", {}).__setitem__(k, tx(l, "technologies", k)) for l in O]
    te.sort(key=lambda x: (x[1], x[3])); ex = [[int(k), v["NextEXP"], v["TotalEXP"], v["PalNextEXP"], v["PalTotalEXP"]] for k, v in J("exp").items()]
    assert len(pals) > 250 and len(M) > 500 and len(it) > 700 and len(te) > 400, f"incomplet {len(pals)} {len(M)} {len(it)} {len(te)}"
    W = lambda n, d: json.dump(d, open(os.path.join(C, f"jeux_{n}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    W("pwen", T["en"]); W("pwo", {"i": it, "b": bu, "t": te, "m": mis, "x": ex, "ic": {k: v for k, v in ico.items() if v}, "T": O["fr"]}); W("pwoen", O["en"])
    return {"sha": sha, "p": pals, "u": uniq, "k": sk, "a": pa, "m": M, "e": {k: v["color"] for k, v in EL.items()}, "mi": mi, "T": T["fr"]}

# ---------------- Rust (rust-items-json, MIT ; données et icônes © Facepunch) ----------------
def rust():
    import collections
    old = ancien("ru"); R = "bobosneefdev/rust-items-json"
    sha = js(f"https://api.github.com/repos/{R}/commits?per_page=1")[0]["sha"]
    if sha == old.get("sha") and os.path.exists(os.path.join(C, "jeux_rul.json")): return old
    L = lambda n: js(f"https://raw.githubusercontent.com/{R}/{sha}/data/{n}.json")
    q = lambda v: int(v) if v == int(v) else round(v, 3)
    li = lambda a: [[x["item"], q(x["amount"])] for x in a or []]
    I = [i for i in L("items") if i.get("name")]; vis = {i["shortname"] for i in I if not i.get("hidden")}; P = L("item-properties"); it = []; de = {}
    for i in I:
        if i.get("hidden"): continue
        c = i.get("crafting") or {}; ok = c.get("craftable") and c.get("ingredients")
        it.append([i["shortname"], i["name"].strip(), i["category"], i.get("stackable") or 1, i.get("rarity") or "", [c.get("amount") or 1, q(c.get("time") or 0), c.get("workbench") or 0, li(c["ingredients"])] if ok else 0, (c.get("researchScrap") or 0) if c.get("researchable") else 0, li(i.get("recycle")), 1 if c.get("defaultBlueprint") else 0])
        if i.get("description"): de[i["shortname"]] = i["description"].strip()
    nom = {i["shortname"]: i["name"].strip() for i in I}
    # raid : explosifs dont les dégâts sont instantanés (le feu n'est pas compté par la source)
    EX = ["explosive.timed", "ammo.rocket.basic", "ammo.rocket.hv", "explosive.satchel", "ammo.rifle.explosive", "grenade.beancan", "grenade.f1", "ammo.grenadelauncher.he"]; ra = []
    for x in L("raid"):
        e = x.get("explosives") or {}; n = x.get("item") or (x.get("prefab") or "").split("/")[-1][:-7]
        if x.get("item") and x["item"] not in vis: continue
        v = [[e[k]["hard"], e[k].get("soft") or e[k]["hard"]] if k in e else 0 for k in EX]
        if any(v): ra.append([n, x.get("grade") or "", q(x["health"]), v, 1 if x.get("item") else 0])
    A = L("combat")["attacks"]; we = {}
    for a in A.values():
        w = a.get("weapon"); d = a.get("damage") or {}
        if a.get("kind") != "projectile" or w not in vis or not sum(d.values()): continue
        we.setdefault(w, {"r": q(a.get("repeatDelay") or 0), "l": q(a.get("reloadTime") or 0), "m": a.get("magazine") or 0, "f": 1 if a.get("fractionalReload") else 0, "a": []})["a"].append([a["item"], {k: q(v) for k, v in d.items()}])
    me = [[a["item"], {k: q(v) for k, v in a["damage"].items()}, q(a.get("repeatDelay") or 0)] for a in A.values() if a.get("kind") == "melee" and a["item"] in vis and sum((a.get("damage") or {}).values())]
    ar = [[k, [z for z in v["wearable"].get("areas") or []], {a: q(b) for a, b in ((v["wearable"].get("protection") or {}).get("amounts") or {}).items() if a in ("bullet", "slash", "blunt", "stab", "bite", "arrow", "explosion", "radiation", "cold", "coldExposure", "heat") and b}] for k, v in P.items() if k in vis and v.get("wearable") and ((v["wearable"].get("protection") or {}).get("amounts"))]
    co = {k: [[e["type"], q(e["amount"])] for e in v["consumable"].get("effects") or [] if e.get("amount")] for k, v in P.items() if k in vis and v.get("consumable")}
    # animaux et minerais
    W = L("world")["entities"]; an = []
    for f, n in (("bear", "Bear"), ("polarbear", "Polar Bear"), ("wolf2", "Wolf"), ("boar", "Boar"), ("stag", "Stag"), ("chicken", "Chicken"), ("crocodile", "Crocodile"), ("tiger", "Tiger"), ("panther", "Panther"), ("simpleshark", "Shark"), ("stone-ore", "Stone Ore"), ("metal-ore", "Metal Ore"), ("sulfur-ore", "Sulfur Ore")):
        x = next((v for k, v in W.items() if k.endswith("/" + f + ".prefab") and (v.get("harvest") or v.get("corpse"))), None)
        if x: an.append([n, x["type"], q(x.get("health") or 0), [[i["item"], q(i["amount"]), next((q(b["amount"]) for b in h.get("finishBonus") or [] if b["item"] == i["item"]), 0)] for h in x.get("harvest") or [] for i in h["items"]], max([sum((a.get("damage") or {}).values()) for a in x.get("attacks") or []] or [0])])
    # monuments : une fiche par nom, la variante la plus fournie
    M = {}
    for f, m in L("monuments")["monuments"].items():
        n = m["name"].strip(); n = "Radtown (safe zone)" if n == "Radtown" and m.get("safeZone") else n.title() if n.islower() or n == "Jungle ruin" else n
        if m["type"] in ("cave", "lake", "mountain", "canyon", "oasis") or n.startswith("monument_") or n.startswith("prevent_") or "Tunnel Link" in n: continue
        cr = collections.Counter(); pnj = 0
        for g in m["spawns"]:
            for c in g["candidates"]:
                b = (c.get("prefab") or "").split("/")[-1][:-7]; k = (g.get("populationLimit") or 0) * (c.get("chance") or 0)
                if re.match(r"(crate_|loot_barrel|oil_barrel|vehicle_parts|foodbox|minecart|codelocked|tech_parts)", b): cr["loot_barrel_1" if b == "loot_barrel_2" else b] += k
                elif "scientist" in b: pnj += k
                elif b.startswith("keycard_"): cr[b.split("_")[1] + "card"] += k
        fc = collections.Counter(x["class"] for x in m["facilities"]); o = [n, 1 if m.get("safeZone") else 0, {k: round(v, 1) for k, v in cr.items() if v >= .05}, round(pnj), dict(fc), sorted({c["code"] for c in m["cameras"] if c.get("code")}), sorted({p["accessLevel"] for p in m["puzzles"] if p["class"] == "CardReader" and p.get("accessLevel")}), max([r.get("tier") or 0 for r in m["radiation"]] or [0]) if m["radiation"] else -1]
        if (o[2] or o[4] or o[5] or o[3]) and (n not in M or sum(o[2].values()) + len(o[5]) > sum(M[n][2].values()) + len(M[n][5])): M[n] = o
    ve = [[v["name"], [[o["sell"], o["amount"], o["currency"], o["price"]] for o in v["orders"] if o.get("price") and not o.get("randomPrice")]] for v in L("vending") if "Primitive" not in v["name"] and not v["name"].startswith("Hapis")]
    meta = L("meta"); lo = L("loot")["containers"]; pr = L("loot-probabilities")["containers"]; T = {}
    CT = ["crate_basic", "crate_normal_2", "crate_normal", "crate_elite", "crate_tools", "crate_normal_2_food", "crate_normal_2_medical", "crate_mine", "crate_shore", "crate_basic_jungle", "crate_cannons", "crate_underwater_basic", "crate_underwater_advanced", "vehicle_parts", "foodbox", "minecart", "loot_barrel_1", "oil_barrel", "trash-pile-1", "roadsign1", "food_cache_001", "crate_ammunition", "crate_fuel", "crate_medical", "tech_parts_1", "tech_parts_2", "supply_drop", "codelockedhackablecrate", "heli_crate", "bradley_crate"]
    for c in CT:
        k = next((k for k in pr if k.endswith("/" + c + ".prefab")), None)
        if k: T[c] = [lo[k].get("scrap") or 0, sorted([[x["item"], round(x["chance"], 5), round(x["expectedAmount"], 3), x["min"], x["max"]] for x in pr[k] if x["item"] in nom], key=lambda x: -x[1])]
    te = [[t["name"], t["workbench"], [[n["id"], n["inputs"], n.get("item") or "", n.get("scrap") or 0] for n in t["nodes"]]] for t in L("techtree") if t.get("vanilla")]
    if len(it) < 800 or len(ra) < 200 or len(T) < 25 or len(we) < 25 or len(M) < 20: raise ValueError(f"données Rust incomplètes {len(it)} {len(ra)} {len(T)} {len(we)} {len(M)}")
    json.dump({"c": T, "t": te, "d": de}, open(os.path.join(C, "jeux_rul.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return {"sha": sha, "b": meta["build"], "up": meta["updated"][:10], "i": it, "h": {k: nom[k] for k in {x[0] for t in T.values() for x in t[1]} | {n[2] for t in te for n in t[2]} | {o[z] for v in ve for o in v[1] for z in (0, 2)} if k in nom and k not in vis}, "ex": EX, "ra": ra, "we": we, "me": me, "ar": ar, "co": co, "an": an, "mo": list(M.values()), "ve": ve, "rc": [[r["type"], r["efficiency"], r["seconds"]] for r in L("recyclers")]}

# ---------------- Wuthering Waves (WutheringWaves_Data pour les tables, encore.moe pour les personnages et les armes) ----------------
def wuwa():
    import collections
    B = "https://raw.githubusercontent.com/Arikatsu/WutheringWaves_Data/HEAD/"; A = "https://api-v2.encore.moe/api/"; IMG = "https://api-v2.encore.moe/resource/Data"
    old = ancien("ww"); v = js(A + "fr/new")[0]; ver = v["GameVer"] + "/" + v["ResVer"]; KS = ("wwen", "wwk", "wwken", "wwh", "wwhen")
    def manque(L):   # images des nouveautés pas encore mises en ligne par la source
        def f(p):
            try:
                with urllib.request.urlopen(urllib.request.Request(IMG + p + ".webp", headers={"User-Agent": UA}, method="HEAD"), timeout=25) as r: return r.status != 200
            except urllib.error.HTTPError as x: return x.code == 404
            except Exception: return False
        with ThreadPoolExecutor(6) as ex: return [p for p, x in zip(L, ex.map(f, L)) if x]
    if old.get("rv") == ver and "no" in old and all(os.path.exists(os.path.join(C, f"jeux_{k}.json")) for k in KS): old["no"] = manque(old["no"]); return old
    b = lambda n: js(B + "BinData/" + n + ".json"); LG = ("fr", "en")
    TX = {l: {x["Id"]: x["Content"] for x in js(B + f"Textmaps/{l}/multi_text/MultiText.json")} for l in LG}
    img = lambda p: (p or "").replace("https://api-v2.encore.moe/resource/Data", "").replace("https://api.encore.moe/resource/Data", "").split(".")[0]
    def net(s, pr=()):
        s = re.sub(r"\{(\d+)\}", lambda m: str(pr[int(m[1])]) if int(m[1]) < len(pr) else "", s or "")
        s = re.sub(r"\{Male=([^;}]*);Female=([^}]*)\}", r"\1", s); s = re.sub(r"\{Cus:[^}]*\}|\{\w+=?[^}]*\}", "", s)
        s = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>|\\n", "\n", s))); return re.sub(r"\n{3,}", "\n\n", s).strip()
    cn = lambda x: x.get("Content") if isinstance(x, dict) else x
    t = lambda l, k, pr=(): net(TX[l].get(k) or TX["en"].get(k) or "", pr)
    L = js(A + "fr/character")["roleList"]; WL = [w for w in js(A + "fr/weapon")["weapons"]]
    def charge(u):
        for i in range(3):
            try: return js(A + u)
            except Exception:
                if i == 2: raise
                time.sleep(3)
    with ThreadPoolExecutor(4) as ex:
        F = {u: r for u, r in zip(us, ex.map(charge, us))} if (us := [f"{l}/character/{c['Id']}" for l in LG for c in L] + [f"{l}/weapon/{w['Id']}" for l in LG for w in WL]) else {}
    con = lambda I, or_=0: [[i["Key"], i["Value"]] for i in I or []] + ([[2, or_]] if or_ else [])
    rec = {x["RoleId"]: x["RecommendFetterGroups"] for x in b("VisionRecommend/phantomrecommend")}; dev = {x["RoleId"]: x["RecommandWeapon"] for x in b("RoleDev/roledevproject")}
    el = {}; wt = {}; c = []; T = {l: {"c": {}, "w": {}, "e": {}, "g": {}, "m": {}, "el": {}, "wt": {}, "p": {}} for l in LG}; K = {l: {} for l in LG}; vus = set()
    TY = {"Attaques normales": 0, "Compétence résonatrice": 1, "Forte Circuit": 2, "Libération résonatrice": 3, "Compétence d'Intro": 4, "Compétence d'Outro": 5, "Compétence essentielle": 6, "Interruption de tonalité": 7}
    for r in sorted(L, key=lambda r: r["Id"]):
        i = r["Id"]; f = F[f"fr/character/{i}"]; g = F[f"en/character/{i}"]
        if (cn(f["Name"]), f["ElementId"]) in vus or not f.get("Skills") or not f.get("Breaches"): continue
        vus.add((cn(f["Name"]), f["ElementId"])); e, w = f["ElementId"], f["WeaponType"]; el[e] = img(f["ElementIcon"]); wt[w] = img(f["WeaponTypeIcon"])
        st = [round(p["GrowthValues"][-1]["value"], 2) for p in f["Properties"][:3]]
        up = list({TY.get(s["SkillType"], 6): s for s in reversed(f["Skills"]) if len(s["Consumes"]) >= 9}.values()); up.sort(key=lambda s: TY.get(s["SkillType"], 6)); tr = f["SkillTree"]
        c.append({"id": i, "q": f["QualityId"], "e": e, "w": w, "i": img(r["RoleHeadIcon"]), "p": img(f["FormationRoleCard"]), "s": st, "ca": [con(x["BreachConsume"]) for x in f["Breaches"] if x["BreachConsume"]],
                  "ct": [[TY.get(s["SkillType"], 6), [con(x["Consume"]) for x in s["Consumes"] if x["Consume"]]] for s in up], "cx": [con(x["Consume"]) for x in tr if x["Consume"]], "rg": rec.get(i) or [], "rw": dev.get(i) or [], "si": [img(s["Icon"]) for s in f["Skills"]], "tg": [x["TagName"] for x in f["Tags"]][:1]})
        for l, z in (("fr", f), ("en", g)):
            T[l]["el"][e] = z["ElementName"]; T[l]["wt"][w] = z["WeaponTypeName"]; T[l]["c"][i] = [cn(z["Name"]), net(cn(z["NickName"])), [x["TagName"] for x in z["Tags"]]]
            fv = z.get("favorRole") or {}; q = lambda k: net(cn(fv.get(k)))
            K[l][i] = {"d": net(cn(z["Introduction"])), "f": [q("Birthday"), q("Country"), q("Influence"), q("TalentName")], "k": [[net(s["SkillType"]), net(s["SkillName"]), net(s["SkillDescribe"]), [[net(a["attributeName"]), (lambda V: V[0] if len(set(V)) == 1 else V)(a["values"][:10])] for a in s["SkillAttributes"] if a.get("values")]] for s in z["Skills"]],
                       "r": [[net(x["NodeName"]), net(x["AttributesDescription"])] for x in z["ResonantChain"]], "t": [net(x["PropertyNodeTitle"]) + "|" + net(x["PropertyNodeDescribe"]) for x in tr and z["SkillTree"]]}
    ws = []
    for w in WL:
        i = w["Id"]; f = F[f"fr/weapon/{i}"]; g = F[f"en/weapon/{i}"]
        if not f.get("IsShow") or not f.get("WeaponName") or len(f.get("Properties") or []) < 2 or not f.get("Breaches"): continue
        ws.append({"id": i, "t": f["WeaponType"], "q": f["QualityId"], "i": img(w["Icon"]), "s": [str(p["GrowthValues"][-1]["Value"]) for p in f["Properties"][:2]], "ca": [con(x["Consume"], x["GoldConsume"]) for x in sorted(f["Breaches"], key=lambda x: x["Level"]) if x["Consume"]]})
        for l, z in (("fr", f), ("en", g)): T[l]["w"][i] = [z["WeaponName"], net(z.get("ResonName")), net(z["Desc"]), z["Properties"][1]["Name"]]
    # échos et sonates
    PI, PS, FG, FE, RA = b("phantom/phantomitem"), {x["PhantomSkillId"]: x for x in b("phantom/phantomskill")}, b("phantom/phantomfettergroup"), {x["Id"]: x for x in b("phantom/phantomfetter")}, {x["Rare"]: x["Cost"] for x in b("phantom/phantomrarity")}
    G = {}; ec = {}
    for x in PI:
        if x["PhantomType"] != 1 or x["ParentMonsterId"] or x["QualityId"] != 5 or not x.get("FetterGroup") or x["MonsterId"] in ec: continue
        n = t("fr", x["MonsterName"])
        if not n: continue
        s = PS.get(x["SkillId"]) or {}; pr = ((s.get("LevelDescStrArray") or [{}])[-1]).get("ArrayString") or []
        ec[x["MonsterId"]] = [x["MonsterId"], RA[x["Rarity"]], x["FetterGroup"], x["ElementType"], img(x["IconMiddle"]), s.get("SkillCD") or 0]
        for l in LG: T[l]["e"][x["MonsterId"]] = [t(l, x["MonsterName"]), t(l, s.get("DescriptionEx"), pr)]
    ug = {g for x in ec.values() for g in x[2]}
    for x in FG:
        if x["Id"] not in ug: continue
        G[x["Id"]] = [img(x["FetterElementPath"]), [m["Key"] for m in x["FetterMap"]]]
        for l in LG: T[l]["g"][x["Id"]] = [t(l, x["FetterGroupName"]), *[t(l, FE[m["Value"]]["EffectDescription"], FE[m["Value"]]["EffectDescriptionParam"]) for m in x["FetterMap"]]]
    # statistiques principales au niveau 25 (la croissance va de 1 à 5)
    PX = {x["Id"]: x for x in b("property/propertyindex")}; MI = {x["Id"]: x for x in b("phantom/phantommainpropitem")}; gr = max(x["Value"] for x in b("phantom/phantomgrowth") if x["GrowthId"] == 1) / 10000; mp = {}; fx = {}
    for x in b("phantom/phantommainproperty"):
        g = x["RandGroupId"]
        if g // 100 != 5 or g > 503: continue
        a, z = (MI[k] for k in x["PropGroup"]); cost = {501: 4, 502: 3, 503: 1}[g]; pc = a["AddType"] == 2 or PX[a["PropId"]]["IsPercent"]; val = a["StandardProperty"] * gr
        mp.setdefault(cost, []).append([a["PropId"], 1 if pc else 0, round(val / 100 if pc else val, 1)]); fx[cost] = [z["PropId"], round(z["StandardProperty"] * gr)]
    for l in LG: T[l]["p"] = {k: t(l, PX[k]["Name"]) for k in {q[0] for M in mp.values() for q in M} | {q[0] for q in fx.values()}}
    # matériaux
    IT = {x["Id"]: x for x in b("item/iteminfo")}; AC = {x["Id"]: x for x in b("accesspath/accesspath")}
    use = collections.OrderedDict((k, 1) for x in c + ws for a in x["ca"] + x.get("cx", []) + [z for q in x.get("ct", []) for z in q[1]] for k, _ in a)
    m = {}
    for k in list(use) + [43010004, 43020004]:
        x = IT.get(k)
        if not x: continue
        m[k] = [x["QualityId"], k // 100000, img(x["IconMiddle"])]
        for l in LG: T[l]["m"][k] = [t(l, x["Name"]), list(dict.fromkeys(q for q in (t(l, AC[a]["Description"]) for a in x["ItemAccess"] if a in AC) if q))[:6]]
    RX = [x for x in b("role_level/rolelevelconsume") if x["ConsumeGroupId"] == 10001]; WX = b("weapon/weaponlevel"); lim = [20, 40, 50, 60, 70, 80, 90]
    xr = [sum(x["ExpCount"] for x in RX if x["Level"] <= n) for n in lim]; xw = {q: [sum(x["Exp"] for x in WX if x["LevelId"] == q and x["Level"] < n) for n in lim] for q in (3, 4, 5)}
    # succès
    AG = {x["Id"]: x for x in b("achievement/achievementgroup") if x.get("Enable")}; H = {l: {} for l in LG}; h = []
    for x in b("achievement/achievement"):
        if x["GroupId"] not in AG or not t("fr", x["Name"]): continue
        h.append([x["Id"], x["GroupId"], 1 if x["Hidden"] else 0])
        for l in LG: H[l][x["Id"]] = [t(l, x["Name"]), t(l, x["Desc"])]
    hg = {l: {g: t(l, AG[g]["Name"]) for g in {x[1] for x in h}} for l in LG}
    if len(c) < 50 or len(ws) < 90 or len(ec) < 100 or len(G) < 20 or len(h) < 900: raise ValueError(f"données Wuthering Waves incomplètes {len(c)} {len(ws)} {len(ec)} {len(G)} {len(h)}")
    def W(n, d): json.dump(d, open(os.path.join(C, f"jeux_{n}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    W("wwen", T["en"]); W("wwk", K["fr"]); W("wwken", K["en"]); W("wwh", {"h": h, "g": hg["fr"], "T": H["fr"]}); W("wwhen", {"g": hg["en"], "T": H["en"]})
    no = manque(sorted({p for p in [q for x in c for q in (x["i"], x["p"], *x["si"])] + [x["i"] for x in ws] + [x[4] for x in ec.values()] + [x[0] for x in G.values()] + [x[2] for x in m.values()] if p}))
    return {"no": no, "rv": ver, "ver": ".".join(v["GameVer"].split(".")[:2]), "u": IMG, "c": c, "w": ws, "x": list(ec.values()), "g": G, "m": m, "mp": mp, "fx": fx, "el": el, "wt": wt, "xr": xr, "xw": xw, "T": T["fr"]}

# ---------------- Arknights: Endfield (rmxlinux/EndfieldData pour les tables, arknights-tracker pour les images) ----------------
def endfield():
    import collections
    GA = "https://api.github.com/repos/"; RD, RI = "rmxlinux/EndfieldData", "ivaqis/arknights-tracker"; KS = ("efen", "efk", "efken", "efx", "efxen")
    old = ancien("ef"); s1 = js(GA + RD + "/commits?per_page=1")[0]; s2 = js(GA + RI + "/commits?per_page=1&path=arknights-tracker/static/images")[0]["sha"]; ver = s1["sha"][:10] + s2[:10]
    if old.get("rv") == ver and all(os.path.exists(os.path.join(C, f"jeux_{k}.json")) for k in KS): return old
    J = lambda n: js(f"https://raw.githubusercontent.com/{RD}/{s1['sha']}/TableCfg/{n}.json"); LG = ("fr", "en"); TX = {"fr": J("I18nTextTable_FR"), "en": J("I18nTextTable_EN")}
    IM = {}; pre = "arknights-tracker/static/images/"
    for x in js(GA + RI + f"/git/trees/{s2}?recursive=1")["tree"]:
        p = x["path"]
        if p.startswith(pre) and p.endswith((".webp", ".png")): IM.setdefault(p[len(pre):].rsplit(".", 1)[0].lower(), p[len(pre):])
    def im(*L): return next((IM[p.lower()] for p in L if p.lower() in IM), "")
    def num(v, f):
        m = re.match(r"0(?:\.(0+|#+))?(%?)", f or "0"); d = len(m[1] or "") if m else 0; pc = bool(m and m[2]); v = v * 100 if pc else v; d = max(d, 2 if abs(v) < 10 else 1 if abs(v - round(v)) > .05 else 0); s = f"{v:.{d}f}"
        return (s.rstrip("0").rstrip(".") if "." in s else s) + ("%" if pc else "")
    def tx(l, i, bb=None):
        i = i["id"] if isinstance(i, dict) else i; s = TX[l].get(str(i)) or TX["en"].get(str(i)) or ""; bb = bb or {}
        def ev(m):
            a, _, f = m[1].partition(":"); e = re.sub(r"[A-Za-z_]\w*", lambda q: repr(float(bb[q[0].lower()])) if q[0].lower() in bb else "?", a)
            if "?" in e or not re.fullmatch(r"[\d.eE+\-*/() ]+", e): return "…"
            try: return num(eval(e, {"__builtins__": {}}), f.strip())
            except Exception: return "…"
        s = re.sub(r"\{([^{}]+)\}", ev, s); s = re.sub(r"<[^>]*>", "", s); return re.sub(r"\n{3,}", "\n\n", s.replace("\\n", "\n")).strip()
    bbd = lambda L: {q["key"].lower(): q["value"] for q in L or []}
    I = J("ItemTable"); JW = J("SystemJumpTable"); XT = J("TextTable"); SK = J("SkillPatchTable"); PT = J("PotentialTalentEffectTable"); GR = J("CharGrowthTable"); SC = J("SpaceshipCharSkillTable"); SS = J("SpaceshipSkillTable"); PO = J("CharacterPotentialTable"); WR = J("CharWpnRecommendTable")
    N = {l: {k: {} for k in ("c", "w", "q", "s", "m", "b", "p", "e", "t", "a", "st")} for l in LG}; K = {l: {} for l in LG}; use = collections.OrderedDict()
    def con(L, g=0):
        r = [[x["id"], x["count"]] for x in L or [] if x.get("count")] + ([["item_gold", g]] if g else [])
        for k, _ in r: use[k] = 1
        return r
    for k, x in J("CharProfessionTable").items():
        for l in LG: N[l]["p"][k] = tx(l, x["name"])
    CT = J("CharTypeTable"); el = {k: "#" + x["color"] for k, x in CT.items()}
    for k, x in CT.items():
        for l in LG: N[l]["e"][k] = tx(l, x["name"])
    for k in "12356":
        for l in LG: N[l]["t"][k] = tx(l, XT[f"LUA_WEAPON_TYPE_{k}"])
    AT = J("AttributeShowConfigTable")
    for k, x in AT.items():
        for l in LG: N[l]["a"][k] = tx(l, (x.get("list") or [x])[0]["name"])
    AN = {1: "maxhp", 3: "def", 9: "criticalrate", 17: "normalattackdamageincrease", 29: "healoutputincrease", 32: "normalskilldamageincrease", 39: "str", 40: "agi", 41: "wisd", 42: "will", 50: "physicaldamageincrease", 51: "firedamageincrease", 52: "pulsedamageincrease", 53: "crystdamageincrease", 54: "naturaldamageincrease", 87: "physicalandspellinflictionenhance"}
    c = []; GT = [0, 1, 3, 2]
    for i, x in J("CharacterTable").items():
        if i in ("chr_0002_endminm", "chr_9000_endmin"): continue
        g = GR[i]; at = {round(a["Attribute"]["attrs"][0]["attrValue"]): {q["attrType"]: q["attrValue"] for q in a["Attribute"]["attrs"]} for a in x["attributes"]}[90]; nd = g["talentNodeMap"]; gs = sorted(g["skillGroupMap"].values(), key=lambda q: GT.index(q["skillGroupType"]) if q["skillGroupType"] in GT else 9)
        cb = sorted((v for v in nd.values() if v["nodeType"] == 1), key=lambda v: int(re.sub(r"\D", "", v["nodeId"]))); up = {}
        for q in g["skillLevelUp"]: up.setdefault(q["skillGroupId"], []).append((q["level"], con(q["itemBundle"], q["goldCost"])))
        c.append({"id": i, "q": x["rarity"], "p": x["profession"], "e": x["charTypeId"], "w": x["weaponType"], "a": [x["mainAttrType"], x["subAttrType"]], "i": im("operators/preview/icon_" + i), "g": im("operators/receptionroom/poster_" + i, "operators/preview/icon_" + i),
                  "s": [round(at.get(k, 0)) for k in (1, 2, 39, 40, 41, 42)], "ca": [con(v["requiredItem"]) for v in cb], "ct": [[q for _, q in sorted(up.get(v["skillGroupId"], []), key=lambda z: z[0])] for v in gs], "cn": [con(v["requiredItem"]) for v in nd.values() if v["nodeType"] in (3, 4, 5)], "ce": [con(v["requiredItem"]) for v in nd.values() if v["nodeType"] == 2],
                  "r": [WR.get(i, {}).get(k) or [] for k in ("weaponIds1", "weaponIds2", "weaponIds3")], "si": [im("operators/skills/" + v["icon"]) for v in gs]})
        bon = collections.OrderedDict()
        for v in nd.values():
            if v["nodeType"] == 3:
                for q in v["attributeNodeInfo"]["attributeModifiers"]: bon[q["attrType"]] = round(bon.get(q["attrType"], 0) + q["attrValue"], 4)
        c[-1]["bn"] = [[k, v] for k, v in bon.items()]
        for l in LG:
            N[l]["c"][i] = tx(l, x["name"]); sk = []
            for v in gs:
                rows = []; bb = {}
                for sid in v["skillIdList"]:
                    b = (SK.get(sid) or {}).get("SkillPatchDataBundle") or []
                    if not b: continue
                    bb = {**bbd(b[-1]["blackboard"]), **bb}
                    for j, d in enumerate(b[0]["subDescDataList"]):
                        V = [z["subDescDataList"][j]["desc"] for z in b if len(z["subDescDataList"]) > j]; rows.append([tx(l, d["name"]), V[0] if len(set(V)) == 1 else V])
                rows = [r for r in rows if r[0]]; b = ((SK.get(v["skillIdList"][0]) or {}).get("SkillPatchDataBundle") or [{}])[-1]
                sk.append([tx(l, v["name"]), v["skillGroupType"], tx(l, v["desc"], bb), rows, round(b.get("costValue") or 0) if v["skillGroupType"] else 0, round(b.get("coolDown") or 0, 1)])
            def pte(k):
                p = PT.get(k) or {}; bb = {}
                for q in p.get("dataList") or []:
                    bb.update(bbd(q["attachBuff"]["blackboard"])); bb.update(bbd(q["attachSkill"]["blackboard"])); m = q["skillBbModifier"]
                    if m["bbKey"]: bb[m["bbKey"].lower()] = m["floatValue"]
                    y = q["attrModifier"]; z = q["skillParamModifier"]
                    if y["attrType"] in AN: bb.setdefault(AN[y["attrType"]], y["attrValue"])
                    if z["skillId"] and z["paramType"] in (1, 2):
                        o = ((SK.get(z["skillId"]) or {}).get("SkillPatchDataBundle") or [{}])[-1].get("costValue" if z["paramType"] == 1 else "coolDown") or 0
                        bb.setdefault("costvalue" if z["paramType"] == 1 else "cooldown", o + z["paramValue"] if z["modifyType"] == 1 else z["paramValue"])
                return tx(l, p.get("desc") or 0, bb)
            ta = collections.OrderedDict()
            for v in sorted((v["passiveSkillNodeInfo"] for v in nd.values() if v["nodeType"] == 4), key=lambda v: (v["index"], v["level"])): ta.setdefault(v["index"], [tx(l, v["name"]), []])[1].append(pte(v["talentEffectId"]))
            K[l][i] = {"k": sk, "t": list(ta.values()), "p": [[tx(l, q["name"]), pte(q["potentialEffectId"])] for q in (PO.get(i) or {}).get("potentialUnlockBundle") or [] if "???" not in pte(q["potentialEffectId"])], "f": [[tx(l, SS[q["skillId"]]["name"]), tx(l, SS[q["skillId"]]["desc"])] for q in (SC.get(i) or {}).get("skillList") or [] if q["skillId"] in SS],
                       "d": tx(l, x["profileRecord"][0]["recordDesc"]) if x["profileRecord"] else ""}
    # armes
    WB = J("WeaponBreakThroughTemplateTable"); WU = J("WeaponUpgradeTemplateTable"); WS = J("WeaponUpgradeTemplateSumTable"); w = []; xw = {}
    for i, x in J("WeaponBasicTable").items():
        p = im("weapons/" + i)
        if not p or i not in I: continue
        U = WU[x["levelTemplateId"]]["list"]; S = WS[x["levelTemplateId"]]["list"]; B = [b for b in WB[x["breakthroughTemplateId"]]["list"] if b["breakthroughShowLv"]]; sk = x["weaponSkillList"]; r = str(x["rarity"])
        xw.setdefault(r, [[S[n - 1]["lvUpExpSum"], S[n - 1]["lvUpGoldSum"]] for n in (20, 40, 60, 80, 90)])
        w.append({"id": i, "q": x["rarity"], "t": x["weaponType"], "i": p, "a": round(U[-1]["baseAtk"]), "ca": [con(b["breakItemList"], b["breakthroughGold"]) for b in B]})
        for l in LG:
            Z = []
            for k in sk:
                b = (SK.get(k) or {}).get("SkillPatchDataBundle") or []
                if b: Z.append([tx(l, b[0]["skillName"]).split(" [")[0], [tx(l, y["description"], bbd(y["blackboard"])) for y in b]])
            N[l]["w"][i] = [tx(l, I[i]["name"]), Z]
    # équipement
    F = J("EquipFormulaTable"); CH = J("EquipFormulaChainTable"); ST = J("EquipSuitTable"); q = []; s = {}; out = {f["outcomeEquipId"]: k for k, f in F.items()}
    for k, x in ST.items():
        y = x["list"][0]; s[k] = [y["equipCnt"], im("suitLogoW/" + y["suitLogoName"])]; b = ((SK.get(y["skillID"]) or {}).get("SkillPatchDataBundle") or [None])[-1]
        for l in LG: N[l]["s"][k] = [tx(l, y["suitName"]), tx(l, b["description"], bbd(b["blackboard"])) if b else ""]
    for i, x in J("EquipTable").items():
        D = x["displayBaseAttrModifier"]; pc = lambda v: v
        q.append({"id": i, "q": I[i]["rarity"], "p": x["partType"], "l": x["minWearLv"], "s": x["suitID"] or "", "i": im("equipment/" + I[i]["iconId"]), "d": round(D["attrValue"]), "a": [[y["attrType"] or y["compositeAttr"], y["attrValue"], (y["enhancedAttrValues"] or [0])[-1], y["modifierType"]] for y in x["displayAttrModifiers"]]})
        for l in LG: N[l]["q"][i] = tx(l, I[i]["name"])
    CA = J("CompositeAttributeShowConfigTable")
    for k, x in CA.items():
        y = (x.get("list") or [x])[0]
        for l in LG: N[l]["a"][k] = tx(l, y["name"])
    # usine
    BT = J("FactoryBuildingTable"); BI = J("FactoryBuildingItemTable"); b = {}; MC = J("FactoryMachineCraftTable"); g1 = lambda L: con([z for a in L for z in a["group"]]); r = []
    for k, x in MC.items():
        if x["machineId"] not in BT: continue
        z = [x["machineId"], x["progressRound"], g1(x["ingredients"]), g1(x["outcomes"]), 1 if x["gasEnv"] else 0]
        if z not in r: r.append(z)
    mine = {}
    for t in ("FactoryMinerTable", "FactoryGasMinerTable"):
        for k, x in J(t).items():
            for y in x["mineable"]: use[y["miningItemId"]] = 1; mine.setdefault(y["miningItemId"], []).append([k, round(60000 / x["msPerRound"] * y["produceRate"], 2)])
    for k, x in J("FactoryFluidPumpInTable").items():   # eau et acide : pompés dans la nature
        for y in x["enableLiquidIds"]:
            if y in ("item_liquid_water", "item_liquid_acid"): use[y] = 1; mine.setdefault(y, []).append([k, round(60000 / x["msPerRound"], 2)])
    hub = {}
    for x in J("FactoryHubCraftTable").values(): hub[x["outcomes"][0]["id"]] = [con(x["ingredients"]), x["outcomes"][0]["count"]]
    b2 = {x["buildingId"]: k for k, x in BI.items() if "buildingId" in x}
    for k, x in BT.items():
        it = b2.get(k); ic = im(*(["items/" + I[it]["iconId"], "items/items/" + I[it]["iconId"]] if it in I else []), "buildings/icons/" + x["iconOnPanel"])
        if not tx("fr", x["name"]) or not ic or not (it in hub or any(z[0] == k for z in r)): continue
        b[k] = [ic, x["powerConsume"], x["range"]["width"], x["range"]["depth"], *(hub.get(it) or [[], 1])]
        for l in LG: N[l]["b"][k] = [tx(l, x["name"]), tx(l, x["desc"])]
    r = [z for z in r if z[0] in b]
    # ventes aux avant-postes, niveau le plus haut
    v = {}
    for k, x in J("SettlementBasicDataTable").items():
        L = x["settlementLevelMap"]; n = max(L, key=int); y = L[n]; Z = sorted(([z["itemId"], z["rewardMoneyCount"]] for z in y["settlementTradeItemMap"].values() if not z["activityId"] and not z["timeId"]), key=lambda z: -z[1])
        for z in Z: use[z[0]] = 1
        v[k] = [x["domainId"], int(n), y["moneyMax"], Z]
        for l in LG: N[l]["st"][k] = tx(l, x["settlementName"])
    for l in LG:
        for k, x in J("DomainDataTable").items() if l == "fr" else DD.items(): N[l]["st"][k] = tx(l, x["domainName"])
        if l == "fr": DD = J("DomainDataTable")
    # ennemis
    EA = J("EnemyAttributeTemplateTable"); ED = J("WikiEnemyDropTable"); AB = J("EnemyAbilityDescTable"); en = []; X = {l: {"e": {}, "a": {}, "g": {}} for l in LG}
    for k, x in J("EnemyTemplateDisplayInfoTable").items():
        a = EA.get(k) or {}; dr = (ED.get(k) or {}).get("dropItemIds") or []
        if not tx("fr", x["name"]): continue
        for z in dr: use[z] = 1
        at = {y["attrType"]: y["attrValue"] for y in (a.get("levelIndependentAttributes") or {}).get("attrs", [])}
        en.append({"id": k, "t": x["displayType"], "i": im("enemies/adventure_" + k, "enemies/" + k), "r": [round(at.get(z, 0)) for z in (94, 98, 97, 96, 95)], "d": dr})
        for l in LG: X[l]["e"][k] = [tx(l, x["name"]), tx(l, x["description"]), [z for z in (tx(l, (AB.get(y) or {}).get("description") or 0) for y in x["abilityDescIds"]) if z]]
    # succès
    AG = {}; h = []
    for k, x in J("AchievementTypeTable").items():
        for y in x["achievementGroupData"]:
            AG[y["groupId"]] = k
            for l in LG: X[l]["g"][k] = tx(l, x["categoryName"])
    for k, x in J("AchievementTable").items():
        if x["groupId"] not in AG or not tx("fr", x["name"]): continue
        L = [x["levelInfos"][n] for n in sorted(x["levelInfos"], key=int)]; h.append([k, AG[x["groupId"]], im(f"achievments/{k}_lv0{L[-1]['achieveLevel']}", f"achievments/{k}", f"achievments/{k}_lv01")])
        for l in LG: X[l]["a"][k] = [tx(l, x["name"]), "\n".join(z for z in (tx(l, z["desc"]) for z in L[-1]["conditions"]) if z) or tx(l, L[-1]["completeDesc"])]
    # objets cités
    EX = {k: y["expGain"] for k, y in J("ExpItemDataMap").items()}
    for k in ("item_expcard_stage1_high", "item_expcard_stage2_high", "item_weapon_expcard_high"): use[k] = 1
    m = {}
    for k in use:
        x = I.get(k)
        if not x: continue
        m[k] = [x["rarity"], im("items/" + x["iconId"], "items/items/" + x["iconId"], "items/" + k), x["type"]]
        for l in LG: N[l]["m"][k] = [tx(l, x["name"]), tx(l, x["desc"]), list(dict.fromkeys(z for z in (tx(l, JW[y]["desc"]) for y in x["obtainWayIds"] if y in JW) if z))[:6]]
    LV = J("CharLevelUpTable"); xr = []; sm = lambda a, z, f: sum(LV[str(n)][f] for n in range(a, z) if str(n) in LV)
    for n in (20, 40, 60, 80, 90): xr.append([sm(1, min(n, 60), "exp"), sm(60, n, "exp") if n > 60 else 0, sm(1, n, "gold")])
    G = J("GachaCharPoolTypeTable")["0"]; pc = J("GachaCharPoolContentTable"); gp = [[k, x["upCharIds"]] for k, x in J("GachaCharPoolTable").items() if x["type"] == 0 and x["upCharIds"]]
    ga = [G["star6BaseRate"] / 1e6, G["star6RatePromotePullCount"][0], G["star6RatePromoteValue"][0] / 1e6, G["softGuarantee"], G["hardGuarantee"], G["singlePullCostItemCounts"][-1]]
    if len(c) < 30 or len(w) < 70 or len(q) < 200 or len(r) < 250 or len(en) < 80 or len(h) < 150 or len(v) < 4: raise ValueError(f"données Endfield incomplètes {len(c)} {len(w)} {len(q)} {len(r)} {len(en)} {len(h)} {len(v)}")
    def W(n, d): json.dump(d, open(os.path.join(C, f"jeux_{n}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    W("efen", N["en"]); W("efk", K["fr"]); W("efken", K["en"]); W("efx", {"n": en, "h": h, "T": X["fr"]}); W("efxen", X["en"])
    return {"rv": ver, "d": s1["commit"]["author"]["date"][:10], "u": f"https://cdn.jsdelivr.net/gh/{RI}@{s2}/{pre}", "c": c, "w": w, "q": q, "s": s, "m": m, "r": r, "b": b, "mi": mine, "v": v, "el": el, "xr": xr, "xw": xw, "ga": ga, "gp": gp, "T": N["fr"]}

# ---------------- codes gratuits de tous les jeux (hoyo-codes.seria.moe, api.ennead.cc) ----------------
def codes():
    old = ancien("cx"); vu = old.get("vu") or {}; g = {}; j = int(time.time() // 86400)
    for k in ("gi", "sr"): g[k] = [c for c in ((ancien(k).get("live") or {}).get("co") or [])]
    def lots(s):
        o = []
        for z in re.split(r"\s*;\s*", s):
            m = re.match(r"(.+?)\s*[x×*]\s*([\d,]+)$", z.strip())
            if m: o.append([m[1].strip()] * 2 + [int(m[2].replace(",", ""))])
        return o
    try: a = {x["code"].strip(): x.get("rewards") or "" for x in js("https://hoyo-codes.seria.moe/codes?game=nap")["codes"] if x.get("status") == "OK"}
    except Exception: a = {}
    try: b = {x["code"].strip(): "; ".join(x.get("rewards") or []) for x in js("https://api.ennead.cc/mihoyo/zenless/codes")["active"]}
    except Exception: b = {}
    g["zz"] = [[c, lots(b.get(c) or "") or lots(a.get(c) or ""), (c in a) + (c in b)] for c in dict.fromkeys([*a, *b]) if re.fullmatch(r"[A-Za-z0-9]{6,30}", c)] or (old.get("g") or {}).get("zz") or []
    if not any(g.values()): raise ValueError("aucun code")
    # jour où le site a vu chaque code pour la première fois ; 0 = déjà là au premier relevé de ce jeu
    return {"g": g, "vu": {f"{k}:{c[0]}": vu.get(f"{k}:{c[0]}", j if any(x.startswith(k + ":") for x in vu) else 0) for k in g for c in g[k]}}

# ---------------- GTA 6 : carte (lieux GTA6Help CC BY 4.0, GTAVIMap, gtadb.org CC BY 4.0) ----------------
G6_G = [["À collectionner", "🏆"], ["Cartes à collectionner", "🃏"], ["Activités", "🎯"], ["Cascades et courses", "🏁"], ["Crime", "💰"], ["Véhicules et trajets", "🚗"], ["Boutiques", "🛍️"], ["Manger et boire", "🍔"], ["Lieux et bâtiments", "🏙️"]]
# catégorie : (groupe, icône, pluriel, singulier affiché à la place d'un nom générique)
G6_C = {"meteorites": (0, "☄️", "Météorites", "Fragment de météorite"), "cocaine-flamingos": (0, "🦩", "Flamants à la cocaïne", "Flamant à la cocaïne"), "scoop-containers": (0, "🧊", "Conteneurs SCOOP", "Conteneur SCOOP"), "doubloons": (0, "🪙", "Doublons", "Doublons"), "ahol-street-art": (0, "🎨", "Œuvres d’Ahol", ""), "murals": (0, "🖼️", "Fresques 1010", "Fresque 1010"), "underwater": (0, "🤿", "Découvertes sous-marines", ""), "waink-scans": (0, "📡", "Scans WAiNK", ""), "reading": (0, "📚", "Magazines, livres et BD", ""), "style-magazines": (0, "💇", "Magazines de style", ""), "tattoo-magazines": (0, "🐉", "Magazines de tatouage", ""), "luxury-watches": (0, "⌚", "Montres de luxe", ""), "book-swaps": (0, "📖", "Boîtes à livres", "Boîte à livres"), "playlists": (0, "🎵", "Playlists uniques", "Playlist unique"), "kenton-treasures": (0, "🗝️", "Trésors de Kenton", ""), "meditations": (0, "🧘", "Lieux de méditation", ""), "easter-eggs": (0, "👽", "Secrets et mystères", ""),
 **{"cards-" + k: (1, "🃏", v, "") for k, v in {"jack-of-hearts": "Danseuses de Jack of Hearts", "nine1nine": "Danseuses de NINE1NINE", "delights": "Danseuses de Delights", "hooker": "America’s Next Top Hooker", "ratface": "The Legends of Ratface", "eduni": "Ed Comics Universe", "amhero": "Right Wing America’s Hero", "bywrestling": "Backyard Wrestling", "clubfutbol": "Vice City Club de Futbol", "flamingos": "Vice City Flamingos", "manatees": "Vice City Manatees", "narcos": "Vice City Narcos", "penetrators": "Liberty City Penetrators", "swingers": "Liberty City Swingers", "wrath": "Liberty City Wrath", "corkers": "Los Santos Corkers", "panic": "Los Santos Panic", "pounders": "Los Santos Pounders"}.items()},
 "random-events": (2, "❗", "Événements aléatoires", ""), "unique-weapons": (2, "🔫", "Armes uniques", ""), "rare-animals": (2, "🐊", "Animaux rares", ""), "car-meets": (2, "🚙", "Rassemblements auto", ""), "basketball": (2, "🏀", "Paniers de basket", "Panier de basket"), "pool": (2, "🎱", "Billards", "Billard"), "arcade": (2, "🕹️", "Bornes d’arcade", "Borne d’arcade"), "fishing": (2, "🎣", "Coins de pêche", ""), "shooting-ranges": (2, "🎯", "Stands de tir", ""), "gyms": (2, "🏋️", "Salles de sport", ""), "golf": (2, "⛳", "Golfs", ""), "mini-golf": (2, "🏌️", "Mini-golfs", ""),
 "stunt-jumps": (3, "🛹", "Sauts de cascade", "Saut de cascade"), "under-the-bridge": (3, "🌉", "Passages sous les ponts", "Passage sous un pont"), "knife-flights": (3, "✈️", "Vols sur la tranche", "Vol sur la tranche"), "base-jumps": (3, "🪂", "Sauts en parachute", "Saut en parachute"), "drone-races": (3, "🚁", "Courses de drones", ""), "races": (3, "🏁", "Courses", ""), "race-challenges": (3, "⏱️", "Défis de course", ""),
 "safes": (4, "🔒", "Coffres-forts", "Coffre-fort"), "towable-atms": (4, "🏧", "Distributeurs à arracher", "Distributeur à arracher"), "banks": (4, "🏦", "Banques", ""), "jewelry-stores": (4, "💎", "Bijouteries", ""), "payday-loans": (4, "💵", "Prêteurs", ""), "illegal-operations": (4, "🌿", "Trafics", ""), "criminal-compounds": (4, "🏚️", "Repaires criminels", ""), "contacts": (4, "🤝", "Contacts", ""), "pawn-shops": (4, "🧾", "Prêteurs sur gages", ""),
 "standout-vehicles": (5, "🏎️", "Véhicules remarquables", ""), "contact-cars": (5, "🔑", "Voitures pour Randy, Moses et Wyman", ""), "mod-shops": (5, "🔧", "Ateliers de personnalisation", ""), "pay-n-spray": (5, "🧴", "Pay ’n’ Spray", ""), "garages": (5, "🅿️", "Garages", ""), "gas-stations": (5, "⛽", "Stations-service", ""), "ev-chargers": (5, "🔌", "Bornes électriques", "Borne électrique"), "car-washes": (5, "🫧", "Stations de lavage", ""), "train-stations": (5, "🚆", "Gares", ""), "ferry-terminals": (5, "⛴️", "Embarcadères", ""), "bus-stops": (5, "🚌", "Arrêts de bus", "Arrêt de bus"),
 "gun-stores": (6, "🔫", "Armureries", ""), "convenience-stores": (6, "🏪", "Supérettes", ""), "liquor-stores": (6, "🍾", "Magasins d’alcool", ""), "electronics": (6, "📱", "Électronique", ""), "barbers": (6, "💈", "Coiffeurs et beauté", ""), "tattoos": (6, "🖋️", "Tatoueurs", ""), "atms": (6, "💳", "Distributeurs", "Distributeur"), "casual-street": (6, "👕", "Vêtements de ville", ""), "sportswear": (6, "🎽", "Vêtements de sport", ""), "formal": (6, "👔", "Tenues habillées", ""), "souvenir-swimwear": (6, "🩱", "Souvenirs et maillots", ""), "thrift": (6, "🧥", "Friperies", ""), "footwear": (6, "👟", "Chaussures", ""),
 "bars-clubs": (7, "🍸", "Bars et clubs", ""), "cafes": (7, "☕", "Cafés et plats à emporter", ""), "fast-food": (7, "🍔", "Fast-foods", ""), "street-food": (7, "🌭", "Stands et kiosques", ""),
 "safehouses": (8, "🏠", "Planques", ""), "sights": (8, "📸", "Curiosités", ""), "airports": (8, "🛫", "Aéroports", ""), "public-services": (8, "🚓", "Police, hôpitaux et prisons", ""), "marinas": (8, "⚓", "Marinas", ""), "landmark-named": (8, "🏢", "Bâtiments nommés", ""), "landmark-real": (8, "📍", "Inspirés de vrais lieux", "")}
G6_N = {"Attempted Carjacking": "Tentative de car-jacking", "Broken-Down Car": "Voiture en panne", "Bud the Alien Hunter": "Bud, le chasseur d’aliens", "Corrupt Police Shakedown": "Racket de policiers corrompus", "Sobriety Test": "Test d’alcoolémie", "Gang Execution": "Exécution de gang", "Street Ambush": "Embuscade dans la rue", "Couch Trap": "Le piège du canapé", "Informal Target Practice": "Tir improvisé", "Bear Encounter": "Rencontre avec un ours", "Polar Bear Protest": "Manifestation pour les ours polaires", "Van Stuck in the Mud": "Van embourbé", "Tow Truck Scuffle": "Bagarre avec une dépanneuse", "Hunting Accident": "Accident de chasse", "Overpass Vandals": "Vandales sur le pont", "Bridge Jumpers": "Sauteurs du pont", "Kolt & Associates Ambush": "Embuscade de Kolt & Associates", "Burning Car Crash": "Accident et voiture en feu", "Skunk Ape Traces": "Traces du Skunk Ape", "Banana Holdup": "Braquage à la banane", "Roadside Arrest": "Arrestation au bord de la route", "Jet Ski Dog Destination": "Le chien en jet-ski", "Drive-Thru Argument": "Dispute au drive", "Drive-By Shooting": "Fusillade en voiture", "Escape from a Police Stop": "Fuite d’un contrôle de police", "Haunted Road": "Route hantée", "Police Raid": "Descente de police", "Suspicious Abandoned Car": "Voiture abandonnée suspecte", "VR Gamer": "Joueur en réalité virtuelle", "Van Cargo Robbery": "Vol de cargaison dans un van", "Influencer on the Bridge": "Influenceur sur le pont", "Police Drug Bust": "Saisie de drogue", "M7 Gang Initiation": "Initiation du gang M7", "Drunk on a Police Car": "Ivrogne sur une voiture de police", "Botched Robbery": "Braquage raté", "Police Pursuit of the Fox": "La police poursuit le renard", "Roadside Police Search": "Fouille au bord de la route", "Mobility Scooter Robber": "Voleur en scooter médical", "Swamp Witch": "Sorcière du marais", "Late-Night Unloading": "Déchargement nocturne", "Gasoline Bath": "Bain d’essence", "Bank Robbery Getaway": "Fuite après un braquage de banque", "Package Delivery": "Livraison de colis", "Drunken Sea Captain": "Capitaine ivre", "Paleo Bro": "L’adepte du paléo", "Influencers Looking for Trouble": "Influenceurs en quête d’ennuis", "Smuggling Plane Crash": "Crash d’un avion de contrebande", "Crop Dusting Job": "Épandage aérien", "Escaped Prisoners": "Prisonniers évadés", "Car Dealership Theft": "Vol chez un concessionnaire", "Store Holdup": "Braquage de magasin", "Lab Explosion": "Explosion d’un labo", "Mobility Scooter Race": "Course de scooters médicaux", "Smash and Grab": "Casse à la va-vite", "Chimpanzee Sanctuary Protest": "Manifestation au refuge des chimpanzés", "Influencer on the Antenna": "Influenceur sur l’antenne", "Caravan Fight": "Bagarre au camping", "Store Hostage Rescue": "Prise d’otages dans un magasin", "Missing Wife": "L’épouse disparue",
 "Tiger Grouper": "Mérou tigre", "Black Grouper": "Mérou noir", "Hogfish": "Labre capitaine", "Largemouth Bass": "Black-bass à grande bouche", "Black Drum": "Grand tambour", "Channel Catfish": "Barbue de rivière", "Yellowfin Tuna": "Thon jaune", "Cobia": "Cobia", "Mahi-Mahi": "Mahi-mahi", "Green Moray Eel": "Murène verte", "Red Lionfish": "Rascasse volante", "Great Barracuda": "Grand barracuda", "Spotted Moray Eel": "Murène tachetée", "American Eel": "Anguille d’Amérique", "Bluegill": "Crapet arlequin", "Atlantic Herring": "Hareng de l’Atlantique", "Greater Amberjack": "Sériole couronnée", "Striped Bass": "Bar rayé",
 "Selfie Circle": "Cercle des selfies", "Kraken Sculpture": "Sculpture de kraken", "Aquatic Bones": "Ossements", "Sunken Fighter Plane": "Avion de chasse coulé", "Sailboat Wreck": "Épave de voilier", "Sunken Yacht": "Yacht coulé", "Wrecked Sailing Ship": "Épave de grand voilier", "Trolley Car Reefs": "Récif de tramways", "Sunken Helicopter": "Hélicoptère coulé", "Freighter Wreck": "Épave de cargo", "Submerged Fishing Boat": "Bateau de pêche immergé", "Underwater Hotel": "Hôtel sous-marin", "Old Shipwreck": "Vieille épave", "Sunken Passenger Jet": "Avion de ligne coulé", "Sunken Fishing Vessel": "Chalutier coulé", "Wrecked Submarine": "Épave de sous-marin", "Coral Farm": "Ferme de corail", "Downed Private Jet": "Jet privé coulé", "Wrecked Galleon": "Épave de galion",
 "Waterfall Meditation": "Méditation de la cascade", "Water Wheel Meditation": "Méditation de la roue à eau", "Jutting Cliff Meditation": "Méditation de la falaise", "Red Rocks Meditation": "Méditation des roches rouges", "Seaside Meditation": "Méditation du bord de mer", "Swamp Meditation": "Méditation du marais", "Bridge": "Pont", "Train Bridge": "Pont ferroviaire", "Bus Stop": "Arrêt de bus", "Prison Building": "Bâtiment de la prison", "Abandoned Church": "Église abandonnée", "Abandoned Hovercraft": "Aéroglisseur abandonné", "Airfield": "Aérodrome", "Jason's House": "Maison de Jason"}
G6_T = {"Likely the encounter that can pay": "Sans doute la rencontre qui peut rapporter le fusil Hunter’s Laird 350 : deux chasseurs, dont un blessé, à conduire à l’hôpital. Pas toujours active.", "Approximate position": "Position approximative.", "Search area": "Zone de recherche : l’animal se déplace.", "Ultimate Edition owners only": "Réservé à l’Ultimate Edition.", "Where the Cursed Knife": "Début du mystère du couteau maudit. D’après des joueurs : viens vers minuit, avant 4 h, lis le journal de bord dans la maison au nord-ouest, puis prends un bateau vers l’est dans la brume.", "The Assassin Nipper": "L’Assassin Nipper .38, un pistolet silencieux, serait dans une trappe cachée de cette épave. Gratuit, dès le chapitre 1.", "Only shows up if": "N’apparaît que si tu as sauté la première méditation de Lucia, chez Jason, au chapitre 1.", "The Kingfishers W-22": "Le fusil Kingfishers W-22 serait ici, dans une caisse d’armes du grand bâtiment près des quais.", "Reported: the logbook": "Le journal de bord du couteau maudit serait dans cette maison, au nord-ouest du phare St. Lucia."}
def gta6carte():
    import csv, io, statistics
    R = "https://raw.githubusercontent.com/clientswebynite-blip/gta6-leonida-data/"
    sha = js("https://api.github.com/repos/clientswebynite-blip/gta6-leonida-data/commits?per_page=1")[0]["sha"]
    with urllib.request.urlopen(urllib.request.Request(R + sha + "/data/map/places.csv", headers={"User-Agent": UA}), timeout=60) as r: L = list(csv.DictReader(io.StringIO(r.read().decode("utf-8-sig"))))
    cats = list(G6_C); ci = {k: i for i, k in enumerate(cats)}; en = {}
    N, A, T, V = {}, {"": 0}, {}, {}; ix = lambda D, k: D.setdefault(k, len(D)); P = []; ar = {}; inconnu = set()
    for x in L:
        k = x["category"]
        if k == "landmark-unnamed": continue
        if k not in ci: inconnu.add(k); continue
        en[k] = x["categoryName"]; n = x["name"].strip(); real = x["realPlace"].strip()
        if n == "Unnamed building" and not real: continue
        gen = G6_C[k][3] and (n.lower().rstrip("s") in en[k].lower() or n in ("Cocaine Flamingo", "Scoop Crate", "Doubloons", "Safe", "ATM (Towable)", "ATMs", "Electric chargers", "Arcade machines", "Knife Flight", "Meteorite Fragment", "Base jump", "Stunt jump"))
        a = x["area"] or x["near"]; X, Y = round(float(x["x"])) + 12288, 12288 - round(float(x["y"]))
        note = x["note"].strip(); key = x["key"]; key = key.rsplit("-", 1)[1] if key.startswith("game:") else key.replace("gtadb:", "").replace("gta6help:", "")
        p = [ci[k], X, Y, key, -1 if gen else ix(N, n), ix(A, a)]
        if note or real: p.append(ix(T, note) if note else -1)
        if real: p.append(ix(V, real.removesuffix(", USA")))
        P.append(p)
        if a and x["source"] == "gtadb":
            z = [s.strip() for s in a.split(",")]; ar.setdefault((0, z[-1]), []).append((X, Y))
            if len(z) > 1: ar.setdefault((1, z[-2] if z[-1] in ("Vice City", "Vice Beach") else z[0]), []).append((X, Y))
    if inconnu: print("gta6 : catégories inconnues", inconnu)
    keys = [p[3] for p in P]; assert len(P) > 7000 and len(set(keys)) == len(keys), ("carte GTA 6 incomplète", len(P), len(keys) - len(set(keys)))
    lb = [[n, round(statistics.median(a for a, _ in v)), round(statistics.median(b for _, b in v)), 1 if "Raceway" in n else l] for (l, n), v in ar.items() if len(v) >= (40 if l == 0 else 18) and not re.search(r"County|Route|Highway|Expressway|Causeway|\bAve|\bSt$|\bBlvd|\d", n)]
    mois = max(x["lastChecked"] for x in L)
    note = lambda t: "Code " + t[5:] if t.startswith("Code ") else next((v for k, v in G6_T.items() if t.startswith(k)), t)
    return {"maj": mois, "g": G6_G, "c": [[k, *G6_C[k][:4], en.get(k, "")] for k in cats], "n": list(N), "f": {str(i): G6_N[n] for n, i in N.items() if n in G6_N}, "a": list(A), "t": [[t, note(t)] for t in T], "v": list(V), "p": P, "lb": lb}

# ---------------- Hades II (fiches et illustrations : Neonsy/NeonHades2, Apache-2.0 ; effets traduits dans hades2_fr.json) ----------------
def hades2():
    import base64, collections, io
    R0 = "https://raw.githubusercontent.com/Neonsy/NeonHades2/"; co = js("https://api.github.com/repos/Neonsy/NeonHades2/commits?per_page=1&path=project/web/src/content/publication.json")[0]; sha = co["sha"]
    FR = json.load(open(os.path.join(B, "hades2_fr.json"), encoding="utf-8")); PF = FR.pop("_p"); V = 3   # V : à augmenter quand le format change
    vieux = ancien("ht")
    if vieux.get("sha") == sha and vieux.get("fmt") == V and os.path.exists(os.path.join(C, "jeux_hten.json")) and "-f" not in sys.argv: return vieux
    pub, art = js(R0 + sha + "/project/web/src/content/publication.json"), js(R0 + sha + "/project/web/src/content/artwork-production-manifest.json")
    R, KE = {}, {}
    for r in pub["records"]: t = r["recordType"].split("/")[1]; R.setdefault(t, {})[r["id"]] = {f["id"].split("/")[-1]: f["value"] for f in r["fields"]}
    A = {}
    for a in art["assets"].values():
        s = (a.get("delivery") or {}).get("source")
        if s:
            for k in a["recordKeys"]: A.setdefault(k.split("/", 1)[1], s)
    EN, manque = {}, []
    def T(s):
        s = (s or "").strip(); f = FR.get(s)
        if s and not f: manque.append(s); return s
        if s: EN[f] = s
        return f or ""
    faire = {}
    def I(k, px=128):
        s = A.get(k)
        if s: faire["h" + str(px) + s[4:-5]] = (s, px); return "\0h" + str(px) + s[4:-5]
        return ""
    RO = ["Common", "Rare", "Epic", "Heroic", "Legendary", "Duo"]
    # valeur affichée et unité, multiplicateurs du joueur à 1
    def lire(z):
        r = z["resolution"]; s = z["source"].get("value")
        if r["kind"] == "resolved":
            v = r["value"]
            if isinstance(v, (int, float)) and isinstance(s, (int, float)) and abs(v - s) > 1e-6 and v > 1.5 and any(abs(v - x) < .6 for x in ((s - 1) * 100, s * 100, (1 - s) * 100)): return v, "%"
            return v, ""
        x = r["expression"]
        if not isinstance(s, (int, float)): return None, ""
        if "LuckMultiplier) * 100" in x or "* HealingMultiplier * 100" in x or "OlympianBoonCount" in x: return round(s * 100, 2), "%"
        if "UniqueGodCount" in x: return round((s - 1) * 100, 2), "%"
        return s, ""
    LAB = {"Damage": "Dégâts", "TooltipDamageBonus": "Bonus de dégâts", "TooltipDamage": "Dégâts", "Chance": "Chances", "DoubleChance": "Chances", "RewardChance": "Chances", "TooltipBonus": "Chances", "TooltipBonusChance": "Chances", "DamageIncrease": "Bonus de dégâts", "TooltipRegen": "Magie rendue", "TooltipManaRecovery": "Magie rendue", "DropManaRestore": "Magie rendue", "TooltipSpeed": "Vitesse", "TooltipAmount": "Armure", "MaxStrikes": "Éclairs", "TooltipTraitNum": "Niveaux", "TooltipRoomInterval": "Combats nécessaires", "DodgeChance": "Esquive", "BurnIncrease": "Vitesse de Scorch", "TooltipHeal": "PV rendus", "ElementCount": "De chaque élément", "TooltipWeaponSpeed": "Vitesse", "TooltipHealth": "PV", "TooltipMana": "Magie max", "ManaCost": "Magie économisée", "TooltipMoneyRewardIncrease": "Or en plus", "TooltipTotalDamageBonus": "Bonus de dégâts", "TooltipSpeedBonus": "Vitesse", "OlympianMultiplier": "Bonus par dieu", "TooltipAttackBonus": "Bonus de dégâts", "TooltipDodgeBonus": "Par bienfait", "TooltipThreshold": "PV minimum", "BonusDamage": "Puissance", "HealthBonus": "PV max", "ManaBonus": "Magie max", "Cooldown": "Attente", "Amount": "Attente", "Speed": "Vitesse", "BurnDamage": "Scorch", "ReportedDamage": "Dégâts", "Multiplier": "Bonus de dégâts", "HealAmount": "PV rendus", "TooltipLuck": "Chance en plus", "BonusHealth": "Part de la Magie", "DelayedKnockbackModifier": "Effet de Glow", "TooltipCashBonus": "Or en plus", "Stacks": "Scorch", "TooltipHealthConversion": "PV rendus", "Duration": "Durée", "FontAmp": "Bonus de Froth", "FontDamage": "Dégâts de Froth", "TooltipManaReservation": "Magie réservée", "TooltipDiscount": "Réduction", "TooltipPercentIncrease": "Bonus", "DurationExtension": "Durée en plus", "TooltipMultiplier": "Bonus", "TooltipShields": "Coups ignorés", "Modifier": "Bonus",
        "DoorArmor": "Armure par lieu", "RarityValue": "Rareté", "RarityLevel": "Rareté", "TooltipMoney": "Or", "StartingBonus": "Bonus de dégâts", "TooltipDoorHeal": "PV rendus", "IncreasePerRoom": "Par combat", "Levels": "Niveaux", "ManaCount": "Magie max", "Uses": "Utilisations", "TooltipLastStandHealth": "PV rendus", "Count": "Améliorations", "TooltipDuration": "Combats", "SpeedBoost": "Vitesse", "RarityBonus": "Chances", "CardNum": "Cartes", "TooltipSlowDuration": "Durée", "ShieldNum": "Coups ignorés", "Rerolls": "Relances", "TooltipHealthRecovery": "PV rendus", "ReportedLastStands": "Death Defiance", "BlockMultiplier": "Dégâts en moins", "DamageBoost": "Bonus de dégâts", "CritBonusAmount": "Critique", "GrowthValue": "PV et Magie max", "MetaConversionUse": "Utilisations", "ChargePerSecond": "Charge par seconde", "SprintSpeed": "Vitesse", "StartingGold": "Or", "TooltipSpeedIncrease": "Vitesse", "DamageBonus": "Puissance", "SpeedBonus": "Vitesse", "SpeedIncrease": "Vitesse", "Projectiles": "Tirs en plus", "AspectModifier": "Vitesse", "BoonRank": "Niveau des bienfaits", "PulseInterval": "Intervalle", "StackCount": "Charges max", "SplitDamage": "Dégâts", "SprintDamageBonus": "Bonus de dégâts", "TooltipExplosionDamage": "Bonus de dégâts", "Bonus": "Critique"}
    UN = {"Cooldown": "s", "Duration": "s", "DurationExtension": "s", "TooltipSlowDuration": "s", "PulseInterval": "s", "TooltipSpeed": "%", "Speed": "%", "TooltipMultiplier": "%", "SprintSpeed": "%", "IncreasePerRoom": "%", "AspectModifier": "%"}
    SP = {("Super Nova", "Damage"): ("Agrandissement", "%"), ("Heaven Strike", "Damage"): ("Dégâts de Blitz", ""), ("Heaven Flourish", "Damage"): ("Dégâts de Blitz", ""), ("Controlled Burn", "Damage"): ("Dégâts", ""), ("Tough Gain", "Damage"): ("Dégâts en moins", ""), ("Hereditary Bane", "TooltipAmount"): ("Dégâts de Hitch", "%"), ("Uncommon Grace", "TooltipSpeedBonus"): ("Bonus de dégâts", "%"), ("Born Gain", "Amount"): ("Magie réservée", ""), ("Ionic Gain", "Amount"): ("Attente", "s"), ("Hard Target", "TooltipDodgeBonus"): ("Ralentissement", "%"), ("Mutual Destruction", "Chance"): ("Chances par PV manquant", "%"), ("Flame Strike", "TooltipDamage"): ("Scorch", ""), ("Flame Flourish", "TooltipDamage"): ("Scorch", ""), ("Broken Resolve", "Modifier"): ("Effet de Weak", "%"), ("Tranquil Gain", "TooltipManaRecovery"): ("Magie rendue", ""), ("Engraved Pin", "TooltipHealth"): ("PV rendus", ""), ("Knuckle Bones", "Damage"): ("PV du Gardien en moins", "%"), ("Evil Eye", "Damage"): ("Bonus de dégâts", "%"), ("White Antler", "Chance"): ("Critique", "%"), ("Aspect of Nergal", "Count"): ("Coups nécessaires", ""), ("Aspect of Melinoë", "Damage"): ("Puissance", ""), ("Aspect of Anubis", "TooltipSpeed"): ("Bonus", "%"), ("Aspect of the Morrigan", "Damage"): ("Dégâts du rituel", ""), ("Aspect of Selene", "ManaCost"): ("Magie nécessaire", ""), ("The Sorceress", "TooltipDamageBonus"): ("Vitesse", "%"), ("Aspect of Medea", "DamageIncrease"): ("Bonus de dégâts", "%"), ("Metallic Droplet", "Duration"): ("Durée", "s"), ("Aspect of Charon", "TooltipDamage"): ("Bonus de dégâts", "%"), ("Local Climate", "TooltipDamage"): ("Bonus de dégâts", "%"), ("Hydraulic Might", "TooltipDamage"): ("Bonus de dégâts", "%")}
    SKIP = {"PlayerArmor", "UnmodifiedCooldown", "TotalOlympianMultiplier", "TooltipTotalDodgeBonus", "CurrentMultiplier"}
    def vals(nom, L, niv=1):
        G, U = collections.OrderedDict(), {}
        for q in L:
            for z in q["result"].get("values", []):
                if z["id"] in SKIP: continue
                a, u = lire(z); G.setdefault(z["id"], {}).setdefault((RO.index(q["rarity"]), q["level"]), {})[q["endpoint"]] = a; U[z["id"]] = U.get(z["id"]) or u
        out = []
        for i, g in G.items():
            t = {k: v["fixed"] if "fixed" in v else v.get("maximum") if v.get("minimum") == v.get("maximum") else f"{v.get('minimum')}-{v.get('maximum')}" for k, v in g.items()}
            if len(set(map(str, t.values()))) < 2: continue
            lab, un = SP.get((nom, i)) or (LAB.get(i), UN.get(i) or U[i])
            if not lab: manque.append(f"valeur {i} ({nom})"); continue
            if lab == "Dégâts" and un == "%" : lab = "Bonus de dégâts"
            f = lambda v: abs(v) if isinstance(v, (int, float)) else {"MetaRank1": "I", "MetaRank2": "II", "MetaRank3": "III"}.get(v, v)
            rs = sorted({k[0] for k in t}); M = [[f(t.get((r, l))) for l in range(1, niv + 1) if t.get((r, l)) is not None] for r in rs]
            if nom == "Stutter Step": M = [m[:1] for m in M]
            out.append([lab, un, rs, M])
        return out
    ref = lambda L: [x["id"] for x in L or []]; cout = lambda L: [[x["resource"]["id"], x["amount"]] for x in L or []]
    DI = {"Aphrodite": "Aphrodite", "Apollo": "Apollon", "Ares": "Arès", "Demeter": "Déméter", "Hephaestus": "Héphaïstos", "Hera": "Héra", "Hermes": "Hermès", "Hestia": "Hestia", "Poseidon": "Poséidon", "Zeus": "Zeus", "Chaos": "Chaos", "Arachne": "Arachné", "Artemis": "Artémis", "Athena": "Athéna", "Circe": "Circé", "Dionysus": "Dionysos", "Echo": "Écho", "Eris": "Éris", "Hecate": "Hécate", "Heracles": "Héraclès", "Icarus": "Icare", "Medea": "Médée", "Narcissus": "Narcisse", "Nemesis": "Némésis", "Odysseus": "Ulysse", "Selene": "Séléné", "Zagreus": "Zagreus", "Prometheus": "Prométhée", "Polyphemus": "Polyphème", "Typhon": "Typhon"}
    fr = lambda n: [DI.get(n, n), n]
    note = lambda t, k: next((v[f].get("rating") for f in v if isinstance(v[f], dict) and v[f].get("rating")), "") if (v := R.get(t, {}).get(k)) else ""
    G = {k: fr(v["name"]) + [I("god:" + k, 240)] for k, v in R["god"].items()}
    SL = {"Melee": "a", "Secondary": "s", "Ranged": "c", "Rush": "r", "Mana": "m"}; boon = {}
    for k, v in R["boon"].items():
        gs = ref(v["god"]); mal = "TrialUpgrade" in gs and v["description"].startswith(("For the next", "The next")) or v["name"] in ("Ordinary", "Rejected")
        e = v.get("elements") or []; e = [x["id"] if isinstance(x, dict) else x for x in (e if isinstance(e, list) else [])]
        q = v.get("prerequisites") or {}; Q = [ref(x) for x in q.get("choiceGroups") or []]
        boon[k] = {"n": v["name"], "g": gs, "k": {"normal": "n", "duo": "d", "legendary": "l", "infusion": "i"}[v["kind"]] if not mal else "x", "s": SL.get((v.get("effects") or {}).get("Slot"), ""), "e": e, "d": T(v["description"]), "r": note("boon-rating", "general:" + k), "q": Q, "v": [] if mal else vals(v["name"], v["level-scaling"], 5), "i": I("boon:" + k)}
    ham = {k: {"n": v["name"], "w": v["compatibility"]["weapon"]["id"], "d": T(v["description"]), "a": ref(v["compatibility"]["requiredAspects"]) or ref(v["compatibility"]["allowedAspects"]), "i": I("hammer-upgrade:" + k)} for k, v in R["hammer-upgrade"].items()}
    grille = "The Sorceress,The Wayward Son,The Huntress,Eternity,The Moon,The Furies,Persistence,The Messenger,The Unseen,Night,The Swift Runner,Death,The Centaur,Origination,The Lovers,The Enchantress,The Boatman,The Artificer,Excellence,The Queen,The Fates,The Champions,Strength,Divinity,Judgment".split(",")
    arc = sorted(({"id": k, "n": v["name"], "c": v["grasp-cost"], "d": T(v["description"]), "v": vals(v["name"], v["rank-costs-effects"]["rankEffects"]), "u": cout(v["rank-costs-effects"]["unlockCosts"]), "up": [cout(x["upgradeFromPreviousCosts"]) for x in v["rank-costs-effects"]["ranks"][1:]], "r": note("arcana-rating", k), "i": I("arcana-card:" + k, 230)} for k, v in R["arcana-card"].items()), key=lambda x: grille.index(x["n"]))
    g = R["grasp-progression"]["Grasp"]; emp = [[g["starting-capacity"]["startingCapacity"], []]] + [[x["cumulativeCapacity"], cout(x["costs"])] for x in g["upgrade-series"]]
    rel = {k: {"n": fr(v["character"]), "h": v["gift-track"]["maximumHearts"], "l": v["gift-track"]["eventLockAfterHearts"], "k": (v.get("rewards") or {}).get("id", ""), "i": I("relationship:" + k, 240)} for k, v in R["relationship"].items()}
    kee = {k: {"n": v["name"], "d": T(v["description"]), "v": vals(v["name"], v["rank-effects"]["rankEffects"]), "t": v["rank-effects"].get("chamberThresholds", []), "b": ((v.get("acquisition") or {}).get("relationship") or {}).get("id", ""), "r": (v.get("leveling-priority") or {}).get("priority", ""), "i": I("keepsake:" + k)} for k, v in R["keepsake"].items()}
    arm = {k: {"n": v["name-description"]["name"], "d": T(v["name-description"]["description"]), "c": cout(v["unlock-costs"]), "i": I("weapon:" + k, 230)} for k, v in R["weapon"].items()}
    def guide(k):
        z = R["aspect-guide"][k]; P = lambda L: [[x["reference"]["id"], x["rating"]] for x in L]; sw = z["strengths-weaknesses"]; bv = z["build-variants"]
        arcs = lambda q: ref([x["reference"] for x in q["cards"]])
        return {"q": [T(x) for x in z["playstyle-combat-sequence"]], "p": [T(x) for x in sw["strengths"]], "m": [T(x) for x in sw["weaknesses"]], "f": sw["beginnerDifficulty"], "b": [[x["slot"], x["role"], [y["reference"]["id"] for y in x["preferred"]], [y["reference"]["id"] for y in x["fallback"]]] for x in z["boon-priorities"]], "u": P(z["duo-legendary-targets"]), "h": P(z["hammer-rankings"]), "a": arcs(z["arcana-loadout"]), "as": arcs(bv["safest"]["arcanaLoadout"]), "k": [[x["reference"]["id"], x["stage"]] for x in z["keepsake-route"]], "x": [x["reference"]["id"] for x in z["familiar-hex"]], "r": z["rank-evaluations"]["overallRating"], "rm": next((x["rating"] for x in z["rank-evaluations"]["ranks"] if x["rank"] == "maximum"), ""), "n": {x["context"]: x["rating"] for x in z["context-ratings"]}}
    asp = {k: {"n": v["name"], "w": v["weapon"]["id"], "d": T(v["description"]), "v": vals(v["name"], v["rank-effects"]), "c": [cout(x["costs"]) for x in v["rank-costs"]], "i": I("weapon-aspect:" + k, 230), "g": guide(k)} for k, v in R["weapon-aspect"].items()}
    hx = {k: {"n": v["name"], "d": T(v["base-effect"]["description"]), "m": next((lire(z)[0] for z in v["base-effect"]["effects"][0]["result"].get("values", []) if z["id"] == "ManaCost"), None), "p": [[x["name"], x["category"][0], T(x["description"])] for x in v["path-upgrades"]], "r": note("hex-rating", k), "i": I("hex:" + k)} for k, v in R["hex"].items()}
    voe = {k: {"n": v["name"], "d": T(v["description"]), "r": [[T(x["effect"]), x["fear"]] for x in v["rank-effects"]["ranks"]], "i": I("oath-condition:" + k)} for k, v in R["oath-condition"].items()}
    ni = {v["name"]: k for k, v in R["incantation"].items()}; inc = {}
    for k, v in R["incantation"].items():
        ap = [ni[n] for r in (v["unlock-requirements"] or {}).get("rules", []) if r.startswith("Complete all of these incantations: ") for n in r[36:].rstrip(".").split(", ") if n in ni]; o = v["effects"]["output"]
        inc[k] = {"n": v["name"], "d": T(v["effects"]["description"]), "c": cout(v["costs"]), "a": ap, "o": [o["resource"]["id"], o["amount"]] if o else 0, "x": 1 if v["effects"]["repeatable"] else 0, "i": I("incantation:" + k)}
    res = {k: {"n": v["name"], "i": I("resource:" + k)} for k, v in R["resource"].items()}
    jar = [{"s": v["seed-output"]["seed"]["id"], "p": v["seed-output"]["output"]["id"], "q": v["seed-output"]["amount"], "t": [v["growth"]["growTimeMin"], v["growth"]["growTimeMax"]], "w": v["growth"]["weight"]} for v in R["cultivation"].values()]
    rn = {k: "The Crossroads" if k == "Home" else v["name"] for k, v in R["region"].items()}
    reg = {k: {"n": rn[k], "r": (v.get("route") or {}).get("id", ""), "o": (v.get("route") or {}).get("order", 0), "i": I("region:" + k, 320)} for k, v in R["region"].items() if k != "N_SubRooms"}
    poi = {k: {"z": v["catch-location"]["region"]["id"], "r": v["catch-location"]["rarity"][0], "s": [v["sale"]["currency"]["id"], v["sale"]["amount"]] if v.get("sale") else 0} for k, v in R["fish"].items()}
    fam = {}
    for k, v in R["familiar"].items():
        U = []
        for u in v["abilities-upgrades"]["upgrades"]:
            L = u["ranks"]; D = [T(L[0]["description"])]; a = T(L[-1]["description"]); num = lambda s: re.findall(r"\d+(?:-\d+)?", s)
            for x in L[1:-1]:
                it = iter(num(x["description"])); f = re.sub(r"\d+(?:-\d+)?", lambda m: next(it, m[0]), a) if len(num(a)) == len(num(x["description"])) and num(a) == num(L[-1]["description"]) else a; EN[f] = x["description"]; D.append(f)
            U.append([u["name"], D + [T(L[-1]["description"])], [cout(x["costs"]) for x in L]])
        fam[k] = {"n": v["name"], "u": U, "r": note("familiar-rating", k), "i": I("familiar:" + k, 230)}
    aid = {k: {"n": v["name-description"]["name"], "d": T(v["name-description"]["description"]), "b": v["provider"]["id"], "i": I("encounter-aid:" + k)} for k, v in R["encounter-aid"].items()}
    ami = {k: fr(v.get("name") or v.get("name-description", {}).get("name") or k) + [I("encounter-friend:" + k, 240)] for k, v in R["encounter-friend"].items()}
    for a in aid.values(): ami.setdefault(a["b"], fr(a["b"]) + [I("relationship:NPC_" + a["b"] + "_01", 240)])
    ene = {k: {"n": v["name"], "t": "g" if "guardian" in v["classification"]["classifications"] else "m" if v["classification"]["classifications"] == ["miniboss"] else "n", "z": [x for x in ref(v["classification"]["regions"]) if x != "N_SubRooms"], "p": v["stats"].get("maximum-life") or 0, "a": v["stats"].get("health-buffer") or 0, "i": I("enemy:" + k, 200)} for k, v in R["enemy"].items()}
    typ = {"boon": "b", "encounter-aid": "aid", "hammer-upgrade": "h", "weapon-aspect": "as", "familiar": "fam", "hex": "x", "keepsake": "k"}
    pro = {k: {"n": v["name"], "d": PF.get(v["name"], ""), "l": [[typ[x["recordType"].split("/")[1]], x["id"]] for x in v["objectives"].get("references") or [] if x["recordType"].split("/")[1] in typ], "g": cout(v.get("rewards") if isinstance(v.get("rewards"), list) else [])} for k, v in R["prophecy"].items()}
    ach = {k: {"n": v["name-description"]["name"], "d": T(v["name-description"]["description"])} for k, v in R["achievement"].items()}
    mk = [[v["availability"]["category"][0], cout(v["exchange"]["costs"]), cout([v["exchange"]["receive"]])[0]] for v in R["market-offer"].values()]
    ele = {k: [v["name"], T(v["behavior"]["description"]), I("status-element:" + k)] for k, v in R["status-element"].items()}
    assert len(boon) > 180 and len(inc) > 80 and len(asp) >= 24 and len(arc) == 25 and len(ham) > 80, "données incomplètes"
    # illustrations réduites, gardées en cache
    f = os.path.join(C, "jeux_htimg.json"); IM = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}
    tail = {s: s.replace("/art/", "/art-responsive/256/") for s, _ in faire.values()}
    def img(z):
        k, (s, px) = z
        from PIL import Image
        for u in (("/art-responsive/640/" + s[5:]) if px > 256 else tail[s], tail[s], s):
            try:
                with urllib.request.urlopen(urllib.request.Request(R0 + sha + "/project/web/public" + urllib.parse.quote(u), headers={"User-Agent": UA}), timeout=40) as r: a = Image.open(io.BytesIO(r.read())).convert("RGBA")
                a = a.crop(a.getbbox()) if a.getbbox() else a; a.thumbnail((px, px), Image.LANCZOS); b = io.BytesIO(); a.save(b, "WEBP", quality=72, method=6); return k, "data:image/webp;base64," + base64.b64encode(b.getvalue()).decode()
            except Exception: pass
        return k, ""
    with ThreadPoolExecutor(12) as ex: neuf = {k: v for k, v in ex.map(img, [z for z in faire.items() if not IM.get(z[0])]) if v}
    if neuf: IM.update(neuf); json.dump(IM, open(f, "w", encoding="utf-8"))
    if manque: print("hades2 : textes à traduire", len(manque), manque[:8])
    if "-v" in sys.argv: print("sans image", [k for k in faire if not IM.get(k)][:20], "images", len(faire), sum(len(IM.get(k, "")) for k in faire) // 1000, "ko")
    d = {"sha": sha, "fmt": V, "maj": co["commit"]["committer"]["date"][:10], "g": G, "b": boon, "h": ham, "ar": arc, "gr": emp, "rel": rel, "k": kee, "w": arm, "as": asp, "x": hx, "o": voe, "inc": inc, "res": res, "jar": jar, "reg": reg, "poi": poi, "fam": fam, "aid": aid, "ami": ami, "en": ene, "pro": pro, "ach": ach, "mk": mk, "el": ele}
    d = json.loads(re.sub(r'"\\u0000(h[^"]+)"', lambda m: json.dumps(IM.get(m[1], "")), json.dumps(d)))
    json.dump(EN, open(os.path.join(C, "jeux_hten.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return d

# ---------------- Pokémon Champions (tables et textes : projectpokemon/champout, MIT ; noms : Pokémon Showdown, MIT ; usage : jamesrcode/project-red-data ; images : PokeAPI/sprites) ----------------
def pokechampions():
    import base64, io
    R = "https://raw.githubusercontent.com/"; X = R + "projectpokemon/champout/" + js("https://api.github.com/repos/projectpokemon/champout/commits?per_page=1")[0]["sha"] + "/"
    def tx(u):
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60) as r: return r.read().decode("utf-8")
    liste = lambda d: d if isinstance(d, list) else next(v for v in d.values() if isinstance(v, list))
    noms = ["monsname_syn", "zkn_form_syn", "wazaname", "wazainfo_syn", "tokusei", "tokuseiinfo_syn", "itemname", "iteminfo_syn", "seikaku", "typename"]
    with ThreadPoolExecutor(6) as ex:
        md = dict(zip(("personal", "waza", "waza_learn", "item"), ex.map(lambda f: liste(js(X + f"masterdata/{f}.json")), ("personal", "waza", "waza_learn", "item"))))
        L = [(l, f) for l in ("fra", "usa") for f in noms]
        T = dict(zip(L, ex.map(lambda z: {x["LabelName"]: re.sub(r"\s*\n\s*", " ", x["OriginalText"]).replace("\xa0", " ").strip() for x in js(X + f"rom-txt/{z[0]}/{z[1]}.json")["mSDataSet"]}, L)))
        dex, csv_, us, com = ex.map(tx, [R + "smogon/pokemon-showdown/HEAD/data/pokedex.ts", R + "PokeAPI/pokeapi/master/data/v2/csv/pokemon.csv", R + "jamesrcode/project-red-data/main/stats.json", "https://api.github.com/repos/projectpokemon/champout/commits?per_page=1"])
    us = json.loads(us); com = json.loads(com)[0]["commit"]["committer"]["date"][:10]
    cle = lambda s: re.sub(r"[^a-z0-9]", "", s.lower().replace("é", "e")); api = {l.split(",")[1]: l.split(",")[0] for l in csv_.splitlines()[1:]}
    D = {}
    for m in re.finditer(r"\n\t(\w+): \{(.*?)\n\t\},", dex, re.S):
        b = m[2]; g = lambda r: (re.search(r, b) or [0, ""])[1]; s = re.search(r"baseStats: \{ hp: (\d+), atk: (\d+), def: (\d+), spa: (\d+), spd: (\d+), spe: (\d+)", b)
        if s and not re.search(r"Gmax|Totem|Busted|Cosplay|Rock-Star|Belle|Pop-Star|PhD|Libre|Starter|Bond|Antique|Fancy|Pokeball|Masterpiece|Four|Hangry", g(r'name: "([^"]+)"')): D.setdefault(int(g(r"num: (-?\d+)")), []).append((g(r'name: "([^"]+)"'), tuple(map(int, s.groups())), re.findall(r'"(\w+)"', g(r"types: \[([^\]]+)\]"))))
    nt = lambda l: {str(int(k[-3:]) - (int(k[-3:]) > 9)): v for k, v in T[l, "typename"].items()}; ty, tf = nt("usa"), nt("fra")  # le jeu saute le numéro 9 dans ses textes
    F, FE = T["fra", "zkn_form_syn"], T["usa", "zkn_form_syn"]; P, par, vu, stat = [], {}, set(), ("hp", "atk", "def", "spatk", "spdef", "agi"); ok = {x["id"] for x in md["waza"] if x["available"] == "1"}; lr = {x["id"]: [int(a) for a in x["waza"].split(",") if a in ok] for x in md["waza_learn"]}
    mots = {"Heat": "Heat", "Wash": "Wash", "Frost": "Frost", "Fan": "Fan", "Mow": "Mow", "Combat": "Combat", "Blaze": "Blaze", "Aqua": "Aqua", "Sunny": "Sunny", "Rainy": "Rainy", "Snowy": "Snowy", "Female": "-F", "Curly": "Curly", "Droopy": "Droopy", "Stretchy": "Stretchy", "Low Key": "Low-Key"}
    perdu = []
    for x in md["personal"]:
        if x["is_valid"] != "1": continue
        no = int(x["no"]); s = tuple(int(x[k]) for k in stat); fe = FE.get(x["ms_form_lbl"], ""); fr = F.get(x["ms_form_lbl"], ""); t = list(dict.fromkeys((ty[x["type1"]], ty[x["type2"]])))
        K = [z for z in D.get(no, []) if z[1] == s and sorted(z[2]) == sorted(t)] or [z for z in D.get(no, []) if z[1] == s]
        if len(K) > 1:
            m = next((v for k, v in mots.items() if k in fe), None); K = [z for z in K if m and m in z[0]] or [z for z in K if "-" not in z[0]] or K
        if not K: perdu.append((x["id"], fe)); continue
        en = K[0][0].replace("\\u2019", "’").replace("\\u00e9", "é"); i = cle(en)
        if i in vu: par[x["id"]] = i; continue
        vu.add(i); par[x["id"]] = i; mega = "-Mega" in en
        n = T["fra", "monsname_syn"][x["ms_name_lbl"]]; n = fr if mega and fr else n if not fr or "-" not in en or fr.startswith(("Motif", "Fleur Rouge")) and en != "Floette-Eternal" else fr if fr.startswith("Motisma") else re.sub(r"\(Race (\w+)\)", lambda m: "(" + m[1].lower() + ")", n + fr.removeprefix("Forme")) if re.match(r"Forme (de Paldea|de Galar|de Hisui|d’Alola)", fr) else f"{n} ({fr[0].lower() + fr[1:]})"
        if en in ("Kommo-o", "Hakamo-o", "Jangmo-o", "Porygon-Z", "Ho-Oh"): n = T["fra", "monsname_syn"][x["ms_name_lbl"]]
        a = en.lower().replace("’", "").replace("'", "").replace(". ", "-").replace(".", "").replace(" ", "-").replace("é", "e"); a = {"meowstic-m-mega": "meowstic-male-mega", "meowstic-f-mega": "meowstic-female-mega", "meowstic-f": "meowstic-female", "tauros-paldea-combat": "tauros-paldea-combat-breed", "tauros-paldea-blaze": "tauros-paldea-blaze-breed", "tauros-paldea-aqua": "tauros-paldea-aqua-breed", "indeedee-f": "indeedee-female", "basculegion-f": "basculegion-female", "oinkologne-f": "oinkologne-female"}.get(a, a); num = api.get(a) or str(no)
        P.append({"k": x["id"], "id": i, "n": n, "e": en, "no": no, "t": [next(k for k, v in ty.items() if v == z) for z in t], "s": list(s), "a": list(dict.fromkeys(int(x[k]) for k in ("toku0", "toku1", "toku2") if x[k] not in ("", "0"))), "w": round(int(x["weight"]) / 10, 1), "im": num, "m": lr.get(x["id"], [])})
    if perdu: print("champions : formes non reconnues", perdu[:12])
    par2 = {p["k"]: p for p in P}; O = {}
    for x in md["item"]:
        i = int(x["id"]); e = T["usa", "itemname"].get(x["ms_lbl"], ""); f = T["fra", "itemname"].get(x["ms_lbl"], "")
        if not e: continue
        O[i] = [f, e.replace("’", "'"), int(x["category_a"]), T["fra", "iteminfo_syn"].get(x["ms_lbl_info"], ""), int(x["vp_conversion"])]
        if x["personal_usepoke"]:   # pierre : relie la base et sa Méga
            for b in x["personal_usepoke"].split(","):
                base = par2.get(b); suf = e.rsplit(" ", 1)[-1] if e[-2:] in (" X", " Y", " Z") else ""
                M = [p for p in P if base and p["no"] == base["no"] and "-Mega" in p["e"] and (p["e"].endswith("-" + suf) if suf else not re.search(r"-Mega-[XYZ]$", p["e"]))]
                if base and len(M) > 1: M = [p for p in M if (("-F-" in p["e"]) == base["e"].endswith("-F")) and (base["e"].split("-")[-1] in p["e"] or "Tatsugiri" not in p["e"])] or M
                for p in M[:1]: p.setdefault("b", base["id"]); p["o"] = i; base.setdefault("g", []).append(p["id"]); p["m"] = 0 if p["m"] == base["m"] else p["m"]
    utiles = {a for p in P for a in (p["m"] or [])}; W = {}
    for x in md["waza"]:
        i = int(x["id"])
        if i in utiles: W[i] = [T["fra", "wazaname"][x["ms_lbl"]], T["usa", "wazaname"][x["ms_lbl"]].replace("’", "'"), x["type"], int(x["category"]), int(x["power"] or 0), int(x["accuracy"] or 0), int(x["pp"]), int(x["priority"] or 0), int(x["target"]), int(x["direct"] or 0), T["fra", "wazainfo_syn"].get(x["ms_lbl_info"], "")]
    ab = sorted({a for p in P for a in p["a"]}); A = {a: [T["fra", "tokusei"][f"TOKUSEI_{a:03}"], T["usa", "tokusei"][f"TOKUSEI_{a:03}"].replace("’", "'"), T["fra", "tokuseiinfo_syn"].get(f"TOKUSEIINFO_SYN_{a:03}", "")] for a in ab}
    assert len(P) > 300 and len(W) > 400 and len(O) > 150 and all(p["a"] and p["n"] for p in P), ("données incomplètes", len(P), len(W), len(O))
    # usage : clés anglaises -> numéros du jeu
    ip, iw, ia, io_ = {p["e"]: p["id"] for p in P}, {v[1]: k for k, v in W.items()}, {v[1]: k for k, v in A.items()}, {v[1]: k for k, v in O.items()}
    top = lambda d, m, n: [[m[k], round(v * 100, 1)] for k, v in sorted((d or {}).items(), key=lambda z: -z[1]) if k in m and v >= .005][:n]
    U = [{"p": ip[k], "u": round(v["usage"]["real"] * 100, 2), "a": top(v.get("abilities"), ia, 3), "i": top(v.get("items"), io_, 8), "m": top(v.get("moves"), iw, 10), "s": [[z.split(":")[0], [int(q) for q in z.split(":")[1].split("/")], round(n * 100, 1)] for z, n in sorted((v.get("spreads") or {}).items(), key=lambda z: -z[1])[:5]], "t": top(v.get("teammates"), ip, 8)} for k, v in us["pokemon"].items() if k in ip]
    U.sort(key=lambda z: -z["u"]); jour = us["info"]["generated"][:10]; h = (ancien("cp").get("h") or {}); h[jour] = {z["p"]: z["u"] for z in U}; h = dict(sorted(h.items())[-15:])
    # images réduites, gardées en cache
    f = os.path.join(C, "jeux_cpimg.json"); IM = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}
    def img(z):
        k, u, px = z
        try:
            from PIL import Image
            with urllib.request.urlopen(urllib.request.Request(R + "PokeAPI/sprites/master/sprites/" + u, headers={"User-Agent": UA}), timeout=40) as r: a = Image.open(io.BytesIO(r.read())).convert("RGBA")
            a = a.crop(a.getbbox()) if a.getbbox() else a; a.thumbnail((px, px), Image.LANCZOS); b = io.BytesIO(); a.save(b, "WEBP", quality=74, method=6); return k, "data:image/webp;base64," + base64.b64encode(b.getvalue()).decode()
        except Exception: return k, ""
    slug = lambda s: {"Leek": "stick"}.get(s) or re.sub(r"[^a-z0-9]+", "-", s.lower().replace("'", "")).strip("-")
    faire = [("p" + p["im"], f"pokemon/other/home/{p['im']}.png", 240) for p in P] + [(f"o{i}", f"items/{slug(o[1])}.png", 48) for i, o in O.items()]; faire = [z for z in dict.fromkeys(faire) if not IM.get(z[0])]
    with ThreadPoolExecutor(12) as ex: neuf = {k: v for k, v in ex.map(img, faire) if v}
    if neuf: IM.update(neuf); json.dump(IM, open(f, "w", encoding="utf-8"))
    for p in P: p["i"] = IM.get("p" + p["im"], ""); p.pop("k")
    for i, o in O.items(): o.append(IM.get(f"o{i}", ""))
    if "-v" in sys.argv: print("sans image", [p["e"] for p in P if not p["i"]], [o[1] for o in O.values() if not o[-1]], "sans Méga reliée", [p["e"] for p in P if "-Mega" in p["e"] and "b" not in p])
    json.dump({"m": {i: T["usa", "wazainfo_syn"].get(f"WAZAINFO_SYN_{i:03}", "") for i in W}, "a": {a: T["usa", "tokuseiinfo_syn"].get(f"TOKUSEIINFO_SYN_{a:03}", "") for a in A}, "o": {i: T["usa", "iteminfo_syn"].get(f"ITEMINFO_SYN_{i:03}", "") for i in O}}, open(os.path.join(C, "jeux_cpen.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump({"js": open(os.path.join(B, "pokechamp_calc.js"), encoding="utf-8").read()}, open(os.path.join(C, "jeux_cpc.json"), "w", encoding="utf-8"), ensure_ascii=False)
    N = {T["usa", "seikaku"][k]: v for k, v in T["fra", "seikaku"].items()}
    return {"maj": com, "ty": {k: [tf[k], v] for k, v in ty.items()}, "p": P, "m": W, "a": A, "o": O, "n": N, "u": U, "ui": {"d": jour, "r": us["info"].get("regulation", ""), "e": us["info"].get("teams", 0), "x": 1 if us["info"].get("spreadsEstimated") else 0}, "h": h}

SRC = {"cx": (codes, 0), "cp": (pokechampions, 6), "ht": (hades2, 12), "g6m": (gta6carte, 12), "ru": (rust, 6), "ww": (wuwa, 6), "ef": (endfield, 6), "pw": (palworld, 12), "dt": (dota, 3), "dts": (dota_stats, 0.9), "pe": (poe2, 6), "pep": (poe2_prix, 0.9), "tt": (tft, 6), "sr": (rail, 0), "gi": (genshin, 0), "wa": (warframe, 0), "mh": (wilds, 24), "dd": (dbd, 4), "hd": (helldivers, 0), "pk": (pocket, 12), "g6": (gta, 6), "rb": (roblox, 0.6), "rbb": (rb_badges, 20), "ar": (arc, 20), "are": (arc_ev, 0.6), "ow": (overwatch, 20), "dl": (deadlock, 12)}  # âge maximal en heures

def main(force=(), seuls=()):
    os.makedirs(C, exist_ok=True)
    def un(k):
        f, age = SRC[k]; p = os.path.join(C, f"jeux_{k}.json")
        # copie faite avant l'ajout de l'évolution de la méta : à refaire
        o = ancien(k) if k in ("ow", "dl") else {}
        vieux = (k == "ow" and not o.get("hist")) or (k == "dl" and (not any("ev" in h for h in o.get("heroes") or []) or not any("ord" in h for h in o.get("heroes") or []) or not any("en" in i for i in o.get("items") or [])))
        if (k == "dd" and not os.path.exists(os.path.join(C, "jeux_dden.json"))) or (k == "mh" and not os.path.exists(os.path.join(C, "jeux_mhen.json"))): vieux = True
        if k == "rb" and "ev" not in ancien("rb"): vieux = True
        if k == "ar" and not any("rc" in i for i in ancien("ar").get("items") or []): vieux = True
        if k == "pe" and not all(os.path.exists(os.path.join(C, f"jeux_{x}.json")) for x in ("peen", "pet", "peten", "pem", "pemen")): vieux = True
        if k == "tt" and not os.path.exists(os.path.join(C, "jeux_tten.json")): vieux = True
        if k == "pw" and not all(os.path.exists(os.path.join(C, f"jeux_{x}.json")) for x in ("pwen", "pwo", "pwoen")): vieux = True
        if k == "ef" and not all(os.path.exists(os.path.join(C, f"jeux_{x}.json")) for x in ("efen", "efk", "efken", "efx", "efxen")): vieux = True
        if k == "ww" and not all(os.path.exists(os.path.join(C, f"jeux_{x}.json")) for x in ("wwen", "wwk", "wwken", "wwh", "wwhen")): vieux = True
        if k == "cp" and not all(os.path.exists(os.path.join(C, f"jeux_{x}.json")) for x in ("cpen", "cpc")): vieux = True
        if k == "ht" and not os.path.exists(os.path.join(C, "jeux_hten.json")): vieux = True
        if k == "ru" and not os.path.exists(os.path.join(C, "jeux_rul.json")): vieux = True
        if k == "dt" and not os.path.exists(os.path.join(C, "jeux_dten.json")): vieux = True
        if k not in force and not vieux and os.path.exists(p) and time.time() - os.path.getmtime(p) < age * 3600: return f"{k}: à jour"
        try:
            d = f(); d["at"] = int(time.time() * 1000)
            json.dump(d, open(p + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); os.replace(p + ".tmp", p)
            return f"{k}: ok"
        except Exception as e:
            return f"{k}: erreur {type(e).__name__} {str(e)[:120]}" + (" (ancienne copie gardée)" if os.path.exists(p) else "")
    with ThreadPoolExecutor(13) as ex: print("nouveaux jeux:", " | ".join(ex.map(un, [k for k in SRC if k != "cx" and (not seuls or k in seuls)])))
    if not seuls or "cx" in seuls: print(un("cx"))  # après les autres : reprend les codes de Genshin et Star Rail

if __name__ == "__main__":
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    a = [x for x in sys.argv[1:] if x in SRC]
    main(force=a, seuls=a)
