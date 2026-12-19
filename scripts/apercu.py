"""
Plan de l'île pour régler blender/layout.json : eau, herbe, circuit, routes, ponts, bâtiments,
quadrillage tous les 10 m. Signale les bâtiments trop près de l'eau, du circuit ou d'une route.

    python3 scripts/apercu.py      # écrit concepts/plan.png
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw

import ile
import reseau

ROOT = reseau.ROOT
L = reseau.L
SIZE = ile.SIZE
N = 1024
k = N / SIZE


def vers(x, z):
    return ((x + SIZE / 2) * k, (z + SIZE / 2) * k)


def main():
    C = ile.calculer(N)
    B, G = C["B"], C["herbe"]
    sable = np.array([226, 205, 160])
    herbe = np.array([112, 176, 84])
    peu = np.array([95, 208, 196])
    fond = np.array([22, 63, 120])
    col = sable * np.ones((N, N, 1))
    col = col * (1 - G[..., None]) + herbe * G[..., None]
    w = ile.smooth(B, 0.18, 0.24)[..., None]
    t = ile.smooth(B, 0.2, 0.75)[..., None]
    col = col * (1 - w) + (peu * (1 - t) + fond * t) * w
    img = Image.fromarray(col.astype(np.uint8))
    d = ImageDraw.Draw(img)

    # quadrillage
    for v in range(-int(SIZE / 2) // 10 * 10, int(SIZE / 2) // 10 * 10 + 1, 10):
        c = (255, 255, 255) if v % 50 == 0 else (200, 200, 200)
        x0, _ = vers(v, 0)
        d.line([(x0, 0), (x0, N)], fill=c + (60,), width=1)
        _, z0 = vers(0, v)
        d.line([(0, z0), (N, z0)], fill=c, width=1)
        if v % 20 == 0:
            d.text((x0 + 2, 2), str(v), fill=(255, 255, 255))
            d.text((2, z0 + 2), str(v), fill=(255, 255, 255))

    # routes
    for r in C["routes"]:
        couleur = {"route": (70, 76, 96), "chemin": (190, 160, 110), "allee": (200, 175, 130)}[r["type"]]
        p = [vers(x, z) for x, z in r["pts"]]
        d.line(p, fill=couleur, width=max(1, int(r["w"] * k)), joint="curve")
    # circuit et vibreurs
    ci = reseau.circuit()
    p = [vers(x, z) for x, z in ci["pts"] + ci["pts"][:1]]
    d.line(p, fill=(52, 56, 70), width=int(ci["w"] * k), joint="curve")
    for i, ((x, z), (nx, nz), c) in enumerate(zip(ci["pts"], ci["norm"], ci["courb"])):
        if abs(c) > 1 / 45:
            cote = 1 if c < 0 else -1  # vibreur à l'extérieur du virage
            for s in (cote, -cote):
                ex, ez = x + nx * s * (ci["w"] / 2 + 0.5), z + nz * s * (ci["w"] / 2 + 0.5)
                px, pz = vers(ex, ez)
                rouge = (int(ci["s"][i] / 1.5) % 2) == 0
                d.ellipse((px - 2.5, pz - 2.5, px + 2.5, pz + 2.5), fill=(220, 60, 50) if rouge else (245, 245, 245))
    x, z = ci["pts"][ci["depart"]]
    nx, nz = ci["norm"][ci["depart"]]
    a, b = vers(x - nx * ci["w"] / 2, z - nz * ci["w"] / 2), vers(x + nx * ci["w"] / 2, z + nz * ci["w"] / 2)
    d.line([a, b], fill=(255, 255, 255), width=4)

    # ponts
    for pt in C["ponts"]:
        (ax, az), (bx, bz) = pt["a"], pt["b"]
        d.line([vers(ax, az), vers(bx, bz)], fill=(150, 95, 55), width=int(pt["w"] * k))

    # circuit v2 : voie des stands, emplacement de l'arrêt, garages
    st = reseau.stands()
    if st:
        d.line([vers(x, z) for x, z in st["pts"]], fill=(74, 80, 100), width=int(st["w"] * k), joint="curve")
        for q in [st["box"]] + st["garages"]:
            lo, la = (q["longueur"], q["largeur"]) if "longueur" in q else (st["garage"]["largeur"], st["garage"]["profondeur"])
            coins = [(q["x"] + q["tx"] * a * lo / 2 - q["tz"] * b * la / 2, q["z"] + q["tz"] * a * lo / 2 + q["tx"] * b * la / 2)
                     for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            d.polygon([vers(x, z) for x, z in coins], outline=(242, 207, 74) if "longueur" in q else (236, 228, 212))
    for zone in reseau.drs():
        n_ = len(ci["pts"])
        i = zone["debut"]
        while i != zone["fin"]:
            px, pz = vers(*ci["pts"][i])
            d.ellipse((px - 2, pz - 2, px + 2, pz + 2), fill=(95, 220, 240))
            i = (i + 1) % n_
    # Car-Foot : terrain, cages, entrées
    cf = L.get("carfoot")
    if cf:
        d.rectangle((*vers(cf["x"] - cf["demiX"], cf["z"] - cf["demiZ"]), *vers(cf["x"] + cf["demiX"], cf["z"] + cf["demiZ"])),
                    fill=(86, 160, 78), outline=(246, 239, 228), width=2)
        b = cf["but"]
        for s_ in (-1, 1):
            z0 = cf["z"] + s_ * cf["demiZ"]
            z1 = z0 + s_ * b["profondeur"]
            d.rectangle((*vers(cf["x"] - b["largeur"] / 2, min(z0, z1)), *vers(cf["x"] + b["largeur"] / 2, max(z0, z1))), outline=(255, 255, 255))
        for e in cf["entrees"]:
            x = cf["x"] + cf["demiX"]
            d.line([vers(x, e["z"] - e["largeur"] / 2), vers(x, e["z"] + e["largeur"] / 2)], fill=(240, 138, 60), width=4)

    # sport, place, portail
    t = L["track"]
    a_ = t["straight"] / 2
    for sx in (-1, 1):
        cx, cz = vers(t["x"] + sx * a_, t["z"])
        r = (t["r"] + t["w"] / 2) * k
        d.ellipse((cx - r, cz - r, cx + r, cz + r), outline=(200, 85, 61), width=int(t["w"] * k))
    x0, z0 = vers(t["x"] - a_, t["z"] - t["r"] - t["w"] / 2)
    x1, z1 = vers(t["x"] + a_, t["z"] + t["r"] + t["w"] / 2)
    d.rectangle((x0, z0, x1, z1), outline=(200, 85, 61), width=int(t["w"] * k))
    pl = L["pool"]
    d.rectangle((*vers(pl["x"] - pl["w"] / 2, pl["z"] - pl["d"] / 2), *vers(pl["x"] + pl["w"] / 2, pl["z"] + pl["d"] / 2)), fill=(80, 170, 230))
    P = L["place"]
    cx, cz = vers(P["x"], P["z"])
    d.rectangle((cx - P["demiX"] * k, cz - P["demiZ"] * k, cx + P["demiX"] * k, cz + P["demiZ"] * k), fill=(207, 140, 92), outline=(157, 159, 169), width=max(1, int(P["bordure"] * k)))
    for pk in L.get("paddock", {}).get("places", []):
        px, pz = vers(pk["x"], pk["z"])
        d.rectangle((px - 1.2 * k, pz - 2.4 * k, px + 1.2 * k, pz + 2.4 * k), outline=(246, 239, 228))
    po = L["portal"]
    cx, cz = vers(po["x"], po["z"])
    d.rectangle((cx - 4 * k, cz - 0.5 * k, cx + 4 * k, cz + 0.5 * k), fill=(42, 63, 122))
    sp = L["spawn"]
    cx, cz = vers(sp["x"], sp["z"])
    d.ellipse((cx - 5, cz - 5, cx + 5, cz + 5), fill=(255, 210, 60))

    # bâtiments
    for b in reseau.batiments():
        d.polygon([vers(x, z) for x, z in b["coins"]], fill=(236, 228, 212), outline=(60, 60, 60))
        px, pz = vers(*b["porte"])
        d.ellipse((px - 4, pz - 4, px + 4, pz + 4), fill=(230, 60, 60))
        cx, cz = vers(b["cx"], b["cz"])
        d.text((cx - 14, cz - 5), b["id"], fill=(20, 20, 20))

    img.save(os.path.join(ROOT, "concepts", "plan.png"))
    verifier(C, ci)


def verifier(C, ci):
    terre, dd = C["terre"], C["d"]
    bats = reseau.batiments()
    for b in bats:
        cx, cz, u, v = b["cx"], b["cz"], b["u"], b["v"]
        pire = 1e9
        for su in np.linspace(-1, 1, 7):
            for sv in np.linspace(-1, 1.6, 9):  # jusqu'au parvis
                x = cx + u[0] * su * b["w"] / 2 - v[0] * sv * b["d"] / 2
                z = cz + u[1] * su * b["w"] / 2 - v[1] * sv * b["d"] / 2
                pire = min(pire, -ile.echantillon(dd, x, z))
        if pire < C["plage"].max() + 1:
            print(f"! {b['id']} à {pire:.1f} m de l'eau")
        dc = min(math.hypot(x - cx, z - cz) for x, z in ci["pts"]) - max(b["w"], b["d"]) / 2 - ci["w"] / 2
        if dc < 3:
            print(f"! {b['id']} à {dc:.1f} m du circuit")
        for r in C["routes"]:
            if r["type"] == "allee":
                continue
            for x, z in r["pts"]:
                lu = (x - cx) * u[0] + (z - cz) * u[1]
                lv = (x - cx) * v[0] + (z - cz) * v[1]
                if abs(lu) < b["w"] / 2 + r["w"] / 2 + 0.5 and abs(lv) < b["d"] / 2 + r["w"] / 2 + 0.5:
                    print(f"! la route {r['id']} traverse {b['id']}")
                    break
    for i, a in enumerate(bats):
        for b in bats[i + 1:]:
            e = math.hypot(a["cx"] - b["cx"], a["cz"] - b["cz"]) - (max(a["w"], a["d"]) + max(b["w"], b["d"])) / 2
            if e < 4:
                print(f"! {a['id']} et {b['id']} trop proches ({e:.1f} m)")
    # le circuit doit rester sur terre
    mouille = sum(1 for x, z in ci["pts"] if not ile.echantillon(terre, x, z))
    if mouille:
        print(f"! {mouille} points du circuit dans l'eau")
    print(f"circuit {ci['longueur']:.0f} m, {len(C['ponts'])} ponts :",
          ", ".join(f"{p['route']} {p['longueur']:.0f} m" for p in C["ponts"]))


if __name__ == "__main__":
    main()
