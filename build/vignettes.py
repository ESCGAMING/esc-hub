# Vignettes : certaines sources n'ont que des images énormes (Valorant 500 Ko à 3 Mo, boutique Fortnite 1 Mo).
# Ce script les télécharge une seule fois, les réduit en webp et les garde dans cache/vig. build.py --web sert la version légère ;
# une image pas encore réduite garde simplement son adresse d'origine.
import concurrent.futures as cf, hashlib, io, json, os, re, subprocess, sys, time

B = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(B, "cache"); V = os.path.join(C, "vig"); BUDGET = 260  # secondes au plus par passage
cle = lambda u: hashlib.sha1(u.encode()).hexdigest()[:16]
IMG = re.compile(r'https://(?:media\.valorant-api\.com/(?:agents|maps|weapons|weaponskins|weaponskinchromas|gear)/|d15f34w2p8l1cc\.cloudfront\.net/overwatch/|blz-contentstack-images\.akamaized\.net/|overfast-api\.tekrop\.fr/static/|static\.metaforge\.app/arc-raiders/|unhbvkszwhczbjxgetgk\.supabase\.co/|fortnite-api\.com/images/cosmetics/br/newdisplayassets/|fortnite-api\.com/images/vbuck)[^"\\\s]+')

def cote(u):  # plus grand côté gardé, assez large pour un écran de téléphone net
    if "/splash" in u: return 1400
    if "/fullportrait" in u: return 1000
    if re.search(r"/maps/[^/]+/displayicon", u): return 1024
    if "listviewicon" in u or "/static/maps/" in u or "960_" in u: return 720
    if "newdisplayassets" in u: return 512
    if "vbuck" in u: return 64
    return 384

def adresses():
    U = []
    for f in ("jeux_va.json", "jeux_vas.json", "jeux_ow.json", "jeux_ar.json", "fortnite.json"):
        try: t = open(os.path.join(C, f), encoding="utf-8").read()
        except OSError: continue
        U += IMG.findall(t.replace("\\/", "/"))
    return list(dict.fromkeys(U))

def table():
    """adresse d'origine -> fichier réduit, pour build.py"""
    return {u: cle(u) + ".webp" for u in adresses() if os.path.exists(os.path.join(V, cle(u) + ".webp"))}

def main():
    from PIL import Image
    os.makedirs(V, exist_ok=True); fin = time.time() + BUDGET; U = adresses(); K = {cle(u) for u in U}
    def un(u):
        p = os.path.join(V, cle(u))
        if os.path.exists(p + ".webp") or os.path.exists(p + ".non"): return 0
        if time.time() > fin: return 3
        try:
            b = subprocess.run(["curl", "-4", "-sfL", "-m", "30", "-A", "Mozilla/5.0", u], capture_output=True, timeout=40).stdout
            im = Image.open(io.BytesIO(b)); im.load(); im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB"); n = cote(u); im.thumbnail((n, n), Image.LANCZOS)
            o = io.BytesIO(); im.save(o, "WEBP", quality=82, method=4)
            if o.tell() > len(b) * .7: open(p + ".non", "w").close(); return 2  # déjà légère : l'originale suffit
            open(p + ".tmp", "wb").write(o.getvalue()); os.replace(p + ".tmp", p + ".webp"); return 1
        except Exception: return 4
    # carte Fortnite : même adresse à chaque saison, donc refaite toutes les 6 heures ; une grande et une petite pour l'accueil
    try:
        q = os.path.join(V, "carte.webp")
        if not os.path.exists(q) or time.time() - os.path.getmtime(q) > 6 * 3600:
            im = Image.open(io.BytesIO(subprocess.run(["curl", "-4", "-sfL", "-m", "40", "https://fortnite-api.com/images/map.png"], capture_output=True, timeout=50).stdout)).convert("RGB")
            im.resize((512, 512), Image.LANCZOS).save(os.path.join(V, "carte_mini.webp"), "WEBP", quality=80); im.thumbnail((2048, 2048), Image.LANCZOS); im.save(q, "WEBP", quality=84)
    except Exception as e: print("carte :", repr(e)[:100])
    with cf.ThreadPoolExecutor(8) as ex: R = list(ex.map(un, U))
    for f in os.listdir(V):  # images qui ne servent plus depuis 15 jours
        q = os.path.join(V, f)
        if f.startswith("carte"): continue
        if f.split(".")[0] in K: os.utime(q)
        elif time.time() - os.path.getmtime(q) > 15 * 86400: os.remove(q)
    print(f"vignettes : {R.count(1)} faites, {R.count(0)} déjà là, {R.count(2)} assez légères, {R.count(3)} plus tard, {R.count(4)} échecs, {sum(os.path.getsize(os.path.join(V, f)) for f in os.listdir(V)) // 1024} Ko")

if __name__ == "__main__":
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    main()
