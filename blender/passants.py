"""Les passants de la place : un seul modèle, que le jeu répète avec d'autres couleurs et d'autres accessoires.

    blender -b --factory-startup --python-exit-code 3 -P blender/passants.py [-- apercu.png]

Même échelle que Yani (1,30 m environ, grosse tête). Tout tient dans un maillage ; le shader du jeu
(sources/yani/Passants.js) lit deux jeux d'UV :
    uv  : x = rôle de couleur (ROLES), y = accessoire (VARIANTES, 0 = toujours visible)
    uv1 : x = membre qui bouge (MEMBRES)
Repère : z vers le haut, le visage vers −y. Export : static/yani/passants-draco.glb (Draco dans la foulée).
"""
import math
import os
import subprocess
import sys

import bmesh
import bpy

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ROLES = ["peau", "cheveux", "haut", "bas", "chaussures", "accent", "sombre", "blanc"]
VARIANTES = ["base", "court", "long", "chignon", "casquette", "beret", "jupe", "manteau", "sac", "echarpe"]
MEMBRES = ["tronc", "brasG", "brasD", "jambeG", "jambeD"]

bpy.ops.wm.read_factory_settings(use_empty=True)
BM = bmesh.new()
UV0 = BM.loops.layers.uv.new("UVMap")
UV1 = BM.loops.layers.uv.new("UVMembre")


def marquer(faces, role, variante="base", membre="tronc"):
    u = (ROLES.index(role) + 0.5) / 8
    v = (VARIANTES.index(variante) + 0.5) / 16
    m = (MEMBRES.index(membre) + 0.5) / 8
    for f in faces:
        f.smooth = True
        for l in f.loops:
            l[UV0].uv = (u, v)
            l[UV1].uv = (m, 0.5)


def tube(sections, role, seg=10, bouts=(True, True), **kw):
    """sections : (x, y, z, demi-largeur, demi-profondeur), de bas en haut"""
    anneaux = []
    for x, y, z, a, b in sections:
        anneaux.append([BM.verts.new((x + a * math.cos(2 * math.pi * k / seg), y + b * math.sin(2 * math.pi * k / seg), z)) for k in range(seg)])
    faces = []
    for A, B in zip(anneaux, anneaux[1:]):
        for k in range(seg):
            faces.append(BM.faces.new((A[k], A[(k + 1) % seg], B[(k + 1) % seg], B[k])))
    if bouts[0]:
        faces.append(BM.faces.new(list(reversed(anneaux[0]))))
    if bouts[1]:
        faces.append(BM.faces.new(anneaux[-1]))
    marquer(faces, role, **kw)


def boule(centre, r, role, u=12, v=8, garder=None, **kw):
    """ellipsoïde ; garder(direction) : ne garder que cette partie de la surface"""
    if isinstance(r, (int, float)):
        r = (r, r, r)
    geo = bmesh.ops.create_uvsphere(BM, u_segments=u, v_segments=v, radius=1.0)
    verts = geo["verts"]
    faces = {f for s in verts for f in s.link_faces}
    if garder:
        retirees = [f for f in faces if not garder(f.calc_center_median().normalized())]
        faces -= set(retirees)
        bmesh.ops.delete(BM, geom=retirees, context="FACES")
        verts = [s for s in verts if s.is_valid]
    for s in verts:
        s.co = (centre[0] + s.co.x * r[0], centre[1] + s.co.y * r[1], centre[2] + s.co.z * r[2])
    marquer(faces, role, **kw)


def construire():
    # jambes et chaussures
    for s, membre in ((1, "jambeG"), (-1, "jambeD")):
        x = s * 0.078
        tube([(x, 0, 0.075, 0.056, 0.058), (x, 0, 0.28, 0.060, 0.064), (x * 0.98, 0, 0.44, 0.072, 0.080), (x * 0.92, 0, 0.53, 0.074, 0.090)], "bas", membre=membre)
        tube([(x, -0.035, 0.0, 0.056, 0.108), (x, -0.035, 0.035, 0.060, 0.112), (x, -0.012, 0.085, 0.050, 0.070)], "chaussures", membre=membre)
    # bassin et buste
    tube([(0, 0, 0.46, 0.120, 0.090), (0, 0, 0.52, 0.146, 0.104), (0, 0, 0.58, 0.146, 0.104)], "bas", seg=14)
    tube([(0, 0, 0.545, 0.152, 0.110), (0, 0, 0.60, 0.152, 0.110), (0, -0.004, 0.74, 0.158, 0.112), (0, 0, 0.84, 0.150, 0.100),
          (0, 0.004, 0.895, 0.105, 0.080), (0, 0.006, 0.92, 0.062, 0.060)], "haut", seg=14)
    tube([(0, 0.006, 0.89, 0.048, 0.048), (0, 0.0, 0.97, 0.046, 0.046)], "peau", seg=8)
    # bras : l'épaule au point (±0.165, 0.845), un peu écartés
    for s, membre in ((1, "brasG"), (-1, "brasD")):
        boule((s * 0.158, 0, 0.838), 0.056, "haut", u=8, v=6, membre=membre)
        tube([(s * 0.232, -0.012, 0.525, 0.040, 0.042), (s * 0.214, 0.0, 0.66, 0.044, 0.046), (s * 0.186, 0, 0.790, 0.050, 0.052), (s * 0.166, 0, 0.838, 0.040, 0.042)], "haut", seg=8, membre=membre)
        boule((s * 0.237, -0.016, 0.495), (0.036, 0.042, 0.048), "peau", u=8, v=6, membre=membre)
    # tête : menton un peu plus étroit que le crâne
    boule((0, -0.004, 1.115), (0.158, 0.156, 0.176), "peau", u=16, v=12)
    boule((0, -0.158, 1.085), (0.020, 0.020, 0.018), "peau", u=6, v=5)
    for s in (1, -1):
        boule((s * 0.157, 0.006, 1.10), (0.020, 0.030, 0.038), "peau", u=6, v=5)
        boule((s * 0.058, -0.143, 1.122), (0.018, 0.012, 0.026), "sombre", u=8, v=6)
        boule((s * 0.053, -0.1545, 1.132), (0.005, 0.003, 0.006), "blanc", u=5, v=4)
        tube([(s * 0.058, -0.143, 1.163, 0.024, 0.008), (s * 0.058, -0.139, 1.172, 0.022, 0.008)], "cheveux", seg=6)
    for x, z in ((-0.020, 1.041), (0.0, 1.036), (0.020, 1.041)):      # un sourire léger
        boule((x, -0.1445, z), (0.013, 0.006, 0.0045), "sombre", u=6, v=4)

    # coiffures : une coque sur le crâne, dégagée devant le visage
    def coque(front, nuque):
        return lambda d: d.z > (front if d.y < -0.25 else nuque + (front - nuque) * max(0, min(1, (0.35 - d.y) / 0.6)))
    crane = (0, 0.008, 1.130)
    boule(crane, (0.172, 0.170, 0.180), "cheveux", u=16, v=12, garder=coque(0.42, -0.30), variante="court")
    boule((0.045, -0.115, 1.262), (0.085, 0.062, 0.042), "cheveux", u=8, v=6, variante="court")
    for v in ("long", "chignon"):
        boule(crane, (0.176, 0.174, 0.184), "cheveux", u=16, v=12, garder=coque(0.36, -0.35), variante=v)
    tube([(0, 0.105, 0.88, 0.110, 0.040), (0, 0.108, 0.98, 0.150, 0.062), (0, 0.075, 1.10, 0.172, 0.100), (0, 0.055, 1.17, 0.168, 0.110)], "cheveux", seg=12, variante="long")
    boule((0, 0.120, 1.285), 0.066, "cheveux", u=10, v=7, variante="chignon")
    # casquette et béret : avec les cheveux de la nuque
    for v in ("casquette", "beret"):
        boule(crane, (0.168, 0.167, 0.172), "cheveux", u=14, v=10, garder=lambda d: d.y > -0.1 and -0.38 < d.z < 0.55, variante=v)
    boule((0, 0.004, 1.150), (0.178, 0.178, 0.178), "accent", u=14, v=10, garder=lambda d: d.z > 0.18, variante="casquette")
    tube([(0, -0.200, 1.176, 0.108, 0.080), (0, -0.196, 1.190, 0.104, 0.080)], "accent", seg=12, variante="casquette")
    boule((0.022, 0.018, 1.262), (0.196, 0.188, 0.062), "accent", u=14, v=8, variante="beret")
    boule((0.022, 0.018, 1.330), (0.012, 0.012, 0.022), "accent", u=5, v=4, variante="beret")
    # tenues
    tube([(0, 0, 0.300, 0.205, 0.180), (0, 0, 0.42, 0.178, 0.148), (0, 0, 0.56, 0.154, 0.112), (0, 0, 0.60, 0.150, 0.108)], "accent", seg=14, bouts=(False, True), variante="jupe")
    tube([(0, 0.004, 0.330, 0.196, 0.160), (0, 0, 0.46, 0.176, 0.136), (0, 0, 0.62, 0.164, 0.122), (0, 0, 0.78, 0.168, 0.122), (0, 0, 0.855, 0.156, 0.108), (0, 0.004, 0.905, 0.092, 0.078)], "haut", seg=14, bouts=(False, True), variante="manteau")
    tube([(0, 0.165, 0.600, 0.095, 0.052), (0, 0.172, 0.64, 0.112, 0.066), (0, 0.168, 0.80, 0.108, 0.062), (0, 0.158, 0.855, 0.080, 0.042)], "accent", seg=10, variante="sac")
    tube([(0, 0, 0.880, 0.098, 0.092), (0, -0.004, 0.905, 0.112, 0.106), (0, 0, 0.945, 0.104, 0.098), (0, 0.004, 0.962, 0.080, 0.076)], "accent", seg=12, variante="echarpe")
    tube([(0.050, -0.128, 0.700, 0.034, 0.012), (0.046, -0.130, 0.80, 0.034, 0.014), (0.040, -0.108, 0.915, 0.030, 0.016)], "accent", seg=8, variante="echarpe")


construire()
BM.normal_update()
me = bpy.data.meshes.new("passant")
BM.to_mesh(me)
ob = bpy.data.objects.new("passant", me)
bpy.context.collection.objects.link(ob)
me.materials.append(bpy.data.materials.new("passant"))
print("triangles", sum(len(p.vertices) - 2 for p in me.polygons))

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
brut = os.path.join(ROOT, "static", "yani", "passants.glb")
bpy.ops.object.select_all(action="DESELECT")
ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=brut, use_selection=True, export_format="GLB", export_yup=True, export_animations=False, export_materials="EXPORT")
subprocess.run(["npx", "gltf-transform", "draco", brut, brut.replace(".glb", "-draco.glb"), "--method", "edgebreaker", "--quantize-position", "12",
                "--quantize-normal", "8", "--quantize-texcoord", "10"], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)

if args:
    # planche de contrôle : quatre tenues, de face et de trois quarts
    import random
    R = random.Random(3)
    tenues = [("court", ()), ("long", ("jupe", "echarpe")), ("casquette", ("sac",)), ("chignon", ("manteau",)), ("beret", ("manteau", "echarpe"))]
    couleurs = [dict(peau="#c98f68", cheveux="#2b211d", haut="#3f6ea8", bas="#33405e", chaussures="#ece7dc", accent="#c0563f"),
                dict(peau="#f0c3a0", cheveux="#8a4b2a", haut="#e4d9c3", bas="#b5563f", chaussures="#4a3b38", accent="#3f7a6a"),
                dict(peau="#8a5a3f", cheveux="#1f1a1c", haut="#d9a441", bas="#4b5a72", chaussures="#c0563f", accent="#2f5f9a"),
                dict(peau="#e2ab84", cheveux="#4a3a35", haut="#5b7f63", bas="#3a3f55", chaussures="#5b4638", accent="#d9a441"),
                dict(peau="#f2cdb0", cheveux="#b9b3ad", haut="#8a6f9a", bas="#4a4a5c", chaussures="#3a3335", accent="#b5563f")]
    lin = lambda h: [((int(h[i:i + 2], 16) / 255) ** 2.2) for i in (1, 3, 5)] + [1]
    for rang in range(2):
        for i, ((coiffe, extras), col) in enumerate(zip(tenues, couleurs)):
            b = bmesh.new(); b.from_mesh(me); u = b.loops.layers.uv["UVMap"]
            vus = {"base", coiffe, *extras}
            bmesh.ops.delete(b, geom=[f for f in b.faces if VARIANTES[int(f.loops[0][u].uv.y * 16)] not in vus], context="FACES")
            m2 = bpy.data.meshes.new("t"); b.to_mesh(m2); m2.materials.clear()
            for r in ROLES:
                m = bpy.data.materials.new(r); m.use_nodes = True
                m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = lin(col.get(r, "#241f26" if r == "sombre" else "#ffffff"))
                m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
                m2.materials.append(m)
            for p in m2.polygons:
                p.material_index = int(m2.uv_layers["UVMap"].data[p.loop_start].uv.x * 8)
            o = bpy.data.objects.new("t", m2); o.location = (i * 0.72, 0, -rang * 1.5); o.rotation_euler[2] = (0.35, 2.5)[rang]
            bpy.context.collection.objects.link(o)
    ob.hide_render = True
    sc = bpy.context.scene
    sc.world = bpy.data.worlds.new("w"); sc.world.color = (0.5, 0.6, 0.75)
    for e, rot in ((3.0, (0.9, 0.2, 0.5)),):
        s = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN")); s.data.energy = e; s.rotation_euler = rot; bpy.context.collection.objects.link(s)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); cam.data.type = "ORTHO"; cam.data.ortho_scale = 3.8; cam.location = (1.44, -6, -0.1); cam.rotation_euler = (math.pi / 2, 0, 0)
    bpy.context.collection.objects.link(cam); sc.camera = cam
    sc.render.engine = "CYCLES"; sc.cycles.samples = 16; sc.cycles.use_denoising = False; sc.render.resolution_x = 1300; sc.render.resolution_y = 1020; sc.view_settings.view_transform = "Standard"
    sc.render.filepath = args[0]; bpy.ops.render.render(write_still=True)
