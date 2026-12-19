"""
La voiture de Yani, au format du moteur (voir sources/Game/World/VisualVehicle.js).

    blender -b --factory-startup --python blender/voiture.py

Écrit static/yani/voiture.glb :
  chassis           origine = corps physique ; l'avant est +x (jeu) ; roues à x ±0,9, z ±0,75
    bodyPainted     carrosserie (repeinte par le jeu : dégradé selon les UV en v)
    body            vitres, chromes, toit, plaques...
    headlights      phares (toujours allumés)
    stopLights      feux stop (allumés au freinage)
    backLights      feux arrière
    blinkerLeft / blinkerRight
    antenna         mât qui tourne vers la cible ; antennaHeadReference au sommet
  antennaHead       moulinet au bout de l'antenne (le jeu le place) ; enfant = axe qui tourne
  wheelContainer    modèle de roue copié quatre fois
    wheelCylinder ─ wheel (pneu), wheelPainted (jante peinte)
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from formes import lisser, tuyau  # noqa: E402
from lib import ROOT, box, colorize, cyl, empty, export, face_uv, glow, merge, reset, sphere, torus, tris  # noqa: E402

# le modèle v1 regardait -y et faisait 3,76 m : on le tourne vers +x et on le ramène
# à la taille de la physique du moteur (2,6 × 1,7 m, roues de 0,4 m)
SX, SY, SZ = 0.72, 0.86, 0.8      # longueur, largeur, hauteur
DZ = -0.42 + 0.47 * SZ             # la roue v1 était à z = -0,47
WHEEL_R = 0.4


def v1(x, y, z):
    """point du repère v1 (largeur x, avant -y, z haut) vers le repère du jeu dans Blender"""
    return (-y * SX, x * SY, z * SZ + DZ)


def b(name, size, center, col=None, mat=None, bevel=0.0, seg=2):
    """boîte v1 (taille largeur × longueur × hauteur) convertie"""
    sx, sy, sz = size
    return box(name, (sy * SX, sx * SY, sz * SZ), v1(*center), col, mat, bevel=bevel, seg=seg)


def uv_vertical(ob):
    """UV v = hauteur normalisée (le dégradé de peinture va du haut au bas)"""
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    zs = [v.co.z for v in me.vertices]
    lo, hi = min(zs), max(zs)
    uv = me.uv_layers.active.data
    for p in me.polygons:
        for li in p.loop_indices:
            z = me.vertices[me.loops[li].vertex_index].co.z
            uv[li].uv = (0.5, (z - lo) / max(hi - lo, 1e-6))
    return ob


def uv_flammes(ob):
    """deuxième jeu d'UV (TEXCOORD_1) pour la peinture « flammes » : u le long de la voiture, v en hauteur"""
    me = ob.data
    lay = me.uv_layers.new(name="UVFlammes")
    xs = [v.co.x for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
    for p in me.polygons:
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            lay.data[li].uv = ((co.x - x0) / (x1 - x0), (co.z - z0) / (z1 - z0))
    me.uv_layers.active = me.uv_layers[0]


def apply_mods(ob):
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    ob.select_set(False)


ARCHES = (-1.22, 1.18)     # passages de roue (y du repère v1)


def carrosserie():
    body = b("caisse", (1.92, 3.76, 0.7), (0, 0, 0.16), "bleu", bevel=0.2, seg=4)
    apply_mods(body)
    for y in ARCHES:
        cut = cyl("arche", 0.5, 3.0, v1(0, y, -0.5), "bleu", axis="Y", verts=32)
        mod = body.modifiers.new("arche", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = cut
        apply_mods(body)
        bpy.data.objects.remove(cut)
    # capot bombé et ailes : petites surépaisseurs
    capot = b("capot", (1.5, 1.1, 0.12), (0, -1.25, 0.52), "bleu", bevel=0.06)
    bpy.ops.object.select_all(action="DESELECT")
    parts = [body, capot]
    for s in (-1, 1):
        parts.append(b("aile", (0.18, 1.0, 0.12), (s * 0.9, -1.22, 0.06), "bleu", bevel=0.05))
        parts.append(b("aile", (0.18, 1.0, 0.12), (s * 0.9, 1.18, 0.06), "bleu", bevel=0.05))
    ob = merge("bodyPainted", parts)
    for p in ob.data.polygons:
        p.use_smooth = True
    uv_vertical(ob)
    uv_flammes(ob)
    ob.data.materials.clear()
    ob.data.materials.append(bpy.data.materials.get("carrosserie") or bpy.data.materials.new("carrosserie"))
    return ob


def habitacle():
    bm = bmesh.new()
    zb, zt = 0.46, 1.2
    yb0, yb1 = -0.72, 1.32
    yt0, yt1 = -0.2, 1.12
    xb, xt = 0.82, 0.68
    pts = [(-xb, yb0, zb), (xb, yb0, zb), (xb, yb1, zb), (-xb, yb1, zb),
           (-xt, yt0, zt), (xt, yt0, zt), (xt, yt1, zt), (-xt, yt1, zt)]
    v = [bm.verts.new(v1(*p)) for p in pts]
    for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        bm.faces.new([v[i] for i in f])
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    glass = bmesh.new()
    for f in bm.faces:
        n = f.normal
        if abs(n.z) > 0.9:
            continue
        c = f.calc_center_median()
        quad = []
        for vert in f.verts:
            d = vert.co - c
            lat = abs(n.y) > 0.5  # face latérale (repère tourné : le côté est ±y)
            k = 0.82 if lat else 0.78
            p = c + Vector((d.x * k, d.y * k, d.z * 0.72)) + n * 0.025
            p.z += 0.03
            quad.append(glass.verts.new(p))
        glass.faces.new(quad)
    me = bpy.data.meshes.new("habitacle")
    bm.to_mesh(me)
    bm.free()
    cab = bpy.data.objects.new("habitacle", me)
    bpy.context.scene.collection.objects.link(cab)
    colorize(cab, "blanc")
    m = cab.modifiers.new("bevel", "BEVEL")
    m.width = 0.1
    m.segments = 3
    m.limit_method = "ANGLE"
    me2 = bpy.data.meshes.new("vitres")
    glass.to_mesh(me2)
    glass.free()
    vit = bpy.data.objects.new("vitres", me2)
    bpy.context.scene.collection.objects.link(vit)
    colorize(vit, "vitre")
    return cab, vit


def main():
    reset()
    chassis = empty("chassis")

    painted = carrosserie()

    cab, vit = habitacle()
    parts = [cab, vit]
    parts += [b(f"montant{s}", (0.06, 0.1, 0.62), (s * 0.79, 0.48, 0.84), "blanc") for s in (-1, 1)]
    # pare-chocs sombres de tout-terrain, sabot de protection et crochets devant, calandre à lattes
    parts += [b("dessous", (1.7, 3.5, 0.1), (0, 0, -0.2), "sombre"),
              b("parechocAv", (1.98, 0.3, 0.3), (0, -1.9, -0.06), "ardoise", bevel=0.1),
              b("parechocAr", (1.98, 0.3, 0.3), (0, 1.9, -0.06), "ardoise", bevel=0.1),
              b("sabot", (1.0, 0.36, 0.07), (0, -1.86, -0.235), "metal", bevel=0.02),
              b("calandre", (0.74, 0.06, 0.2), (0, -1.9, 0.22), "sombre", bevel=0.04),
              b("plaqueAv", (0.5, 0.03, 0.12), (0, -2.06, -0.06), "blanc"),
              b("plaqueAr", (0.42, 0.03, 0.12), (0.55, 2.06, -0.06), "blanc"),
              cyl("echappement", 0.045, 0.2, v1(-0.6, 1.98, -0.2), "chrome", axis="X", verts=8)]
    for dz in (-0.055, 0.0, 0.055):
        parts.append(b("latte", (0.66, 0.03, 0.025), (0, -1.935, 0.22 + dz), "chrome"))
    # pare-buffle : un arceau devant la calandre, une traverse
    arceau = [v1(-0.4, -2.07, -0.02), v1(-0.4, -2.12, 0.34), v1(-0.3, -2.13, 0.45), v1(0.3, -2.13, 0.45), v1(0.4, -2.12, 0.34), v1(0.4, -2.07, -0.02)]
    parts.append(tuyau("pareBuffle", arceau, 0.03, "ardoise", seg=6))
    parts.append(tuyau("traverse", [v1(-0.4, -2.115, 0.22), v1(0.4, -2.115, 0.22)], 0.022, "ardoise", seg=6))
    # roue de secours sur le hayon
    sx_, sy_, sz_ = v1(0, 1.88, 0.32)
    parts += [cyl("secours", 0.27, 0.15, (sx_ - 0.1, 0, sz_), "pneu", axis="X", verts=20, bevel=0.045, seg=2),
              cyl("secoursJante", 0.15, 0.165, (sx_ - 0.1, 0, sz_), "blanc", axis="X", verts=14, bevel=0.015, seg=1),
              cyl("secoursMoyeu", 0.06, 0.18, (sx_ - 0.1, 0, sz_), "chrome", axis="X", verts=8),
              cyl("secoursSupport", 0.05, 0.1, (sx_ - 0.02, 0, sz_), "sombre", axis="X", verts=6)]
    for s in (-1, 1):
        parts += [b("retro", (0.2, 0.12, 0.14), (s * 0.98, -0.5, 0.66), "bleuNuit", bevel=0.04),
                  b("bras", (0.14, 0.05, 0.05), (s * 0.88, -0.5, 0.62), "sombre"),
                  b("poignee", (0.03, 0.2, 0.05), (s * 0.965, 0.15, 0.42), "chrome"),
                  b("crochet", (0.07, 0.1, 0.07), (s * 0.42, -2.06, -0.13), "rouge", bevel=0.015),
                  # marchepied entre les roues, joints des portières
                  b("marchepied", (0.16, 1.32, 0.06), (s * 0.93, -0.02, -0.21), "sombre", bevel=0.02),
                  b("joint", (0.012, 0.016, 0.3), (s * 0.961, -0.58, 0.16), "bleuNuit"),
                  b("joint", (0.012, 0.016, 0.3), (s * 0.961, 0.44, 0.16), "bleuNuit")]
        parts.append(cyl("cerclage", 0.2 * SY, 0.05, v1(s * 0.6, -1.865, 0.28), "chrome", axis="X", verts=20))
        # élargisseurs d'ailes : un arc sombre autour de chaque passage de roue
        for y in ARCHES:
            cx, cy, cz = v1(s * 0.975, y, -0.5)
            arc_ = [(cx + math.cos(math.radians(a)) * 0.535, cy, cz + math.sin(math.radians(a)) * 0.535) for a in range(26, 155, 16)]
            parts.append(tuyau("elargisseur", arc_, 0.062, "sombre", seg=4, phase=math.pi / 4))
    # galerie : deux barres sur quatre pieds
    for i, y in enumerate((0.05, 0.85)):
        parts.append(b("barre", (1.3, 0.07, 0.06), (0, y, 1.3), "sombre", bevel=0.02))
        for s in (-1, 1):
            parts.append(b("pied", (0.06, 0.07, 0.12), (s * 0.6, y, 1.24), "sombre"))
    # une planche de surf sur le toit : petit clin d'œil aux patins. Un ovale allongé, une bande claire au
    # milieu, un aileron et deux sangles
    pl = v1(0, 0.45, 1.385)
    parts.append(sphere("planche", 1.0, pl, "orange", subdiv=2, scale=(0.62, 0.25, 0.035)))
    parts.append(sphere("bande", 1.0, pl, "blanc", subdiv=2, scale=(0.585, 0.055, 0.039)))
    parts.append(b("aileron", (0.03, 0.2, 0.12), (0, 1.0, 1.45), "sombre", bevel=0.01))
    for y in (0.05, 0.85):
        parts.append(b("sangle", (0.56, 0.05, 0.085), (0, y, 1.385), "sombre", bevel=0.02))
    body = merge("body", parts)
    lisser(body, 40)

    lights = merge("headlights", [cyl("phare", 0.16 * SY, 0.08, v1(s * 0.6, -1.88, 0.28), mat="emissiveWhiteRadialGradient", axis="X", verts=20) for s in (-1, 1)])
    face_uv(lights)
    stop = merge("stopLights", [glow("stop", (0.06 * SX, 0.42 * SY, 0.16 * SZ), v1(s * 0.62, 1.9, 0.3), "emissiveRedRadialGradient") for s in (-1, 1)])
    back = merge("backLights", [glow("feu", (0.05 * SX, 0.4 * SY, 0.15 * SZ), v1(s * 0.62, 1.89, 0.3), "redGradient") for s in (-1, 1)])
    bl = merge("blinkerLeft", [glow("cligno", (0.08, 0.12, 0.06), v1(0.78, s * 1.85, 0.36), "emissiveOrangeRadialGradient") for s in (-1, 1)])
    br = merge("blinkerRight", [glow("cligno", (0.08, 0.12, 0.06), v1(-0.78, s * 1.85, 0.36), "emissiveOrangeRadialGradient") for s in (-1, 1)])

    # antenne : mât + référence au sommet
    base = v1(-0.6, 1.0, 1.2)
    ant = empty("antenna", base)
    mast = cyl("mat", 0.02, 0.8, (0, 0, 0.4), "sombre", verts=6)
    mast.parent = ant
    empty("antennaHeadReference", (0, 0, 0.82), parent=ant)
    # moulinet (le jeu oriente sa tête vers la cible et fait tourner l'axe)
    head = empty("antennaHead", (0, 0, 0))
    axle = empty("antennaHeadAxle", (0, 0, 0), parent=head)
    pales = []
    for k in range(4):
        a = k * math.pi / 2
        o = box("pale", (0.05, 0.16, 0.012), (math.cos(a) * 0.08, math.sin(a) * 0.08, 0), ["rouge", "jaune", "bleu", "vert"][k], rot=(0, 0, a))
        o.rotation_euler = (0.35, 0, a)
        pales.append(o)
    pales.append(sphere_(0.03))
    mw = merge("moulinet", pales)
    mw.parent = axle

    for o in (painted, body, lights, stop, back, bl, br, ant):
        o.parent = chassis

    # ------------------------------------------------ roue modèle
    container = empty("wheelContainer", (0, 0, 0))
    cylinder = empty("wheelCylinder", (0, 0, 0), parent=container)
    # pneu à crampons : les pavés dépassent sur les deux épaules, en quinconce. La roue est la même des
    # deux côtés (le moteur la retourne à gauche).
    R_PNEU = WHEEL_R - 0.012
    roue = [cyl("pneu", R_PNEU, 0.34, (0, 0, 0), "pneu", axis="Y", verts=28, bevel=0.085, seg=3),
            cyl("moyeu", 0.065, 0.39, (0, 0, 0), "chrome", axis="Y", verts=10, bevel=0.012, seg=1)]
    N_CRAMPONS = 14
    for k in range(N_CRAMPONS * 2):
        a = k / (N_CRAMPONS * 2) * math.tau
        cote = 1 if k % 2 else -1
        roue.append(box("crampon", (0.1, 0.15, 0.035), (math.cos(a) * (R_PNEU - 0.002), cote * 0.085, math.sin(a) * (R_PNEU - 0.002)), "noir",
                        rot=(0, math.pi / 2 - a, 0)))
    for cote in (-1, 1):
        # bord de jante chromé et cinq trous sombres, de chaque côté
        roue.append(torus("rebord", 0.25, 0.022, (0, cote * 0.176, 0), "chrome", rot=(math.pi / 2, 0, 0), major=20, minor=5))
        for k in range(5):
            a = k / 5 * math.tau + 0.3
            roue.append(cyl("trou", 0.042, 0.02, (math.cos(a) * 0.15, cote * 0.181, math.sin(a) * 0.15), "sombre", axis="Y", verts=8))
    wheel = merge("wheel", roue)
    lisser(wheel, 40)
    wheel.parent = cylinder
    rim_parts = [cyl("jante", 0.245, 0.36, (0, 0, 0), "blanc", axis="Y", verts=20, bevel=0.03, seg=2)]
    rim = merge("wheelPainted", rim_parts)
    lisser(rim, 40)
    uv_vertical(rim)
    rim.data.materials.clear()
    rim.data.materials.append(bpy.data.materials.get("carrosserie"))
    rim.parent = cylinder
    # amortisseur au-dessus de la roue (le jeu le cherche, il peut manquer)
    susp = cyl("wheelSuspension", 0.05, 0.4, (0, 0, 0.45), "chrome", verts=8)
    susp.parent = container

    bpy.context.view_layer.update()
    total = sum(tris(o) for o in bpy.data.objects if o.type == "MESH")
    print("voiture", total, "triangles")
    export(os.path.join(ROOT, "static", "yani", "voiture.glb"), [chassis, head, container])


def sphere_(r):
    from lib import sphere
    return sphere("moyeuMoulinet", r, (0, 0, 0.01), "blanc", subdiv=1)


main()
