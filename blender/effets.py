"""
Effets visuels du Monde de Yani (sprint 4), faits dans Blender au lieu d'être dessinés à la main en shader.

    blender -b --factory-startup -P blender/effets.py            (Cycles, GPU si possible : RunPod)

Rendus Cycles (volumes réels, lumière qui diffuse dans un milieu), écrits dans static/yani/effets/ :
- halo.png       128²   lueur d'une petite source dans un air légèrement brumeux (phares, lampadaires,
                         impacts du LiDAR) ; niveaux de gris : le jeu s'en sert comme masque, teinté ;
- fumee.png      4×4 images de 128²  bouffée de fumée volumique qui gonfle et se dissipe (drift, turbo) ;
- onde.png       4×4 images de 128²  anneau de poussière soulevée, vu de dessus, qui s'élargit (klaxon) ;
- etincelle.png  32×128 trait d'étincelle (une braise étirée par le mouvement), niveaux de gris ;
- lidar.png      256²   balayage du LiDAR dans l'espace de l'éventail : u = rayon (13 rayons), v = distance ;
                         points de mesure et trois arcs de balayage, niveaux de gris.

Modèles (static/yani/effets.glb, compressé en effets-draco.glb) : trois confettis de papier (rectangle
gondolé, pastille, serpentin), une feuille de chêne roux et un pétale de cerisier, en quelques triangles.
Le jeu les instancie (sources/yani/Effets.js) avec les couleurs mates de la palette (cases 167 à 191).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

from lib import ROOT, colorize, export, new_object, reset  # noqa: E402
import palette_enseignes  # noqa: E402,F401

SORTIE = os.path.join(ROOT, "static", "yani", "effets")
TMP = os.path.join(ROOT, "rendus", "effets")
os.makedirs(SORTIE, exist_ok=True)
os.makedirs(TMP, exist_ok=True)


# ------------------------------------------------------------------ scène et rendu

def scene(res, transparent, samples=96, ortho=2.2, cam=(0, 0, 10), cible=(0, 0, 0)):
    reset()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    gpu = False
    for t in ("OPTIX", "CUDA", "HIP"):
        try:
            prefs.compute_device_type = t
            prefs.get_devices()
            if any(d.type == t for d in prefs.devices):
                for d in prefs.devices:
                    d.use = True
                gpu = True
                break
        except TypeError:
            continue
    sc.cycles.device = "GPU" if gpu else "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.volume_bounces = 2
    sc.cycles.volume_step_rate = 0.5
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = transparent
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    w = bpy.data.worlds.new("monde")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    sc.world = w
    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cd.ortho_scale = ortho
    co = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(co)
    co.location = cam
    direction = Vector(cible) - Vector(cam)
    co.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    sc.camera = co
    print("rendu", "GPU" if gpu else "CPU", res)
    return sc


def rendre(nom):
    sc = bpy.context.scene
    chemin = os.path.join(TMP, nom + ".png")
    sc.render.filepath = chemin
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(chemin)
    a = np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4)
    bpy.data.images.remove(im)
    return a        # ligne 0 = bas de l'image


def ecrire(nom, a):
    """a : tableau (h, w, 4), ligne 0 = bas (convention de Blender)"""
    h, w = a.shape[:2]
    im = bpy.data.images.new(nom, w, h, alpha=True)
    im.pixels = np.clip(a, 0, 1).ravel().tolist()
    im.filepath_raw = os.path.join(SORTIE, nom + ".png")
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)
    print("écrit", nom, w, h)


def atlas(images, n=4):
    """n×n images, la première en haut à gauche (lecture du jeu : ligne du haut d'abord)"""
    h, w = images[0].shape[:2]
    out = np.zeros((h * n, w * n, 4), np.float32)
    for k, im in enumerate(images):
        i, j = k // n, k % n
        y0 = (n - 1 - i) * h
        out[y0:y0 + h, j * w:(j + 1) * w] = im
    return out


def gris(a):
    """niveaux de gris dans les trois canaux, alpha plein (masque lu par .r dans le jeu)"""
    l = a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722
    l = l / max(1e-6, float(l.max()))
    out = np.ones_like(a)
    out[..., 0] = out[..., 1] = out[..., 2] = l
    return out


def mat_emission(nom, force, couleur=(1, 1, 1)):
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs[0].default_value = (*couleur, 1)
    e.inputs[1].default_value = force
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], o.inputs["Surface"])
    return m


def mat_volume(nom, densite, couleur=(1, 1, 1), anisotropie=0.0, bruit=None, rayon=None, w=0.0, emission=0.0):
    """volume principled ; bruit = (échelle, contraste) multiplie la densité par un bruit 4D ; rayon = fondu
    radial (1 au centre de l'objet, 0 à « rayon »)"""
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = (*couleur, 1)
    v.inputs["Anisotropy"].default_value = anisotropie
    if emission:
        v.inputs["Emission Strength"].default_value = emission
        v.inputs["Emission Color"].default_value = (*couleur, 1)
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(v.outputs[0], o.inputs["Volume"])
    d = nt.nodes.new("ShaderNodeValue")
    d.outputs[0].default_value = densite
    sortie = d.outputs[0]
    coord = nt.nodes.new("ShaderNodeTexCoord")
    if bruit:
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.noise_dimensions = "4D"
        n.inputs["Scale"].default_value = bruit[0]
        n.inputs["Detail"].default_value = 6
        n.inputs["Roughness"].default_value = 0.55
        n.inputs["W"].default_value = w
        nt.links.new(coord.outputs["Object"], n.inputs["Vector"])
        r = nt.nodes.new("ShaderNodeMapRange")
        r.inputs["From Min"].default_value = 0.5 - 0.5 / bruit[1]
        r.inputs["From Max"].default_value = 0.5 + 0.5 / bruit[1]
        nt.links.new(n.outputs["Fac"], r.inputs["Value"])
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        nt.links.new(sortie, mul.inputs[0])
        nt.links.new(r.outputs["Result"], mul.inputs[1])
        sortie = mul.outputs[0]
    if rayon:
        lg = nt.nodes.new("ShaderNodeVectorMath")
        lg.operation = "LENGTH"
        nt.links.new(coord.outputs["Object"], lg.inputs[0])
        f = nt.nodes.new("ShaderNodeMapRange")
        f.inputs["From Min"].default_value = rayon * 0.35
        f.inputs["From Max"].default_value = rayon
        f.inputs["To Min"].default_value = 1
        f.inputs["To Max"].default_value = 0
        f.interpolation_type = "SMOOTHSTEP"
        nt.links.new(lg.outputs["Value"], f.inputs["Value"])
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        nt.links.new(sortie, mul.inputs[0])
        nt.links.new(f.outputs["Result"], mul.inputs[1])
        sortie = mul.outputs[0]
    nt.links.new(sortie, v.inputs["Density"])
    return m


def icosphere(nom, r, loc=(0, 0, 0), sub=3, mat=None, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    ob = new_object(nom, bm)
    ob.location = loc
    ob.scale = scale
    if mat:
        ob.data.materials.append(mat)
    return ob


def cube(nom, taille, mat):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=taille)
    ob = new_object(nom, bm)
    ob.data.materials.append(mat)
    return ob


def soleil(force=3.0, rot=(0.6, 0.2, 0.4), couleur=(1, 1, 1)):
    ld = bpy.data.lights.new("soleil", "SUN")
    ld.energy = force
    ld.color = couleur
    ld.angle = 0.3
    lo = bpy.data.objects.new("soleil", ld)
    bpy.context.scene.collection.objects.link(lo)
    lo.rotation_euler = rot


def ambiance(force):
    bpy.context.scene.world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    bpy.context.scene.world.node_tree.nodes["Background"].inputs[1].default_value = force


# ------------------------------------------------------------------ textures

def halo():
    """une petite source dans une brume légère : la lumière diffusée donne la vraie forme d'une lueur"""
    scene((128, 128), False, samples=256, ortho=2.0)
    icosphere("source", 0.04, mat=mat_emission("source", 60))
    cube("brume", 2.4, mat_volume("brume", 0.9, anisotropie=0.55))
    ecrire("halo", gris(rendre("halo")))


def fumee():
    """une bouffée volumique : elle gonfle, monte un peu et se dilue en 16 images"""
    images = []
    for k in range(16):
        t = k / 15
        scene((128, 128), True, samples=64, ortho=2.3, cam=(0, -10, 0.1), cible=(0, 0, 0.1))
        soleil(3.2, (0.9, 0.0, 0.6))
        ambiance(0.55)
        r = 0.42 + 0.55 * t ** 0.6
        mat = mat_volume(f"fumee{k}", 9.0 * (1 - t) ** 1.6 + 0.2, (0.93, 0.92, 0.9), 0.2, bruit=(2.2, 1.6), rayon=1.0, w=t * 1.2)
        icosphere("bouffee", 1.0, loc=(0, 0, -0.25 + 0.4 * t), mat=mat, scale=(r, r, r * 0.92))
        images.append(rendre(f"fumee{k}"))
    ecrire("fumee", atlas(images))


def onde():
    """anneau de poussière soulevée par l'onde du klaxon, vu de dessus, qui s'élargit et retombe"""
    images = []
    for k in range(16):
        t = k / 15
        e = 1 - (1 - t) ** 3
        scene((128, 128), True, samples=64, ortho=2.1)
        soleil(2.6, (0.5, 0.3, 0.8))
        ambiance(0.7)
        R = 0.18 + 0.8 * e
        rr = 0.07 + 0.07 * t
        bm = bmesh.new()
        # tore en maillage fermé, rempli d'un volume bruité
        maj, mi = 48, 10
        anneaux = []
        for i in range(maj):
            a = i / maj * math.tau
            anneaux.append([bm.verts.new(((R + rr * math.cos(b)) * math.cos(a), (R + rr * math.cos(b)) * math.sin(a), rr * 0.6 * math.sin(b)))
                            for b in [j / mi * math.tau for j in range(mi)]])
        for i in range(maj):
            for j in range(mi):
                bm.faces.new((anneaux[i][j], anneaux[(i + 1) % maj][j], anneaux[(i + 1) % maj][(j + 1) % mi], anneaux[i][(j + 1) % mi]))
        bm.normal_update()
        ob = new_object("anneau", bm)
        ob.data.materials.append(mat_volume(f"onde{k}", 14.0 * (1 - t) ** 1.3 + 0.3, (0.95, 0.9, 0.82), 0.1, bruit=(5.0, 1.8), w=t * 0.8))
        images.append(rendre(f"onde{k}"))
    ecrire("onde", atlas(images))


def etincelle():
    """une braise étirée par le mouvement, dans un voile de brume : trait chaud, bout plus vif"""
    scene((32, 128), False, samples=256, ortho=1.0, cam=(0, -10, 0))
    icosphere("braise", 0.03, mat=mat_emission("braise", 40), scale=(1, 1, 9))
    icosphere("bout", 0.035, loc=(0, 0, 0.27), mat=mat_emission("bout", 60))
    cube("brume", 1.2, mat_volume("brume", 0.6, anisotropie=0.4))
    ecrire("etincelle", gris(rendre("etincelle")))


def lidar():
    """balayage du LiDAR déplié : 13 colonnes de points (les rayons), plus serrés près du capteur, et trois
    arcs de balayage ; une brume légère donne à chaque point son petit halo"""
    scene((256, 256), False, samples=192, ortho=2.0)
    m_point = mat_emission("point", 18)
    m_arc = mat_emission("arc", 5)
    for i in range(13):
        x = -1 + 2 * i / 12
        x = x * 0.97
        v = 0.03
        while v < 1:
            icosphere("point", 0.011 + 0.008 * (1 - v), loc=(x, -1 + 2 * v, 0), sub=1, mat=m_point)
            v += 0.035 + 0.05 * v
    for v in (0.34, 0.67, 0.97):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        ob = new_object("arc", bm)
        ob.scale = (1.0, 0.004 + 0.004 * v, 0.004)
        ob.location = (0, -1 + 2 * v, 0)
        ob.data.materials.append(m_arc)
    cube("brume", 2.6, mat_volume("brume", 0.5, anisotropie=0.5))
    ecrire("lidar", gris(rendre("lidar")))


# ------------------------------------------------------------------ modèles

def quad_courbe(nom, lx, ly, n, courbe, torsion=0.0):
    """papier gondolé : une bande de n×2 quadrilatères, cintrée le long de x, un peu vrillée"""
    bm = bmesh.new()
    lignes = []
    for i in range(n + 1):
        u = i / n - 0.5
        a = u * torsion
        z = courbe * (u * u * 4 - 1) * 0.5
        rang = []
        for j in (-0.5, 0.0, 0.5):
            y = j * ly
            rang.append(bm.verts.new((u * lx, y * math.cos(a), z + y * math.sin(a))))
        lignes.append(rang)
    for i in range(n):
        for j in range(2):
            bm.faces.new((lignes[i][j], lignes[i + 1][j], lignes[i + 1][j + 1], lignes[i][j + 1]))
    bm.normal_update()
    return new_object(nom, bm)


def pastille(nom, r, n=8, bombe=0.01):
    bm = bmesh.new()
    c = bm.verts.new((0, 0, bombe))
    bord = [bm.verts.new((r * math.cos(k / n * math.tau), r * math.sin(k / n * math.tau), 0)) for k in range(n)]
    for k in range(n):
        bm.faces.new((c, bord[k], bord[(k + 1) % n]))
    bm.normal_update()
    return new_object(nom, bm)


def feuille(nom):
    """feuille de chêne : contour lobé (n-gone triangulé), pliée le long de la nervure, pétiole"""
    lobes = [(0.12, -0.38), (0.22, -0.3), (0.16, -0.16), (0.3, -0.04), (0.2, 0.08), (0.3, 0.22), (0.16, 0.3), (0.12, 0.44)]
    contour = [(0.0, -0.5)] + lobes + [(0.0, 0.52)] + [(-x, y) for x, y in reversed(lobes)]
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, 0.05 * (1 - min(1, abs(x) / 0.3)))) for x, y in contour]
    bm.faces.new(vs)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="EAR_CLIP")
    petiole = [bm.verts.new(p) for p in ((-0.015, -0.48, 0.04), (0.015, -0.48, 0.04), (0.0, -0.66, 0.0))]
    bm.faces.new(petiole)
    bm.normal_update()
    return new_object(nom, bm)


def petale(nom):
    """pétale de cerisier : ovale échancré au bout, un peu creusé en cuillère"""
    pts = [(0.0, -0.5, 0.0), (0.16, -0.36, 0.03), (0.26, -0.1, 0.06), (0.27, 0.18, 0.06), (0.18, 0.4, 0.04), (0.06, 0.46, 0.03),
           (0.0, 0.36, 0.02)]
    bm = bmesh.new()
    c = bm.verts.new((0, 0, 0.0))
    bord = [bm.verts.new(p) for p in pts] + [bm.verts.new((-x, y, z)) for x, y, z in reversed(pts[1:-1])]
    for k in range(len(bord)):
        bm.faces.new((c, bord[k], bord[(k + 1) % len(bord)]))
    bm.normal_update()
    return new_object(nom, bm)


def modeles():
    reset()
    objs = [quad_courbe("confettiCarre", 1.0, 0.62, 4, 0.18, 0.5), pastille("confettiRond", 0.42),
            quad_courbe("serpentin", 2.2, 0.22, 8, 0.0, 6.0), feuille("feuille"), petale("petale")]
    for o in objs:
        colorize(o, "enseigneCreme")
    export(os.path.join(ROOT, "static", "yani", "effets.glb"), objs)


if __name__ == "__main__":
    quoi = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["tout"]
    if "tout" in quoi or "modeles" in quoi:
        modeles()
    for nom, f in (("halo", halo), ("fumee", fumee), ("onde", onde), ("etincelle", etincelle), ("lidar", lidar)):
        if "tout" in quoi or nom in quoi:
            f()
