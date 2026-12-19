"""
Les trois voitures garées à côté du 4×4 (plan directeur, page 5) : monoplace F1, coupé drift, buggy IA.

    blender -b --factory-startup --python blender/voitures.py

Écrit static/yani/voiture-f1.glb, voiture-coupe.glb, voiture-buggy.glb (et palette.png).
Même format que le 4×4 (blender/voiture.py, lu par sources/Game/World/VisualVehicle.js) :
  chassis           origine = corps physique ; l'avant est +x (jeu) ; roues à x ±0,9, z ±0,75
    body            carrosserie (couleurs de la palette, pas de peinture du jeu)
    headlights      phares
    stopLights / backLights / blinkerLeft / blinkerRight
    lidar           (buggy) dôme qui tourne (sources/yani/Garage.js), origine au centre du dôme
  wheelContainer    modèle de roue copié quatre fois
    wheelCylinder ─ wheel

Repère Blender : x = avant, y = gauche, z = haut. Au repos sur un sol plat, le centre des roues est à
z = −0,686 et le sol à z = −1,086 (mesuré en jeu sur le 4×4 : mêmes ressorts, même rayon de roue 0,4).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from formes import lisser, tuyau  # noqa: E402
from lib import ROOT, box, colorize, cyl, empty, export, glow, merge, new_object, reset, sphere, torus, tris, write_palette  # noqa: E402

ROUE_Z = -0.686
SOL = -1.086
ROUES = [(sx * 0.9, sy * 0.75) for sx in (1, -1) for sy in (1, -1)]


def loft(nom, sections, col, chanfrein=0.06, yc=0.0):
    """volume tendu entre des sections rectangulaires chanfreinées en haut :
    sections = [(x, demi-largeur, z bas, z haut)] de l'avant vers l'arrière"""
    bm = bmesh.new()
    anneaux = []
    for x, w, zb, zt in sections:
        c = min(chanfrein, w * 0.45, (zt - zb) * 0.45)
        pts = [(-w, zb), (w, zb), (w, zt - c), (w - c, zt), (-(w - c), zt), (-w, zt - c)]
        anneaux.append([bm.verts.new((x, yc + y, z)) for y, z in pts])
    n = len(anneaux[0])
    for a, b in zip(anneaux, anneaux[1:]):
        for k in range(n):
            j = (k + 1) % n
            bm.faces.new((a[k], a[j], b[j], b[k]))
    bm.faces.new(anneaux[0])
    bm.faces.new(anneaux[-1][::-1])
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_object(nom, bm)
    colorize(ob, col)
    return ob


def appliquer(ob):
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    ob.select_set(False)


def passages(ob, r=0.5, col="nacre"):
    """creuse les passages de roue sur les flancs seulement (un cylindre court par roue)"""
    for x, y in ROUES:
        cut = cyl("arche", r, 0.6, (x, y * 1.15, ROUE_Z), col, axis="Y", verts=24)
        m = ob.modifiers.new("arche", "BOOLEAN")
        m.operation = "DIFFERENCE"
        m.solver = "EXACT"
        m.object = cut
        appliquer(ob)
        bpy.data.objects.remove(cut)
    return ob


def feux(avant, arriere, cligno, phares=True):
    """phares, feux stop / arrière, clignotants (gauche = +y) ; positions (x, |y|, z) et tailles (dx, dy, dz)"""
    out = []
    if phares:
        (x, y, z), (dx, dy, dz) = avant
        ph = merge("headlights", [glow("phare", (dx, dy, dz), (x, s * y, z), "emissiveWhiteRadialGradient") for s in (-1, 1)])
        out.append(ph)
    (x, y, z), (dx, dy, dz) = arriere
    out.append(merge("stopLights", [glow("stop", (dx, dy, dz), (x - 0.005, s * y, z), "emissiveRedRadialGradient") for s in (-1, 1)]))
    out.append(merge("backLights", [glow("feu", (dx * 0.9, dy * 0.95, dz * 0.95), (x, s * y, z), "redGradient") for s in (-1, 1)]))
    (x, y, z), (dx, dy, dz), xr = cligno
    out.append(merge("blinkerLeft", [glow("cligno", (dx, dy, dz), (xx, y, z), "emissiveOrangeRadialGradient") for xx in (x, xr)]))
    out.append(merge("blinkerRight", [glow("cligno", (dx, dy, dz), (xx, -y, z), "emissiveOrangeRadialGradient") for xx in (x, xr)]))
    return out


def roue(pneu_r, largeur, jante, jante_col, extra=()):
    """roue symétrique (le moteur la clone et la retourne à gauche)"""
    container = empty("wheelContainer", (0, 0, 0))
    cylinder = empty("wheelCylinder", (0, 0, 0), parent=container)
    parts = [cyl("pneu", pneu_r, largeur, (0, 0, 0), "pneu", axis="Y", verts=24, bevel=min(0.07, largeur * 0.22), seg=2),
             cyl("jante", jante, largeur + 0.02, (0, 0, 0), jante_col, axis="Y", verts=16, bevel=0.015, seg=1)]
    parts += list(extra)
    w = merge("wheel", parts)
    lisser(w, 40)
    w.parent = cylinder
    return container


def assembler(nom, body_parts, lumieres, roue_container, extra_roots=(), extra_children=()):
    chassis = empty("chassis")
    body = merge("body", body_parts)
    lisser(body, 35)
    for o in [body, *lumieres, *extra_children]:
        o.parent = chassis
    bpy.context.view_layer.update()
    total = sum(tris(o) for o in bpy.data.objects if o.type == "MESH")
    print(nom, total, "triangles")
    export(os.path.join(ROOT, "static", "yani", f"voiture-{nom}.glb"), [chassis, roue_container, *extra_roots])


# ---------------------------------------------------------------- monoplace F1 (cobalt, blanc, or ; halo ; slicks)

def f1():
    reset()
    p = []
    z0 = -0.97  # dessous de la coque, 12 cm au-dessus du sol
    # coque : nez fin, cockpit, capot moteur avec prise d'air haute, queue
    p.append(loft("coque", [(1.78, 0.08, z0 + 0.05, z0 + 0.13), (1.35, 0.14, z0 + 0.02, z0 + 0.24), (0.92, 0.2, z0, z0 + 0.32),
                             (0.48, 0.24, z0, z0 + 0.38), (0.0, 0.25, z0, z0 + 0.38), (-0.22, 0.24, z0, z0 + 0.56),
                             (-0.6, 0.22, z0, z0 + 0.48), (-1.15, 0.15, z0, z0 + 0.28), (-1.48, 0.1, z0 + 0.02, z0 + 0.18)], "cobalt", 0.07))
    # pontons latéraux blancs, entre les roues
    p.append(loft("pontons", [(0.42, 0.28, z0, z0 + 0.12), (0.28, 0.5, z0, z0 + 0.27), (-0.18, 0.5, z0, z0 + 0.26), (-0.58, 0.3, z0, z0 + 0.15)], "nacre", 0.08))
    # fond plat et lame
    p.append(box("fond", (2.6, 0.95, 0.04), (0.05, 0, z0 - 0.01), "carbone"))
    # liserés or le long du capot et des pontons
    p.append(loft("lisere", [(1.3, 0.03, z0 + 0.23, z0 + 0.255), (0.6, 0.03, z0 + 0.35, z0 + 0.39)], "or", 0.0))
    p.append(loft("dosOr", [(-0.25, 0.05, z0 + 0.53, z0 + 0.575), (-0.6, 0.05, z0 + 0.46, z0 + 0.495), (-1.15, 0.04, z0 + 0.26, z0 + 0.295)], "or", 0.0))
    for s in (-1, 1):
        p.append(loft("bandePonton", [(0.25, 0.035, z0 + 0.265, z0 + 0.28), (-0.15, 0.035, z0 + 0.255, z0 + 0.27)], "or", 0.0, yc=s * 0.36))
        # flancs du capot en blanc (la livrée bleu-blanc du concept)
        p.append(loft("flanc", [(-0.1, 0.012, z0 + 0.3, z0 + 0.46), (-0.9, 0.012, z0 + 0.15, z0 + 0.34)], "nacre", 0.0, yc=s * 0.23))
    # cockpit, pilote (casque jaune et visière sombre), halo
    p.append(box("baquet", (0.42, 0.34, 0.05), (0.2, 0, z0 + 0.37), "carbone"))
    p.append(sphere("casque", 0.12, (0.08, 0, z0 + 0.46), "jaune", subdiv=2))
    p.append(box("visiere", (0.06, 0.18, 0.05), (0.18, 0, z0 + 0.47), "noir", bevel=0.015))
    p.append(box("bandeCasque", (0.2, 0.245, 0.03), (0.07, 0, z0 + 0.5), "cobalt", bevel=0.01))
    halo = [(-0.08, 0.22, z0 + 0.38), (0.02, 0.21, z0 + 0.53), (0.24, 0.16, z0 + 0.56), (0.34, 0, z0 + 0.56), (0.24, -0.16, z0 + 0.56),
            (0.02, -0.21, z0 + 0.53), (-0.08, -0.22, z0 + 0.38)]
    p.append(tuyau("halo", halo, 0.025, "carbone", seg=6))
    p.append(tuyau("pyloneHalo", [(0.34, 0, z0 + 0.56), (0.46, 0, z0 + 0.38)], 0.025, "carbone", seg=6))
    # caméra de toit et rétroviseurs
    p.append(box("camera", (0.12, 0.05, 0.05), (-0.2, 0, z0 + 0.6), "noir"))
    for s in (-1, 1):
        p.append(box("retro", (0.05, 0.12, 0.05), (0.5, s * 0.33, z0 + 0.43), "cobalt", bevel=0.01))
        p.append(tuyau("brasRetro", [(0.5, s * 0.22, z0 + 0.36), (0.5, s * 0.3, z0 + 0.42)], 0.01, "carbone", seg=4))
    # aileron avant : plan principal, volets blancs à bord or, dérives
    p.append(box("ailAv", (0.36, 1.66, 0.03), (1.7, 0, z0 + 0.05), "cobalt", bevel=0.01))
    p.append(box("voletAv", (0.2, 1.5, 0.025), (1.62, 0, z0 + 0.1), "nacre", rot=(0, -0.28, 0)))
    p.append(box("bordAv", (0.05, 1.5, 0.028), (1.53, 0, z0 + 0.135), "or", rot=(0, -0.28, 0)))
    for s in (-1, 1):
        p.append(box("deriveAv", (0.42, 0.03, 0.15), (1.68, s * 0.83, z0 + 0.1), "cobalt", bevel=0.01))
    # aileron arrière : deux plans, dérives, pylône ; diffuseur
    for s in (-1, 1):
        p.append(box("deriveAr", (0.46, 0.03, 0.5), (-1.52, s * 0.48, z0 + 0.4), "cobalt", bevel=0.01))
        p.append(box("ouie", (0.2, 0.032, 0.03), (-1.52, s * 0.48, z0 + 0.5), "or"))
    p.append(box("ailAr", (0.3, 0.98, 0.04), (-1.52, 0, z0 + 0.58), "nacre", bevel=0.008))
    p.append(box("ailAr2", (0.18, 0.98, 0.035), (-1.44, 0, z0 + 0.66), "cobalt", bevel=0.008, rot=(0, 0.25, 0)))
    p.append(box("bordAr", (0.04, 0.98, 0.036), (-1.37, 0, z0 + 0.585), "or"))
    p.append(box("pylone", (0.12, 0.04, 0.38), (-1.46, 0, z0 + 0.4), "carbone"))
    p.append(box("diffuseur", (0.3, 0.8, 0.12), (-1.42, 0, z0 + 0.04), "carbone", rot=(0, 0.25, 0)))
    # bras de suspension vers les moyeux
    for x in (0.9, -0.9):
        for s in (-1, 1):
            p.append(tuyau("triangle", [(x + 0.18, s * 0.2, z0 + 0.25), (x, s * 0.6, ROUE_Z + 0.04), (x - 0.18, s * 0.2, z0 + 0.25)], 0.018, "carbone", seg=4))
            p.append(tuyau("triangleBas", [(x + 0.18, s * 0.22, z0 + 0.06), (x, s * 0.6, ROUE_Z - 0.06), (x - 0.18, s * 0.22, z0 + 0.06)], 0.018, "carbone", seg=4))
    # feu pluie (le stop des F1) en deux moitiés sous l'aileron ; clignotants sur les dérives avant
    lum = feux(None, ((-1.6, 0.05, z0 + 0.2), (0.04, 0.08, 0.06)), ((1.9, 0.85, z0 + 0.12), (0.05, 0.03, 0.04), 1.46), phares=False)
    # roue : slick, flanc rouge, jante sombre à écrou or
    extra = []
    for c in (-1, 1):
        extra.append(torus("flanc", 0.32, 0.012, (0, c * 0.19, 0), "rougeCourse", rot=(math.pi / 2, 0, 0), major=24, minor=4))
        extra.append(cyl("ecrou", 0.05, 0.02, (0, c * 0.2, 0), "or", axis="Y", verts=8))
    r = roue(0.4, 0.36, 0.24, "carbone", extra)
    assembler("f1", p, lum, r)


# ---------------------------------------------------------------- coupé drift (blanc nacré, bandes rouges)

def coupe():
    reset()
    p = []
    bas = loft("caisse", [(1.56, 0.7, -0.88, -0.66), (1.42, 0.84, -0.9, -0.52), (0.6, 0.87, -0.9, -0.45), (-0.6, 0.87, -0.9, -0.43),
                          (-1.3, 0.85, -0.9, -0.43), (-1.52, 0.78, -0.86, -0.5)], "nacre", 0.07)
    passages(bas, 0.49)
    p.append(bas)
    # habitacle vitré, toit et montants
    p.append(loft("vitres", [(0.66, 0.74, -0.46, -0.44), (0.22, 0.66, -0.46, -0.12), (-0.5, 0.65, -0.46, -0.1), (-1.08, 0.74, -0.46, -0.44)], "vitre", 0.06))
    p.append(loft("toit", [(0.2, 0.62, -0.14, -0.08), (-0.5, 0.61, -0.12, -0.06)], "nacre", 0.04))
    for s in (-1, 1):
        p.append(tuyau("montantAv", [(0.66, s * 0.72, -0.45), (0.2, s * 0.63, -0.1)], 0.03, "nacre", seg=4))
        p.append(tuyau("montantAr", [(-0.5, s * 0.63, -0.09), (-1.06, s * 0.72, -0.44)], 0.04, "nacre", seg=4))
        p.append(tuyau("montantMi", [(-0.12, s * 0.665, -0.45), (-0.12, s * 0.625, -0.1)], 0.025, "nacre", seg=4))
        # bas de caisse rouges, rétroviseurs
        p.append(box("jupe", (1.6, 0.05, 0.07), (0, s * 0.875, -0.87), "rougeCourse", bevel=0.01))
        p.append(box("retro", (0.1, 0.13, 0.08), (0.55, s * 0.83, -0.38), "nacre", bevel=0.02))
        p.append(box("poignee", (0.12, 0.012, 0.025), (-0.15, s * 0.875, -0.52), "carbone"))
    # deux bandes rouges du capot au coffre, par-dessus le toit
    for y in (-0.14, 0.14):
        p.append(loft("bandeCapot", [(1.46, 0.055, -0.53, -0.515), (0.66, 0.055, -0.455, -0.44)], "rougeCourse", 0.0, yc=y))
        p.append(loft("bandeToit", [(0.2, 0.055, -0.09, -0.055), (-0.5, 0.055, -0.07, -0.035)], "rougeCourse", 0.0, yc=y))
        p.append(loft("bandeCoffre", [(-1.08, 0.055, -0.44, -0.425), (-1.48, 0.055, -0.45, -0.435)], "rougeCourse", 0.0, yc=y))
    # prise d'air de capot, lame avant, calandre, aileron
    p.append(loft("ecope", [(1.05, 0.18, -0.5, -0.47), (0.8, 0.2, -0.48, -0.42)], "nacre", 0.02))
    p.append(box("ecopeTrou", (0.04, 0.3, 0.04), (0.815, 0, -0.445), "carbone"))
    p.append(box("lame", (0.12, 1.5, 0.05), (1.56, 0, -0.88), "rougeCourse", bevel=0.01))
    p.append(box("calandre", (0.04, 0.7, 0.1), (1.57, 0, -0.72), "carbone", bevel=0.01))
    p.append(box("aileron", (0.22, 1.5, 0.035), (-1.4, 0, -0.27), "rougeCourse", bevel=0.01, rot=(0, 0.12, 0)))
    for s in (-1, 1):
        p.append(box("pied", (0.07, 0.04, 0.16), (-1.38, s * 0.55, -0.36), "carbone"))
        p.append(box("derive", (0.26, 0.025, 0.1), (-1.4, s * 0.76, -0.28), "rougeCourse"))
    p.append(cyl("echappement", 0.055, 0.14, (-1.54, 0.45, -0.84), "chrome", axis="X", verts=10))
    p.append(box("plaque", (0.03, 0.4, 0.1), (-1.535, -0.15, -0.7), "blanc"))
    p.append(box("dessous", (2.8, 1.5, 0.06), (0, 0, -0.92), "carbone"))
    lum = feux(((1.5, 0.56, -0.6), (0.08, 0.26, 0.08)), ((-1.53, 0.55, -0.56), (0.04, 0.3, 0.09)), ((1.47, 0.76, -0.66), (0.06, 0.06, 0.04), -1.5))
    # roues : jantes dorées à rayons, pneus fins
    extra = []
    for c in (-1, 1):
        for k in range(6):
            a = k / 6 * math.tau
            extra.append(box("rayon", (0.05, 0.02, 0.22), (math.cos(a) * 0.11, c * 0.15, math.sin(a) * 0.11), "carbone", rot=(0, math.pi / 2 - a, 0)))
        extra.append(cyl("moyeu", 0.06, 0.02, (0, c * 0.16, 0), "carbone", axis="Y", verts=8))
    r = roue(0.4, 0.3, 0.27, "or", extra)
    assembler("coupe", p, lum, r)


# ---------------------------------------------------------------- buggy IA (blanc, cyan, dôme LiDAR)

def buggy():
    reset()
    p = []
    bas = loft("caisse", [(1.48, 0.68, -0.84, -0.6), (1.32, 0.82, -0.87, -0.42), (0.45, 0.86, -0.87, -0.36), (-0.9, 0.86, -0.87, -0.36),
                          (-1.38, 0.8, -0.85, -0.44), (-1.5, 0.68, -0.8, -0.58)], "nacre", 0.12)
    passages(bas, 0.5)
    p.append(bas)
    # bulle vitrée arrondie et toit blanc
    p.append(loft("bulle", [(0.86, 0.72, -0.38, -0.36), (0.55, 0.7, -0.38, -0.12), (0.25, 0.67, -0.38, 0.0), (-0.6, 0.66, -0.38, 0.02),
                            (-1.05, 0.7, -0.38, -0.16), (-1.3, 0.74, -0.38, -0.36)], "vitre", 0.14))
    p.append(loft("toit", [(0.25, 0.6, -0.02, 0.035), (-0.6, 0.59, 0.0, 0.055)], "nacre", 0.05))
    for s in (-1, 1):
        p.append(tuyau("arceau", [(0.86, s * 0.71, -0.37), (0.55, s * 0.69, -0.11), (0.25, s * 0.66, 0.01), (-0.6, s * 0.65, 0.03),
                                  (-1.05, s * 0.69, -0.15), (-1.3, s * 0.73, -0.36)], 0.035, "nacre", seg=5))
        # bas de caisse sombre, ligne cyan lumineuse le long du flanc
        p.append(box("jupe", (2.3, 0.05, 0.14), (0, s * 0.87, -0.8), "carbone", bevel=0.02))
        p.append(box("ligneCyan", (2.2, 0.02, 0.025), (0, s * 0.875, -0.6), mat="emissiveEnseigneCyan"))
        p.append(box("retro", (0.1, 0.12, 0.07), (0.7, s * 0.8, -0.3), "nacre", bevel=0.025))
        # capteurs latéraux (petites caméras)
        p.append(cyl("capteur", 0.03, 0.04, (0.9, s * 0.86, -0.5), "carbone", axis="Y", verts=8))
    # face avant : bandeau lumineux cyan, bouclier sombre
    p.append(box("bandeau", (0.03, 1.1, 0.03), (1.49, 0, -0.62), mat="emissiveEnseigneCyan"))
    p.append(box("bouclier", (0.1, 1.3, 0.14), (1.47, 0, -0.8), "carbone", bevel=0.03))
    p.append(box("bouclierAr", (0.1, 1.3, 0.14), (-1.49, 0, -0.78), "carbone", bevel=0.03))
    p.append(box("bandeauAr", (0.03, 1.0, 0.02), (-1.51, 0, -0.62), "cyanVif"))
    p.append(box("dessous", (2.7, 1.5, 0.06), (0, 0, -0.9), "carbone"))
    # socle du LiDAR sur le toit
    p.append(cyl("socleLidar", 0.17, 0.06, (-0.15, 0, 0.08), "carbone", verts=16, bevel=0.015, seg=1))
    lum = feux(((1.44, 0.58, -0.52), (0.08, 0.22, 0.05)), ((-1.5, 0.56, -0.52), (0.04, 0.24, 0.05)), ((1.44, 0.74, -0.6), (0.05, 0.06, 0.035), -1.48))
    # dôme LiDAR : cloche cyan lumineuse, fenêtre sombre et ailette (on la voit tourner)
    lidar = merge("lidar", [sphere("dome", 0.13, (0, 0, 0), mat="emissiveEnseigneCyan", subdiv=2, scale=(1, 1, 0.8)),
                            box("fenetre", (0.06, 0.12, 0.05), (0.11, 0, 0.0), "carbone", bevel=0.01),
                            box("ailette", (0.12, 0.02, 0.05), (-0.13, 0, 0.03), "nacre", bevel=0.008),
                            cyl("chapeau", 0.06, 0.03, (0, 0, 0.1), "nacre", verts=12)])
    lidar.location = (-0.15, 0, 0.19)
    # roues : jantes blanches, cerclage cyan
    extra = []
    for c in (-1, 1):
        extra.append(torus("cerclage", 0.25, 0.018, (0, c * 0.18, 0), "cyanVif", rot=(math.pi / 2, 0, 0), major=20, minor=4))
        extra.append(cyl("moyeu", 0.08, 0.02, (0, c * 0.18, 0), "carbone", axis="Y", verts=8))
    r = roue(0.4, 0.34, 0.24, "nacre", extra)
    assembler("buggy", p, lum, r, extra_children=[lidar])


f1()
coupe()
buggy()
write_palette(os.path.join(ROOT, "static", "yani", "palette.png"))
