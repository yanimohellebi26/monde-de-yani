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
    """routes du layout lissées, puis une allée de chaque porte vers la route goudronnée la plus proche"""
    out = []
    for r in L["roads"]:
        out.append({"id": r["id"], "w": r["w"], "ferme": r.get("closed", False),
                    "pts": lisser(r["pts"], r.get("closed", False)), "type": r.get("type", "route")})
    if allees:
        principales = [r for r in out if r["type"] == "route"]
        for b in batiments():
            dx, dz = b["devant"]
            cible, _ = plus_proche(dx, dz, principales)
            out.append({"id": f"allee-{b['id']}", "w": ALLEE, "ferme": False, "type": "allee", "batiment": b["id"],
                        "pts": [b["porte"], b["devant"], cible]})
    return out


def circuit(pas=1.0):
    """la boucle du circuit : points lissés, abscisse curviligne, normales (vers la droite du sens de course)
    et courbure signée (positive = virage à droite)"""
    C = L["circuit"]
    pts = lisser(C["pts"], True, pas)[:-1]
    n = len(pts)
    s, tang, norm, courb = [0.0], [], [], []
    for i in range(n):
        ax, az = pts[i - 1]
        bx, bz = pts[(i + 1) % n]
        l = math.hypot(bx - ax, bz - az) or 1
        tang.append(((bx - ax) / l, (bz - az) / l))
    for i in range(n):
        tx, tz = tang[i]
        norm.append((-tz, tx))  # droite du pilote (x vers l'est, z vers le sud)
        if i:
            s.append(s[-1] + math.dist(pts[i - 1], pts[i]))
    longueur = s[-1] + math.dist(pts[-1], pts[0])
    for i in range(n):
        t0, t1 = tang[i - 1], tang[(i + 1) % n]
        cross = t0[0] * t1[1] - t0[1] * t1[0]
        ds = math.dist(pts[i - 1], pts[(i + 1) % n]) or 1
        courb.append(cross / ds)
    # le départ : le point lissé le plus proche du point de contrôle désigné
    dx, dz = C["pts"][C["depart"]]
    i0 = min(range(n), key=lambda i: (pts[i][0] - dx) ** 2 + (pts[i][1] - dz) ** 2)
    return {"pts": pts, "s": s, "tang": tang, "norm": norm, "courb": courb, "w": C["w"], "longueur": longueur, "depart": i0}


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
