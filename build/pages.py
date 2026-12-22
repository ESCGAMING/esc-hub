# Pages légères de la version en ligne (une par sujet) : Google peut les lire et chacune a son aperçu quand on partage le lien.
# Appelé par build.py --web. Les données sont celles du site, rien n'est ajouté.
import datetime, html, os, re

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

    SRC = {"rob-run": "Données : robrun.info. ROB RUN © Kefir.", "fortnite": "Données : fortnite-api.com. Fortnite © Epic Games.", "valorant": "Données : valorant-api.com et vlr.gg (matchs pros). Valorant © Riot Games.",
           "cs2": "Données : fichiers du jeu suivis par SteamDatabase, images ByMykel/CSGO-API. Counter-Strike © Valve.", "warzone": "Données : codmunity.gg. Call of Duty © Activision.", "mw4": "Données : codmunity.gg. Call of Duty © Activision."}
    for ch, ti, ds, tab, bt, corps, img in P:
        R = "../" * (ch.count("/") + 1); img = img or U + "partage.jpg"
        nav = "".join(f'<a href="{R}{c}/">{e(t2)}</a>' for c, t2, *_ in P if c != ch)
        os.makedirs(os.path.join(web, *ch.split("/")), exist_ok=True)
        open(os.path.join(web, *ch.split("/"), "index.html"), "w", encoding="utf-8").write(f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(ti)} · ESC</title>
<meta name="description" content="{e(ds)}"><link rel="canonical" href="{U}{ch}/"><link rel="icon" type="image/png" href="{R}icon-192.png"><meta name="theme-color" content="#12151c">
<meta property="og:type" content="article"><meta property="og:site_name" content="ESC"><meta property="og:url" content="{U}{ch}/"><meta property="og:title" content="{e(ti)}"><meta property="og:description" content="{e(ds)}"><meta property="og:image" content="{e(img)}"><meta name="twitter:card" content="summary_large_image">
<style>{CSS}</style></head><body><header><img src="{R}icon-192.png" alt=""><a href="{R}">ESC, guides et outils de jeux</a></header>
<main><h1>{e(ti)}</h1><p>{e(ds)}</p><a class="b" href="{R}#{tab}">{e(bt)}</a><p class="m">Page mise à jour le {jour}.</p>
{corps}</main><footer><h2>Autres pages</h2><nav>{nav}</nav><p class="m">Site de fans non officiel. {SRC[ch.split('/')[0]]}</p></footer></body></html>""")
    return [(ch, ti) for ch, ti, *_ in P]
