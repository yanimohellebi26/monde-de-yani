"""
Implantation des bâtiments et réseau de routes, lus dans blender/layout.json.
Partagé par terrain.py (peinture du sol), placements.py (décor, lampadaires, réapparitions)
et carte.py (carte du jeu).

Conventions : mètres, nord = −z, angles en degrés dans le sens horaire vu du dessus (0 = nord).
Pour un bâtiment, « angle » est la direction de son fond : la porte regarde à l'opposé.
"""
import json
import math
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
L = json.load(open(os.path.join(ROOT, "blender", "layout.json")))

ALLEE = 3.6  # largeur des allées entre une porte et la route


def polar(angle_deg, r):
    a = math.radians(angle_deg)
    return r * math.sin(a), -r * math.cos(a)


def coast_r(x, z):
    a = math.atan2(x, -z)
    r = L["coast"]["r"]
    for amp, freq, ph in L["coast"]["waves"]:
        r += amp * math.sin(a * freq + ph)
    return r


def batiments():
    """pour chaque bâtiment : centre, repère (u le long de la façade, v vers le fond), porte, parvis"""
    out = []
    for b in L["buildings"]:
        a = math.radians(b["angle"])
        u = (math.cos(a), math.sin(a))
        v = (math.sin(a), -math.cos(a))
        cx, cz = b["x"], b["z"]
        porte = (cx - v[0] * b["d"] / 2, cz - v[1] * b["d"] / 2)
        devant = (cx - v[0] * (b["d"] / 2 + 2.5), cz - v[1] * (b["d"] / 2 + 2.5))
        coins = [(cx + u[0] * su * b["w"] / 2 + v[0] * sv * b["d"] / 2,
                  cz + u[1] * su * b["w"] / 2 + v[1] * sv * b["d"] / 2)
                 for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        out.append({**b, "cx": cx, "cz": cz, "u": u, "v": v, "porte": porte, "devant": devant, "coins": coins})
    return out


def lisser(pts, ferme, pas=1.0):
    """Catmull-Rom centripète échantillonnée tous les ~pas mètres"""
    P = [tuple(p) for p in pts]
    if ferme:
        ctrl = [P[-1]] + P + [P[0], P[1]]
    else:
        ctrl = [P[0]] + P + [P[-1]]
    out = []
    for i in range(1, len(ctrl) - 2):
        p0, p1, p2, p3 = ctrl[i - 1], ctrl[i], ctrl[i + 1], ctrl[i + 2]
        n = max(2, int(math.dist(p1, p2) / pas))
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            z = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, z))
    out.append(P[0] if ferme else P[-1])
    return out


def plus_proche(x, z, routes):
    """point le plus proche sur l'ensemble des routes (polylignes denses)"""
    best = (1e9, None, None)
    for r in routes:
        for p in r["pts"]:
            d = (p[0] - x) ** 2 + (p[1] - z) ** 2
            if d < best[0]:
                best = (d, p, r)
    return best[1], best[2]


def routes(allees=True):
    """routes du layout lissées, puis une allée de chaque porte vers la route la plus proche"""
    out = []
    for r in L["roads"]:
        pts = r.get("pts")
        if "cote" in r:
            c = r["cote"]
            pts = []
            a = c["de"]
            while a <= c["a"] + 1e-6:
                x, z = polar(a, 70)
                pts.append(polar(a, coast_r(x, z) - c["ecart"]))
                a += c["pas"]
        out.append({"id": r["id"], "w": r["w"], "ferme": r.get("closed", False),
                    "pts": lisser(pts, r.get("closed", False)), "type": r.get("type", "route")})
    if allees:
        principales = [r for r in out if r["type"] == "route"]
        for b in batiments():
            dx, dz = b["devant"]
            cible, _ = plus_proche(dx, dz, principales)
            out.append({"id": f"allee-{b['id']}", "w": ALLEE, "ferme": False, "type": "allee", "batiment": b["id"],
                        "pts": [b["porte"], b["devant"], cible]})
    return out


def le_long(pts, ecart, decalage=0.0):
    """points tous les « ecart » mètres le long d'une polyligne, avec la direction locale"""
    out, reste = [], decalage
    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
        seg = math.hypot(bx - ax, bz - az)
        if seg < 1e-6:
            continue
        t = reste
        while t < seg:
            f = t / seg
            out.append((ax + (bx - ax) * f, az + (bz - az) * f, (bx - ax) / seg, (bz - az) / seg))
            t += ecart
        reste = t - seg
    return out
