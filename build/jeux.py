# Récupère les données de Counter-Strike 2, Valorant, League of Legends et Brawl Stars pour le site ESC.
# Chaque jeu est gardé dans cache/jeux_<jeu>.json et n'est retéléchargé qu'une fois par jour (les sources sont lourdes).
# Sources :
#   CS2      : ByMykel/CSGO-API (licence MIT) pour skins et caisses, pnxenopoulos/awpy-data (MIT) pour radars et callouts
#              SteamDatabase/GameTracking-CS2 pour les stats d'armes et les règles d'argent (fichiers du jeu)
#   Valorant : valorant-api.com (API de fans) + vlr.gg (stats des matchs pros : choix des agents par map)
#   LoL      : Data Dragon (données officielles de Riot)
#   Brawl    : api.brawlapi.com (Brawlify)
#   CoD      : codmunity.gg (llms-full.txt publié pour les assistants, classements et pages d'armes autorisées par son robots.txt)
import base64, html, io, json, os, re, sys, time, urllib.request, zipfile

B = os.path.dirname(os.path.abspath(__file__))
# IPv4 d'abord : quand l'IPv6 de la box ne répond pas, Python attendait 60 s à chaque requête
import socket
_gai = socket.getaddrinfo
socket.getaddrinfo = lambda *a, **k: sorted(_gai(*a, **k), key=lambda x: x[0] != socket.AF_INET)
C = os.path.join(B, "cache")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
MAXAGE = 20 * 3600

def raw(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def js(url):
    return json.loads(raw(url).decode("utf-8"))

def txt(x):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x or ""))).strip()

# ---------------- Counter-Strike 2 ----------------
def _det(m):
    return (m[0][0]*(m[1][1]*m[2][2]-m[1][2]*m[2][1]) - m[0][1]*(m[1][0]*m[2][2]-m[1][2]*m[2][0]) + m[0][2]*(m[1][0]*m[2][1]-m[1][1]*m[2][0]))

def _center(planes):
    """centre (x, y) d'une zone décrite par des plans n.p <= d : moyenne des sommets du volume"""
    import itertools
    P = [p for p in planes if len(p) == 4]
    V = []
    for a, b, c in itertools.combinations(P, 3):
        M = [a[:3], b[:3], c[:3]]
        D = _det(M)
        if abs(D) < 1e-9:
            continue
        r = [a[3], b[3], c[3]]
        sol = []
        for k in range(3):
            Mk = [row[:] for row in M]
            for i in range(3):
                Mk[i][k] = r[i]
            sol.append(_det(Mk) / D)
        if all(p[0]*sol[0] + p[1]*sol[1] + p[2]*sol[2] <= p[3] + 0.5 for p in P):
            V.append(sol)
    if not V:
        return None
    return (sum(v[0] for v in V) / len(V), sum(v[1] for v in V) / len(V))

CS_SIDE = {"t": "glock tec9 mac10 ak47 galilar sg556 g3sg1 sawedoff molotov".split(),
           "ct": "hkp2000 usp_silencer fiveseven mp9 aug famas m4a1 m4a1_silencer scar20 mag7 incgrenade".split()}  # used_by_classes dans items_game.txt
def cs2_weap(old=None):
    """armes et règles d'argent : fichiers du jeu suivis par SteamDatabase/GameTracking-CS2"""
    G = "https://raw.githubusercontent.com/SteamDatabase/GameTracking-CS2/master/game/csgo/"
    v = raw(G + "pak01_dir/scripts/weapons.vdata").decode("utf-8")
    cfg = raw(G + "cfg/gamemode_competitive.cfg").decode("utf-8", "ignore")
    names = {w["id"].replace("base_weapon-", ""): w for w in js("https://raw.githubusercontent.com/ByMykel/CSGO-API/main/public/api/en/base_weapons.json")}
    blk = {m[1]: m[2] for m in re.finditer(r"^\t(\w+) = ?\r?\n\t\{\r?\n(.*?)^\t\}", v, re.S | re.M)}
    def f(b, k, d=0):
        x = blk.get(b)
        if x is None:
            return None
        m = re.search(r"^\t\t" + k + r" = (.+?)\r?$", x, re.M)
        if m:
            return m[1].strip()
        q = re.search(r'_base = "(\w+)"', x)
        return f(q[1], k, d + 1) if q and d < 6 else None
    def n(b, k):
        m = re.search(r"-?[\d.]+", f(b, k) or "")
        return float(m[0]) if m else 0
    W = []
    for b in blk:
        if not b.startswith("weapon_") or b not in names or b in ("weapon_c4", "weapon_healthshot") or n(b, "m_nPrice") <= 0:
            continue
        ty = (f(b, "m_WeaponType") or "").strip('"').replace("WEAPONTYPE_", "")
        k = b[7:]
        W.append({"id": k, "n": names[b]["name"], "img": names[b]["image"], "ty": ty, "s": "t" if k in CS_SIDE["t"] else "ct" if k in CS_SIDE["ct"] else "",
                  "p": int(n(b, "m_nPrice")), "d": n(b, "m_nDamage"), "nb": int(n(b, "m_nNumBullets")), "ar": n(b, "m_flArmorRatio"), "hs": n(b, "m_flHeadshotMultiplier"),
                  "rm": n(b, "m_flRangeModifier"), "rg": n(b, "m_flRange"), "ct": n(b, "m_flCycleTime"), "mag": int(n(b, "m_iMaxClip1")), "k": int(n(b, "m_nKillAward")),
                  "v": n(b, "m_flMaxSpeed"), "auto": 1 if f(b, "m_bIsFullAuto") == "true" else 0})
    E = {m[1]: float(m[2]) for m in re.finditer(r"^\s*((?:cash_|mp_startmoney|mp_maxmoney|mp_starting_losses|ammo_grenade_limit)\w*)\s+(-?[\d.]+)", cfg, re.M)}
    for b, k in (("item_kevlar", "kevlar"), ("item_assaultsuit", "casque"), ("item_defuser", "kit")):
        E["p_" + k] = n(b, "m_nPrice")
    if len(W) < 35 or "cash_team_loser_bonus" not in E or not E["p_kevlar"]:
        raise ValueError(f"armes CS2 illisibles ({len(W)})")
    return {"w": W, "e": E}

def cs2():
    A = "https://raw.githubusercontent.com/ByMykel/CSGO-API/main/public/api/en/"
    skins = js(A + "skins.json")
    crates = js(A + "crates.json")
    S = []
    for s in skins:
        S.append({"id": s["id"], "n": s["name"], "w": (s.get("weapon") or {}).get("name"), "c": (s.get("category") or {}).get("name"),
                  "p": (s.get("pattern") or {}).get("name"), "r": (s.get("rarity") or {}).get("name"), "rc": (s.get("rarity") or {}).get("color"),
                  "f": [s.get("min_float"), s.get("max_float")], "st": 1 if s.get("stattrak") else 0, "sv": 1 if s.get("souvenir") else 0,
                  "img": s.get("image"), "cr": [c.get("name") for c in s.get("crates") or []][:6],
                  "co": [c.get("name") for c in s.get("collections") or []][:3]})
    K = []
    for c in crates:
        if c.get("type") != "Case":
            continue
        K.append({"id": c["id"], "n": c["name"], "img": c.get("image"), "d": c.get("first_sale_date"),
                  "in": [{"n": x["name"], "r": (x.get("rarity") or {}).get("name"), "rc": (x.get("rarity") or {}).get("color"), "img": x.get("image")} for x in c.get("contains") or []],
                  "rare": [{"n": x["name"], "rc": (x.get("rarity") or {}).get("color"), "img": x.get("image")} for x in c.get("contains_rare") or []]})
    K.sort(key=lambda k: k.get("d") or "", reverse=True)
    # radars et callouts (awpy-data)
    rel = js("https://api.github.com/repos/pnxenopoulos/awpy-data/releases/latest")
    urls = {a["name"]: a["browser_download_url"] for a in rel.get("assets", [])}
    callouts = json.loads(raw(urls["callouts.json"]).decode("utf-8"))
    mdata = json.loads(raw(urls["map_data.json"]).decode("utf-8"))
    z = zipfile.ZipFile(io.BytesIO(raw(urls["images.zip"], 300)))
    radars = {os.path.basename(n)[:-4]: z.read(n) for n in z.namelist() if n.endswith(".png")}
    M = []
    for key, areas in callouts.items():
        if not key.startswith("de_") or key.endswith("_night") or key not in radars or key not in mdata:
            continue
        md = mdata[key]
        pts = []
        for a in areas:
            c = _center(a.get("planes", []))
            if not c:
                continue
            x, y = c
            u = (x - md["pos_x"]) / md["scale"] / 1024; v = (md["pos_y"] - y) / md["scale"] / 1024
            if 0 <= u <= 1 and 0 <= v <= 1:
                pts.append([a["name"], round(u, 4), round(v, 4)])
        if len(pts) < 5:
            continue
        M.append({"id": key, "n": key[3:].replace("dust2", "Dust II").title().replace("Dust Ii", "Dust II"), "pts": pts,
                  "img": "data:image/png;base64," + base64.b64encode(radars[key]).decode(),
                  "lower": ("data:image/png;base64," + base64.b64encode(radars[key + "_lower"]).decode()) if key + "_lower" in radars else None})
    M.sort(key=lambda m: m["n"])
    try:
        wp = cs2_weap()
    except Exception as e:  # format du jeu changé : on garde les dernières stats connues
        print("armes CS2 :", e)
        try:
            wp = json.load(open(os.path.join(C, "jeux_cs.json"), encoding="utf-8")).get("weap")
        except Exception:
            wp = None
    return {"skins": S, "cases": K, "maps": M, "weap": wp, "awpy": rel.get("tag_name")}

# ---------------- Valorant ----------------
VLR = "https://www.vlr.gg"
def vlr_table(event_id):
    s = raw(f"{VLR}/event/agents/{event_id}/x").decode("utf-8", "ignore")
    t = s[s.find("<table"):s.find("</table>")]
    if not t:
        return None
    head = t[:t.find("</tr>")]
    ag = re.findall(r"agents/(\w+)\.png", head)
    out = {}
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S)[1:]:
        cells = [txt(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
        if len(cells) < 4 + len(ag):
            continue
        name = re.sub(r"^\w\s+", "", cells[0]).strip()
        if not name:
            continue
        num = lambda x: float(x.replace("%", "")) if re.match(r"^[\d.]+%?$", x or "") else 0.0
        out[name] = {"n": int(num(cells[1])), "atk": num(cells[2]), "def": num(cells[3]), "pick": {a: num(cells[4 + i]) for i, a in enumerate(ag)}}
    return out

def vlr_stats():
    ev = raw(f"{VLR}/events/?tier=60").decode("utf-8", "ignore")
    done = []
    for m in re.finditer(r'href="/event/(\d+)/([^"]+)"[^>]*>(.*?)</a>', ev, re.S):
        t = txt(m.group(3))
        if " completed " in f" {t} " and "Open Qualifier" not in t:
            done.append((m.group(1), t.split(" completed")[0]))
    # les derniers tournois terminés + le dernier Champions
    pick = done[:8]
    champs = [d for d in done if "Champions" in d[1]][:1]
    for c in champs:
        if c not in pick:
            pick.append(c)
    agg, used = {}, []
    for eid, name in pick:
        try:
            tb = vlr_table(eid)
        except Exception:
            tb = None
        time.sleep(1.2)
        if not tb:
            continue
        used.append(name)
        for mp, row in tb.items():
            a = agg.setdefault(mp, {"n": 0, "atk": 0.0, "def": 0.0, "pick": {}})
            a["n"] += row["n"]; a["atk"] += row["atk"] * row["n"]; a["def"] += row["def"] * row["n"]
            for k, v in row["pick"].items():
                a["pick"][k] = a["pick"].get(k, 0.0) + v * row["n"]
    res = {}
    for mp, a in agg.items():
        if a["n"] == 0:
            continue
        res[mp] = {"n": a["n"], "atk": round(a["atk"] / a["n"], 1), "def": round(a["def"] / a["n"], 1),
                   "pick": {k: round(v / a["n"], 1) for k, v in a["pick"].items() if v > 0}}
    return {"maps": res, "events": used}

def valorant():
    A = "https://valorant-api.com/v1/"
    ag = js(A + "agents?isPlayableCharacter=true&language=fr-FR")["data"]
    AG = []
    for a in ag:
        AG.append({"id": re.sub(r"[^a-z0-9]", "", a["displayName"].lower()), "n": a["displayName"], "d": a.get("description"),
                   "role": (a.get("role") or {}).get("displayName"), "roleImg": (a.get("role") or {}).get("displayIcon"),
                   "img": a.get("displayIcon"), "full": a.get("fullPortrait"), "bg": a.get("backgroundGradientColors"),
                   "ab": [{"s": x.get("slot"), "n": x.get("displayName"), "d": re.sub(r"</?[a-zA-Z]*>", "", x.get("description") or "").strip(), "img": x.get("displayIcon")} for x in a.get("abilities") or [] if x.get("displayName")]})
    AG.sort(key=lambda a: a["n"])
    W = []
    for w in js(A + "weapons?language=fr-FR")["data"]:
        st = w.get("weaponStats") or {}
        W.append({"n": w["displayName"], "cat": (w.get("category") or "").split("::")[-1], "img": w.get("displayIcon"),
                  "cost": (w.get("shopData") or {}).get("cost"), "rate": st.get("fireRate"), "mag": st.get("magazineSize"),
                  "reload": st.get("reloadTimeSeconds"), "pen": (st.get("wallPenetration") or "").split("::")[-1],
                  "dmg": [{"r": [d.get("rangeStartMeters"), d.get("rangeEndMeters")], "h": d.get("headDamage"), "b": d.get("bodyDamage"), "l": d.get("legDamage")} for d in st.get("damageRanges") or []]})
    MP = []
    for m in js(A + "maps?language=fr-FR")["data"]:
        co = m.get("callouts") or []
        if not co or not m.get("xMultiplier") or not m.get("displayIcon"):
            continue
        pts = []
        for c in co:
            L = c.get("location") or {}
            u = L.get("y", 0) * m["xMultiplier"] + m["xScalarToAdd"]; v = L.get("x", 0) * m["yMultiplier"] + m["yScalarToAdd"]
            pts.append([c.get("regionName"), c.get("superRegionName"), round(u, 4), round(v, 4)])
        MP.append({"n": m["displayName"], "sites": m.get("tacticalDescription"), "img": m.get("displayIcon"), "splash": m.get("splash"),
                   "list": m.get("listViewIcon"), "coord": m.get("coordinates"), "pts": pts})
    MP.sort(key=lambda m: m["n"])
    try:
        stats = vlr_stats()
    except Exception as e:
        stats = {"maps": {}, "events": [], "err": str(e)}
    return {"agents": AG, "weapons": W, "maps": MP, "stats": stats}

# ---------------- League of Legends ----------------
def lol():
    v = js("https://ddragon.leagueoflegends.com/api/versions.json")[0]
    D = f"https://ddragon.leagueoflegends.com/cdn/{v}/"
    full = js(D + "data/fr_FR/championFull.json")["data"]
    CH = []
    for k, c in full.items():
        st = c.get("stats") or {}
        CH.append({"id": c["id"], "n": c["name"], "t": c.get("title"), "tags": c.get("tags"), "res": c.get("partype"), "info": c.get("info"),
                   "blurb": c.get("blurb"), "img": D + "img/champion/" + c["image"]["full"],
                   "ally": [txt(x) for x in c.get("allytips") or []], "enemy": [txt(x) for x in c.get("enemytips") or []],
                   "st": {k2: st.get(k2) for k2 in ("hp", "hpperlevel", "mp", "armor", "armorperlevel", "spellblock", "spellblockperlevel", "attackdamage", "attackdamageperlevel", "attackspeed", "movespeed", "attackrange")},
                   "p": {"n": (c.get("passive") or {}).get("name"), "d": txt((c.get("passive") or {}).get("description")), "img": D + "img/passive/" + ((c.get("passive") or {}).get("image") or {}).get("full", "")},
                   "sp": [{"n": s.get("name"), "d": txt(s.get("description")), "cd": s.get("cooldownBurn"), "img": D + "img/spell/" + s["image"]["full"]} for s in c.get("spells") or []]})
    CH.sort(key=lambda c: c["n"])
    # Data Dragon donne 0 dégât gagné par niveau pour tout le monde : on lit la valeur dans les fichiers du jeu (une fois par patch)
    if CH and not any(c["st"].get("attackdamageperlevel") for c in CH):
        try: o = json.load(open(os.path.join(C, "jeux_lo.json"), encoding="utf-8")); vus = {c["id"]: c["st"].get("attackdamageperlevel") for c in o["champs"]} if o.get("v") == v else {}
        except Exception: vus = {}
        def gain(c):
            if vus.get(c["id"]): return vus[c["id"]]
            k = c["id"].lower()
            try: b = js(f"https://raw.communitydragon.org/latest/game/data/characters/{k}/{k}.bin.json")
            except Exception: return None
            y = next((y for n, y in b.items() if n.lower() == f"characters/{k}/characterrecords/root"), None)
            if not y: return None
            x = y.get("damagePerLevelModifiable") or {}  # absent = 0 (Senna)
            return round(x.get("baseValue") or 0, 3)
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(8) as ex:
            for c, g in zip(CH, ex.map(gain, CH)): c["st"]["attackdamageperlevel"] = g
    it = js(D + "data/fr_FR/item.json")["data"]
    IT = []
    for k, i in it.items():
        if not (i.get("maps") or {}).get("11") or not (i.get("gold") or {}).get("purchasable") or i.get("hideFromAll") or i.get("inStore") is False:
            continue
        if i.get("requiredChampion") or i.get("requiredAlly"):
            continue
        desc = i.get("description") or ""
        stats = txt(re.search(r"<stats>(.*?)</stats>", desc, re.S).group(1)) if "<stats>" in desc else ""
        IT.append({"id": k, "n": i["name"], "g": i["gold"]["total"], "tags": i.get("tags"), "st": stats, "d": txt(re.sub(r"<stats>.*?</stats>", "", desc, flags=re.S))[:400],
                   "img": D + "img/item/" + i["image"]["full"], "from": i.get("from") or [], "into": i.get("into") or [], "depth": i.get("depth") or 1})
    try: ei = js(D + "data/en_US/item.json")["data"]
    except Exception: ei = {}
    for i in IT: i["en"] = (ei.get(i["id"]) or {}).get("name") or i["n"]
    IT.sort(key=lambda i: (-i["g"], i["n"]))
    return {"v": v, "champs": CH, "items": IT}

# ---------------- Brawl Stars ----------------
def brawl():
    A = "https://api.brawlapi.com/v1/"
    br = js(A + "brawlers")["list"]
    BR = [{"id": b["id"], "n": b["name"], "cls": (b.get("class") or {}).get("name"), "r": (b.get("rarity") or {}).get("name"), "rc": (b.get("rarity") or {}).get("color"),
           "d": b.get("description"), "img": b.get("imageUrl2") or b.get("imageUrl"),
           "sp": [{"n": x["name"], "d": x.get("description"), "img": x.get("imageUrl")} for x in b.get("starPowers") or []],
           "ga": [{"n": x["name"], "d": x.get("description"), "img": x.get("imageUrl")} for x in b.get("gadgets") or []]}
          for b in br if b.get("released", True)]
    BR.sort(key=lambda b: b["n"])
    gm = js(A + "gamemodes")["list"]
    GM = [{"id": g["id"], "n": g["name"], "c": g.get("color"), "img": g.get("imageUrl"), "d": g.get("shortDescription") or g.get("description"),
           "tut": g.get("tutorial"), "dis": 1 if g.get("disabled") else 0} for g in gm]
    mp = js(A + "maps")["list"]
    MP = [{"id": m["id"], "n": m["name"], "gm": (m.get("gameMode") or {}).get("name"), "img": m.get("imageUrl")} for m in mp if not m.get("disabled")]
    # les brawlers récents n'ont pas encore d'icônes : seule une réponse 404 fait retirer l'image
    from concurrent.futures import ThreadPoolExecutor
    import urllib.error
    PW = [x for b in BR for x in (b.get("sp") or []) + (b.get("ga") or []) if x.get("img")]
    def absente(x):
        try: urllib.request.urlopen(urllib.request.Request(x["img"], method="HEAD", headers={"User-Agent": "Mozilla/5.0"}), timeout=12).close()
        except urllib.error.HTTPError as e: return e.code == 404
        except Exception: pass
        return False
    with ThreadPoolExecutor(10) as ex:
        for x, a in zip(PW, ex.map(absente, PW)):
            if a: x["img"] = None
    return {"brawlers": BR, "modes": GM, "maps": MP, "icv": 1}


# ---------------- Call of Duty : MW4 et Warzone (CODMunity) ----------------
CM = "https://codmunity.gg"
def _ld(page):
    out = []
    for m in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S):
        try: out.append(json.loads(m))
        except Exception: pass
    return out
def _builds(page):
    cl = lambda x: re.sub(r"(\|\s*)+", "| ", html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", re.sub(r"<script.*?</script>|<style.*?</style>|<svg.*?</svg>", "", x, flags=re.S)))))
    P = [m.start() for m in re.finditer("Build code", page)]
    segs = [cl(page[a:b]) for a, b in zip([0] + P, P + [len(page)])]
    res = []
    for i, seg in enumerate(segs[:-1]):
        hs = list(re.finditer(r"(Warzone|Multiplayer|DMZ|Resurgence|Ranked)\s*\|\s*Last Updated:\s*\|\s*([\d/]+)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*#\s*\|\s*(\d+)\s*\|", seg))
        if not hs: continue
        h = hs[-1]; body = seg[h.end():]
        att = re.findall(r"(Optic|Muzzle|Barrel|Underbarrel|Magazine|Rear Grip|Stock|Laser|Ammunition|Fire Mods|Apex|Comb|Bolt|Lever|Guard|Trigger Action)\s*\|\s*·\s*Level \d+\s*\|\s*([^|]+?)\s*\|", body)
        nxt = segs[i + 1]
        code = re.match(r"\s*Build code\s*\|\s*([A-Z0-9\-]+)", nxt)
        ttk = re.findall(r"Avg TTK\s*\|\s*([\d–\-]+ m)\s*\|\s*(\d+)\s*\|\s*ms", nxt[:1500])
        res.append({"g": h.group(1), "d": h.group(2), "type": h.group(4), "rank": int(h.group(5)), "att": [[a, b] for a, b in att],
                    "code": code.group(1) if code else None, "ttk": [[a, int(b)] for a, b in ttk]})
    return res
def cod():
    txtfull = raw(CM + "/llms-full.txt").decode("utf-8")
    def table(sec):
        i = txtfull.find("## " + sec); j = txtfull.find("\n## ", i + 3)
        part = txtfull[i:j]
        date = re.search(r"Ranking date: ([\d-]+)", part)
        rows = []
        for line in part.splitlines():
            c = [x.strip() for x in line.strip().strip("|").split("|")]
            if len(c) == 9 and c[0].isdigit():
                rows.append({"n": c[1], "cls": c[2], "tier": c[3], "pick": c[4], "ttk": [c[5], c[6], c[7]], "url": c[8]})
        return {"date": date.group(1) if date else None, "top": rows}
    wz, mw = table("Warzone"), table("Modern Warfare 4")
    patches = []
    for m in re.finditer(r"### (Warzone|Modern Warfare 4): patch of ([\d-]+) \(([^)]*)\)\n\n([^\n]*)\n\n((?:- .*\n?)+)", txtfull):
        items = []
        for l in m.group(5).strip().splitlines():
            mm = re.match(r"- (Buff|Nerf|Adjustment), ([^:]+): (.*?) \((https://[^)]+)\)$", l)
            if mm: items.append({"k": mm.group(1), "n": mm.group(2), "d": mm.group(3)})
        patches.append({"g": m.group(1), "date": m.group(2), "season": m.group(3), "sum": m.group(4), "items": items})
    rank = {}
    for key, url in (("wz", CM + "/"), ("mw", CM + "/mw4")):
        L = []
        for d in _ld(raw(url).decode("utf-8", "ignore")):
            if d.get("@type") == "ItemList":
                L = [[x["name"], x["url"]] for x in d["itemListElement"]]
        rank[key] = L
        time.sleep(1)
    perks = {}
    for key, g in (("wz", "warzone"), ("mw", "mw4")):
        pg = raw(f"{CM}/perk-tier-list/{g}").decode("utf-8", "ignore"); P = {"list": [], "slots": {}}
        for d in _ld(pg):
            if d.get("@type") == "ItemList":
                P["list"] = [x["url"].split("#perk-")[-1].replace("-", " ").title() if x["name"].startswith("Perk ") else x["name"] for x in d["itemListElement"]]
            if d.get("@type") == "FAQPage":
                for q in d["mainEntity"]:
                    mm = re.search(r"slot (\d)", q["name"]); a = re.search(r" is (.+?)\.$", q["acceptedAnswer"]["text"])
                    if mm and a: P["slots"][mm.group(1)] = a.group(1)
        perks[key] = P; time.sleep(1)
    urls = []
    for k in ("wz", "mw"):
        for n, u in rank[k][:15]:
            if u not in urls: urls.append(u)
    W = {}
    for u in urls:
        try:
            pg = raw(u).decode("utf-8", "ignore")
        except Exception:
            continue
        time.sleep(1.2)
        info = {}
        for d in _ld(pg):
            if d.get("@type") == "BreadcrumbList":
                info["n"] = d["itemListElement"][-1]["name"]
        desc = re.search(r"\|\s*(Built around[^|]+|[A-Z][^|]{60,400}?\.)\s*\|", re.sub(r"(\|\s*)+", "| ", html.unescape(re.sub(r"<[^>]+>", " | ", pg[:200000]))))
        imgs = re.findall(r"https://assets\.codmunity\.gg/optimized/([A-Za-z0-9\-\.]*-(?:Warzone|Multiplayer)-Loadout-CODMunity-\d+\.webp)", pg)
        slug = (info.get("n") or "").replace(" ", "-")
        own = [x for x in imgs if x.startswith(slug + "-")]
        cls = re.search(r'"position":2,"name":"([^"]+) Tier List"', pg)
        W[u] = {"n": info.get("n"), "url": u, "cls": cls.group(1) if cls else None,
                "img": ("https://assets.codmunity.gg/optimized/" + own[0] + "?size=440x160&quality=90&format=webp") if own else None,
                "builds": [b for b in _builds(pg) if b["g"] in ("Warzone", "Multiplayer")]}
    return {"wz": {**wz, "rank": rank["wz"], "perks": perks["wz"]}, "mw": {**mw, "rank": rank["mw"], "perks": perks["mw"]}, "patches": patches, "weapons": W}

GAMESRC = {"cs": cs2, "va": valorant, "lo": lol, "bs": brawl, "cod": cod}

def main(force=False):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    os.makedirs(C, exist_ok=True)
    rep = []
    for k, f in GAMESRC.items():
        p = os.path.join(C, f"jeux_{k}.json")
        tx = open(p, encoding="utf-8").read() if k in ("cs", "va", "lo", "bs") and os.path.exists(p) else ""  # copie d'avant un changement de format
        vieux = bool(tx) and ((k == "bs" and '"icv":1' not in tx) or (k == "cs" and '"weap":{' not in tx) or (k == "lo" and ('"en":' not in tx or '"armorperlevel"' not in tx or not re.search(r'"attackdamageperlevel":[1-9]', tx))) or (k == "va" and "<whitebold>" in tx))
        if not force and not vieux and os.path.exists(p) and time.time() - os.path.getmtime(p) < MAXAGE:
            rep.append(f"{k}: à jour"); continue
        try:
            d = f(); d["at"] = int(time.time() * 1000)
            json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            rep.append(f"{k}: ok")
        except Exception as e:
            rep.append(f"{k}: erreur {e} (ancienne copie gardée)" if os.path.exists(p) else f"{k}: erreur {e}")
    print("jeux:", " | ".join(rep))
    return 0

if __name__ == "__main__":
    sys.exit(main("--force" in sys.argv))
