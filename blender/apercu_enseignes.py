"""
Planche de contrôle des enseignes (blender/enseignes.py) : chaque style côte à côte, rendu Cycles de jour et
de nuit (lampes allumées, rétroéclairage). Sert à vérifier les volumes et la lisibilité avant l'export.

    blender -b --factory-startup -P blender/apercu_enseignes.py      ->  rendus/enseignes-jour.png, -nuit.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

from lib import IDX, PALETTE_SUITE, ROOT, box, hex_rgb, put, reset  # noqa: E402
import lib  # noqa: E402
import enseignes as EN  # noqa: E402

DOSSIER = os.path.join(ROOT, "rendus")
os.makedirs(DOSSIER, exist_ok=True)


def couleur(i):
    if i >= 128:
        h = PALETTE_SUITE.get(i, "#ff00ff")
    else:
        h = {**dict(lib.PALETTE)}.get({v: k for k, v in IDX.items()}.get(i), None)
        if h is None:
            for liste, base in ((lib.PALETTE_SALLES, lib.CASE_SALLES), (lib.PALETTE_PLACE, lib.CASE_PLACE), (lib.PALETTE_ARCHIPEL, lib.CASE_ARCHIPEL)):
                for k, (_, c) in enumerate(liste):
                    if base + k == i:
                        h = c
        h = h or "#ff00ff"
    return tuple((c / 255) ** 2.2 for c in hex_rgb(h))


def materiaux(nuit):
    cache = {}
    for ob in bpy.data.objects:
        if ob.type != "MESH" or not ob.data.materials:
            continue
        nom = ob.data.materials[0].name
        uv = ob.data.uv_layers.active.data[0].uv if ob.data.uv_layers.active and len(ob.data.uv_layers.active.data) else (0.5, 0.5)
        i = int(uv[0] * 128) + (128 if uv[1] < 0.3 else 0)
        cle = (nom, i)
        if cle not in cache:
            m = bpy.data.materials.new(f"{nom}{i}")
            m.use_nodes = True
            b = m.node_tree.nodes["Principled BSDF"]
            b.inputs["Roughness"].default_value = 0.8
            if nom == "emissiveLanterne":
                b.inputs["Base Color"].default_value = (0.8, 0.65, 0.45, 1)
                if nuit:
                    b.inputs["Emission Color"].default_value = (1.0, 0.75, 0.45, 1)
                    b.inputs["Emission Strength"].default_value = 6
            elif nom.startswith("enseigneRetro"):
                b.inputs["Base Color"].default_value = (*couleur(i), 1)
                if nuit:
                    b.inputs["Emission Color"].default_value = (1.0, 0.7, 0.4, 1) if nom == "enseigneRetro" else (0.8, 0.88, 1.0, 1)
                    b.inputs["Emission Strength"].default_value = 2.5
            else:
                b.inputs["Base Color"].default_value = (*couleur(i), 1)
            cache[cle] = m
        ob.data.materials[0] = cache[cle]


def planche():
    reset()
    import palette_enseignes  # noqa: F401
    mur = box("mur", (22, 0.2, 6), (0, 0.3, 2.6), "brique")
    styles = [
        (EN.planche("ANIME & MANGA", "ANIME & MANGA", 0.32), (-8, 0, 3.6)),
        (EN.plaque("BUREAU", "OFFICE", 0.38), (-3.2, 0, 3.6)),
        (EN.relief("DISQUES", "RECORDS", 0.44, col="boisPeint", fond="emailFond", larg=4.2, haut=0.66), (2.0, 0, 3.6)),
        (EN.relief("ARCADE", "ARCADE", 0.6, col="peintureMoutarde", fond="peintureBleu", larg=4.2, haut=0.95), (7.6, 0, 3.6)),
        (EN.tableau("CE SOIR", "TONIGHT", 0.3, 4.2, 0.5), (-6.0, 0, 1.4)),
        (EN.affiche("CINÉ", "CINEMA", 0.4), (-1.2, 0, 1.4)),
        (EN.relief("LE MONDE DE YANI", "YANI'S WORLD", 0.48, col="laitonMat", fond="pierre", larg=7.8, haut=0.66, fonte="slab"), (5.2, 0, 1.4)),
    ]
    for parts, P in styles:
        # on ne garde que le français
        parts = [o for o in parts if o.get("langue") != "En"]
        put(parts, P)
    put(EN.col_de_cygne([-3.9, -2.5], 3.6 + 0.4, y=0.06), (0, 0, 0))
    put(EN.auvent("FLEURS", "FLOWERS", 0.2, 2.4), (-9.5, 0.2, 2.2))
    for o in list(bpy.data.objects):
        if o.get("langue") == "En":
            bpy.data.objects.remove(o)
    _ = mur
    sc = bpy.context.scene
    # Cycles : EEVEE a besoin d'un contexte Vulkan, absent sur les machines RunPod sans écran (plantage)
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for t in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = t
            prefs.refresh_devices()
            if any(d.type == t for d in prefs.devices):
                for d in prefs.devices:
                    d.use = True
                sc.cycles.device = "GPU"
                break
        except (TypeError, AttributeError):
            continue
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    print("appareil", sc.cycles.device)
    sc.render.resolution_x, sc.render.resolution_y = 1600, 560
    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cd.ortho_scale = 22
    co = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(co)
    co.location = (0, -20, 2.6)
    co.rotation_euler = (math.pi / 2, 0, 0)
    sc.camera = co
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    sc.world = w
    for nuit in (False, True):
        materiaux(nuit)
        bg = w.node_tree.nodes["Background"]
        bg.inputs[0].default_value = (0.05, 0.07, 0.16, 1) if nuit else (0.75, 0.82, 0.95, 1)
        bg.inputs[1].default_value = 0.35 if nuit else 1.0
        for o in [o for o in bpy.data.objects if o.type == "LIGHT"]:
            bpy.data.objects.remove(o)
        ld = bpy.data.lights.new("soleil", "SUN")
        ld.energy = 0.25 if nuit else 3.0
        lo = bpy.data.objects.new("soleil", ld)
        sc.collection.objects.link(lo)
        lo.rotation_euler = (0.9, 0.2, 0.5)
        if nuit:
            for o in bpy.data.objects:
                if o.type == "MESH" and o.name.startswith("ampoule"):
                    lp = bpy.data.lights.new("lampe", "POINT")
                    lp.energy = 40
                    lp.color = (1.0, 0.78, 0.5)
                    l2 = bpy.data.objects.new("lampe", lp)
                    sc.collection.objects.link(l2)
                    l2.location = o.matrix_world.translation + o.matrix_world.to_3x3() @ __import__("mathutils").Vector((0, -0.15, -0.1))
        sc.render.filepath = os.path.join(DOSSIER, "enseignes-nuit.png" if nuit else "enseignes-jour.png")
        bpy.ops.render.render(write_still=True)
        print("rendu", sc.render.filepath)


planche()
