# Récupère les données de Minecraft Java pour le site ESC (cache/jeux_mc.json).
# Source : fichiers officiels du jeu publiés par Mojang (piston-meta / resources.download.minecraft.net), dernière version stable.
# Ne télécharge le jeu que si la version a changé.
import base64, io, json, os, re, sys, tempfile, time, urllib.request, zipfile
import socket
_gai = socket.getaddrinfo
socket.getaddrinfo = lambda *a, **k: sorted(_gai(*a, **k), key=lambda x: x[0] != socket.AF_INET)
B = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(B, "cache", "jeux_mc.json")
FMT = 5  # à augmenter quand la forme des données change
get = lambda u: urllib.request.urlopen(u, timeout=60).read()
sh = lambda x: x.replace("minecraft:", "") if isinstance(x, str) else x

class Jeu:
    def __init__(s, jar, fr):
        s.z = zipfile.ZipFile(jar); s.N = [n for n in s.z.namelist() if n.endswith(".json")]; s.S = set(s.N); s.fr = fr
        s.en = json.loads(s.z.read("assets/minecraft/lang/en_us.json")); s.T = {}
    def j(s, p): return json.loads(s.z.read("data/minecraft/" + p + ".json"))
    def liste(s, d): d = "data/minecraft/" + d; return [n[15:-5] for n in s.N if n.startswith(d)]
    def nom(s, k): return s.fr.get(k) or s.en.get(k)
    def tag(s, t, k="item"):
        # contenu d'une étiquette (#planks...), étiquettes imbriquées comprises
        t = sh(t.lstrip("#"))
        if (k, t) in s.T: return s.T[k, t]
        s.T[k, t] = []; R = []
        if f"data/minecraft/tags/{k}/{t}.json" in s.S:
            for v in s.j(f"tags/{k}/{t}")["values"]:
                v = v["id"] if isinstance(v, dict) else v
                R += s.tag(v, k) if v.startswith("#") else [sh(v)]
        s.T[k, t] = list(dict.fromkeys(R)); return s.T[k, t]
    def ing(s, x):
        # ingrédient -> liste d'objets possibles
        if x is None: return []
        if isinstance(x, list): return [b for a in x for b in s.ing(a)]
        if isinstance(x, dict): x = x.get("item") or x.get("id") or x.get("items")
        if isinstance(x, list): return s.ing(x)
        return s.tag(x) if x.startswith("#") else [sh(x)]

def nb(x, d=1):
    # nombre du jeu -> [min, max]
    if x is None: return [d, d]
    if isinstance(x, (int, float)): return [x, x]
    t = sh(x.get("type", "uniform"))
    if t == "constant": return nb(x.get("value"))
    if t == "binomial": return [0, nb(x["n"])[1]]
    a, b = x.get("min", x.get("min_inclusive")), x.get("max", x.get("max_inclusive"))
    return [nb(a)[0], nb(b)[1]] if a is not None and b is not None else [d, d]

def recettes(J):
    R = {}; ck = {"smelting": "f", "blasting": "b", "smoking": "k", "campfire_cooking": "c"}
    for n in J.liste("recipe/"):
        d = J.j(n); t = sh(d["type"]); r = d.get("result") or {}; id = sh(r.get("id", "")) if isinstance(r, dict) else ""
        if not id or t == "brewing": continue
        c = r.get("count", 1); q = None
        if t == "crafting_shaped":
            P = d["pattern"]; w = max(map(len, P)); q = {"t": "s", "w": w, "g": [J.ing(d["key"].get(ch)) if ch != " " else [] for l in P for ch in l.ljust(w)]}
        elif t == "crafting_shapeless": q = {"t": "l", "g": [J.ing(i) for i in d["ingredients"]]}
        elif t == "crafting_transmute": q = {"t": "l", "g": [J.ing(d["input"]), J.ing(d["material"])]}
        elif t in ck: q = {"t": ck[t], "g": [J.ing(d["ingredient"])], "x": d.get("experience", 0), "s": d.get("cookingtime", 200) // 20}
        elif t == "stonecutting": q = {"t": "t", "g": [J.ing(d["ingredient"])]}
        elif t == "smithing_transform": q = {"t": "m", "g": [J.ing(d.get("template")), J.ing(d["base"]), J.ing(d.get("addition"))]}
        if not q or (t != "crafting_shaped" and any(not g for g in q["g"])): continue
        if c != 1: q["n"] = c
        if n == "recipe/" + id or (t == "smelting" and re.fullmatch(id + "(_from_smelting.*)?", n[7:])): q["k"] = 1  # recette principale de l'objet
        R.setdefault(id, []).append(q)
    return R

def potions(J):
    L, K = [], set()
    def eff(x): return sh((x or {}).get("potion_contents", {}).get("potions", "") if "potion_contents" in (x or {}) else "")
    for n in J.liste("recipe/brewing/"):
        d = J.j(n); i, o = d["input"], d["output"]; a, b = sh(i.get("item")), sh(o.get("id")); r = J.ing(d["reagent"])
        pa = (i.get("potion_contents") or {}).get("potions"); pb = ((o.get("components") or {}).get("minecraft:potion_contents") or {}).get("potion")
        if a == b == "potion" and isinstance(pa, str) and pb: L.append([sh(pa), r[0], sh(pb)])
        elif a != b and r: K.add((a, r[0], b))
    N = {p: [J.nom(f"item.minecraft.potion.effect.{q}"), J.en.get(f"item.minecraft.potion.effect.{q}")] for p in {x for l in L for x in (l[0], l[2])} for q in [re.sub(r"^(long|strong)_", "", p)]}
    return {"r": sorted(L), "k": sorted(K), "n": N}

def enchantements(J):
    mal, tre = set(J.tag("curse", "enchantment")), set(J.tag("treasure", "enchantment")); L = []
    for n in J.liste("enchantment/"):
        d = J.j(n); id = n.split("/")[-1]; e = d.get("exclusive_set") or []
        e = J.tag(e, "enchantment") if isinstance(e, str) and e.startswith("#") else [sh(x) for x in ([e] if isinstance(e, str) else e)]
        L.append({"id": id, "n": J.nom("enchantment.minecraft." + id), "en": J.en.get("enchantment.minecraft." + id), "m": d["max_level"], "w": d["weight"], "a": d["anvil_cost"],
                  "c": [d["min_cost"]["base"], d["min_cost"]["per_level_above_first"], d["max_cost"]["base"], d["max_cost"]["per_level_above_first"]],
                  "i": J.ing(d["supported_items"]), "x": [x for x in e if x != id], **({"mal": 1} if id in mal else {}), **({"tre": 1} if id in tre else {}), **({"tab": 1} if id in J.tag("in_enchanting_table", "enchantment") else {})})
    return L

# minerais : règles de génération -> quantité relative à chaque hauteur
ORE = {"coal": ("coal_ore", ["coal_upper", "coal_lower"]), "iron": ("iron_ore", ["iron_upper", "iron_middle", "iron_small"]), "copper": ("copper_ore", ["copper"]), "gold": ("gold_ore", ["gold", "gold_lower"]),
       "gold_x": ("gold_ore", ["gold", "gold_lower", "gold_extra"]), "redstone": ("redstone_ore", ["redstone", "redstone_lower"]), "lapis": ("lapis_ore", ["lapis", "lapis_buried"]),
       "diamond": ("diamond_ore", ["diamond", "diamond_medium", "diamond_large", "diamond_buried"]), "emerald": ("emerald_ore", ["emerald"]),
       "debris": ("ancient_debris", ["ancient_debris_large", "debris_small"]), "quartz": ("nether_quartz_ore", ["quartz_nether"]), "ngold": ("nether_gold_ore", ["gold_nether"])}
def minerais(J):
    O = {}
    for k, (it, F) in ORE.items():
        lo, hi = (0, 127) if k in ("debris", "quartz", "ngold") else (-64, 319); D = [0.0] * (hi - lo + 1); vu = []
        def Y(v): return v["absolute"] if "absolute" in v else lo + v["above_bottom"] if "above_bottom" in v else hi - v["below_top"]
        for f in F:
            if f"data/minecraft/worldgen/placed_feature/ore_{f}.json" not in J.S: continue
            p = J.j("worldgen/placed_feature/ore_" + f); g = J.j("worldgen/feature/" + sh(p["feature"])); c, h = 1.0, None
            for q in p["placement"]:
                t = sh(q["type"])
                if t == "count": a, b = nb(q["count"]); c *= (a + b) / 2
                elif t == "rarity_filter": c /= q["chance"]
                elif t == "height_range": h = q["height"]
            if not h: continue
            a, b, t = Y(h["min_inclusive"]), Y(h["max_inclusive"]), sh(h["type"]); w = c * g["size"]; vu.append([f, round(c, 3), g["size"], a, b, t[0]])
            if t == "uniform": W = {y: 1 / (b - a + 1) for y in range(a, b + 1)}
            elif t == "trapezoid":
                m, pl = (a + b) / 2, h.get("plateau", 0) / 2; W = {y: max(0, min(1, ((b - a) / 2 - abs(y - m) + 1) / max(1, (b - a) / 2 - pl))) for y in range(a, b + 1)}; s_ = sum(W.values()); W = {y: v / s_ for y, v in W.items()}
            else: raise ValueError("hauteur inconnue " + t)
            for y, v in W.items():
                if lo <= y <= hi: D[y - lo] += w * v
        if vu: O[k] = {"i": it, "lo": lo, "d": [round(x, 4) for x in D], "f": vu}
    return O

def echanges(J):
    J_ = {}
    # chaque métier a une liste d'échanges par niveau (certains sont communs aux trois forgerons)
    X = []
    for n in J.liste("trade_set/"):
        q = n.split("/"); t = J.j(n)["trades"]
        if len(q) == 3 and re.fullmatch(r"level_\d", q[2]): X += [("villager_trade/" + v, ["", q[1], q[2][6:]]) for v in (J.tag(t, "villager_trade") if isinstance(t, str) else [sh(x) for x in t])]
    for n, p in X:
        d = J.j(n); f = lambda x: [sh(x["id"]), nb(x.get("count"))] if x else None
        g = f(d["gives"]); e = {"l": int(p[2]), "w": [x for x in (f(d["wants"]), f(d.get("additional_wants"))) if x], "g": g, "u": d.get("max_uses", 4)}
        if "enchant" in json.dumps(d.get("given_item_modifier", "")): e["e"] = 1
        J_.setdefault(p[1], []).append(e)
    for v in J_.values(): v.sort(key=lambda e: e["l"])
    return J_

def butin(J, table, prof=0):
    # chance d'obtenir chaque objet : {objet: [chance, min, max]}
    R = {}
    if f"data/minecraft/loot_table/{table}.json" not in J.S or prof > 4: return R
    for p in J.j("loot_table/" + table).get("pools", []):
        E = p["entries"]; W = sum(e.get("weight", 1) for e in E); a, b = [int(x) for x in nb(p.get("rolls"))]
        for e in E:
            q = e.get("weight", 1) / W; t = sh(e["type"]); mo = e.get("modifier") or []; mo = mo if isinstance(mo, list) else [mo]
            c = next((nb(m.get("count")) for m in mo if sh(m["type"]) == "set_count"), [1, 1])
            if t == "item": X = {sh(e["name"]): [1, *c]}
            elif t == "loot_table" and isinstance(e.get("value"), str): X = butin(J, sh(e["value"]), prof + 1)
            elif t == "tag": g = J.ing(e.get("items") or e.get("name")); X = {i: [1 / len(g), *c] for i in g} if g else {}
            else: X = {}
            for i, (k, m, M) in X.items():
                pr = sum(1 - (1 - q * k) ** r for r in range(a, b + 1)) / (b - a + 1); o = R.get(i)
                R[i] = [1 - (1 - o[0]) * (1 - pr), min(o[1], m), max(o[2], M)] if o else [pr, m, M]
    return R

def mobs(J):
    M = {}; lieux = {}
    for n in J.liste("worldgen/biome/"):
        for c, L in re.findall(r'"(\w+)": (\[[^\]]*\])', json.dumps(((J.j(n).get("attributes") or {}).get("minecraft:gameplay/natural_mob_spawns") or {}).get("argument", {}).get("spawns_by_category", {}))):
            for m in re.findall(r'"type": "minecraft:(\w+)", "count"', L): lieux.setdefault(m, set()).add(n.split("/")[-1])
    for n in J.liste("loot_table/entities/"):
        id = n.split("/", 2)[2]
        if "/" in id or not J.nom("entity.minecraft." + id): continue
        D = []
        for p in J.j(n).get("pools", []):
            cd = json.dumps(p.get("condition", "")) + json.dumps(p.get("conditions", ""))
            for e in p["entries"]:
                if sh(e["type"]) not in ("item", "tag"): continue
                mo = e.get("modifier") or []; mo = mo if isinstance(mo, list) else [mo]; c = next((nb(m.get("count")) for m in mo if sh(m["type"]) == "set_count"), [1, 1])
                k = cd + json.dumps(e.get("condition", "")); ch = re.search(r'"(?:unenchanted_chance|chance)": ([\d.]+)', k)
                o = {"i": J.ing(e.get("name") or e.get("items"))[:20], "c": c}
                if "killed_by_player" in k: o["p"] = 1
                if ch: o["h"] = float(ch.group(1))
                if "enchanted_count_increase" in json.dumps(mo): o["l"] = 1
                if re.search(r'"(vehicle|minecraft:vehicle|minecraft:entity_type|minecraft:type_specific.*)"', k): o["s"] = 1
                if o["i"]: D.append(o)
        if D or id in lieux: M[id] = {"n": J.nom("entity.minecraft." + id), "en": J.en.get("entity.minecraft." + id), "d": D, "b": sorted(lieux.get(id, []))}
    return M

def progres(J):
    L = []
    for n in J.liste("advancement/"):
        if "/recipes/" in n: continue
        d = J.j(n); a = d.get("display")
        if not a or not isinstance(a.get("title"), dict): continue
        t, e = a["title"]["translate"], a["description"].get("translate", "")
        L.append({"id": n[12:], "p": sh(d.get("parent", "")), "n": J.nom(t), "d": J.nom(e), "en": J.en.get(t), "i": sh(a["icon"]["id"]), "f": a.get("frame", "task")[0], "x": (d.get("rewards") or {}).get("experience", 0), **({"h": 1} if a.get("hidden") else {})})
    return L

def main(force=False):
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    old = {}
    try: old = json.load(open(OUT, encoding="utf-8"))
    except Exception: pass
    try:
        m = json.loads(get("https://launchermeta.mojang.com/mc/game/version_manifest_v2.json")); v = m["latest"]["release"]
        if not force and old.get("v") == v and old.get("fmt") == FMT: print("minecraft: à jour", v); return
        import mc_images; from PIL import Image
        V = json.loads(get(next(x["url"] for x in m["versions"] if x["id"] == v))); A = json.loads(get(V["assetIndex"]["url"]))["objects"]; h = A["minecraft/lang/fr_fr.json"]["hash"]
        fr = json.loads(get(f"https://resources.download.minecraft.net/{h[:2]}/{h}"))
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            jar = os.path.join(tmp, "client.jar"); open(jar, "wb").write(get(V["downloads"]["client"]["url"])); J = Jeu(jar, fr)
            ids = sorted(n.split("/")[-1][:-5] for n in J.N if n.startswith("assets/minecraft/items/")); nom_ = lambda i, L: L.get("item.minecraft." + i) or L.get("block.minecraft." + i)
            def nom(i, L):  # disques, motifs et modèles de forge portent tous le même nom dans le jeu : on ajoute le vrai titre
                if i.startswith("music_disc_"): return f'{nom_(i, L)} ({L.get("jukebox_song.minecraft." + i[11:], i[11:])})'
                return L.get(f"item.minecraft.{i}.new") or nom_(i, L)
            ids = [i for i in ids if nom(i, J.en) and i != "air"]; ok, non, _ = mc_images.tout(jar, ids, os.path.join(tmp, "img")); k = {i: n for n, i in enumerate(ok)}; T, c = mc_images.T, 42
            P = Image.new("RGBA", (c * T, -(-len(ok) // c) * T))
            for i, n in k.items(): P.paste(Image.open(os.path.join(tmp, "img", i + ".png")), (n % c * T, n // c * T))
            # grandes images pour l'accueil
            G, pi = mc_images.Rendu(jar), {}; mc_images.T = 192
            for i in ("grass_block", "crafting_table", "diamond_ore", "beacon", "enchanted_book", "brewing_stand", "chest", "emerald", "creeper_spawn_egg", "diamond_pickaxe", "ender_eye", "obsidian"):
                try: b = io.BytesIO(); G.icone(i).save(b, "WEBP", quality=88, method=6); pi[i] = "data:image/webp;base64," + base64.b64encode(b.getvalue()).decode()
                except Exception as e: print("image", i, e)
            mc_images.T = T; G.z.close()
            b = io.BytesIO(); P.save(b, "WEBP", quality=82, method=6, alpha_quality=90); J.z.testzip
            ch = {n[18:]: {i: [round(q, 4), *r] for i, (q, *r) in sorted(butin(J, n[11:]).items(), key=lambda x: -x[1][0])} for n in J.liste("loot_table/chests/")}
            d = {"v": v, "fmt": FMT, "date": V["releaseTime"][:10], "at": int(time.time() * 1000), "img": "data:image/webp;base64," + base64.b64encode(b.getvalue()).decode(), "c": c, "pi": pi,
                 "it": [[i, nom(i, J.fr) or nom(i, J.en), nom(i, J.en), k.get(i, -1)] for i in ids], "r": recettes(J), "p": potions(J), "e": enchantements(J), "o": minerais(J), "t": echanges(J),
                 "job": {j: J.nom("entity.minecraft.villager." + j) or J.nom("entity.minecraft." + j) for j in echanges(J)}, "ch": ch, "tr": {n: butin(J, "gameplay/" + n) for n in ("piglin_bartering", "fishing/treasure", "fishing/fish", "fishing/junk")},
                 "m": mobs(J), "a": progres(J), "bi": {n.split("/")[-1]: J.nom("biome.minecraft." + n.split("/")[-1]) for n in J.liste("worldgen/biome/")}}
            J.z.close()
        assert len(d["it"]) > 1000 and len(d["r"]) > 500 and len(d["e"]) > 30, "données incomplètes"
        json.dump(d, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); print("minecraft: ok", v)
        return d
    except Exception as e:
        if "--debug" in sys.argv: raise
        print("minecraft: erreur", repr(e)[:200], "(ancienne copie gardée)" if old else "")

if __name__ == "__main__":
    main("--force" in sys.argv)
