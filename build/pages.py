# Pages légères de la version en ligne (une par sujet) : Google peut les lire et chacune a son aperçu quand on partage le lien.
# Appelé par build.py --web. Les données sont celles du site, rien n'est ajouté.
import datetime, html, json, os, re

U = "https://escgaming.github.io/esc-hub/"
e = lambda x: html.escape(str(x if x is not None else ""))
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
CSS = """*{box-sizing:border-box}body{margin:0;background:#12151c;color:#e9ecf3;font:16px/1.5 system-ui,Segoe UI,sans-serif}main,header,footer{max-width:1080px;margin:auto;padding:16px}
a{color:#ffb84d}header{display:flex;gap:10px;align-items:center}header img{width:40px;border-radius:10px}header a{font-weight:800;text-decoration:none;color:#fff}h1{font-size:30px;line-height:1.15;margin:8px 0}h2{font-size:20px;margin:28px 0 10px}
.b{display:inline-block;margin:6px 8px 6px 0;padding:11px 18px;border-radius:12px;background:#ffb03a;color:#17130a;font-weight:800;text-decoration:none}.m{color:#a5adbd;font-size:14px}
.t{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:15px}th,td{padding:8px 10px;text-align:left;border-bottom:1px solid #2a3040;vertical-align:middle}th{color:#a5adbd;font-size:13px}td img{width:44px;height:44px;object-fit:contain;display:block}.n{white-space:nowrap;font-weight:700}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}.c{padding:10px;border-radius:14px;background:#1b202b;border:1px solid #2a3040;font-size:14px}.c img{width:100%;aspect-ratio:1;object-fit:contain}.c b{display:block;line-height:1.2}
nav{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:14px}"""

def generer(d, web):
    now = datetime.datetime.now(); jour = f"{now.day}{'er' if now.day == 1 else ''} {MOIS[now.month-1]} {now.year}"
    P = []  # (chemin, titre, description, tab, bouton, corps, image)
    def table(head, rows):
        return '<div class="t"><table><thead><tr>' + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr></thead><tbody>" + "".join("<tr>" + "".join(r) + "</tr>" for r in rows) + "</tbody></table></div>"
    td = lambda x, c="": f'<td class="{c}">{e(x)}</td>' if c else f"<td>{e(x)}</td>"
    im = lambda s, n="": f'<td><img src="{e(s)}" alt="{e(n)}" loading="lazy" width="44" height="44"></td>' if s else "<td></td>"
    # ---- ROB RUN ----
    I = d["items"]; by = {i["id"]: i for i in I}
    pic = lambda i: "../../" + d["imgs"][i["imgk"]] if i.get("imgk") in d["imgs"] else ""
    prix = lambda i: (i.get("rows") or {}).get("Prix de vente") or (i.get("rows") or {}).get("Remise au contrebandier") or ""
    num = lambda s: int(re.sub(r"\D", "", s) or 0)
    val = sorted([i for i in I if (i.get("cat") or "").startswith("Objets de valeur") and prix(i)], key=lambda i: -num(prix(i)))
    P.append(("rob-run/objets-de-valeur", "ROB RUN : prix de vente de tous les objets de valeur", f"Le prix de vente des {len(val)} objets de valeur de ROB RUN, du plus cher au moins cher, au niveau criminel 1 et au niveau 5.", "valuables", "Ouvrir l'index complet",
        table(["", "Objet", "Rareté", "Prix niveau 1", "Prix niveau 5"], [[im(pic(i), i["name"]), td(i["name"]), td(i.get("rarity")), td(prix(i), "n"), td(((i.get("levels") or {}).get("Prix de vente") or [""])[-1], "n")] for i in val]), None))
    car = sorted([i for i in I if i.get("cat") == "Contrebande / Cargaison" and prix(i)], key=lambda i: -num(prix(i)))
    P.append(("rob-run/cargaisons", "ROB RUN : prix de toutes les cargaisons", f"Combien rapportent les {len(car)} cargaisons de ROB RUN chez le contrebandier, et combien quand un policier les saisit.", "cargo", "Voir ce qu'il y a dedans",
        table(["", "Cargaison", "Rareté", "Contrebandier (niveau 1)", "Niveau 5", "Saisie policier"], [[im(pic(i), i["name"]), td(i["name"]), td(i.get("rarity")), td(prix(i), "n"), td(((i.get("levels") or {}).get("Remise au contrebandier") or [""])[-1], "n"), td(i["rows"].get("Saisie par un policier"), "n")] for i in car]), None))
    cles = sorted([i for i in I if i.get("cat") == "Clés et outils / Clé"], key=lambda i: i["name"])
    def ouvre(i):
        L = []
        for s in i.get("secs") or []:
            if s.get("h") == "Ouvre":
                for r in s["rows"]:
                    x = " : ".join(r["parts"])
                    if x not in L: L.append(x)
        return ", ".join(L[:6]) + (f" et {len(L)-6} autres" if len(L) > 6 else "")
    P.append(("rob-run/cles", "ROB RUN : toutes les clés et ce qu'elles ouvrent", f"La liste des {len(cles)} clés et cartes d'accès de ROB RUN, les portes et coffres qu'elles ouvrent et leur prix de vente.", "keys", "Voir les clés sur la carte",
        table(["", "Clé", "Ouvre", "Prix de vente"], [[im(pic(i), i["name"]), td(i["name"]), td(ouvre(i)), td(prix(i), "n")] for i in cles]), None))
    if d.get("troc"):
        nm = lambda k: by[k]["name"] if k in by else k
        P.append(("rob-run/trocs-de-lenny", "ROB RUN : tous les trocs de Lenny", f"Les {len(d['troc'])} échanges possibles chez Lenny dans ROB RUN : ce qu'il faut donner et ce que tu reçois.", "troc", "Cocher ce que j'ai déjà",
            table(["", "Tu reçois", "Tu donnes"], [[im(pic(by[x["out"]]), "") if x["out"] in by else "<td></td>", td(nm(x["out"])), td(" + ".join(f"{(n['n'] or 1):,}".replace(",", " ") + " × " + nm(n["id"]) for n in x["in"]))] for x in d["troc"]]), None))
    # ---- Fortnite ----
    F = d.get("fn") or {}
    if (F.get("shop") or {}).get("entries"):
        E = [x for x in F["shop"]["entries"] if x.get("items")]; S = {}
        for x in E: S.setdefault((x.get("sec") or "").strip() or "Autres offres", []).append(x)
        dj = F["shop"].get("date", "")[:10]
        try: a = datetime.date.fromisoformat(dj); dj = f"{a.day} {MOIS[a.month-1]} {a.year}"
        except ValueError: dj = jour
        def carte(x):
            i = x["items"][0]; n = x.get("bn") or i["n"]
            return f'<div class="c"><img src="{e(i.get("img") or x.get("img"))}" alt="{e(n)}" loading="lazy"><b>{e(n)}</b>{e(x["p"])} V-bucks</div>'
        P.append(("fortnite/boutique", f"Boutique Fortnite du {dj}", f"Tout ce qui est en vente dans la boutique Fortnite le {dj} : {len(E)} offres avec leur image et leur prix en V-bucks.", "fnshop", "Boutique avec filtres et liste de souhaits",
            "".join(f"<h2>{e(k)}</h2><div class=\"g\">{''.join(map(carte, v))}</div>" for k, v in S.items()), next((x["img"] for x in E if x.get("img")), None)))
    # ---- Valorant ----
    V = d.get("va") or {}; st = (V.get("stats") or {}).get("maps") or {}
    ag = {re.sub(r"\W", "", a["n"].lower()): a for a in V.get("agents") or []}
    if st:
        C = ""
        for m in sorted(st):
            s = st[m]; top = sorted(s["pick"].items(), key=lambda x: -x[1])[:6]
            C += f"<h2>{e(m)}</h2><p>Attaque {s['atk']} % de rounds gagnés, défense {s['def']} % ({s['n']} maps jouées).</p>" + table(["", "Agent", "Rôle", "Choisi"], [[im((ag.get(k) or {}).get("img"), k), td((ag.get(k) or {}).get("n", k.title())), td((ag.get(k) or {}).get("role")), td(f"{p} %".replace(".", ","), "n")] for k, p in top])
        P.append(("valorant/meilleurs-agents-par-map", "Valorant : quels agents jouer sur chaque map", f"Les agents les plus choisis par les pros sur {len(st)} maps de Valorant, avec le taux de rounds gagnés en attaque et en défense.", "vl_maps", "Voir les callouts sur les minimaps", C, None))
    # ---- Counter-Strike 2 ----
    W = ((d.get("cs") or {}).get("weap") or {}).get("w") or []
    if W:
        TY = {"PISTOL": "Pistolet", "SUBMACHINEGUN": "Mitraillette", "RIFLE": "Fusil", "SNIPER_RIFLE": "Fusil de précision", "SHOTGUN": "Fusil à pompe", "MACHINEGUN": "Mitrailleuse"}
        L = sorted([w for w in W if w["ty"] in TY], key=lambda w: w["p"])
        P.append(("cs2/armes", "CS2 : prix, dégâts et prime de toutes les armes", f"Prix, dégâts, chargeur, cadence et argent gagné par élimination pour les {len(L)} armes de Counter-Strike 2, lus dans les fichiers du jeu.", "c2_buy", "Simuler mon achat",
            table(["", "Arme", "Type", "Camp", "Prix", "Dégâts de base", "Chargeur", "Tirs/min", "Prime"], [[im(w["img"], w["n"]), td(w["n"]), td(TY[w["ty"]]), td({"t": "T", "ct": "CT"}.get(w["s"], "T et CT")), td(f"{w['p']} $", "n"), td(f"{w['d']:g}" + (f" × {w['nb']}" if w["nb"] > 1 else "")), td(w["mag"]), td(round(60 / w["ct"])), td(f"{w['k']} $", "n")] for w in L]), None))
    # ---- Call of Duty ----
    CL = {"Assault Rifle": "Fusil d'assaut", "SMG": "Mitraillette", "Sniper": "Fusil de précision", "Marksman Rifle": "Fusil tactique", "LMG": "Mitrailleuse", "Shotgun": "Fusil à pompe"}
    for k, ch, nom, gname in (("wz", "warzone/armes-meta", "Warzone", "Warzone"), ("mw", "mw4/armes-meta", "Modern Warfare 4", "MW4")):
        x = (d.get("cod") or {}).get(k) or {}
        if not x.get("top"): continue
        WP = d["cod"].get("weapons") or {}; C = ""
        for n, w in enumerate(x["top"], 1):
            B = [b for b in (WP.get(w["url"]) or {}).get("builds", []) if (b["g"] == "Warzone") == (k == "wz")]
            C += f"<h2>{n}. {e(w['n'])}</h2><p>{e(CL.get(w['cls'], w['cls']))}" + (f" · choisie par {e(w['pick'].replace('.', ','))} des joueurs" if w.get("pick") else "") + "</p>"
            if B:
                C += table(["Emplacement", "Accessoire"], [[td(a[0]), td(a[1])] for a in B[0]["att"]]) + (f"<p>Code du build : <b>{e(B[0]['code'])}</b></p>" if B[0].get("code") else "")
        P.append((ch, f"{nom} : les armes méta et leurs classes", f"Les {len(x['top'])} meilleures armes de {nom} en ce moment, avec les accessoires et le code du build à copier.", k + "_meta", "Voir toutes les classes", C, None))

    # ---- GTA 6, Roblox, ARC Raiders, Overwatch, Deadlock ----
    v1 = lambda x, u=" %": "" if x is None else f"{x:.1f}".replace(".", ",") + u
    mil = lambda x: f"{x:,}".replace(",", " ")
    MCP = {}
    g = d.get("g6") or {}
    if g.get("cars"):
        P.append(("gta-6/vehicules", "GTA 6 : la liste de tous les véhicules", f"Les {len(g['cars'])} véhicules de GTA 6 connus à ce jour, avec leur marque, leur année et leur photo.", "g6_cars", "Cocher les véhicules de mon garage",
            table(["", "Véhicule", "Marque", "Année", "Nouveau ?"], [[im(c.get("img"), c["n"]), td(c["n"]), td(c.get("manu")), td(c.get("make")), td("Oui" if c.get("new") else "")] for c in g["cars"]]), None))
        ch, C = None, ""
        for m in g["miss"]:
            if m["c"] != ch: C += ("</ol>" if ch else "") + f"<h2>{e(m['c'])}</h2><ol>"; ch = m["c"]
            C += f"<li>{e(m['n'])}</li>"
        P.append(("gta-6/missions", "GTA 6 : la liste des missions, sans spoiler", f"Les {len(g['miss'])} missions de GTA 6 déjà répertoriées, chapitre par chapitre, avec une liste à cocher. Aucun résumé n'est affiché ici.", "g6_miss", "Cocher mes missions", C + "</ol>", None))
    gm = d.get("g6m") or {}
    if gm.get("p"):
        ck = [c[0] for c in gm["c"]]; import collections as _co; nb = _co.Counter(x[0] for x in gm["p"]); lieu = lambda x: gm["a"][x[5]] or "Leonida"
        SF = sorted([x for x in gm["p"] if ck[x[0]] == "safes" and len(x) > 6 and x[6] >= 0 and gm["t"][x[6]][0].startswith("Code ")], key=lieu)
        gsa = lambda l: table(["Code", ("Quartier", "Area")[l]], [[td(gm["t"][x[6]][0][5:]), td(lieu(x))] for x in SF])
        gco6 = lambda l: table(["", ("Collection", "Collectible")[l], ("Nombre", "Count")[l]], [[td(c[2]), td(c[5] if l else c[3]), td(nb[i], "n")] for i, c in enumerate(gm["c"]) if c[1] in (0, 1, 3, 4) and nb[i]])
        P.append(("gta-6/codes-des-coffres", "GTA 6 : les codes des coffres-forts", f"Les {len(SF)} codes de coffres déjà trouvés dans GTA 6, avec leur quartier. Les {nb[ck.index('safes')]} coffres sont sur la carte.", "g6_safe", "Voir les coffres sur la carte", gsa(0), None))
        P.append(("gta-6/objets-a-collectionner", "GTA 6 : la liste de tous les objets à collectionner", "Combien d'objets à trouver dans chaque collection de GTA 6 : flamants, doublons, météorites, cartes, sauts de cascade et coffres.", "g6_coll", "Suivre mon avancement", gco6(0), None))
        MCP["g6_sa"] = ("gta-6/codes-des-coffres", ("gta-6/safe-codes", "GTA 6: every known safe code", f"The {len(SF)} safe codes found so far in GTA 6, with their area.", "See the safes on the map", gsa(1)))
        MCP["g6_co"] = ("gta-6/objets-a-collectionner", ("gta-6/collectibles", "GTA 6: every collectible and how many there are", "How many items to find in each GTA 6 collection: flamingos, doubloons, meteorites, cards, stunt jumps and safes.", "Track my progress", gco6(1)))
    rb = d.get("rb") or {}
    if (rb.get("l") or {}).get("top"):
        G = {x["id"]: x for x in rb["games"]}; T = [G[i] for i in rb["l"]["top"] if i in G]
        P.append(("roblox/jeux-les-plus-joues", "Roblox : les jeux les plus joués en ce moment", f"Le classement des {len(T)} jeux Roblox les plus joués, avec le nombre de joueurs et les avis, mis à jour toutes les heures.", "rb_top", "Voir les tendances et les hausses",
            table(["", "N°", "Jeu", "Joueurs", "Avis positifs"], [[im(x.get("img"), x["n"]), td(k, "n"), td(x["n"]), td(mil(x["j"]), "n"), td(f"{100*x['up']/max(1,x['up']+x['dn']):.0f} %", "n")] for k, x in enumerate(T, 1)]), T[0].get("img")))
    ar = d.get("ar") or {}
    if ar.get("quests"):
        N = {}
        for x in ar["quests"]:
            for n, c, i in x["need"]: z = N.setdefault(n, [0, i, []]); z[0] += c; z[2].append(x["n"])
        L = sorted(N.items(), key=lambda z: (-len(z[1][2]), -z[1][0]))
        P.append(("arc-raiders/objets-a-garder", "ARC Raiders : les objets à garder pour les quêtes", f"Les {len(L)} objets que les quêtes d'ARC Raiders demandent, avec la quantité totale. Ne les vends pas et ne les recycle pas.", "ar_need", "Cocher mes quêtes",
            table(["", "Objet", "Quantité", "Quêtes"], [[im(z[1], n), td(n), td(z[0], "n"), td(", ".join(z[2]))] for n, z in L]), None))
    ow = d.get("ow") or {}
    ROL = {"tank": "Tank", "damage": "Dégâts", "support": "Soutien"}
    if (ow.get("rank") or {}).get("all"):
        A = ow["rank"]["all"]; L = sorted([h for h in ow["heroes"] if (A.get(h["id"]) or [None]*3)[1] is not None], key=lambda h: -A[h["id"]][1])
        P.append(("overwatch/meilleurs-heros", "Overwatch : les héros qui gagnent le plus", f"Le taux de victoire, de choix et de bannissement des {len(L)} héros d'Overwatch en parties classées, d'après les statistiques officielles.", "ow_meta", "Voir selon mon rang",
            table(["", "Héros", "Rôle", "Victoires", "Choisi", "Banni"], [[im(h["img"], h["n"]), td(h["n"]), td(ROL[h["r"]])] + [td(v1(A[h["id"]][k]), "n") for k in (1, 0, 2)] for h in L]), L[0]["img"]))
    dl = d.get("dl") or {}
    if dl.get("heroes"):
        L = sorted([h for h in dl["heroes"] if h.get("wr")], key=lambda h: -h["wr"]); H = {str(h["id"]): h for h in dl["heroes"]}
        fort = lambda h: ", ".join(H[k]["n"] for k, _ in sorted(dl["ct"].get(str(h["id"]), {}).items(), key=lambda z: -z[1])[:3] if k in H)
        P.append(("deadlock/meilleurs-heros", "Deadlock : les meilleurs héros et leurs contres", f"Le taux de victoire des {len(L)} héros de Deadlock et ceux contre qui ils gagnent le plus, calculés sur des parties réelles.", "dl_meta", "Trouver qui jouer contre l'équipe d'en face",
            table(["", "Héros", "Victoires", "Présence", "Fort contre"], [[im(h["sm"] or h["img"], h["n"]), td(h["n"]), td(v1(h["wr"]), "n"), td(v1(h["pr"]), "n"), td(fort(h))] for h in L]), L[0]["img"]))

    # ---- Minecraft ----
    mc = d.get("mc") or {}; MCP = MCP
    if mc.get("o"):
        MN = {i[0]: i for i in mc["it"]}
        OR = [("diamond", "Diamant", "Diamond", "Partout", "Everywhere"), ("iron", "Fer", "Iron", "Partout", "Everywhere"), ("gold", "Or", "Gold", "Hors des badlands", "Outside badlands"), ("gold_x", "Or (badlands)", "Gold (badlands)", "Badlands", "Badlands"), ("redstone", "Redstone", "Redstone", "Partout", "Everywhere"), ("lapis", "Lapis-lazuli", "Lapis lazuli", "Partout", "Everywhere"),
              ("copper", "Cuivre", "Copper", "Partout", "Everywhere"), ("coal", "Charbon", "Coal", "Partout", "Everywhere"), ("emerald", "Émeraude", "Emerald", "Montagnes", "Mountains"), ("debris", "Débris antiques (netherite)", "Ancient debris (netherite)", "Nether", "Nether"), ("quartz", "Quartz", "Quartz", "Nether", "Nether"), ("ngold", "Or du Nether", "Nether gold", "Nether", "Nether")]
        def haut(k):  # même calcul que mcTop() dans la page
            o = mc["o"][k]; lo = -59 if o["lo"] < 0 else 0; V = [(o["lo"] + i, v) for i, v in enumerate(o["d"])]; M = max(o["d"]); m = max(v for y, v in V if y >= lo); T = [y for y, v in V if y >= lo and v >= m * .9999]; Z = [y for y, v in V if v >= M * .8]
            return T[0 if m < M * .9999 else len(T) // 2], Z[0], Z[-1]
        OR = [x for x in OR if x[0] in mc["o"]]; ore = lambda en: [[td(x[2 if en else 1]), td(haut(x[0])[0], "n"), td(("from {} to {}" if en else "de {} à {}").format(*haut(x[0])[1:])), td(x[4 if en else 3])] for x in OR]
        P.append(("minecraft/hauteur-minerais", "Minecraft : la meilleure hauteur pour chaque minerai", f"À quelle hauteur (Y) miner le diamant, le fer, l'or et {len(OR)-3} autres minerais dans Minecraft Java {mc['v']}, calculé avec les règles de génération du jeu.", "mc_ores", "Voir le graphique de chaque minerai", table(["Minerai", "Meilleur Y", "Zone riche", "Où"], ore(0)), None))
        MCP["ore"] = ("minecraft/hauteur-minerais", ("minecraft/best-ore-levels", "Minecraft: best Y level for every ore", f"The best Y level to mine diamonds, iron, gold and {len(OR)-3} other ores in Minecraft Java {mc['v']}, computed from the game's own generation rules.", "See the chart for each ore", table(["Ore", "Best Y", "Rich zone", "Where"], ore(1))))
        po = mc["p"]; de = {"water": None}; Q = ["water"]
        while Q:
            x = Q.pop(0)
            for r in po["r"]:
                if r[0] == x and r[2] not in de: de[r[2]] = r; Q.append(r[2])
        def etapes(p):
            L = []
            while de.get(p): L.insert(0, de[p][1]); p = de[p][0]
            return L
        PO = sorted([p for p in de if len(etapes(p)) and p not in ("mundane", "thick", "awkward")], key=lambda p: (po["n"][p][0], p.startswith(("long_", "strong_"))))
        var = lambda p, en: (" (long)" if en else " (longue)") if p.startswith("long_") else " (II)" if p.startswith("strong_") else ""
        bre = lambda en: table(["Potion", "Ingredients, in order" if en else "Ingrédients, dans l'ordre"], [[td(po["n"][p][en] + var(p, en)), td(" → ".join(MN[i][2 if en else 1] for i in etapes(p)))] for p in PO])
        P.append(("minecraft/potions", "Minecraft : toutes les recettes de potions", f"Les {len(PO)} potions de Minecraft Java {mc['v']} avec leurs ingrédients dans l'ordre, à partir d'une fiole d'eau.", "mc_brew", "Voir chaque étape en images", bre(0) + "<p>Ajoute de la poudre à canon pour une potion jetable, puis du souffle de dragon pour une potion persistante.</p>", None))
        MCP["po"] = ("minecraft/potions", ("minecraft/potion-recipes", "Minecraft: every potion recipe", f"All {len(PO)} potions in Minecraft Java {mc['v']} with their ingredients in order, starting from a water bottle.", "See each step with pictures", bre(1) + "<p>Add gunpowder for a splash potion, then dragon's breath for a lingering potion.</p>"))

    # ---- Pokémon Pocket : cartes de la dernière extension ----
    pk = d.get("pk") or {}
    if pk.get("s"):
        s = max((x for x in pk["s"] if x["p"] and not x["k"].startswith(("PROMO", "SP"))), key=lambda x: x["d"]); CC = [c for c in pk["c"] if c[0] == s["k"]]
        RP = {"C": "◆", "U": "◆◆", "R": "◆◆◆", "RR": "◆◆◆◆", "AR": "★", "SR": "★★", "SAR": "★★", "IM": "★★★", "UR": "♛", "S": "✦", "SSR": "✦✦"}
        crt = lambda n: '<div class="g">' + "".join(f'<div class="c"><img src="https://cdn.jsdelivr.net/gh/flibustier/pokemon-tcg-exchange@main/public/images/thumbnails/{c[0]}/{c[1]}.webp" alt="{e(c[n])}" loading="lazy" style="aspect-ratio:208/290"><b>{e(c[n])}</b>{c[1]} · {RP.get(c[4], "")}</div>' for c in CC) + "</div>"
        P.append(("pokemon-pocket/derniere-extension", f"Pokémon Pocket : toutes les cartes de {s['n']}", f"Les {len(CC)} cartes de l'extension {s['n']} ({s['k']}) de Pokémon TCG Pocket, avec leur image et leur rareté.", "pk_cards", "Cocher ma collection", crt(2), None))
        MCP["pk"] = ("pokemon-pocket/derniere-extension", ("pokemon-pocket/latest-set", f"Pokémon Pocket: every card in {s['en']}", f"All {len(CC)} cards in the {s['en']} ({s['k']}) set of Pokémon TCG Pocket, with picture and rarity.", "Track my collection", crt(3)))

    # ---- Helldivers 2 : codes de stratagèmes ----
    hd = d.get("hd") or {}
    if hd.get("s"):
        AR = {"W": "⬆", "S": "⬇", "A": "⬅", "D": "➡"}; CF = {"Common": ("Communs", "Common"), "Offensive": ("Frappes offensives", "Offensive"), "Supply": ("Équipement", "Supply"), "Defense": ("Défense", "Defense"), "Objectives": ("Objectifs de mission", "Mission objectives")}
        hst = lambda k: "".join(f"<h2>{e(v[k])}</h2><table>" + "".join(f'<tr><td>{e(s["n"])}</td><td style="font-size:20px;letter-spacing:4px;white-space:nowrap">{"".join(AR[q] for q in s["q"])}</td></tr>' for s in hd["s"] if s["c"] == c) + "</table>" for c, v in CF.items())
        P.append(("helldivers-2/codes-stratagemes", "Helldivers 2 : tous les codes de stratagèmes", f"Les {len(hd['s'])} codes de flèches des stratagèmes de Helldivers 2, rangés par famille : frappes, équipement, défense et objectifs.", "hd_hero", "M'entraîner aux codes", hst(0), None))
        MCP["hd"] = ("helldivers-2/codes-stratagemes", ("helldivers-2/stratagem-codes", "Helldivers 2: every stratagem code", f"All {len(hd['s'])} Helldivers 2 stratagem arrow codes, sorted by type: strikes, supply, defense and mission objectives.", "Practice the codes", hst(1)))

    # ---- Dead by Daylight : vitesses des tueurs ----
    dd = d.get("dd") or {}
    if dd.get("c"):
        KL = sorted((c for c in dd["c"] if c["r"] == "killer" and c.get("sp")), key=lambda c: -c["sp"])
        dst = lambda n, H: f"<table><tr><th>{H[0]}</th><th>{H[1]}</th><th>{H[2]}</th></tr>" + "".join(f'<tr><td>{e(c[n])}</td><td>{c["sp"] / 100:g} m/s ({round(c["sp"] / 4)} %)</td><td>{str(c["tr"] // 100) + " m" if c.get("tr") else "-"}</td></tr>' for c in KL) + "</table>"
        P.append(("dead-by-daylight/vitesse-tueurs", "Dead by Daylight : vitesse et rayon de terreur des tueurs", f"La vitesse de base et le rayon de terreur des {len(KL)} tueurs de Dead by Daylight, version {dd['v']}.", "dd_speed", "Voir les fiches des tueurs", dst("n", ("Tueur", "Vitesse", "Rayon de terreur")), None))
        MCP["dd"] = ("dead-by-daylight/vitesse-tueurs", ("dead-by-daylight/killer-speeds", "Dead by Daylight: killer speeds and terror radius", f"Base movement speed and terror radius of all {len(KL)} Dead by Daylight killers, version {dd['v']}.", "Open killer pages", dst("en", ("Killer", "Speed", "Terror radius"))))

    # ---- Genshin Impact : codes et jours des donjons ----
    gi = d.get("gi") or {}; gen = d.get("gien") or {}
    if gi.get("c"):
        JF = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]; JE = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]; CO = [c for c in (gi.get("live") or {}).get("co", []) if c[2] > 1]
        def gco(k): return ("<table>" + "".join(f'<tr><td><b>{e(c[0])}</b></td><td>{e(", ".join(f"{q} {en if k else fr}" for fr, en, q in c[1]))}</td></tr>' for c in CO) + "</table>") if CO else f"<p>{'No confirmed code right now.' if k else 'Aucun code confirmé en ce moment.'}</p>"
        def gch(k):
            T = gen if k else gi["T"]; J = JE if k else JF; o = ""
            for x in sorted(gi["c"], key=lambda x: T["c"][x["id"]]["n"]):
                b = max((i for L in x["ct"] for i, _ in L if str(i) in gi["m"] and gi["m"][str(i)][2]), key=lambda i: gi["m"][str(i)][1], default=None)
                if b: o += f'<tr><td>{e(T["c"][x["id"]]["n"])}</td><td>{e(T["m"][str(b)][0])}</td><td>{", ".join(J[q] for q in gi["m"][str(b)][2])}</td></tr>'
            return f"<table><tr><th>{'Character' if k else 'Personnage'}</th><th>{'Talent book' if k else 'Livre'}</th><th>{'Days' if k else 'Jours'}</th></tr>{o}</table>"
        P.append(("genshin-impact/codes", "Codes Genshin Impact actifs", "Les codes Genshin Impact confirmés par deux sources, avec leurs récompenses. Mis à jour toutes les heures.", "gi_now", "Voir les codes et bannières", gco(0), None)); MCP["gi_co"] = ("genshin-impact/codes", ("genshin-impact/active-codes", "Active Genshin Impact codes", "Genshin Impact codes confirmed by two sources, with their rewards. Updated hourly.", "See codes and banners", gco(1)))
        P.append(("genshin-impact/livres-aptitude", "Genshin Impact : jours des livres d'aptitude par personnage", f"Quel livre d'aptitude farmer pour chacun des {len(gi['c'])} personnages, et quels jours.", "gi_plan", "Ouvrir le planificateur", gch(0), None))
        if gen: MCP["gi_bk"] = ("genshin-impact/livres-aptitude", ("genshin-impact/talent-books", "Genshin Impact: talent book days for every character", f"Which talent book to farm for all {len(gi['c'])} characters, and on which days.", "Open the planner", gch(1)))

    # ---- Brawl Stars : stats et coûts ----
    bs = d.get("bs") or {}; ben = d.get("bsen") or {}
    if bs.get("ver"):
        CL = {"Damage Dealer": "Dégâts bruts", "Support": "Soutien", "Controller": "Contrôle", "Marksman": "Tireur d'élite", "Artillery": "Artillerie"}
        def bst(k):
            h = ("Brawler", "Class", "Health (level 1)", "Health (level 11)", "Range", "Speed", "Hypercharge") if k else ("Brawler", "Classe", "PV (puissance 1)", "PV (puissance 11)", "Portée", "Vitesse", "Hypercharge")
            return "<table><tr>" + "".join(f"<th>{x}</th>" for x in h) + "</tr>" + "".join(f'<tr><td>{e(b["e"] if k else b["n"])}</td><td>{e(b["cls"] if k else CL.get(b["cls"], b["cls"]))}</td><td>{b["h"]}</td><td>{b["h"] * 2}</td><td>{b.get("pt", "-")}</td><td>{b["v"]}</td><td>{e((ben[str(b["id"])]["hc"][0] if k else b["hc"]["n"]))}</td></tr>' for b in sorted(bs["brawlers"], key=lambda b: b["e" if k else "n"]) if b.get("hc") and b.get("h")) + "</table>"
        P.append(("brawl-stars/stats-brawlers", "Brawl Stars : PV, portée et vitesse de tous les brawlers", f"Les stats des {len(bs['brawlers'])} brawlers de Brawl Stars à la puissance 1 et 11, avec leur hypercharge en français.", "bs_stats", "Voir le classement", bst(0), None))
        if ben: MCP["bs_st"] = ("brawl-stars/stats-brawlers", ("brawl-stars/brawler-stats", "Brawl Stars: health, range and speed of every brawler", f"Stats for all {len(bs['brawlers'])} Brawl Stars brawlers at Power Level 1 and 11, with their Hypercharge.", "See the ranking", bst(1)))

    # ---- codes gratuits ----
    cx = d.get("cx") or {}
    if any((cx.get("g") or {}).values()):
        def cxt(k): return "".join(f"<h2>{n}</h2><table>" + "".join(f'<tr><td><b>{e(c[0])}</b></td><td>{e(", ".join((str(q) + " " if q else "") + (en if k else fr) for fr, en, q in c[1]) or "?")}</td></tr>' for c in L) + "</table>" for g, n in (("gi", "Genshin Impact"), ("sr", "Honkai: Star Rail"), ("zz", "Zenless Zone Zero")) if (L := [c for c in cx["g"].get(g) or [] if c[2] > 1]))
        P.append(("codes-gratuits/hoyoverse", "Codes gratuits : Genshin, Star Rail et Zenless Zone Zero", "Les codes confirmés par deux sources, avec leurs récompenses. Mis à jour toutes les heures.", "codes", "Voir tous les codes", cxt(0), None))
        MCP["cx"] = ("codes-gratuits/hoyoverse", ("free-codes/hoyoverse", "Free codes: Genshin, Star Rail and Zenless Zone Zero", "Codes confirmed by two sources, with their rewards. Updated hourly.", "See every code", cxt(1)))
    # ---- Hades II : bienfaits, Duos, incantations ----
    ht = d.get("ht") or {}
    if ht.get("b"):
        htE = d.get("hten") or {}; htx = lambda s, k: htE.get(s, s) if k else s; htg = lambda b, k: " + ".join(ht["g"][g][k] for g in b["g"])
        def htt(h, L): return "<table><tr>" + "".join(f"<th>{x}</th>" for x in h) + "</tr>" + "".join("<tr>" + "".join(f"<td>{e(str(c))}</td>" for c in l) + "</tr>" for l in L) + "</table>"
        def htbo(k): return htt(("Boon", "God", "Effect", "Rating") if k else ("Bienfait", "Dieu", "Effet", "Note"), [(b["n"], htg(b, k), htx(b["d"], k), b["r"]) for b in sorted(ht["b"].values(), key=lambda b: (htg(b, k), b["n"])) if b["k"] in "ni"])
        def htdu(k): return htt(("Boon", "Gods", "Effect", "Requires one of each") if k else ("Bienfait", "Dieux", "Effet", "Un de chaque groupe"), [(b["n"], htg(b, k), htx(b["d"], k), " + ".join("(" + ", ".join(ht["b"][i]["n"] for i in q if i in ht["b"]) + ")" for q in b["q"])) for b in sorted(ht["b"].values(), key=lambda b: (b["k"], b["n"])) if b["k"] in "dl"])
        def htin(k): return htt(("Incantation", "Effect", "Ingredients") if k else ("Incantation", "Effet", "Ingrédients"), [(x["n"], htx(x["d"], k), ", ".join(f"{n} {ht['res'].get(r, {'n': r})['n']}" for r, n in x["c"])) for x in sorted(ht["inc"].values(), key=lambda x: x["n"])])
        P.append(("hades-2/bienfaits", "Hades II : tous les bienfaits", "Effet et note de chaque bienfait de Hades II, dieu par dieu.", "ht_boon", "Voir les valeurs par rareté", htbo(0), None))
        P.append(("hades-2/duos-legendaires", "Hades II : Duos et légendaires", "Tous les bienfaits Duo et légendaires de Hades II avec leurs conditions.", "ht_duo", "Voir ceux que je peux avoir", htdu(0), None))
        P.append(("hades-2/incantations", "Hades II : toutes les incantations", "Effet et ingrédients de chaque incantation du chaudron de Hades II.", "ht_inc", "Cocher mes incantations", htin(0), None))
        MCP["ht_bo"] = ("hades-2/bienfaits", ("hades-2/boons", "Hades II: every boon", "Effect and rating of every Hades II boon, god by god.", "See values by rarity", htbo(1)))
        MCP["ht_du"] = ("hades-2/duos-legendaires", ("hades-2/duo-legendary-boons", "Hades II: Duo and Legendary boons", "Every Duo and Legendary boon in Hades II with its requirements.", "See which I can get", htdu(1)))
        MCP["ht_in"] = ("hades-2/incantations", ("hades-2/incantation-list", "Hades II: every incantation", "Effect and ingredients of every Hades II cauldron incantation.", "Track my incantations", htin(1)))
    # ---- Pokémon Champions : méta, vitesses, Méga, types ----
    cp = d.get("cp") or {}
    if cp.get("p"):
        cpp = {x["id"]: x for x in cp["p"]}; cpq = lambda x, k: x["e"] if k else x["n"]; cpy = lambda x, k: " / ".join(cp["ty"][t][k] for t in x["t"])
        def cpt(h, L): return "<table><tr>" + "".join(f"<th>{x}</th>" for x in h) + "</tr>" + "".join("<tr>" + "".join(f"<td>{e(str(c))}</td>" for c in l) + "</tr>" for l in L) + "</table>"
        def cpme(k): return ("<p>Regulation {}, {} teams from Pokémon Showdown public battles, {}.</p>" if k else "<p>Règle {}, {} équipes des combats publics de Pokémon Showdown, au {}.</p>").format(e(cp["ui"]["r"]), cp["ui"]["e"], cp["ui"]["d"]) + cpt(("#", "Pokémon", "Usage", "Main moves", "Main items") if k else ("#", "Pokémon", "Usage", "Capacités", "Objets"), [(i + 1, cpq(cpp[u["p"]], k), f"{u['u']} %", ", ".join(cp["m"][str(m[0])][k] for m in u["m"][:4]), ", ".join(cp["o"][str(o[0])][k] for o in u["i"][:2])) for i, u in enumerate(cp["u"])])
        def cpvi(k): return cpt(("Pokémon", "Base Speed", "Uninvested", "Max neutral", "Max (Speed nature)") if k else ("Pokémon", "Vitesse de base", "Sans points", "Max neutre", "Max (nature vitesse)"), [(cpq(x, k), x["s"][5], x["s"][5] + 20, x["s"][5] + 52, (x["s"][5] + 52) * 11 // 10) for x in sorted(cp["p"], key=lambda x: -x["s"][5])])
        def cpmg(k): return cpt(("Mega Evolution", "Type", "Ability", "HP", "Atk", "Def", "SpA", "SpD", "Spe") if k else ("Méga-évolution", "Type", "Talent", "PV", "Att", "Déf", "AtS", "DéS", "Vit"), [(cpq(x, k), cpy(x, k), cp["a"][str(x["a"][0])][k], *x["s"]) for x in cp["p"] if x.get("b")])
        P.append(("pokemon-champions/meta", "Pokémon Champions : les Pokémon les plus joués", "Classement des Pokémon les plus joués de Pokémon Champions, avec leurs capacités et objets.", "cp_meta", "Voir les sets complets", cpme(0), None))
        P.append(("pokemon-champions/vitesses", "Pokémon Champions : toutes les vitesses", "La vitesse de chaque Pokémon de Champions au niveau 50, sans et avec points de stats.", "cp_speed", "Comparer ma vitesse", cpvi(0), None))
        P.append(("pokemon-champions/mega-evolutions", "Pokémon Champions : toutes les Méga-évolutions", "Types, talents et statistiques de chaque Méga-évolution de Pokémon Champions.", "cp_mega", "Voir les fiches", cpmg(0), None))
        MCP["cp_me"] = ("pokemon-champions/meta", ("pokemon-champions/meta-usage", "Pokémon Champions: most used Pokémon", "Usage ranking of Pokémon Champions with main moves and items.", "See full sets", cpme(1)))
        MCP["cp_vi"] = ("pokemon-champions/vitesses", ("pokemon-champions/speed-tiers", "Pokémon Champions: speed tiers", "Every Pokémon Champions speed at level 50, with and without Stat Points.", "Compare my speed", cpvi(1)))
        MCP["cp_mg"] = ("pokemon-champions/mega-evolutions", ("pokemon-champions/mega-evolution-list", "Pokémon Champions: every Mega Evolution", "Types, abilities and stats of every Mega Evolution in Pokémon Champions.", "See the profiles", cpmg(1)))
    # ---- Arknights: Endfield : recettes, opérateurs, ventes ----
    ef = d.get("ef") or {}; efe = d.get("efen") or {}
    if ef.get("r"):
        def eft(h, L): return "<table><tr>" + "".join(f"<th>{x}</th>" for x in h) + "</tr>" + "".join("<tr>" + "".join(f"<td>{e(str(c))}</td>" for c in l) + "</tr>" for l in L) + "</table>"
        def efr(k): T = efe if k else ef["T"]; g = lambda L: " + ".join(f"{n} {T['m'].get(i, [i])[0]}" for i, n in L); return "".join(f"<h2>{e(T['b'][b][0])}</h2>" + eft(("Input", "Output", "Time") if k else ("Entrée", "Sortie", "Durée"), [(g(r[2]), g(r[3]), f"{r[1]} s") for r in ef["r"] if r[0] == b]) for b in dict.fromkeys(r[0] for r in ef["r"]))
        def efo(k): T = efe if k else ef["T"]; wn = T["w"]; return eft(("Operator", "Class", "Element", "Weapon type", "Recommended weapons") if k else ("Opérateur", "Classe", "Élément", "Type d’arme", "Armes conseillées par le jeu"), sorted(((T["c"][c["id"]] + f" ({c['q']}★)", T["p"][str(c["p"])], T["e"][c["e"]], T["t"][str(c["w"])], ", ".join(dict.fromkeys(wn[w][0] for r in c["r"] for w in r if w in wn))) for c in ef["c"]), key=lambda r: r[0]))
        def efv(k): T = efe if k else ef["T"]; return "".join(f"<h2>{e(T['st'][s])}</h2>" + eft(("Item", "Price") if k else ("Article", "Prix"), [(T["m"].get(i, [i])[0], n) for i, n in v[3]]) for s, v in ef["v"].items())
        P.append(("endfield/recettes", "Arknights: Endfield : toutes les recettes d’usine", "Entrées, sorties et durée de chaque recette de machine d’Arknights: Endfield.", "ef_calc", "Calculer mon usine", efr(0), None))
        P.append(("endfield/operateurs", "Arknights: Endfield : opérateurs et armes conseillées", "Classe, élément et armes conseillées par le jeu pour chaque opérateur d’Arknights: Endfield.", "ef_char", "Voir les fiches complètes", efo(0), None))
        P.append(("endfield/que-vendre", "Arknights: Endfield : que vendre aux avant-postes", "Le prix de chaque article dans les avant-postes d’Arknights: Endfield, au niveau maximal.", "ef_sell", "Voir les prix", efv(0), None))
        if efe.get("m"):
            MCP["ef_re"] = ("endfield/recettes", ("endfield/recipes", "Arknights: Endfield: every factory recipe", "Inputs, outputs and duration of every machine recipe in Arknights: Endfield.", "Plan my factory", efr(1)))
            MCP["ef_op"] = ("endfield/operateurs", ("endfield/operators", "Arknights: Endfield: operators and recommended weapons", "Class, element and the weapons the game recommends for every Arknights: Endfield operator.", "See full profiles", efo(1)))
            MCP["ef_ve"] = ("endfield/que-vendre", ("endfield/what-to-sell", "Arknights: Endfield: what to sell to outposts", "The price of every item at each Arknights: Endfield outpost, at max level.", "See the prices", efv(1)))
    # ---- Wuthering Waves : personnages, sonates, armes ----
    ww = d.get("ww") or {}; wwe = d.get("wwen") or {}
    if ww.get("c"):
        def wwt(h, L): return "<table><tr>" + "".join(f"<th>{x}</th>" for x in h) + "</tr>" + "".join("<tr>" + "".join(f"<td>{e(str(c))}</td>" for c in l) + "</tr>" for l in L) + "</table>"
        wwn = {w["id"] for w in ww["w"]}
        def wpe(k): T = wwe if k else ww["T"]; S = str; return wwt(("Resonator", "Element", "Weapon", "Role", "Recommended Sonata", "Recommended weapons") if k else ("Personnage", "Élément", "Arme", "Rôle", "Sonate conseillée", "Armes conseillées"), sorted(((T["c"][S(c["id"])][0] + f" ({c['q']}★)", T["el"][S(c["e"])], T["wt"][S(c["w"])], (T["c"][S(c["id"])][2] or [""])[0], ", ".join(T["g"][S(g)][0] for g in c["rg"] if S(g) in T["g"]), ", ".join(T["w"][S(w)][0] for w in c["rw"] if w in wwn)) for c in ww["c"]), key=lambda r: r[0]))
        def wso(k): T = wwe if k else ww["T"]; return "".join(f"<h2>{e(T['g'][g][0])}</h2>" + "".join(f"<p><b>{n}</b> : {e(T['g'][g][j + 1])}</p>" for j, n in enumerate(ww["g"][g][1])) for g in sorted(ww["g"], key=lambda g: T["g"][g][0]))
        def war(k): T = wwe if k else ww["T"]; return wwt(("Weapon", "Rarity", "Type", "ATK (lv. 90)", "Second stat") if k else ("Arme", "Rareté", "Type", "ATQ (niv. 90)", "Seconde statistique"), [(T["w"][str(w["id"])][0], f"{w['q']}★", T["wt"][str(w["t"])], w["s"][0], f"{T['w'][str(w['id'])][3]} {w['s'][1]}") for w in sorted(ww["w"], key=lambda w: (-w["q"], T["w"][str(w["id"])][0])) if w["q"] >= 4])
        P.append(("wuthering-waves/personnages", "Wuthering Waves : sonates et armes conseillées par personnage", "Tous les personnages de Wuthering Waves avec leur élément, leur rôle, la sonate et les armes que le jeu conseille.", "ww_char", "Voir les fiches complètes", wpe(0), None))
        P.append(("wuthering-waves/sonates", "Wuthering Waves : tous les effets de sonate", "Le bonus de chaque set d’échos de Wuthering Waves, en français.", "ww_set", "Voir les échos de chaque set", wso(0), None))
        P.append(("wuthering-waves/armes", "Wuthering Waves : armes 5 et 4 étoiles, statistiques", "ATQ et seconde statistique au niveau 90 de chaque arme de Wuthering Waves.", "ww_wep", "Voir les passifs", war(0), None))
        if wwe.get("c"):
            MCP["ww_pe"] = ("wuthering-waves/personnages", ("wuthering-waves/resonators", "Wuthering Waves: recommended Sonata and weapons for every Resonator", "Every Wuthering Waves Resonator with element, role, and the Sonata Effect and weapons the game recommends.", "See full profiles", wpe(1)))
            MCP["ww_so"] = ("wuthering-waves/sonates", ("wuthering-waves/sonata-effects", "Wuthering Waves: every Sonata Effect", "The bonus of every echo set in Wuthering Waves.", "See the echoes of each set", wso(1)))
            MCP["ww_ar"] = ("wuthering-waves/armes", ("wuthering-waves/weapons", "Wuthering Waves: 5-star and 4-star weapon stats", "ATK and second stat at level 90 for every Wuthering Waves weapon.", "See the passives", war(1)))
    # ---- Rust : raid, butin, caméras ----
    ru = d.get("ru") or {}; rul = d.get("rul") or {}
    if ru.get("i") and rul.get("c"):
        def rut(h, L): return "<table><tr>" + "".join(f"<th>{x}</th>" for x in h) + "</tr>" + "".join("<tr>" + "".join(f"<td>{e(str(c))}</td>" for c in l) + "</tr>" for l in L) + "</table>"
        run = {i[0]: i[1] for i in ru["i"]} | ru["h"]
        rg_ = ({"wood": "bois", "stone": "pierre", "metal": "tôle", "armored": "blindé"}, {"wood": "wood", "stone": "stone", "metal": "metal", "armored": "armored"})
        def rra(k): return rut(("Target", "Health", "C4", "Rockets", "Satchels", "Explosive ammo") if k else ("Cible", "PV", "C4", "Roquettes", "Satchels", "Balles explosives"), [((run[x[0]] if x[4] else ("Wall, " if k else "Mur, ") + rg_[k][x[1]]), x[2], *[x[3][j][0] if x[3][j] else "-" for j in (0, 1, 3, 4)]) for x in ru["ra"] if (x[0] == "wall" and x[1] in rg_[0]) or (x[4] and ("door" in x[0] or "gates" in x[0] or "wall.external" in x[0] or x[0] in ("cupboard.tool", "autoturret", "samsite", "floor.ladder.hatch", "wall.frame.garagedoor")))])
        def rlo(k): N = {"crate_elite": ("Caisse d’élite", "Elite crate"), "crate_normal": ("Caisse militaire", "Military crate"), "crate_normal_2": ("Caisse normale", "Normal crate"), "loot_barrel_1": ("Baril", "Barrel"), "supply_drop": ("Largage aérien", "Supply drop")}; return "".join(f"<h2>{n[k]}</h2>" + rut(("Item", "Chance") if k else ("Objet", "Chance"), [(run.get(x[0], x[0]), f"{x[1]*100:.1f} %") for x in rul["c"][c][1][:40]]) for c, n in N.items() if c in rul["c"])
        def rcc(k): return rut(("Monument", "Camera codes") if k else ("Monument", "Codes des caméras"), [(m[0], ", ".join(m[5])) for m in ru["mo"] if m[5]])
        P.append(("rust/raid", "Rust : combien d’explosifs pour chaque porte et chaque mur", "Nombre de C4, de roquettes, de satchels et de balles explosives pour casser chaque porte et chaque mur de Rust.", "ru_raid", "Ouvrir le calculateur", rra(0), None))
        P.append(("rust/butin", "Rust : chances de butin de chaque caisse", "La chance de trouver chaque objet dans les caisses d’élite, militaires et normales, les barils et les largages de Rust.", "ru_loot", "Voir toutes les caisses", rlo(0), None))
        P.append(("rust/cameras", "Rust : tous les codes des caméras", "Les codes CCTV des monuments de Rust : plateformes pétrolières, dôme, silo, avant-poste et plus.", "ru_cctv", "Copier les codes", rcc(0), None))
        MCP["ru_ra"] = ("rust/raid", ("rust/raid-costs", "Rust: explosives needed for every door and wall", "How many C4, rockets, satchels and explosive rounds it takes to break every door and wall in Rust.", "Open the calculator", rra(1)))
        MCP["ru_lo"] = ("rust/butin", ("rust/loot-chances", "Rust: loot chances of every crate", "The chance to find each item in Rust elite, military and normal crates, barrels and supply drops.", "See every crate", rlo(1)))
        MCP["ru_cc"] = ("rust/cameras", ("rust/cctv-codes", "Rust: all CCTV camera codes", "CCTV codes for every Rust monument: oil rigs, dome, missile silo, outpost and more.", "Copy the codes", rcc(1)))
    # ---- Palworld : Paldeck, reproductions spéciales, boss ----
    pw = d.get("pw") or {}; pwe = d.get("pwen") or {}
    if pw.get("p"):
        def pwt(h, L): return "<table><tr>" + "".join(f"<th>{x}</th>" for x in h) + "</tr>" + "".join("<tr>" + "".join(f"<td>{e(str(c))}</td>" for c in l) + "</tr>" for l in L) + "</table>"
        pp_ = {p["id"]: p for p in pw["p"]}
        def pdk(k): T = pwe if k else pw["T"]; return pwt(("No.", "Pal", "Elements", "HP", "Attack", "Defense", "Work") if k else ("N°", "Pal", "Éléments", "Vie", "Attaque", "Défense", "Travaux"), [(f"{p['n']}{p['sx']}", T["p"][p["id"]][0], ", ".join(T["e"][x] for x in p["e"]), *p["s"], ", ".join(f"{T['w'][a]} {v}" for a, v in p["w"].items())) for p in pw["p"] if p["n"] > 0])
        def pbr(k): T = pwe if k else pw["T"]; return pwt(("First parent", "Second parent", "Child") if k else ("Premier parent", "Deuxième parent", "Bébé"), sorted((T["p"][a][0], T["p"][b][0], T["p"][c][0]) for a, b, c, *_ in pw["u"] if not (a == b == c)))
        def pbo(k): T = pwe if k else pw["T"]; return pwt(("Boss", "Level", "Elements", "Coordinates") if k else ("Boss", "Niveau", "Éléments", "Coordonnées"), [(T["p"][m[6]][0], m[7], ", ".join(T["e"][x] for x in pp_[m[6]]["e"]), f"{m[4]}, {m[5]}") for m in sorted((m for m in pw["m"] if m[0] == "a" and m[7]), key=lambda m: m[7])])
        P.append(("palworld/paldeck", "Palworld : tous les Pals, statistiques et travaux", f"Le Paldeck complet de Palworld : éléments, vie, attaque, défense et travaux de chaque Pal.", "pw_pal", "Ouvrir le Paldeck", pdk(0), None))
        P.append(("palworld/reproduction", "Palworld : combinaisons de reproduction spéciales", "Les couples de parents qui donnent un Pal précis dans Palworld, et un calculateur pour tous les autres.", "pw_breed", "Ouvrir le calculateur", pbr(0), None))
        P.append(("palworld/boss", "Palworld : boss alpha, niveaux et coordonnées", "Tous les boss alpha de Palworld, du plus faible au plus fort, avec leur élément et leur position.", "pw_map", "Voir la carte", pbo(0), None))
        if pwe.get("p"):
            MCP["pw_pa"] = ("palworld/paldeck", ("palworld/all-pals", "Palworld: every Pal, stats and work suitability", "The full Palworld Paldeck: elements, HP, attack, defense and work suitability of every Pal.", "Open the Paldeck", pdk(1)))
            MCP["pw_br"] = ("palworld/reproduction", ("palworld/breeding", "Palworld: special breeding combinations", "Parent pairs that give a specific Pal in Palworld, plus a calculator for all the others.", "Open the calculator", pbr(1)))
            MCP["pw_bo"] = ("palworld/boss", ("palworld/alpha-bosses", "Palworld: alpha bosses, levels and coordinates", "Every Palworld alpha boss from weakest to strongest, with element and position.", "See the map", pbo(1)))
    # ---- Dota 2 : classement, héros et objets ----
    dt = d.get("dt") or {}; dte = d.get("dten") or {}; dts = d.get("dts") or {}
    if dt.get("h") and dts.get("h"):
        def dta(h, L): return "<table><tr>" + "".join(f"<th>{x}</th>" for x in h) + "</tr>" + "".join("<tr>" + "".join(f"<td>{e(str(c))}</td>" for c in l) + "</tr>" for l in L) + "</table>"
        gx = lambda D_, k: D_.get(str(k)) or D_.get(k)
        def dwr(k):
            T = (dte if k else dt["T"])["h"]; L = []
            for h in dt["h"]:
                r = gx(dts["h"], h["id"])["r"] if gx(dts["h"], h["id"]) else []; f = lambda R: (sum(x[1] for x in R) / sum(x[0] for x in R) * 100) if sum(x[0] for x in R) > 200 else None
                v = [f(r), f(r[:3]), f(r[3:5]), f(r[5:])]
                if v[0]: L.append((v[0], [gx(T, h["id"])[0]] + [f"{x:.1f} %" if x else "" for x in v]))
            return dta(("Hero", "All ranks", "Herald to Crusader", "Archon and Legend", "Ancient and above") if k else ("Héros", "Tous rangs", "Herald à Crusader", "Archon et Legend", "Ancient et plus"), [x[1] for x in sorted(L, key=lambda x: -x[0])])
        def dhe(k): T = (dte if k else dt["T"])["h"]; return dta(("Hero", "In short", "Abilities") if k else ("Héros", "En bref", "Capacités"), sorted((gx(T, h["id"])[0], gx(T, h["id"])[1], ", ".join(a[0] for a in gx(T, h["id"])[4])) for h in dt["h"]))
        def dit(k): T = (dte if k else dt["T"])["i"]; return dta(("Item", "Cost", "Built from", "Effect") if k else ("Objet", "Prix", "Fabriqué avec", "Effet"), sorted((gx(T, i["id"])[0], i["c"], ", ".join(gx(T, x)[0] for x in i["r"]), re.sub(r"[⟦⟧]", "", gx(T, i["id"])[1]).replace("\n", " ")) for i in dt["i"] if i["nt"] < 0))
        P.append(("dota-2/classement-heros", "Dota 2 : taux de victoire des héros par rang", f"Le taux de victoire réel des {len(dt['h'])} héros de Dota 2, du rang Herald au rang le plus haut, version {dt['v']}.", "dt_tier", "Choisir mon rang", dwr(0), None))
        P.append(("dota-2/heros", "Dota 2 : tous les héros et leurs capacités", f"Les {len(dt['h'])} héros de Dota 2 avec leur style de jeu et leurs capacités.", "dt_hero", "Voir les fiches complètes", dhe(0), None))
        P.append(("dota-2/objets", "Dota 2 : prix, recettes et effets des objets", "Tous les objets de la boutique de Dota 2 avec leur prix, leur recette et leur effet en français.", "dt_item", "Ouvrir la boutique", dit(0), None))
        if dte.get("h"):
            MCP["dt_wr"] = ("dota-2/classement-heros", ("dota-2/hero-win-rates", "Dota 2: hero win rates by rank", f"Real win rates of all {len(dt['h'])} Dota 2 heroes by rank bracket, patch {dt['v']}.", "Choose my rank", dwr(1)))
            MCP["dt_he"] = ("dota-2/heros", ("dota-2/heroes", "Dota 2: every hero and their abilities", f"All {len(dt['h'])} Dota 2 heroes with their playstyle and abilities.", "See full hero pages", dhe(1)))
            MCP["dt_it"] = ("dota-2/objets", ("dota-2/items", "Dota 2: item costs, recipes and effects", "Every Dota 2 shop item with its cost, recipe and effect.", "Open the shop", dit(1)))
    # ---- Path of Exile 2 : prix, uniques et aptitudes ----
    pe = d.get("pe") or {}; pen = d.get("peen") or {}; pep = d.get("pep") or {}
    if pe.get("g") and pep.get("x"):
        pn_ = lambda s: re.sub(r"\[(?:[^|\]\[]*\|)?([^\]\[]*)\]", r"\1", s or "").replace("\n", " ")
        ex_ = pep["ra"]["exalted"]
        def ppx(v): return f"{v:,.2f} div" if v >= 1 else f"{v * ex_:,.2f} ex"
        fr_ = {u["id"]: u["f"] for u in pe["u"]}
        def pta(h, L): return "<table><tr>" + "".join(f"<th>{x}</th>" for x in h) + "</tr>" + "".join("<tr>" + "".join(f"<td>{e(c)}</td>" for c in l) + "</tr>" for l in L) + "</table>"
        def ppr(k): return pta(("Item", "Price", "7 days") if k else ("Objet", "Prix", "7 jours"), [(x[2] if k else x[3] or x[2], ppx(x[5]), f"{x[7]:+.0f} %") for x in sorted((x for x in pep["x"] if x[0] in (0, 5, 9)), key=lambda x: -x[5])])
        def pun(k): return pta(("Unique", "Effect", "Price") if k else ("Objet unique", "Effet", "Prix"), sorted((n if k else fr_.get(n, n), pn_(" / ".join(u["m" if k else "f"][1])), ppx(u["v"][0][2])) for n, u in pep["u"].items() if u.get("m") and u["t"] < 8))
        def pge(k):
            T = (pen if k else pe["T"]); return pta(("Skill", "Weapon or type", "What it does") if k else ("Aptitude", "Arme ou type", "Effet"), sorted((T["g"][g["id"]][0], ", ".join(T["ct"][i] for i in g["ty"]), pn_(T["g"][g["id"]][1])) for g in pe["g"]))
        P.append(("path-of-exile-2/prix", "Path of Exile 2 : prix des orbes, essences et présages", f"Les prix du marché de Path of Exile 2 dans la ligue {pep['lg']}, avec leur évolution sur 7 jours.", "pe_price", "Voir tous les prix", ppr(0), None))
        P.append(("path-of-exile-2/objets-uniques", "Path of Exile 2 : objets uniques, effets et prix", "Les objets uniques de Path of Exile 2 avec leurs effets en français et leur prix actuel.", "pe_uni", "Ouvrir la collection", pun(0), None))
        P.append(("path-of-exile-2/aptitudes", "Path of Exile 2 : toutes les aptitudes", f"Les {len(pe['g'])} aptitudes de Path of Exile 2 et ce qu'elles font.", "pe_gems", "Voir les valeurs par niveau", pge(0), None))
        if pen:
            MCP["pe_pr"] = ("path-of-exile-2/prix", ("path-of-exile-2/prices", "Path of Exile 2: orb, essence and omen prices", f"Path of Exile 2 market prices in the {pep['lg']} league, with the 7-day trend.", "See every price", ppr(1)))
            MCP["pe_un"] = ("path-of-exile-2/objets-uniques", ("path-of-exile-2/unique-items", "Path of Exile 2: unique items, effects and prices", "Path of Exile 2 unique items with their effects and current price.", "Open the collection", pun(1)))
            MCP["pe_ge"] = ("path-of-exile-2/aptitudes", ("path-of-exile-2/skills", "Path of Exile 2: every skill gem", f"All {len(pe['g'])} Path of Exile 2 skills and what they do.", "See values per level", pge(1)))

    # ---- Teamfight Tactics : recettes et champions ----
    tt = d.get("tt") or {}; ten = d.get("tten") or {}
    if tt.get("c"):
        net_ = lambda s: re.sub(r"\{\w\w\}", "", re.sub(r"[⟦⟧]", "", s)).replace("\n", " ")
        def tre(k):
            T = (ten if k else tt["T"])["i"]; I = tt["i"]
            return "<table><tr>" + "".join(f"<th>{h}</th>" for h in (("Item", "Recipe", "Effect") if k else ("Objet", "Recette", "Effet"))) + "</tr>" + "".join(f'<tr><td>{e(T[i["id"]][0])}</td><td>{e(" + ".join(T[I[c]["id"]][0] for c in i["c"]))}</td><td>{e(net_(T[i["id"]][2]))}</td></tr>' for i in sorted((i for i in I if i["c"]), key=lambda i: (i["k"] == "e", T[i["id"]][0]))) + "</table>"
        def tch(k):
            T = ten if k else tt["T"]
            return "<table><tr>" + "".join(f"<th>{h}</th>" for h in (("Champion", "Cost", "Traits", "Unlock") if k else ("Champion", "Coût", "Synergies", "Déverrouillage"))) + "</tr>" + "".join(f'<tr><td>{e(T["c"][c["id"]][0])}</td><td>{c["co"]}</td><td>{e(", ".join(T["t"][tt["t"][i]["id"]][0] for i in c["t"]))}</td><td>{e(net_(T["c"][c["id"]][4])) or "-"}</td></tr>' for c in sorted(tt["c"], key=lambda c: (c["co"], T["c"][c["id"]][0]))) + "</table>"
        s_ = tt["set"]; P.append(("teamfight-tactics/objets", f"TFT set {s_} : toutes les recettes d'objets", f"Les recettes des objets et emblèmes de Teamfight Tactics, set {s_}, patch {tt['pa']}, avec leurs effets chiffrés.", "tt_craft", "Combiner mes composants", tre(0), None))
        P.append(("teamfight-tactics/champions", f"TFT set {s_} : champions, synergies et déverrouillages", f"Les {len(tt['c'])} champions du set {s_} de TFT avec leur coût, leurs synergies et la condition pour les déverrouiller.", "tt_team", "Créer mon équipe", tch(0), None))
        if ten:
            MCP["tt_re"] = ("teamfight-tactics/objets", ("teamfight-tactics/items", f"TFT Set {s_}: every item recipe", f"Item and emblem recipes for Teamfight Tactics Set {s_}, patch {tt['pa']}, with their exact effects.", "Combine my components", tre(1)))
            MCP["tt_ch"] = ("teamfight-tactics/champions", ("teamfight-tactics/champions-and-traits", f"TFT Set {s_}: champions, traits and unlocks", f"All {len(tt['c'])} TFT Set {s_} champions with their cost, traits and unlock condition.", "Build my team", tch(1)))

    # ---- Honkai: Star Rail : codes et matériaux des personnages ----
    sr = d.get("sr") or {}; sen = d.get("sren") or {}
    if sr.get("c"):
        CS = [c for c in (sr.get("live") or {}).get("co", []) if c[2] > 1]
        def sco(k): return ("<table>" + "".join(f'<tr><td><b>{e(c[0])}</b></td><td>{e(", ".join((str(q) + " " if q else "") + (en if k else fr) for fr, en, q in c[1]) or "?")}</td></tr>' for c in CS) + "</table>") if CS else f"<p>{'No confirmed code right now.' if k else 'Aucun code confirmé en ce moment.'}</p>"
        def sch(k):
            T = sen if k else sr["T"]; o = ""; M = sr["m"]
            for x in sorted(sr["c"], key=lambda x: T["c"][x["id"]]["n"]):
                ids = {str(i) for L in x["ca"] for i, _ in L} | {str(i) for t in x["ct"] for L in t[1] for i, _ in L}; g = lambda s: ", ".join(T["m"][i][0] for i in sorted(ids) if M[i][1] == s and i != "241" and (s != 3 or M[i][0] == 4))
                o += f'<tr><td>{e(T["c"][x["id"]]["n"])}</td><td>{x["s"][3]}</td><td>{e(g(1))}</td><td>{e(g(3))}</td><td>{e(g(2))}</td></tr>'
            return "<table><tr>" + "".join(f"<th>{h}</th>" for h in (("Character", "Base SPD", "Ascension boss", "Traces", "Weekly boss") if k else ("Personnage", "VIT de base", "Boss d'élévation", "Traces", "Boss hebdomadaire"))) + f"</tr>{o}</table>"
        P.append(("honkai-star-rail/codes", "Codes Honkai: Star Rail actifs", "Les codes Honkai: Star Rail confirmés par deux sources, avec leurs récompenses. Mis à jour toutes les heures.", "sr_now", "Voir les codes et bannières", sco(0), None)); MCP["sr_co"] = ("honkai-star-rail/codes", ("honkai-star-rail/active-codes", "Active Honkai: Star Rail codes", "Honkai: Star Rail codes confirmed by two sources, with their rewards. Updated hourly.", "See codes and banners", sco(1)))
        P.append(("honkai-star-rail/materiaux", "Honkai: Star Rail : matériaux et vitesse de chaque personnage", f"Les matériaux d'élévation et de traces des {len(sr['c'])} personnages, avec leur vitesse de base.", "sr_plan", "Ouvrir le planificateur", sch(0), None))
        if sen: MCP["sr_ma"] = ("honkai-star-rail/materiaux", ("honkai-star-rail/materials", "Honkai: Star Rail: materials and speed for every character", f"Ascension and trace materials for all {len(sr['c'])} characters, with their base speed.", "Open the planner", sch(1)))

    # ---- Warframe : reliques des Warframes prime ----
    wa = d.get("wa") or {}
    if wa.get("f"):
        PF = sorted((x for x in wa["f"] if x["p"] and any(c[3] and c[3][0] == "r" for c in x["c"])), key=lambda x: x["n"]); PN = {"Blueprint": "Schéma", "Chassis": "Châssis", "Neuroptics": "Neuroptiques", "Systems": "Systèmes", "Harness": "Harnais", "Wings": "Ailes"}
        RD = wa.get("rd") or {}; vo = lambda x: not any(r[0] in RD for c in x["c"] if c[3] and c[3][0] == "r" for r in c[3][1]); rel = lambda c: ", ".join((f"<b>{r[0]}</b>" if r[0] in RD else r[0]) for r in sorted(c[3][1], key=lambda r: r[0] not in RD))
        wst = lambda k: f"<p>{'Relics in bold currently drop in missions. The others are vaulted: trade for them or wait for a return.' if k else 'En gras : les reliques qui tombent en ce moment en mission. Les autres sont au coffre : échange ou réouverture.'}</p>" +  "".join(f'<h2>{e(x["n"])}{(" (vaulted)" if k else " (au coffre)") if vo(x) else ""}</h2><table>' + "".join(f'<tr><td>{e(c[0] if k else PN.get(c[0], c[0]))}</td><td>{rel(c)}</td></tr>' for c in x["c"] if c[3] and c[3][0] == "r") + "</table>" for x in PF)
        P.append(("warframe/reliques-prime", "Warframe : quelle relique pour chaque Warframe prime", f"Les reliques à ouvrir pour chaque pièce des {len(PF)} Warframes prime, et celles qui sont au coffre.", "wa_farm", "Chercher une relique", wst(0), None))
        MCP["wa"] = ("warframe/reliques-prime", ("warframe/prime-relics", "Warframe: which relics drop every Prime frame", f"Every relic to crack for the parts of all {len(PF)} Prime Warframes, including which ones are vaulted.", "Search a relic", wst(1)))

    # ---- Monster Hunter Wilds : faiblesses ----
    mh = d.get("mh") or {}
    if mh.get("m"):
        EL = {"fire": ("Feu", "Fire"), "water": ("Eau", "Water"), "thunder": ("Foudre", "Thunder"), "ice": ("Glace", "Ice"), "dragon": ("Dragon", "Dragon")}; ML = sorted(mh["m"], key=lambda m: m["en"])
        mst = lambda k, H: "<table><tr>" + "".join(f"<th>{h}</th>" for h in H) + "</tr>" + "".join(f'<tr><td>{e(m["en"] if k else mh["T"]["m"][str(m["id"])][0] if str(m["id"]) in mh["T"]["m"] else mh["T"]["m"][m["id"]][0])}</td><td>{", ".join(EL[w[0]][k] for w in m["w"] if w[0] in EL) or "-"}</td><td>{m["hp"]}</td></tr>' for m in ML) + "</table>"
        P.append(("monster-hunter-wilds/faiblesses-monstres", "Monster Hunter Wilds : faiblesses de tous les monstres", f"L'élément à emporter contre chacun des {len(ML)} grands monstres de Monster Hunter Wilds, avec leur vie de base.", "mh_weak", "Voir où taper chaque monstre", mst(0, ("Monstre", "Faiblesse", "Vie de base")), None))
        MCP["mh"] = ("monster-hunter-wilds/faiblesses-monstres", ("monster-hunter-wilds/monster-weaknesses", "Monster Hunter Wilds: every monster weakness", f"Which element to bring against all {len(ML)} large monsters in Monster Hunter Wilds, with base health.", "Open full hitzones", mst(1, ("Monster", "Weakness", "Base health"))))

    # ---- versions anglaises (mêmes données ; noms anglais quand la source les donne) ----
    EN = {}  # chemin français -> (chemin, titre, description, bouton, corps)
    try: NE = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "names_en.json"), encoding="utf-8"))
    except Exception: NE = {}
    RA = {"Commun": "Common", "Peu commun": "Uncommon", "Rare": "Rare", "Épique": "Epic", "Légendaire": "Legendary", "Exotique": "Exotic"}
    usd = lambda x: "$" + f"{num(x):,}" if num(x) else ""
    pt = lambda x: "" if x is None else f"{x:.1f}%"
    if NE:
        ne = lambda i: NE.get(i["id"], i["name"])
        EN["rob-run/objets-de-valeur"] = ("rob-run/valuables", "ROB RUN: sell price of every valuable", f"Sell prices for all {len(val)} valuables in ROB RUN, from most to least expensive, at criminal level 1 and level 5.", "Open the full guide",
            table(["", "Item", "Rarity", "Price at level 1", "Price at level 5"], [[im(pic(i), ne(i)), td(ne(i)), td(RA.get(i.get("rarity"), "")), td(usd(prix(i)), "n"), td(usd(((i.get("levels") or {}).get("Prix de vente") or [""])[-1]), "n")] for i in val]))
        EN["rob-run/cargaisons"] = ("rob-run/cargo", "ROB RUN: price of every cargo", f"What the {len(car)} cargo crates in ROB RUN pay at the smuggler, at criminal level 1 and level 5.", "See what is inside",
            table(["", "Cargo", "Rarity", "Smuggler (level 1)", "Level 5"], [[im(pic(i), ne(i)), td(ne(i)), td(RA.get(i.get("rarity"), "")), td(usd(prix(i)), "n"), td(usd(((i.get("levels") or {}).get("Remise au contrebandier") or [""])[-1]), "n")] for i in car]))
        EN["rob-run/cles"] = ("rob-run/keys", "ROB RUN: every key and its sell price", f"All {len(cles)} keys and access cards in ROB RUN with their picture, rarity and sell price.", "See keys on the map",
            table(["", "Key", "Rarity", "Sell price"], [[im(pic(i), ne(i)), td(ne(i)), td(RA.get(i.get("rarity"), "")), td(usd(prix(i)), "n")] for i in cles]))
        if d.get("troc"):
            nk = lambda k: NE.get(k, k)
            EN["rob-run/trocs-de-lenny"] = ("rob-run/lenny-trades", "ROB RUN: every Lenny trade", f"All {len(d['troc'])} trades you can make with Lenny in ROB RUN: what you give and what you get.", "Tick what I already have",
                table(["", "You get", "You give"], [[im(pic(by[x["out"]]), "") if x["out"] in by else "<td></td>", td(nk(x["out"])), td(" + ".join(f"{(n['n'] or 1):,} × " + nk(n["id"]) for n in x["in"]))] for x in d["troc"]]))
    if W:
        TE = {"PISTOL": "Pistol", "SUBMACHINEGUN": "SMG", "RIFLE": "Rifle", "SNIPER_RIFLE": "Sniper rifle", "SHOTGUN": "Shotgun", "MACHINEGUN": "Machine gun"}
        L = sorted([w for w in W if w["ty"] in TE], key=lambda w: w["p"])
        EN["cs2/armes"] = ("cs2/weapons", "CS2: price and base damage of every weapon", f"Price, side and base damage for all {len(L)} guns in Counter-Strike 2, read from the game files.", "Open the buy simulator",
            table(["", "Weapon", "Type", "Side", "Price", "Base damage"], [[im(w["img"], w["n"]), td(w["n"]), td(TE[w["ty"]]), td({"t": "T", "ct": "CT"}.get(w["s"], "Both")), td(f"${w['p']}", "n"), td(f"{w['d']:g}" + (f" × {w['nb']}" if w["nb"] > 1 else ""), "n")] for w in L]))
    if (F.get("shop") or {}).get("entries") and any(x.get("en") for x in F["shop"]["entries"]):
        E = [x for x in F["shop"]["entries"] if x.get("items") and x.get("en")]; S = {}
        for x in E: S.setdefault(x["en"][1].strip() or "Other offers", []).append(x)
        carten = lambda x: f'<div class="c"><img src="{e(x["items"][0].get("img") or x.get("img"))}" alt="{e(x["en"][0])}" loading="lazy"><b>{e(x["en"][0])}</b>{x["p"]:,} V-Bucks</div>'
        EN["fortnite/boutique"] = ("fortnite/item-shop", "Fortnite item shop today", f"Everything on sale in today's Fortnite item shop: {len(E)} offers with pictures and V-Bucks prices.", "Shop with filters and wishlist",
            "".join(f"<h2>{e(k)}</h2><div class=\"g\">{''.join(map(carten, v))}</div>" for k, v in S.items()))
    if st:
        RE = {"Contrôleur": "Controller", "Duelliste": "Duelist", "Initiateur": "Initiator", "Sentinelle": "Sentinel"}; C = ""
        for m in sorted(st):
            s = st[m]; top = sorted(s["pick"].items(), key=lambda x: -x[1])[:6]
            C += f"<h2>{e(m)}</h2><p>Attack wins {s['atk']}% of rounds, defense {s['def']}% ({s['n']} maps played).</p>" + table(["", "Agent", "Role", "Pick rate"], [[im((ag.get(k) or {}).get("img"), k), td((ag.get(k) or {}).get("n", k)), td(RE.get((ag.get(k) or {}).get("role"), "")), td(f"{v}%", "n")] for k, v in top])
        EN["valorant/meilleurs-agents-par-map"] = ("valorant/best-agents-by-map", "Valorant: best agents on every map", f"The agents pros pick most on {len(st)} Valorant maps, with attack and defense round win rates.", "Open the map guides", C)
    for k, fr, ch, nom in (("wz", "warzone/armes-meta", "warzone/meta-weapons", "Warzone"), ("mw", "mw4/armes-meta", "mw4/meta-weapons", "Modern Warfare 4")):
        x = (d.get("cod") or {}).get(k) or {}
        if not x.get("top"): continue
        WP = d["cod"].get("weapons") or {}; C = ""
        for n, w in enumerate(x["top"], 1):
            B = [b for b in (WP.get(w["url"]) or {}).get("builds", []) if (b["g"] == "Warzone") == (k == "wz")]
            C += f"<h2>{n}. {e(w['n'])}</h2><p>{e(w['cls'])}" + (f" · picked by {e(w['pick'])} of players" if w.get("pick") else "") + "</p>"
            if B: C += table(["Slot", "Attachment"], [[td(a[0]), td(a[1])] for a in B[0]["att"]]) + (f"<p>Build code: <b>{e(B[0]['code'])}</b></p>" if B[0].get("code") else "")
        EN[fr] = (ch, f"{nom}: meta weapons and loadouts", f"The top {len(x['top'])} weapons in {nom} right now, with attachments and the build code to copy.", "See every loadout", C)
    if g.get("cars"):
        EN["gta-6/vehicules"] = ("gta-6/vehicles", "GTA 6: full vehicle list", f"All {len(g['cars'])} GTA 6 vehicles known so far, with maker, year and picture.", "Track my garage",
            table(["", "Vehicle", "Maker", "Year", "New?"], [[im(c.get("img"), c["n"]), td(c["n"]), td(c.get("manu")), td(c.get("make")), td("Yes" if c.get("new") else "")] for c in g["cars"]]))
        C = re.sub(r"<h2>.*?</h2>", lambda m: m[0], next(x[5] for x in P if x[0] == "gta-6/missions"))
        EN["gta-6/missions"] = ("gta-6/missions", "GTA 6: mission list, spoiler free", f"The {len(g['miss'])} GTA 6 missions listed so far, chapter by chapter, with a checklist. No summaries on this page.", "Tick my missions", C)
    if (rb.get("l") or {}).get("top"):
        T = [G[i] for i in rb["l"]["top"] if i in G]
        EN["roblox/jeux-les-plus-joues"] = ("roblox/most-played-games", "Roblox: most played games right now", f"The {len(T)} most played Roblox games with live player counts and ratings, updated every hour.", "See what is trending",
            table(["", "#", "Game", "Players", "Positive ratings"], [[im(x.get("img"), x["n"]), td(k, "n"), td(x["n"]), td(f"{x['j']:,}", "n"), td(f"{100*x['up']/max(1,x['up']+x['dn']):.0f}%", "n")] for k, x in enumerate(T, 1)]))
    if ar.get("quests"):
        L = sorted(N.items(), key=lambda z: (-len(z[1][2]), -z[1][0]))
        EN["arc-raiders/objets-a-garder"] = ("arc-raiders/items-to-keep", "ARC Raiders: items to keep for quests", f"The {len(L)} items ARC Raiders quests ask for, with the total amount you need. Do not sell or recycle them.", "Tick my quests",
            table(["", "Item", "Amount", "Quests"], [[im(z[1], n), td(n), td(z[0], "n"), td(", ".join(z[2]))] for n, z in L]))
    if (ow.get("rank") or {}).get("all"):
        L = sorted([h for h in ow["heroes"] if (A.get(h["id"]) or [None]*3)[1] is not None], key=lambda h: -A[h["id"]][1])
        EN["overwatch/meilleurs-heros"] = ("overwatch/best-heroes", "Overwatch: heroes with the highest win rate", f"Win, pick and ban rates for all {len(L)} Overwatch heroes in ranked, from Blizzard's official stats (PC, Europe).", "Filter by my rank",
            table(["", "Hero", "Role", "Win rate", "Pick rate", "Ban rate"], [[im(h["img"], h["en"]), td(h["en"]), td(h["r"].capitalize())] + [td(pt(A[h["id"]][k]), "n") for k in (1, 0, 2)] for h in L]))
    if dl.get("heroes"):
        L = sorted([h for h in dl["heroes"] if h.get("wr")], key=lambda h: -h["wr"])
        fen = lambda h: ", ".join(H[k]["en"] for k, _ in sorted(dl["ct"].get(str(h["id"]), {}).items(), key=lambda z: -z[1])[:3] if k in H)
        EN["deadlock/meilleurs-heros"] = ("deadlock/best-heroes", "Deadlock: best heroes and counters", f"Win rates for all {len(L)} Deadlock heroes and who they beat most often, based on real matches.", "Find a counter pick",
            table(["", "Hero", "Win rate", "Presence", "Strong against"], [[im(h["sm"] or h["img"], h["en"]), td(h["en"]), td(pt(h["wr"]), "n"), td(pt(h["pr"]), "n"), td(fen(h))] for h in L]))

    for fr, x in MCP.values(): EN[fr] = x

    SRC = {"brawl-stars": "Données : fichiers du jeu, Brawl Stars Wiki (CC BY-SA). Brawl Stars © Supercell. Contenu ni affilié, ni approuvé par Supercell.", "codes-gratuits": "Sources : hoyo-codes, ennead.cc. Jeux © HoYoverse.", "free-codes": "Sources: hoyo-codes, ennead.cc. Games © HoYoverse.", "hades-2": "Fiches et notes : NeonHades2 (Apache-2.0). Effets traduits par le site. Site de fans non officiel. Hades II © Supergiant Games.", "pokemon-champions": "Données : projectpokemon/champout (MIT). Usage : project-red-data, combats publics de Pokémon Showdown. Pokémon © Nintendo / Creatures / GAME FREAK / The Pokémon Company. Site de fans non officiel.", "endfield": "Données : EndfieldData. Arknights: Endfield © Hypergryph / Gryphline. Site de fans non officiel.", "wuthering-waves": "Données : encore.moe et WutheringWaves_Data. Wuthering Waves © Kuro Games. Site de fans non officiel.", "rust": "Données : rust-items-json (MIT). Rust © Facepunch Studios. ESC n’est ni affilié ni soutenu par Facepunch.", "palworld": "Données : palstudio (GPL-3.0). Palworld © Pocketpair, Inc. ESC n’est pas affilié à Pocketpair.", "dota-2": "Données : dota2.com et OpenDota. Dota 2 © Valve. ESC n’est pas affilié à Valve.", "path-of-exile-2": "Données : RePoE (licence MIT), prix : poe.ninja. Path of Exile 2 © Grinding Gear Games. ESC n’est pas affilié à Grinding Gear Games.", "teamfight-tactics": "Données : Riot Games (Data Dragon), MetaTFT. Teamfight Tactics © Riot Games. ESC n’est pas soutenu par Riot Games.", "honkai-star-rail": "Données : StarRailRes (AGPL-3.0), hoyo-codes, ennead.cc. Honkai: Star Rail © HoYoverse.", "genshin-impact": "Données : genshin-db (MIT), hoyo-codes, ennead.cc. Genshin Impact © HoYoverse.", "warframe": "Données : Warframe Community Developers (MIT). Warframe © Digital Extremes.", "monster-hunter-wilds": "Données : wilds.mhdb.io. Monster Hunter Wilds © CAPCOM.", "dead-by-daylight": "Données : dbd.tricky.lol. Dead by Daylight © Behaviour Interactive.", "helldivers-2": "Codes : k33bs/Helldivers-2-Stratagem-JSON-Generator (MIT). Helldivers 2 © Sony Interactive Entertainment, Arrowhead.", "pokemon-pocket": "Données et images : pokemon-tcg-pocket-database (MIT). Pokémon © Nintendo, Creatures, GAME FREAK, The Pokémon Company, DeNA.", "minecraft": "Données : fichiers officiels de Minecraft Java. Minecraft © Mojang.", "rob-run": "Données : robrun.info. ROB RUN © Kefir.", "fortnite": "Données : fortnite-api.com. Fortnite © Epic Games.", "valorant": "Données : valorant-api.com et vlr.gg (matchs pros). Valorant © Riot Games.",
           "cs2": "Données : fichiers du jeu suivis par SteamDatabase, images ByMykel/CSGO-API. Counter-Strike © Valve.", "warzone": "Données : codmunity.gg. Call of Duty © Activision.", "mw4": "Données : codmunity.gg. Call of Duty © Activision.",
           "gta-6": "Données et images : gta.fandom.com (CC BY-SA). Carte : <a href=\"https://gta6help.com/map/data/\">GTA6Help</a> et <a href=\"https://map.gtadb.org\">gtadb.org</a> (CC BY 4.0), <a href=\"https://jeanropke.github.io/GTAVIMap/\">GTAVIMap</a>. Grand Theft Auto © Rockstar Games.", "roblox": "Données : classements publics de Roblox. Roblox © Roblox Corporation.", "arc-raiders": "Données : <a href=\"https://metaforge.app/arc-raiders\">metaforge.app</a>. ARC Raiders © Embark Studios.",
           "overwatch": "Données : Blizzard, via OverFast API. Overwatch © Blizzard Entertainment.", "deadlock": "Données : deadlock-api.com. Deadlock © Valve."}
    JEN = f"{now.day} {'January February March April May June July August September October November December'.split()[now.month-1]} {now.year}"
    TOUT = [(ch, ti, ds, tab, bt, corps, img, "fr", EN[ch][0] if ch in EN else None) for ch, ti, ds, tab, bt, corps, img in P]
    for fr, (c, ti, ds, bt, corps) in EN.items():
        o = next(x for x in P if x[0] == fr)
        TOUT.append(("en/" + c, ti, ds, o[3], bt, corps.replace('src="../../', 'src="../../../'), o[6], "en", fr))
    for ch, ti, ds, tab, bt, corps, img, lg, jum in TOUT:
        R = "../" * (ch.count("/") + 1); img = img or U + "partage.jpg"; en = lg == "en"
        if jum and not en: jum = "en/" + jum
        alt = "".join(f'<link rel="alternate" hreflang="{a}" href="{U}{b}/">' for a, b in ((lg, ch), ("fr" if en else "en", jum), ("x-default", ch if en else jum))) if jum else ""
        lang = f' <a style="margin-left:auto" hreflang="{"fr" if en else "en"}" href="{R}{jum}/">{"Français" if en else "English"}</a>' if jum else ""
        nav = "".join(f'<a href="{R}{x[0]}/">{e(x[1])}</a>' for x in TOUT if x[0] != ch and x[7] == lg)
        src = SRC[ch.split("/")[1 if en else 0]]
        if en: src = src.replace("Données et images :", "Data and pictures:").replace("Données :", "Data:").replace("fichiers du jeu suivis par", "game files tracked by").replace(", images ByMykel", ", pictures ByMykel").replace("classements publics de Roblox", "public Roblox charts").replace(", via ", ", through ").replace(" et vlr.gg (matchs pros)", " and vlr.gg (pro matches)")
        os.makedirs(os.path.join(web, *ch.split("/")), exist_ok=True)
        open(os.path.join(web, *ch.split("/"), "index.html"), "w", encoding="utf-8").write(f"""<!DOCTYPE html>
<html lang="{lg}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(ti)} · ESC</title>
<meta name="description" content="{e(ds)}"><link rel="canonical" href="{U}{ch}/">{alt}<link rel="icon" type="image/png" href="{R}icon-192.png"><meta name="theme-color" content="#12151c">
<meta property="og:type" content="article"><meta property="og:site_name" content="ESC"><meta property="og:url" content="{U}{ch}/"><meta property="og:title" content="{e(ti)}"><meta property="og:description" content="{e(ds)}"><meta property="og:image" content="{e(img)}"><meta name="twitter:card" content="summary_large_image">
<style>{CSS}</style></head><body><header><img src="{R}icon-192.png" alt=""><a href="{R}">{"ESC, gaming guides and tools" if en else "ESC, guides et outils de jeux"}</a>{lang}</header>
<main><h1>{e(ti)}</h1><p>{e(ds)}</p><a class="b" href="{R}#{tab}">{e(bt)}</a><p class="m">{"Page updated on " + JEN + ". The full site is in French, with an English button at the top." if en else "Page mise à jour le " + jour + "."}</p>
{corps}</main><footer><h2>{"More pages" if en else "Autres pages"}</h2><nav>{nav}</nav><p class="m">{"Unofficial fan site." if en else "Site de fans non officiel."} {src}</p></footer></body></html>""")
    return [(x[0], x[1], x[3], x[7]) for x in TOUT]
