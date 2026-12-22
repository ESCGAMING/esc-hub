"""Builds ../index.html from rr.json, mech.json, cache/img and objets.template.html.

Usage: python build.py                   (single self-contained index.html)
       python build.py --images-a-part  (images in ../img/, lighter page)
"""
import base64, json, os, re, shutil, sys

B = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(B)

d = json.load(open(os.path.join(B, "rr.json"), encoding="utf-8"))
d["mech"] = json.load(open(os.path.join(B, "mech.json"), encoding="utf-8")) if os.path.exists(os.path.join(B, "mech.json")) else []

imgdir = os.path.join(B, "cache", "img")
WEB = os.path.abspath(sys.argv[sys.argv.index("--web") + 1]) if "--web" in sys.argv else None  # version en ligne, dans ce dossier
INLINE = not WEB and "--images-a-part" not in sys.argv  # par défaut tout dans index.html ; --images-a-part : images dans ../img/
if not INLINE:
    os.makedirs(os.path.join(WEB or W, "img"), exist_ok=True)
imgs, missing = {}, 0
for i in d["items"]:
    i["name"] = (i.get("name") or "").replace("\\u00A0", "\u00a0").replace("\\U00A0", "\u00a0")
    src = i.pop("img", None)
    i["imgk"] = None
    if not src:
        continue
    key = src.strip("/").replace("/", "_").rsplit(".", 1)[0]
    f = os.path.join(imgdir, os.path.basename(src))
    if os.path.exists(f) and os.path.getsize(f) > 200:
        if key not in imgs:
            if INLINE:
                imgs[key] = "data:image/webp;base64," + base64.b64encode(open(f, "rb").read()).decode()
            else:
                dst = os.path.join(WEB or W, "img", key + ".webp")
                if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(f):
                    shutil.copyfile(f, dst)
                imgs[key] = "img/" + key + ".webp"
        i["imgk"] = key
    else:
        missing += 1
# ---- comparaison avec la version précédente (créée par mettre_a_jour.py) ----
def _num(t):
    m = re.sub(r"[^0-9]", "", t or "")
    return int(m) if m else None
def _vals(i):
    r = i.get("rows", {})
    v = {"sell": _num(r.get("Prix de vente") or r.get("Remise au contrebandier")), "buy": _num(r.get("Prix d’achat")),
         "police": _num(r.get("Saisie par un policier"))}
    for sc in i.get("secs", []):
        if (sc.get("h") or "").startswith("Arbre de Lenny"):
            for row in sc["rows"]:
                if row["parts"][0] == "Prix de recherche":
                    v["lenny"] = _num(row["parts"][1])
    return v
_pf = os.path.join(B, "rr_prev.json")
if os.path.exists(_pf):
    prev = json.load(open(_pf, encoding="utf-8"))
    pb = {i["id"]: i for i in prev["items"]}
    cb = {i["id"] for i in d["items"]}
    chg = []
    for i in d["items"]:
        o = pb.get(i["id"])
        if not o:
            continue
        a, b = _vals(o), _vals(i)
        for f in ("sell", "buy", "police", "lenny"):
            if a.get(f) and b.get(f) and a[f] != b[f]:
                chg.append({"id": i["id"], "f": f, "a": a[f], "b": b[f]})
    d["diff"] = {"from": prev.get("date"), "to": d.get("date"), "chg": chg,
                 "new": [i["id"] for i in d["items"] if i["id"] not in pb],
                 "gone": [{"id": k, "name": v.get("name")} for k, v in pb.items() if k not in cb]}
# ---- données détaillées des bâtiments (carte robrun.info, usage local uniquement) ----
def _atlas():
    f = os.path.join(B, "cache", "map", "data.js")
    if not os.path.exists(f):
        return None
    t = open(f, encoding="utf-8").read()
    A = json.loads(t[t.index("window.ATLAS_DATA=") + 18: t.rindex("}") + 1])
    out = {}
    for b in A["buildings"]:
        out[b["key"]] = {"k": b["key"], "name": b["name"], "reg": b["region"], "desc": b.get("description") or "",
                         "rew": b.get("rewards") or [], "acc": [], "act": [], "cont": {}, "ckeys": [], "drill": 0,
                         "nodes": {}, "stat": {}, "rnd": {}, "px": round(b["px"]), "py": round(b["py"])}
    cargo, cpts = {}, []
    for p in A["points"]:
        if p["cat"] == "cargo":
            cargo[p["region"]] = cargo.get(p["region"], 0) + 1
            cpts.append([round(p["px"]), round(p["py"]), p["region"]])
            continue
        b = out.get(p.get("buildingKey"))
        if not b:
            continue
        c = p["cat"]
        if c == "access":
            b["acc"].append({"n": p["name"], "req": p.get("requiredItems") or [], "t": p.get("unlockTimeMs")})
        elif c == "actions":
            b["act"].append({"n": p["name"], "req": p.get("requiredItems") or []})
        elif c == "containers":
            b["cont"][p["name"]] = b["cont"].get(p["name"], 0) + 1
            for k in p.get("requiredItems") or []:
                if k not in b["ckeys"]:
                    b["ckeys"].append(k)
            if p.get("drillAllowed"):
                b["drill"] += 1
        elif c in ("nodes", "open"):
            tgt = b["nodes"] if c == "nodes" else b["stat"]
            for l in p.get("loot") or []:
                e = tgt.setdefault(l["id"], [0, 0, 0])
                e[0] += 1; e[1] += l.get("amountMin") or 1; e[2] += l.get("amountMax") or 1
        elif c == "random":
            g = re.sub(r"\[\d+\]", "", p.get("group") or "")
            e = b["rnd"].setdefault(g, {"l": p["name"], "n": 0})
            e["n"] += 1
    return {"b": list(out.values()), "cargo": cargo, "cpts": cpts, "alerts": (A.get("site") or {}).get("itemAlerts", {}), "date": A.get("date")}
_at = _atlas()
if _at:
    d["atlas"] = _at
raw = ""
if INLINE:
    raw = "\n".join(k + " " + v.split(",", 1)[1] for k, v in imgs.items())
    imgs = {}
d["imgs"] = imgs
_ff = os.path.join(B, "cache", "fortnite.json")
if os.path.exists(_ff):
    d["fn"] = json.load(open(_ff, encoding="utf-8"))
for _g in ("cs", "va", "vas", "lo", "los", "bs", "bsen", "cod", "g6", "g6m", "rb", "rbb", "ar", "are", "ow", "dl", "mc", "pk", "hd", "dd", "dden", "mh", "mhen", "wa", "waen", "gi", "gien", "sr", "sren", "tt", "tten", "pe", "peen", "pet", "peten", "pem", "pemen", "pep", "dt", "dten", "dts", "pw", "pwen", "pwo", "pwoen", "cx", "ru", "rul", "ww", "wwen", "wwk", "wwken", "wwh", "wwhen", "ef", "efen", "efk", "efken", "efx", "efxen", "cp", "cpen", "cpc", "ht", "hten"):
    _gf = os.path.join(B, "cache", "jeux_" + _g + ".json")
    if os.path.exists(_gf):
        d[_g] = json.load(open(_gf, encoding="utf-8"))
_cm = os.path.join(B, "cache", "cod_maps.json")
if os.path.exists(_cm):
    d["codm"] = json.load(open(_cm, encoding="utf-8"))
_sf = os.path.join(B, "cache", "servers.json")
if os.path.exists(_sf):
    d["srv"] = json.load(open(_sf, encoding="utf-8"))
# ---- trocs de Lenny : page barter si elle est en cache (PC), sinon dernier troc.json (GitHub) ----
_tj, _th = os.path.join(B, "troc.json"), os.path.join(B, "cache", "mech", "barter.html")
if os.path.exists(_th):
    _h, _tr = open(_th, encoding="utf-8").read(), []
    for _r in re.split(r'<div class="recipe"', _h)[1:]:
        _i, _o = _r.split('class="recipe-out"', 1)
        _in = [{"id": x, "n": _num(q)} for x, q in re.findall(r'href="/fr/items/([^/"]+)/".*?<b[^>]*>([^<]+)</b>', _i, re.S)]
        _tr.append({"in": _in, "out": re.search(r'href="/fr/items/([^/"]+)/"', _o).group(1)})
    if _tr:
        json.dump(_tr, open(_tj, "w", encoding="utf-8"))
if os.path.exists(_tj):
    d["troc"] = json.load(open(_tj, encoding="utf-8"))
d["cdesc"] = {k: v["desc"] for k, v in json.load(open(os.path.join(B, "cargo_desc.json"), encoding="utf-8")).items()}

# noms anglais officiels, affichés quand le site est en anglais
try:
    _en = json.load(open(os.path.join(B, "names_en.json"), encoding="utf-8"))
    for _i in d["items"]:
        if _en.get(_i["id"]) and _en[_i["id"]] != _i["name"]: _i["en"] = _en[_i["id"]]
except Exception as _x: print("noms anglais :", _x)
# Les données de chaque jeu sont dans un bloc à part, lu seulement quand on ouvre ce jeu : la page s'ouvre plus vite.
_dump = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/").replace("<!--", "<\\u0021--")
if d.get("g6m"):  # carte de GTA 6 : vue d'ensemble dans les données, morceaux détaillés à côté (media/g6a)
    d["g6m"]["vu"] = "data:image/webp;base64," + base64.b64encode(open(os.path.join(B, "carte_g6", "vue.webp"), "rb").read()).decode()
    d["g6m"]["tu"] = sorted(f[:-5] for f in os.listdir(os.path.join(B, "carte_g6")) if re.match(r"[ab]\d+_\d+\.webp$", f))
    d["g6m"]["b"] = "media/g6a/" if WEB else "https://escgaming.github.io/esc-hub/media/g6a/"
    if WEB: shutil.copytree(os.path.join(B, "carte_g6"), os.path.join(WEB, "media", "g6a"), dirs_exist_ok=True)
_lz = {k: d[k] for k in ("cs", "va", "vas", "lo", "los", "bs", "bsen", "cod", "g6", "g6m", "rb", "rbb", "ar", "are", "ow", "dl", "mc", "pk", "hd", "dd", "dden", "mh", "mhen", "wa", "waen", "gi", "gien", "sr", "sren", "tt", "tten", "pe", "peen", "pet", "peten", "pem", "pemen", "pep", "dt", "dten", "dts", "pw", "pwen", "pwo", "pwoen", "cx", "ru", "rul", "ww", "wwen", "wwk", "wwken", "wwh", "wwhen", "ef", "efen", "efk", "efken", "efx", "efxen", "cp", "cpen", "cpc", "ht", "hten") if d.get(k)}
_cos = (d.get("fn") or {}).get("cos")
def _cols(L):   # range par colonnes, les valeurs répétées dans un dictionnaire : un tiers de moins à télécharger
    C, D_ = [list(c) for c in zip(*L)], [0] * len(L[0])
    for k in range(2, len(C)):
        u = {}; C[k] = [u.setdefault(json.dumps(v), len(u)) for v in C[k]]; D_[k] = [json.loads(v) for v in u]
    return {"c": C, "d": D_}
_cen = (d.get("fn") or {}).pop("cen", None)
_base = {k: v for k, v in d.items() if k not in _lz}
if _cos:
    _base["fn"] = {k: v for k, v in d["fn"].items() if k != "cos"}
bl = "".join(f'<script type="application/json" id="d_{k}">{_dump(v)}</script>\n' for k, v in [*_lz.items(), *([("fncos", _cols(_cos))] if _cos else [])])
# En ligne, ces blocs sont des fichiers data/<jeu>.json demandés à la première visite du jeu (RR_LOAD) ; un jeu pas encore reçu vaut undefined.
js = "window.RR_DATA=" + _dump(_base) + """;window.RR_EXT=__EXT__;window.RR_TX={};window.RR_WAIT=function(k){return !!(RR_EXT[k]&&RR_TX[k]===undefined)};
window.RR_GET=function(k,low){var one=function(o){return fetch(RR_EXT[k],o).then(tx)},tx=function(r){if(!r.ok)throw r.status;return r.text()},pre=(window.RR_PRE||{})[k];if(pre)delete RR_PRE[k];
return new Promise(function(y,n){var f=0,m=1,T=setInterval(function(){if(Date.now()-d<12000||!document.querySelector(".rr-ld"))return;clearInterval(T);m=2;one({cache:"reload"}).then(y,bad)},1000),d=Date.now(),bad=function(e){if(++f>=m){clearInterval(T);n(e)}};(pre?pre.then(tx):one(low?{priority:"low"}:{})).then(function(t){clearInterval(T);y(t)},bad)})};
window.RR_LOAD=function(L,low){return Promise.all(L.filter(RR_WAIT).map(function(k){var P=RR_LOAD.p=RR_LOAD.p||{};return P[k]||(P[k]=RR_GET(k,low).then(function(t){RR_TX[k]=t;delete P[k]},function(e){delete P[k];throw e}))}))};
(function(D){function z(o,k,id,x){var v,ok=0;Object.defineProperty(o,k,{enumerable:true,configurable:true,get:function(){if(!ok){if(RR_WAIT(x))return undefined;var e=document.getElementById(id);v=RR_TX[x]!==undefined?JSON.parse(RR_TX[x]):e?JSON.parse(e.textContent):null;if(e)e.remove();if(RR_TX[x])RR_TX[x]="";ok=1}return v},set:function(x){v=x;ok=1}})}
""" + json.dumps(list(_lz)) + """.forEach(function(k){z(D,k,"d_"+k,k)});if(D.fn&&(RR_EXT.fncos||document.getElementById("d_fncos")))z(D.fn,"cos","d_fncos","fncos")})(window.RR_DATA);"""
_ext, _gic = {}, {}
if WEB:  # images encodées dans les données -> fichiers media/<empreinte>
    import hashlib
    os.makedirs(os.path.join(WEB, "media"), exist_ok=True)
    def _media(m):
        raw_ = base64.b64decode(m.group(2))
        name = "media/" + hashlib.sha1(raw_).hexdigest()[:16] + "." + {"jpeg": "jpg"}.get(m.group(1), m.group(1))
        open(os.path.join(WEB, name), "wb").write(raw_)
        return name
    # images trop lourdes à la source : version réduite faite par vignettes.py
    _vt, _vu = {}, set()
    try:
        sys.path.insert(0, B)
        import vignettes
        _vt = vignettes.table()
    except Exception as e: print("::warning::vignettes :", repr(e))
    def _vig(t):
        def g(m):
            f = _vt.get(m[0])
            if not f: return m[0]
            if f not in _vu: shutil.copyfile(os.path.join(B, "cache", "vig", f), os.path.join(WEB, "media", f)); _vu.add(f)
            return "media/" + f
        t = vignettes.IMG.sub(g, t) if _vt else t
        return re.sub(r'(https://community\.[^"\s/]+/economy/image/[A-Za-z0-9_-]+)(?=")', r"\1/300fx300f", t)
    js = _vig(js)
    try:
        _cm = {}
        for _n in ("carte", "carte_mini"):
            _b = open(os.path.join(B, "cache", "vig", _n + ".webp"), "rb").read(); _cm[_n] = "media/" + hashlib.sha1(_b).hexdigest()[:16] + ".webp"; open(os.path.join(WEB, _cm[_n]), "wb").write(_b)
        js = js.replace('"blank":"https://fortnite-api.com/images/map.png"', f'"blank":"{_cm["carte"]}","mini":"{_cm["carte_mini"]}"', 1)
    except OSError: pass
    # la boutique Fortnite est relue en direct par le navigateur : il lui faut la correspondance
    _vg = {}
    for _u, _f in _vt.items():
        if "newdisplayassets/" in _u and _f in _vu: _vg[_u.split("newdisplayassets/")[1].rsplit(".", 1)[0]] = _f[:-5]
    js = re.sub(r"data:image/(webp|png|jpeg);base64,([A-Za-z0-9+/=]{2000,})", _media, js)
    os.makedirs(os.path.join(WEB, "data"), exist_ok=True)
    for _k, _t in re.findall(r'<script type="application/json" id="d_(\w+)">(.*?)</script>', bl, re.S):
        _t = re.sub(r"data:image/(webp|png|jpeg);base64,([A-Za-z0-9+/=]{900,})", _media, _vig(_t)).replace("<\\/", "</").encode("utf-8")
        open(os.path.join(WEB, "data", _k + ".json"), "wb").write(_t)
        # nom fixe : une page gardée 10 minutes par un navigateur trouve toujours le fichier
        _ext[_k] = f"data/{_k}.json?v={hashlib.sha1(_t).hexdigest()[:10]}"
    bl = ""
    # icône de chaque jeu pour le menu : évite de charger les données de tous les jeux juste pour les afficher
    def _ic(k, f):
        try:
            v = f(json.load(open(os.path.join(WEB, "data", k + ".json"), encoding="utf-8")))
            for g, s in (v if isinstance(v, dict) else {k: v}).items():
                if s and len(s) < 1500: _gic[g] = s
        except Exception as x: print("icône", k, ":", repr(x))
    _by = lambda L, c, i="img": next(x[i] for x in L if c(x) and x.get(i))
    _ic("g6", lambda d: _by(d["chars"], lambda c: c["n"] == "Lucia Caminos"))
    _ic("mc", lambda d: d["pi"]["grass_block"])
    _ic("gi", lambda d: "https://gi.yatta.moe/assets/UI/UI_AvatarIcon_PlayerGirl.png")
    _ic("ht", lambda d: d["rel"]["NPC_Hecate_01"]["i"])
    _ic("cp", lambda d: next(p for p in d["p"] if p["id"] == "pikachu")["i"])
    _ic("ef", lambda d: d["u"] + next(c for c in d["c"] if c["id"] == "chr_0004_pelica")["i"])
    _ic("ww", lambda d: d["u"] + next(c for c in d["c"] if c["id"] == 1205)["i"] + ".webp")
    _ic("ru", lambda d: f"https://cdn.jsdelivr.net/gh/bobosneefdev/rust-items-json@{d['sha']}/data/icons/rifle.ak.webp")
    _ic("pw", lambda d: f"https://cdn.jsdelivr.net/gh/oMaN-Rod/palstudio@{d['sha']}/ps-ui/src/lib/assets/img/t_sheepball_icon_normal.webp")
    _ic("dt", lambda d: "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/axe.png")
    _ic("pe", lambda d: "https://repoe-fork.github.io/poe2/Art/" + next((g["ic"] for g in d["g"] if g["id"] == "SkillGemFireball"), d["g"][0]["ic"]) + ".webp")
    _ic("tt", lambda d: f"https://ddragon.leagueoflegends.com/cdn/{d['v']}/img/tft-champion/" + next((c["ic"] for c in d["c"] if c["id"] == "DA_Jinx19"), d["c"][0]["ic"]))
    _ic("sr", lambda d: "https://sr.yatta.moe/hsr/assets/UI/avatar/1001.png")
    _ic("wa", lambda d: "https://cdn.warframestat.us/img/" + _by(d["f"], lambda c: c["n"] == "Excalibur", "i"))
    _ic("mh", lambda d: _by(d["m"], lambda c: c.get("en") == "Rathalos", "i"))
    _ic("dd", lambda d: _by(d["c"], lambda c: c.get("en") == "The Trapper", "i"))
    _ic("pk", lambda d: "https://cdn.jsdelivr.net/gh/flibustier/pokemon-tcg-exchange@main/public/images/thumbnails/A1/94.webp")
    _ic("rb", lambda d: _by(d["games"], lambda g: g["id"] == d["l"]["top"][0]))
    _ic("ar", lambda d: _by(d["arcs"], lambda c: c["n"] == "Matriarch"))
    _ic("ow", lambda d: _by(d["heroes"], lambda c: c["id"] == "tracer"))
    _ic("dl", lambda d: _by(d["heroes"], lambda c: c["en"] == "Haze"))
    _ic("cs", lambda d: _by(d["skins"], lambda c: "Karambit | Fade" in c["n"]))
    _ic("va", lambda d: _by(d["agents"], lambda c: c["n"] == "Jett"))
    _ic("lo", lambda d: _by(d["champs"], lambda c: c["id"] == "Ahri"))
    _ic("bs", lambda d: _by(d["brawlers"], lambda c: c["n"] == "Shelly"))
    def _cod(d):
        w = {x["n"]: x.get("img") for x in reversed(list(d["weapons"].values()))}
        m = next(x["n"] for x in d["mw"]["top"] if w.get(x["n"]))
        return {"mw": w[m], "wz": next(w[x["n"]] for x in d["wz"]["top"] if x["n"] != m and w.get(x["n"]))}
    _ic("cod", _cod)
    import urllib.parse
    _ic("hd", lambda d: "data:image/svg+xml," + urllib.parse.quote(_by(d["s"], lambda c: c["n"] == "Eagle 500kg Bomb", "i").replace("<svg ", '<svg style="background:#151a24" ', 1), safe=""))
js = js.replace("__EXT__", json.dumps(_ext) + ";window.RR_GIC=" + json.dumps(_gic) + ";window.RR_VG=" + json.dumps(_vg if WEB else {}), 1)
t = open(os.path.join(B, "objets.template.html"), encoding="utf-8").read()
import datetime
t = t.replace("__BUILD__", datetime.datetime.now().strftime("%d/%m/%Y à %H:%M"))
assert '<script src="data.js"></script>' in t
if WEB:
    U = "https://escgaming.github.io/esc-hub/"
    ds = "ROB RUN, GTA 6, Fortnite, Roblox, ARC Raiders, Overwatch, Deadlock, Minecraft, Pokémon Pocket, Helldivers 2, Dead by Daylight, Monster Hunter Wilds, Warframe, Genshin Impact, Honkai: Star Rail, Teamfight Tactics, Path of Exile 2, Dota 2, Palworld, Rust, Wuthering Waves, Arknights: Endfield, Pokémon Champions, Hades II, CS2, Valorant, LoL, MW4 et Warzone : prix, méta, cartes, listes à cocher et outils. Gratuit, sans pub."
    head = f"""<meta name="description" content="{ds}">
<link rel="canonical" href="{U}"><link rel="icon" type="image/png" href="icon-192.png"><link rel="apple-touch-icon" href="icon-192.png"><link rel="manifest" href="manifest.webmanifest">
<meta name="theme-color" content="#0f1115"><meta property="og:type" content="website"><meta property="og:site_name" content="ESC"><meta property="og:url" content="{U}">
<meta property="og:title" content="ESC · Guides et outils de jeux"><meta property="og:description" content="{ds}"><meta property="og:image" content="{U}partage.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">"""
    # lien direct vers un jeu : ses données partent dès le début de la page, sans attendre la lecture du code
    head += """<script>(function(){var X=__EXT2__,x=location.hash.slice(1),g=x.slice(0,2),e=0;try{e=localStorage.getItem("esc_lang")==="en"}catch(_){}
if(!/^(fn|[a-z][a-z0-9]_)/.test(x))return;var K={c2:["cs"],vl:["va"],mw:["cod"],wz:["cod"],fn:["fncos"],ar:["ar","are"]}[g]||[g];if(e&&X[g+"en"])K.push(g+"en");
var H={gi:"gi.yatta.moe",sr:"sr.yatta.moe",tt:"ddragon.leagueoflegends.com",pe:"repoe-fork.github.io",dt:"cdn.cloudflare.steamstatic.com",pw:"cdn.jsdelivr.net",ru:"cdn.jsdelivr.net",ww:"api-v2.encore.moe",ef:"cdn.jsdelivr.net",fn:"fortnite-api.com",wa:"cdn.warframestat.us",lo:"ddragon.leagueoflegends.com",vl:"media.valorant-api.com",bs:"cdn.brawlify.com",pk:"cdn.jsdelivr.net"}[g];if(H){var l=document.createElement("link");l.rel="preconnect";l.href="https://"+H;document.head.appendChild(l)}
window.RR_PRE={};K.forEach(function(k){if(X[k]){(RR_PRE[k]=fetch(X[k])).catch(function(){})}})})()</script>""".replace("__EXT2__", json.dumps(_ext, separators=(",", ":")))
    t = t.replace("<!--WEBHEAD-->", head)
    t = t.replace("</body>\n</html>", '<script>addEventListener("error",function(e){var i=e.target;if(i&&i.tagName==="IMG"&&!i._re&&/^(img|media)[/]/.test(i.getAttribute("src")||"")){i._re=1;setTimeout(function(){i.src=i.getAttribute("src")+"?r=1"},1500)}},true);if("serviceWorker" in navigator)addEventListener("load",function(){navigator.serviceWorker.register("sw.js").catch(function(){})});</script>\n</body>\n</html>')
    assert "sw.js" in t
    try:
        sys.path.insert(0, B)
        import pages
        PG = pages.generer(d, WEB)
    except Exception as e:  # une page légère ratée ne doit jamais bloquer le site
        print("::warning::pages légères :", repr(e)); PG = []
    t = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + "<noscript><nav>" + "".join(f'<a href="{c}/">{n}</a> ' for c, n, *_ in PG) + "</nav></noscript>", t, count=1)
    t = t.replace("Site de fans non officiel, ROB RUN © Kefir.", "Site de fans non officiel, ROB RUN © Kefir. Pages à partager : " + " · ".join(f'<a class="lnk" href="{c}/">{n.split(" : ")[0] + " (" + c.split("/")[1].replace("-", " ") + ")"}</a>' for c, n, _t, _l in PG if _l == "fr") + ".", 1) if PG else t
    js += "\nwindow.ESC_PG=" + json.dumps({_t: c for c, n, _t, _l in PG if _l == "fr"}) + ";"
    open(os.path.join(WEB, "index.html"), "w", encoding="utf-8").write(t.replace('<script src="data.js"></script>', bl + "<script>" + js + "</script>"))
    for f in os.listdir(os.path.join(B, "web")):
        shutil.copyfile(os.path.join(B, "web", f), os.path.join(WEB, f))
    json.dump(_cen or {}, open(os.path.join(WEB, "fn_en.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    open(os.path.join(WEB, "robots.txt"), "w").write("User-agent: *\nAllow: /\nSitemap: " + U + "sitemap.xml\n")
    open(os.path.join(WEB, "sitemap.xml"), "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>' + U + "</loc><lastmod>" + datetime.date.today().isoformat() + "</lastmod></url>" + "".join(f"<url><loc>{U}{c}/</loc><lastmod>{datetime.date.today().isoformat()}</lastmod></url>" for c, *_ in PG) + "</urlset>\n")
    print(f"version web : index.html {os.path.getsize(os.path.join(WEB, 'index.html'))//1024} KB, {len(imgs)} objets, {len(os.listdir(os.path.join(WEB, 'media')))} médias")
    sys.exit(0)
t = t.replace("<!--WEBHEAD-->\n", "")
blk = ('<script type="text/plain" id="rrimg">' + raw + '</script>') if raw else ""
open(os.path.join(W, "index.html"), "w", encoding="utf-8").write(t.replace('<script src="data.js"></script>', blk + bl + "<script>" + js + "</script>"))
shutil.copyfile(os.path.join(W, "index.html"), os.path.join(W, "ESC-RobRun.html"))  # copie prête à envoyer aux potes
print(f"items={len(d['items'])} images={len(imgs) or raw.count(chr(10)) + (1 if raw else 0)} missing_images={missing} size={os.path.getsize(os.path.join(W, 'index.html'))//1024} KB")
