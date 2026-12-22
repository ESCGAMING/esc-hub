# Icônes d'inventaire Minecraft, dessinées à partir des modèles et textures officiels du jeu (fichier client de Mojang).
import io, json, math, os, zipfile
from PIL import Image

T = 48   # taille d'une icône
class Rendu:
    def __init__(s, jar):
        s.z = zipfile.ZipFile(jar); s.N = set(s.z.namelist()); s.tex = {}; s.special = {}
    def j(s, p):
        p = "assets/minecraft/" + p + ".json"
        return json.loads(s.z.read(p)) if p in s.N else None
    def image(s, t):
        t = t.replace("minecraft:", "")
        if t not in s.tex:
            p = f"assets/minecraft/textures/{t}.png"
            i = Image.open(io.BytesIO(s.z.read(p))).convert("RGBA") if p in s.N else None
            if i and i.height > i.width and i.height % i.width == 0 and not t.startswith("entity/"): i = i.crop((0, 0, i.width, i.width))  # animation : 1re image
            s.tex[t] = i
        return s.tex[t]
    def modele(s, m):
        # remonte les parents : textures, éléments, vue « gui »
        o = {"textures": {}, "elements": None, "gui": None, "plat": False}; k = 0
        while m and k < 12:
            m = m.replace("minecraft:", ""); k += 1
            if m in ("item/generated", "builtin/generated"): o["plat"] = True
            d = s.j("models/" + m)
            if not d: break
            for a, b in (d.get("textures") or {}).items(): o["textures"].setdefault(a, b)
            if o["elements"] is None and d.get("elements"): o["elements"] = d["elements"]
            if o["gui"] is None and (d.get("display") or {}).get("gui"): o["gui"] = d["display"]["gui"]
            m = d.get("parent")
        return o
    def texture(s, o, r):
        k = 0
        while isinstance(r, str) and r.startswith("#") and k < 9: r = o["textures"].get(r[1:]); k += 1
        if isinstance(r, dict): r = r.get("sprite")
        return s.image(r) if r else None
    def teinte(s, t):
        if not t: return None
        v = t.get("value", t.get("default")); y = t.get("type", "").split(":")[-1]
        if y == "grass" or y == "foliage": return (124, 189, 107)
        if y == "constant" or v is not None:
            if isinstance(v, list): return tuple(int(255 * x) for x in v[:3])
            if isinstance(v, int): return ((v >> 16) & 255, (v >> 8) & 255, v & 255)
        return None
    @staticmethod
    def colore(i, c, l=1.0):
        r, g, b, a = i.split(); c = c or (255, 255, 255)
        f = lambda ch, k: ch.point(lambda v, k=k: min(255, int(v * k * l / 255)))
        return Image.merge("RGBA", (f(r, c[0]), f(g, c[1]), f(b, c[2]), a))
    def plat(s, o, tn):
        im = None
        for n in range(6):
            r = o["textures"].get(f"layer{n}")
            if r is None: break
            i = s.texture(o, r)
            if i is None: continue
            c = s.teinte(tn[n]) if n < len(tn) else None
            if c: i = s.colore(i, c)
            i = i.resize((T, T), Image.NEAREST); im = i if im is None else Image.alpha_composite(im, i)
        return im
    def bloc(s, o, tn, elements=None, gui=None):
        g = gui or o["gui"] or {"rotation": [30, 225, 0], "scale": [.625] * 3}; rx, ry, rz = [math.radians(a) for a in g.get("rotation", [0, 0, 0])]; sc = g.get("scale", [1, 1, 1]); tr = g.get("translation", [0, 0, 0]); Q = 4; W = T * Q
        def rot(p, k, a):
            x, y, z = p; c, n = math.cos(a), math.sin(a)
            return (x, y * c - z * n, y * n + z * c) if k == 0 else (x * c + z * n, y, -x * n + z * c) if k == 1 else (x * c - y * n, x * n + y * c, z)
        vue = lambda p: rot(rot(rot(p, 2, rz), 1, ry), 0, rx)
        F = []
        for e in elements or o["elements"] or []:
            a, b = e["from"], e["to"]; er = e.get("rotation")
            def pt(p):
                if er and "angle" in er:
                    q = er["origin"]; k = "xyz".index(er["axis"]); v = rot([p[i] - q[i] for i in range(3)], k, math.radians(er["angle"]))
                    if er.get("rescale"): f = 1 / math.cos(math.radians(er["angle"])); v = [v[i] * (1 if i == k else f) for i in range(3)]
                    p = [v[i] + q[i] for i in range(3)]
                x, y, z = vue([(p[i] - 8) * sc[i] for i in range(3)])
                return ((x + tr[0]) / 16 + .5) * W, (.5 - (y + tr[1]) / 16) * W, z
            x0, y0, z0 = a; x1, y1, z1 = b
            # coins : haut-gauche, haut-droite, bas-gauche de la texture
            C = {"up": ((x0, y1, z0), (x1, y1, z0), (x0, y1, z1), (x0, z0, x1, z1)), "down": ((x0, y0, z1), (x1, y0, z1), (x0, y0, z0), (x0, 16 - z1, x1, 16 - z0)),
                 "north": ((x1, y1, z0), (x0, y1, z0), (x1, y0, z0), (16 - x1, 16 - y1, 16 - x0, 16 - y0)), "south": ((x0, y1, z1), (x1, y1, z1), (x0, y0, z1), (x0, 16 - y1, x1, 16 - y0)),
                 "west": ((x0, y1, z0), (x0, y1, z1), (x0, y0, z0), (z0, 16 - y1, z1, 16 - y0)), "east": ((x1, y1, z1), (x1, y1, z0), (x1, y0, z1), (16 - z1, 16 - y1, 16 - z0, 16 - y0))}
            for f, d in (e.get("faces") or {}).items():
                A, B, D, uv = C[f]; uv = d.get("uv", uv); i = d["img"] if "img" in d else s.texture(o, d.get("texture"))
                if i is None: continue
                A, B, D = pt(A), pt(B), pt(D); det = (B[0] - A[0]) * (D[1] - A[1]) - (B[1] - A[1]) * (D[0] - A[0])
                if det <= .5: continue  # face cachée ou vue par la tranche
                k = i.width / 16 if "img" not in d else 1; ky = i.height / 16 if "img" not in d else 1; u0, v0, u1, v1 = uv
                c = i.crop((round(min(u0, u1) * k), round(min(v0, v1) * ky), max(round(max(u0, u1) * k), round(min(u0, u1) * k) + 1), max(round(max(v0, v1) * ky), round(min(v0, v1) * ky) + 1)))
                if u1 < u0: c = c.transpose(Image.FLIP_LEFT_RIGHT)
                if v1 < v0: c = c.transpose(Image.FLIP_TOP_BOTTOM)
                for _ in range((d.get("rotation", 0) // 90) % 4): c = c.transpose(Image.ROTATE_270)
                n = d.get("tintindex", -1); col = s.teinte(tn[n]) if 0 <= n < len(tn) else None
                l = {"up": 1, "down": .5, "north": .8, "south": .8, "west": .6, "east": .6}[f] if e.get("shade", True) else 1
                F.append((A[2] + ((B[2] - A[2]) + (D[2] - A[2])) / 2, A, B, D, s.colore(c, col, l), det))
        if not F: return None
        im = Image.new("RGBA", (W, W))
        for _, A, B, D, c, det in sorted(F, key=lambda f: f[0]):
            ux, uy, vx, vy = B[0] - A[0], B[1] - A[1], D[0] - A[0], D[1] - A[1]; w, h = c.size
            m = (vy * w / det, -vx * w / det, (-A[0] * vy + A[1] * vx) * w / det, -uy * h / det, ux * h / det, (A[0] * uy - A[1] * ux) * h / det)
            im = Image.alpha_composite(im, c.transform((W, W), Image.AFFINE, m, Image.NEAREST))
        return im.resize((T, T), Image.LANCZOS)
    # modèles dessinés par le code du jeu : boîtes découpées dans une texture « entity »
    def boite(s, img, u, v, a, b, q=1):
        w, h, d = [b[i] - a[i] for i in range(3)]; k = img.width / 64
        f = lambda x, y, x2, y2: {"img": img, "uv": [x * k, y * k, x2 * k, y2 * k]}
        return {"from": a, "to": b, "faces": {"up": f(u + d, v, u + d + w, v + d), "west": f(u, v + d, u + d, v + d + h), "north": f(u + d, v + d, u + d + w, v + d + h), "east": f(u + d + w, v + d, u + 2 * d + w, v + d + h), "south": f(u + 2 * d + w, v + d, u + 2 * d + 2 * w, v + d + h)}}
    def choix(s, m):
        # suit les conditions du modèle jusqu'au cas normal
        while m:
            y = m["type"].split(":")[-1]
            if y in ("model", "special"): return m
            if y == "composite": m = m["models"][0]
            elif y == "condition": m = m["on_false"]
            elif y == "select": m = next((c["model"] for c in m["cases"] if c.get("when") == "gui" or "gui" in (c.get("when") or [])), m.get("fallback") or m["cases"][0]["model"])
            elif y == "range_dispatch": m = m.get("fallback") or m["entries"][0]["model"]
            else: return None
    def icone(s, id):
        d = s.j("items/" + id)
        m = s.choix(d["model"]) if d else None
        if not m: return None
        if m["type"].endswith("special"):
            r = s.speciale(id, m)
            if r is None: s.special[id] = m
            return r
        o = s.modele(m["model"]); tn = m.get("tints") or []
        if o["textures"].get("layer0") is not None and not o["elements"]: return s.plat(o, tn)
        return s.bloc(o, tn)
    def speciale(s, id, m):
        x = m["model"]; y = x["type"].split(":")[-1]; o = s.modele(m.get("base", "")); t = str(x.get("texture", "")).replace("minecraft:", "")
        if y == "chest":
            i = s.image("entity/chest/" + t) or s.image("entity/chest/normal")
            # textures de coffre rangées tête en bas
            i2 = i.copy(); k = i.width // 64
            def f(u, v, w, h): return {"img": i.crop((u * k, v * k, (u + w) * k, (v + h) * k)).transpose(Image.FLIP_TOP_BOTTOM), "uv": [0, 0, w * k, h * k]}
            E = [{"from": [1, 0, 1], "to": [15, 10, 15], "faces": {"north": f(14, 33, 14, 10), "west": f(0, 33, 14, 10), "east": f(28, 33, 14, 10), "south": f(42, 33, 14, 10)}},
                 {"from": [1, 9, 1], "to": [15, 14, 15], "faces": {"up": f(28, 0, 14, 14), "north": f(14, 14, 14, 5), "west": f(0, 14, 14, 5), "east": f(28, 14, 14, 5), "south": f(42, 14, 14, 5)}},
                 {"from": [7, 7, 0], "to": [9, 11, 1], "faces": {"up": f(1, 0, 2, 1), "north": f(1, 1, 2, 4), "west": f(0, 1, 1, 4), "east": f(3, 1, 1, 4)}}]
            return s.bloc(o, [], E, {"rotation": [30, 225, 0], "scale": [.625] * 3})
        if y == "shulker_box":
            i = s.image("entity/shulker/" + t) or s.image("entity/shulker/shulker")
            E = [s.boite(i, 0, 28, [0, 0, 0], [16, 8, 16]), s.boite(i, 0, 0, [0, 4, 0], [16, 16, 16])]
            return s.bloc(o, [], E, {"rotation": [30, 45, 0], "scale": [.625] * 3})
        TETE = {"skeleton_skull": "skeleton/skeleton", "wither_skeleton_skull": "skeleton/wither_skeleton", "zombie_head": "zombie/zombie", "creeper_head": "creeper/creeper", "player_head": "player/wide/steve", "piglin_head": "piglin/piglin"}
        if id in TETE and s.image("entity/" + TETE[id]):
            i = s.image("entity/" + TETE[id]); w = 5 if id == "piglin_head" else 4
            return s.bloc(o, [], [s.boite(i, 0, 0, [8 - w, 4, 4], [8 + w, 12, 12])], {"rotation": [30, 225, 0], "scale": [1.05] * 3})
        if y == "shield":
            i = next((s.image(t) for t in ("entity/shield/shield_base_nopattern", "entity/shield_base_nopattern", "entity/shield/base_nopattern") if s.image(t)), None)
            if i: return s.bloc(o, [], [s.boite(i, 0, 0, [2, -3, 8], [14, 19, 9])], {"rotation": [15, 25, 0], "scale": [.66] * 3})
        return None

def tout(jar, ids, dossier):
    r = Rendu(jar); os.makedirs(dossier, exist_ok=True); ok, non = [], []
    for id in ids:
        try: i = r.icone(id)
        except Exception as e: i = None; r.special[id] = repr(e)[:90]
        if i is None or not i.getbbox(): non.append(id); continue
        i.save(os.path.join(dossier, id + ".png"), optimize=True); ok.append(id)
    return ok, non, r
