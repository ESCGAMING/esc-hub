# Récupère les données de Counter-Strike 2, Valorant, League of Legends et Brawl Stars pour le site ESC.
# Chaque jeu est gardé dans cache/jeux_<jeu>.json et n'est retéléchargé qu'une fois par jour (les sources sont lourdes).
# Sources :
#   CS2      : ByMykel/CSGO-API (licence MIT) pour skins et caisses, pnxenopoulos/awpy-data (MIT) pour radars et callouts
#              SteamDatabase/GameTracking-CS2 pour les stats d'armes et les règles d'argent (fichiers du jeu)
#   Valorant : valorant-api.com (API de fans) + vlr.gg (stats des matchs pros : choix des agents par map)
#   LoL      : Data Dragon (données officielles de Riot)
#   Brawl    : api.brawlapi.com (Brawlify)
#   CoD      : codmunity.gg (llms-full.txt publié pour les assistants, classements et pages d'armes autorisées par son robots.txt)
import base64, html, io, json, os, re, sys, time, urllib.parse, urllib.request, zipfile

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
    # skins : fichier à part, lu seulement par les pages qui en ont besoin
    TI = {"12683d76-48d7-84a3-4e09-6985794f0445": 0, "0cebb8be-46d7-c12a-d306-e9907bfc5a25": 1, "60bca009-4182-7998-dee7-b8a2558dc369": 2, "e046854e-406c-37f4-6607-19a9ba8426fc": 3, "411e4a55-4e59-7757-41f0-86a53f101bb5": 4}
    LI = {"VFX": "V", "Animation": "A", "Finisher": "F", "SoundEffects": "S", "KillCounter": "K", "KillEffect": "F", "Transformation": "T", "InspectAndKill": "I", "KillBanner": "R", "HeartbeatAndMapSensor": "H"}
    wf = js(A + "weapons?language=fr-FR")["data"]; en = {s["uuid"]: s["displayName"] for w in js(A + "weapons?language=en-US")["data"] for s in w["skins"]}
    vid = lambda u: (re.search(r"/([0-9a-f-]{36})_default", u or "") or [None, None])[1]; rel = ""
    SK = []
    for w in wf:
        for s in w["skins"]:
            ic = s.get("displayIcon") or next((c.get("fullRender") or c.get("displayIcon") for c in s["chromas"] if c.get("fullRender") or c.get("displayIcon")), None)
            if not s.get("contentTierUuid") or not ic: continue
            L = [[LI.get((l.get("levelItem") or "").split("::")[-1], "O"), vid(l.get("streamedVideo"))] for l in s["levels"]]
            for l in s["levels"]:
                m = re.search(r"/videos/([^/]+)/", l.get("streamedVideo") or ""); rel = m[1] if m else rel
            CH = []
            for i, c in enumerate(s["chromas"]):
                m = re.search(r"\(([^()]*)\)\s*$", c["displayName"].replace("\n", " ")); CH.append([m[1].strip() if i and m else "De base", c["uuid"], vid(c.get("streamedVideo"))])
            x = {"id": s["uuid"][:13], "n": s["displayName"].strip(), "w": w["displayName"], "t": TI.get(s["contentTierUuid"], 0), "img": ic, "l": L, "c": CH}
            if en.get(s["uuid"], x["n"]).strip() != x["n"]: x["e"] = en[s["uuid"]].strip()
            SK.append(x)
    if len(SK) < 500 or len({x["id"] for x in SK}) != len(SK): raise ValueError("skins Valorant incomplets")
    json.dump({"rel": rel, "w": [w["displayName"] for w in wf if any(x["w"] == w["displayName"] for x in SK)], "s": SK}, open(os.path.join(C, "jeux_vas.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    GE = [{"n": g["displayName"], "d": g["description"], "p": (g.get("shopData") or {}).get("cost") or 0, "img": g.get("displayIcon")} for g in js(A + "gear?language=fr-FR")["data"]]
    se = js(A + "seasons?language=fr-FR")["data"]; pa = {x["uuid"]: x["displayName"] for x in se}
    AC = [[x.get("title") or (pa.get(x.get("parentUuid"), "") + " " + x["displayName"]), x["startTime"], x["endTime"]] for x in se if (x.get("type") or "").endswith("::Act") and x["endTime"] > time.strftime("%Y-%m-%d")][:4]
    AC.sort(key=lambda x: x[1])
    return {"agents": AG, "weapons": W, "maps": MP, "stats": stats, "gear": GE, "acts": AC}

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
    # skins, runes et sorts d'invocateur : fichier à part
    CD = "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/"
    sf, se = js(CD + "fr_fr/v1/skins.json"), js(CD + "default/v1/skins.json"); cle = {int(c["key"]): c["id"] for c in full.values()}
    RA = {"kRare": "r", "kEpic": "e", "kLegendary": "l", "kMythic": "m", "kUltimate": "u", "kExalted": "x", "kTranscendent": "t"}; SK = []
    for k, s in sf.items():
        i = int(k)
        if s.get("isBase") or i // 1000 not in cle: continue
        x = {"i": i, "c": cle[i // 1000], "n": s["name"].strip(), "e": ((se.get(k) or {}).get("name") or s["name"]).strip(), "r": RA.get(s.get("rarity"), "n"), "k": [y["id"] for y in s.get("skinLines") or []]}
        if s.get("isLegacy"): x["g"] = 1
        if s.get("chromas"): x["h"] = [y["id"] for y in s["chromas"]]
        SK.append(x)
    if len(SK) < 1000: raise ValueError("skins LoL incomplets")
    li, le = js(CD + "fr_fr/v1/skinlines.json"), {x["id"]: x["name"] for x in js(CD + "default/v1/skinlines.json")}; vu = {k for x in SK for k in x["k"]}
    pf, pe = {x["id"]: x for x in js(CD + "fr_fr/v1/perks.json")}, {x["id"]: x["name"] for x in js(CD + "default/v1/perks.json")}; sy = js(CD + "fr_fr/v1/perkstyles.json")["styles"]; sye = {x["id"]: x["name"] for x in js(CD + "default/v1/perkstyles.json")["styles"]}
    ico = lambda p: p.split("assets/v1/")[-1]; per = lambda i: {"n": pf[i]["name"], "e": pe.get(i) or pf[i]["name"], "d": txt(pf[i].get("shortDesc") or pf[i].get("longDesc") or ""), "i": ico(pf[i]["iconPath"])}
    RU = [{"id": s["id"], "n": s["name"], "e": sye.get(s["id"]) or s["name"], "i": ico(s["iconPath"]), "ok": s.get("allowedSubStyles") or None, "s": [[per(p) for p in z["perks"]] for z in s["slots"] if z["type"] != "kStatMod"]} for s in sy]
    so, soe = js(D + "data/fr_FR/summoner.json")["data"], js(D + "data/en_US/summoner.json")["data"]
    ZZ = [{"n": x["name"], "e": soe[k]["name"], "d": txt(x["description"]), "cd": x["cooldownBurn"], "i": D + "img/spell/" + x["image"]["full"]} for k, x in so.items() if "CLASSIC" in x["modes"]]
    json.dump({"s": SK, "l": {x["id"]: [x["name"], le.get(x["id"]) or x["name"]] for x in li if x["id"] in vu and x["name"]}, "r": RU, "m": [[per(p) for p in z["perks"]] for z in sy[0]["slots"] if z["type"] == "kStatMod"], "z": ZZ}, open(os.path.join(C, "jeux_los.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return {"v": v, "champs": CH, "items": IT}

# ---------------- Brawl Stars ----------------
# textes et valeurs officiels du jeu (français et anglais), complétés par le wiki pour les dégâts, portées et recharges
BSREPO = "tailsjs/brawl-stars-assets"
BSLAB = {"Damage": "Dégâts", "Health": "Santé", "Heal": "Soins", "Healing": "Soins", "Damage per bullet": "Dégâts par balle", "Damage per dynamite": "Dégâts par dynamite", "Damage per punch": "Dégâts par coup de poing",
 "Damage per rocket": "Dégâts par roquette", "Fire damage": "Dégâts du feu", "Damage per shell": "Dégâts par plomb", "Damage per second": "Dégâts par seconde", "Damage per arrow": "Dégâts par flèche", "Damage per mine": "Dégâts par mine",
 "Damage per dagger": "Dégâts par dague", "Poison Damage": "Dégâts du poison", "Damage on hit": "Dégâts à l’impact", "Damage per swing": "Dégâts par coup", "Damage per beam": "Dégâts par rayon", "Damage per tick": "Dégâts par impulsion",
 "Supercharged Damage": "Dégâts surchargés", "Damage per drone": "Dégâts par drone", "Minimum damage": "Dégâts minimum", "Damage to special targets": "Dégâts aux cibles spéciales", "Damage per flame": "Dégâts par flamme",
 "Damage / Heal per second": "Dégâts / soins par seconde", "Damage / Heal": "Dégâts / soins", "Heal per punch": "Soins par coup de poing", "Bounce Damage": "Dégâts du rebond", "Damage per sound wave": "Dégâts par onde",
 "Stage 1 damage": "Dégâts, niveau de rage 1", "Stage 2 damage": "Dégâts, niveau de rage 2", "Stage 3 damage": "Dégâts, niveau de rage 3", "Health per rat": "Santé par rat", "Damage per rat": "Dégâts par rat", "Kick Damage": "Dégâts du coup de pied",
 "Shoe Damage": "Dégâts de la chaussure", "Small Egg": "Petit œuf", "Medium Egg": "Œuf moyen", "Large Egg": "Gros œuf", "Big Egg Health": "Santé du gros œuf", "Hatchling Health": "Santé des larves", "Hatchling Dmg": "Dégâts des larves",
 "Damage on landing": "Dégâts à l’atterrissage", "Landing Damage": "Dégâts à l’atterrissage", "Damage at min. range": "Dégâts à courte portée", "Damage at max range": "Dégâts à portée max", "Damage at max. range": "Dégâts à portée max",
 "Damage at close range": "Dégâts de près", "Counterattack damage": "Dégâts de la contre-attaque", "Damage per bell": "Dégâts par clochette", "Damage per mushroom": "Dégâts par champignon", "post damage": "Dégâts du poteau", "Dash damage": "Dégâts de la ruée",
 "Dash Damage": "Dégâts de la ruée", "Cocoon Health": "Santé du cocon", "Min. Damage": "Dégâts minimum", "Min. damage": "Dégâts minimum", "Max. Damage": "Dégâts maximum", "Max. damage": "Dégâts maximum", "Maximum damage": "Dégâts maximum",
 "Damage per projectile": "Dégâts par projectile", "Healing per second": "Soins par seconde", "Heal per second": "Soins par seconde", "Dmg/Heal": "Dégâts / soins", "Dmg per second": "Dégâts par seconde", "Damage at Stage 1": "Dégâts au palier 1",
 "Damage at Stage 2": "Dégâts au palier 2", "Max. damage at Stage 1/2": "Dégâts max, paliers 1 et 2", "Max. damage at Stage 3": "Dégâts max, palier 3", "Main Damage": "Dégâts au centre", "Sides Damage": "Dégâts sur les côtés",
 "Min. bonus dmg": "Dégâts bonus minimum", "Special target/Max. bonus dmg": "Dégâts bonus maximum", "Empowered Attack Damage": "Dégâts de l’attaque renforcée", "Explosion Damage": "Dégâts de l’explosion", "After 1st bounce": "Après 1 rebond",
 "After 2nd bounce": "Après 2 rebonds", "Bear Health": "Santé de l’ours", "Bear Damage": "Dégâts de l’ours", "Damage and Healing": "Dégâts et soins", "Damage per blade at min. range": "Dégâts par lame, de près", "Damage per blade at max. range": "Dégâts par lame, de loin",
 "Split Damage": "Dégâts après division", "Split damage": "Dégâts après division", "Base Health": "Santé de la base", "Porter Health": "Santé du robo-porteur", "Porter Dmg": "Dégâts du robo-porteur", "Damage per snowball": "Dégâts par boule de neige",
 "Damage per orb": "Dégâts par orbe", "Damage per snow cone": "Dégâts par glace", "Damage per coin": "Dégâts par pièce", "Damage per banknote at min. range": "Dégâts par billet, de près", "Damage per banknote at max. range": "Dégâts par billet, de loin",
 "Damage per bolt": "Dégâts par tir", "Mecha damage per bolt": "Dégâts par tir du méca", "Mecha Health": "Santé du méca", "Mecha Super Damage": "Dégâts du super du méca", "Mecha Damage Landing": "Dégâts du méca à l’atterrissage", "Damage per jewel": "Dégâts par bijou",
 "Clone Health": "Santé du clone", "Damage per paint blob": "Dégâts par tache", "Damage per balloon": "Dégâts par ballon", "Shield Health": "Points du bouclier", "Heal per spirit": "Soins par esprit", "Damage per torpedo": "Dégâts par torpille",
 "Damage per explosion": "Dégâts par explosion", "Lawrie Health": "Santé de Lawrie", "Lawrie Damage": "Dégâts de Lawrie", "Attached damage": "Dégâts une fois accroché", "Damage over time": "Dégâts sur la durée", "Damage per note": "Dégâts par note",
 "Damage per stone": "Dégâts par caillou", "Driller damage per second": "Dégâts de la foreuse par seconde", "Underground/Destination damage": "Dégâts sous terre et à l’arrivée", "Slash Damage": "Dégâts du coup de lame", "Damage per slice": "Dégâts par coup de lame",
 "Damage on the ground": "Dégâts au sol", "Damage while throwing maces": "Dégâts au lancer des masses", "Damage while retrieving maces": "Dégâts au retour des masses", "1st Explosion": "1re explosion", "2nd Explosion": "2e explosion", "3rd Explosion": "3e explosion",
 "Dmg in work mode": "Dégâts en mode travail", "Dmg in party mode": "Dégâts en mode fête", "Heal in party mode": "Soins en mode fête", "Outer Edge Damage per second": "Dégâts au bord, par seconde", "Mark Damage": "Dégâts de la marque", "Sandal Damage": "Dégâts de la sandale",
 "Tambourine Damage": "Dégâts du tambourin", "Wind Damage": "Dégâts du vent", "Returning damage": "Dégâts au retour", "Initial damage": "Dégâts au premier contact", "Jar Damage": "Dégâts de la jarre", "Snake Damage": "Dégâts du serpent", "Snake Health": "Santé du serpent",
 "Jar Poison Damage": "Poison de la jarre", "Snake Poison Damage": "Poison du serpent", "Melee Damage": "Dégâts au corps à corps", "Dash/Ranged Damage": "Dégâts en ruée et à distance", "Damage per spike": "Dégâts par épine", "Damage per grenade": "Dégâts par grenade",
 "Damage per card": "Dégâts par carte", "Spray Damage": "Dégâts des éclats", "Fire Damage": "Dégâts du feu", "Head Health": "Santé de la tête", "Head Damage": "Dégâts de la tête", "Damage per laser": "Dégâts par laser", "Damage per firework": "Dégâts par fusée",
 "Damage per blob": "Dégâts par boule", "Damage per punch with Knuckle Busters": "Dégâts par coup, avec poings", "Damage per punch without Knuckle Busters": "Dégâts par coup, sans poings", "Damage while throwing Knuckle Busters": "Dégâts au lancer des poings",
 "Damage while retrieving Knuckle Busters": "Dégâts au retour des poings", "Minimum damage per cookie": "Dégâts minimum par cookie", "Maximum damage per cookie": "Dégâts maximum par cookie", "Center Hug Damage": "Dégâts au centre", "Center Damage": "Dégâts au centre",
 "Edge Damage": "Dégâts au bord", "Damage per ant": "Dégâts par fourmi", "Last Ammo Damage": "Dégâts de la dernière balle", "Pickup Shell Damage": "Dégâts des douilles ramassées", "Bomb Damage": "Dégâts de la bombe", "Strike Damage": "Dégâts de la frappe",
 "Sword Damage": "Dégâts de l’épée", "Shield Health on herself": "Bouclier sur elle-même", "Shield Health on allies": "Bouclier sur les alliés", "Max Self Shield": "Bouclier maximum", "Bonus damage per moth": "Dégâts bonus par papillon",
 "Damage (Clyde)": "Dégâts (Clyde)", "Damage (geisha)": "Dégâts (geisha)", "Strike Spot Damage (geisha)": "Dégâts au point de frappe (geisha)", "Damage at close range (ninja)": "Dégâts de près (ninja)", "Damage at max. range (ninja)": "Dégâts à portée max (ninja)", "Candy Popper damage": "Dégâts de Candy Popper", "Jawbreaker damage": "Dégâts de Jawbreaker", "Salmiakki damage per second": "Salmiakki, dégâts par seconde", "Pop Rocks damage per second": "Pop Rocks, dégâts par seconde", "Strong Mint heal per second": "Strong Mint, soins par seconde", "Damage per grenade (Bonnie)": "Dégâts par grenade (Bonnie)", "Bonnie Health": "Santé de Bonnie", "Heal (from Bonnie)": "Soins (Bonnie)"}
BSMODES = {"Gem Grab": "Gem Grab", "Brawl Ball": "Brawl Ball", "Knockout": "Knockout", "Bounty": "Bounty", "Heist": "Heist", "Hot Zone": "Hot Zone", "Showdown": "Solo Showdown", "Duo Showdown": "Duo Showdown", "Duels": "Duels", "Wipeout": "Wipeout", "Brawl Hockey": "Brawl Hockey", "Brawl Arena": "Brawl Arena"}

def _bswiki(T):
    out = {}
    for i in range(0, len(T), 40):
        j = js("https://brawlstars.fandom.com/api.php?" + urllib.parse.urlencode({"action": "query", "prop": "revisions", "rvslots": "main", "rvprop": "content", "format": "json", "formatversion": 2, "redirects": 1, "titles": "|".join(T[i:i + 40])}))["query"]
        P = {p["title"]: p["revisions"][0]["slots"]["main"]["content"] for p in j["pages"] if p.get("revisions")}
        for k in ("redirects", "normalized"):
            for x in j.get(k, []):
                if x["to"] in P: P[x["from"]] = P[x["to"]]
        out.update(P)
    return out

def bsofficiel(BR, GM, MP, ancien):
    """Complète les données Brawlify ; renvoie aussi les textes anglais."""
    import csv, difflib, io
    try: ver = sorted((x["name"] for x in js(f"https://api.github.com/repos/{BSREPO}/contents/") if re.fullmatch(r"\d+\.\d+(\.\d+)?", x["name"])), key=lambda v: [int(y) for y in v.split(".")])[-1]
    except Exception:
        ver = ancien
        if not ver: raise
    def tab(f): return list(csv.reader(io.StringIO(raw(f"https://raw.githubusercontent.com/{BSREPO}/master/{ver}/{f}").decode("utf-8-sig"))))
    tx = lambda f: {x[0]: x[1] for x in tab(f)[1:] if len(x) > 1}
    def cs(f): r = tab("csv_logic/" + f); return [dict(zip(r[0], x)) for x in r[2:]]
    en, fr, cards, ch = tx("localization/texts.csv"), tx("localization/fr.csv"), cs("cards.csv"), cs("characters.csv")
    W = _bswiki([b["n"] for b in BR] + list(BSMODES))
    up = lambda s: re.sub(r"[^A-Z0-9]", "", (s or "").upper())
    net = lambda s: re.sub(r"\s+", " ", re.sub(r"</?c[0-9a-f]*>", "", (s or "").replace("\\n", " ").replace("\\q", '"'))).replace("\u00a0", " ").strip()
    def titre(s):
        s = net(s); return s[:1].upper() + s[1:].lower() if s.upper() == s else s
    H = {}
    for c in ch:
        if c.get("Type") == "Hero" and c.get("Disabled", "").lower() != "true": H.setdefault(up(en.get(c["TID"])), c)
    FRN = {}
    for b in BR:
        c = H.get(up(b["n"])); f = net(fr.get(c["TID"])) if c else ""
        # majuscule à chaque mot du nom, y compris après une apostrophe ou un tiret
        FRN[b["n"]] = b["n"] if not f or up(f) == up(b["n"]) else re.sub(r"[^\W\d_]+", lambda m: m[0][:1].upper() + m[0][1:].lower(), f).replace("'J", "'j")
    def noms(s):  # les noms propres retrouvent leur majuscule dans les titres
        for e, f in FRN.items():
            for x in {e, f}:
                if len(x) > 2: s = re.sub(r"(?<!\w)" + re.escape(x) + r"(?!\w)", x, s, flags=re.I)
        return s
    nq = lambda s: re.sub(r"\s+", " ", net(s).replace("’", "'")).lower().rstrip(".! ")
    PH = r"<(?!/?c[0-9a-f]*>)([^>]+)>"
    EN, manque = {}, []
    def desc(tid, Q):
        t, f = en.get(tid + "_DESC"), fr.get(tid + "_DESC")
        if not t or not f: return None, None
        P = re.findall(PH, t)
        if not P: return net(f), net(t)
        mk = nq(re.sub(PH, "§", t)); D = r"\d[\d.,]*"; val = None
        for x in Q:
            m = re.fullmatch(re.escape(mk).replace("§", "(" + D + ")"), x)
            if m: val = list(m.groups()); break
        if val is None and Q:
            r, x = max((difflib.SequenceMatcher(None, re.sub(D, "§", re.sub(r"\+?§", "§", x)), re.sub(D, "§", mk)).ratio(), x) for x in Q)
            toks, nums = re.findall("§|" + D, mk), re.findall(D, x)
            if r > .6 and len(toks) == len(nums) and all(a == "§" or a == b for a, b in zip(toks, nums)): val = [b for a, b in zip(toks, nums) if a == "§"]
        if val is None: manque.append(tid); return None, None
        V = dict(zip(P, (v.rstrip(".,") for v in val)))
        if set(re.findall(PH, f)) - set(V): manque.append(tid); return None, net(re.sub(PH, lambda m: V[m[1]], t))
        return net(re.sub(PH, lambda m: V[m[1]].replace(".", ","), f)), net(re.sub(PH, lambda m: V[m[1]], t))
    num = lambda s: (lambda m: float(m[0]) if m else None)(re.match(r"\s*\d+(\.\d+)?", s or ""))
    for b in BR:
        h = H.get(up(b["n"])); w = W.get(b["n"], ""); e = b["e"] = b["n"]; b["n"] = FRN[e]
        if not h: continue
        K = [c for c in cards if c["Target"] == h["Name"] and c["Disabled"].lower() != "true"]
        q = [nq(re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", x)) for x in re.findall(r"\{\{Quote\|(.*?)\}\}", w, re.S)]
        cd = [(lambda m: float(m[1]) if m else None)(re.search(r"cooldown: (\d+(?:\.\d+)?)", x)) for x in q]
        q = [re.sub(r"\.? ?cooldown: [\d.]+ sec\w*", "", re.sub(r"<br ?/?>", " ", x)).rstrip(".! ") for x in q]; q = [re.sub(r"\s+", " ", x) for x in q]
        I = {}
        m = re.search(r"\{\{\w+[_ ]Infobox(.*?)\n?\}\}\s*\n", w, re.S)
        if m: I = dict((lambda y: (y[0].strip(), y[2].strip()))(x.partition("=")) for x in re.split(r"\|(?=[A-Za-z0-9 ]+=)", m[1]) if "=" in x)
        if "Health1" in I:  # Kaze : deux formes, chacune avec ses valeurs
            I.update({"AttackRange": I.get("AttackRange1", ""), "Reload": I.get("Reload1", ""), "AttackLabel": "Damage (geisha)", "Attack": I.get("Attack1", ""), "AttackLabel2": "Strike Spot Damage (geisha)", "Attack2": I.get("Attack12", ""), "AttackLabel3": "Damage at close range (ninja)", "Attack3": I.get("Attack2", ""), "AttackLabel4": "Damage at max. range (ninja)", "Attack4": I.get("Attack22", "")})
        b["h"], b["v"] = int(h["Hitpoints"] or 0), int(h["Speed"] or 0)
        b["ro"] = [int(h.get(k) or 0) for k in ("OffenseRating", "DefenseRating", "UtilityRating")]
        d_fr, d_en = net(fr.get(h["TID"] + "_DESC")), net(en.get(h["TID"] + "_DESC")); E = {"d": d_en or b["d"]}; b["d"] = d_fr or b["d"]
        for k, o in (("AttackRange", "pt"), ("Reload", "rl")):
            v = num(I.get(k))
            if v is not None and "after" not in I[k].split("<br")[0]: b[o] = v
        def vals(k):
            R = []
            for i in ("", "2", "3", "4", "5"):
                l, v = I.get(k + "Label" + i, "").strip().rstrip("."), I.get(k + i, "").replace(",", "")
                if re.fullmatch(r"\d+", v) and l: R.append([int(v), BSLAB.get(l, l), l])
            return R
        b["av"], b["sv"] = [x[:2] for x in vals("Attack")], [x[:2] for x in vals("Super")]
        E["al"], E["sl"] = [x[2] for x in vals("Attack")], [x[2] for x in vals("Super")]
        n = re.match(r"\s*(\d+)\s*(<br|$)", I.get("AttackBullets", "")); 
        if n and int(n[1]) > 1: b["np"] = int(n[1])
        old = {up(x["n"]): x for x in b["sp"] + b["ga"]}; b["sp"], b["ga"], E["sp"], E["ga"] = [], [], [], []
        for c in K:
            t, nf, ne = c["MetaType"], noms(titre(fr.get(c["TID"]))), noms(titre(en.get(c["TID"])))
            if t not in "23456" or not ne: continue
            df, de = desc(c["TID"], q)
            if t in "45":
                k = "sp" if t == "4" else "ga"; o = old.get(up(ne), {}); x = {"n": nf or ne, "d": df or "", "img": o.get("img")}
                if t == "5":
                    r = num(I.get("Gadget%dCooldown" % (len(b["ga"]) + 1)))
                    if r and up(I.get("Gadget%dName" % (len(b["ga"]) + 1))) == up(ne): x["cd"] = r
                b[k].append(x); E[k].append([ne, de or ""])
            elif t == "6":
                b["hc"] = {"n": nf or ne, "d": df or "", "b": [int(h.get("Overcharge" + z + "Percent") or 0) for z in ("Damage", "Speed", "Shield")]}; E["hc"] = [ne, de or ""]
            else:
                k = "a" if t == "2" else "s"; b[k] = [nf or ne, df or ""]; E[k] = [ne, de or ""]
        b["bf"] = 1 if any(c["MetaType"] == "13" for c in K) else 0
        EN[str(b["id"])] = E
    GT = {}
    for g in cs("game_mode_variations.csv"): GT.setdefault(up(en.get(g["TID"])), g)
    TE = {}
    for k, v in en.items(): TE.setdefault(up(v), k)
    for g in GM:
        g["e"] = g["n"]; g["ed"] = g["d"]; x = GT.get(up(g["n"])); k = x["TID"] if x else TE.get(up(g["n"]))
        if k and fr.get(k): g["f"] = titre(fr[k])
        if x and fr.get(x["IntroDescText"]): g["d"] = net(fr[x["IntroDescText"]])
        g.pop("tut", None)
    for w, g in BSMODES.items():
        s = re.search(r"==\s*Useful Brawlers\s*==(.*?)\n==[^=]", W.get(w, "") + "\n==x", re.S)
        if not s: continue
        ok = {b["e"].upper(): b["id"] for b in BR}; L = []
        for l in s[1].split("\n"):
            if not re.match(r"^[:*]+\s*'''", l): continue
            for z in re.findall(r"\[\[([^\]|]+)", l.split("''':")[0] if "''':" in l else l.split(":", 2)[1] if l.startswith(":") else l[:160]):
                i = ok.get(z.upper())
                if i and i not in L: L.append(i)
        for m in GM:
            if m["n"] == g and L: m["ok"] = L
    LT = {}
    for l in cs("locations.csv"): LT.setdefault(up(en.get(l["TID"])), l["TID"])
    for m in MP:
        t = LT.get(up(m["n"]))
        if t and fr.get(t) and up(fr[t]) != up(m["n"]): m["f"] = titre(fr[t])
    GE = []
    for g in cs("gear_boosts.csv"):
        if not g.get("TID"): continue
        f = lambda T: re.sub(r"<NUM>", str(int(g["ModifierValue"]) // 20 if g["Name"] == "Vision" else g["ModifierValue"]), net(T.get(g["InfoTID"])))
        GE.append({"k": g["Name"], "r": g["Rarity"], "n": noms(titre(fr.get(g["TID"]))), "d": f(fr), "en": noms(titre(en.get(g["TID"]))), "ed": f(en)})
    print("  brawl stars", ver, "| valeurs introuvables :", len(manque), manque[:8])
    return ver, GE, EN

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
    # les gadgets et pouvoirs sans image chez Brawlify gardent leur texte
    p = os.path.join(C, "jeux_bs.json"); ancien = ""
    if os.path.exists(p):
        m = re.search(r'"ver":"([\d.]+)"', open(p, encoding="utf-8").read()); ancien = m[1] if m else ""
    ver, GE, EN = bsofficiel(BR, GM, MP, ancien)
    json.dump(EN, open(os.path.join(C, "jeux_bsen.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return {"brawlers": BR, "modes": GM, "maps": MP, "gears": GE, "ver": ver, "icv": 3}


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
        vieux = bool(tx) and ((k == "bs" and ('"icv":3' not in tx or not os.path.exists(os.path.join(C, "jeux_bsen.json")))) or (k == "cs" and '"weap":{' not in tx) or (k == "lo" and ('"en":' not in tx or '"armorperlevel"' not in tx or not re.search(r'"attackdamageperlevel":[1-9]', tx))) or (k == "lo" and not os.path.exists(os.path.join(C, "jeux_los.json"))) or (k == "va" and ("<whitebold>" in tx or '"acts":' not in tx or not os.path.exists(os.path.join(C, "jeux_vas.json")))))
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
