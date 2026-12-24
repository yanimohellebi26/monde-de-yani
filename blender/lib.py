"""
Outils communs aux scripts Blender du Monde de Yani.

Repère : Blender a z en haut. L'export glTF donne au jeu (x, z, -y) : un point Blender
(x, y, z) arrive en jeu à (x, z, -y). Une rotation autour de z dans Blender devient la
même rotation autour de y dans le jeu.

Couleurs : un seul matériau « yani » qui lit static/yani/palette.png (128×4) par UV.
Chaque pièce reçoit des UV qui pointent sur le pixel de sa couleur. Les pièces lumineuses
utilisent les matériaux nommés du moteur (emissiveOrangeRadialGradient, etc.).
"""
import json
import math
import os
import struct
import zlib

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LAYOUT = json.load(open(os.path.join(HERE, "layout.json")))

PALETTE = [
    ("blanc", "#f4f1ea"), ("creme", "#f3e3c3"), ("sable", "#e8c98f"), ("pierre", "#d8d2c4"),
    ("pierreFonce", "#a9a091"), ("gris", "#6f7688"), ("ardoise", "#3d4558"), ("nuit", "#1f2536"),
    ("bois", "#b47b4c"), ("boisFonce", "#7a4f31"), ("ecorce", "#6d4c3a"), ("boisClair", "#d6a36f"),
    ("brique", "#b8614a"), ("briqueFonce", "#8e4636"), ("tuile", "#c75a4a"), ("tuileBleue", "#3f5d9c"),
    ("vertFonce", "#3f7d4a"), ("vert", "#5f9e4a"), ("vertClair", "#9cc45a"), ("olive", "#8fae6a"),
    ("bleu", "#4f7ee8"), ("bleuNuit", "#2a3f7a"), ("ciel", "#8fd3f5"), ("turquoise", "#5fd0c4"),
    ("rouge", "#e0483f"), ("orange", "#f08a3c"), ("jaune", "#f2cf4a"), ("or", "#d9a63a"),
    ("rose", "#f29ab8"), ("violet", "#7d55c7"), ("lavande", "#b9a5f0"), ("menthe", "#8fd8c0"),
    ("piste", "#c8553d"), ("ligne", "#f6efe4"), ("vitre", "#2b3a63"), ("metal", "#9aa3b5"),
    ("chrome", "#dfe4ee"), ("noir", "#1b1d26"), ("peau", "#c98e64"), ("cheveux", "#2a1d17"),
    ("hoodie", "#3b5aa8"), ("jogging", "#c5c8cf"), ("baskets", "#f4f4f4"), ("sac", "#b8a684"),
    ("eau", "#4fc3e0"), ("chaume", "#d1a55a"), ("papier", "#fff3dc"), ("saumon", "#f0a48a"),
    ("bleuPierre", "#7f93b5"), ("cuir", "#8a4b32"), ("feuille", "#4f8f3f"), ("sombre", "#2a2f3d"),
    ("asphalte", "#424a5e"), ("asphalteBord", "#d9d4c4"), ("roche", "#8f8c99"), ("rocheClaire", "#b3afba"),
    ("rocheFoncee", "#6c6978"), ("planche", "#a8703f"), ("plancheClaire", "#c58d55"), ("pneu", "#25262d"),
]
IDX = {n: i for i, (n, _) in enumerate(PALETTE)}

# Couleurs des salles (sols, tissus, verre) : rangées dans les cases 80 à 111 de la palette, pour que les
# couleurs ajoutées à la suite de PALETTE (cases 60 à 79 libres) ne les décalent pas, et sans toucher la fin de
# la palette (cases 117 à 127 : couleurs du personnage, dans une autre branche). Ajouter à la fin de la liste.
PALETTE_SALLES = [
    ("parquetMiel", "#cf9a62"), ("parquetMiel2", "#c48d57"), ("parquetMiel3", "#d9a870"), ("parquetJoint", "#9b6b41"),
    ("parquetBrun", "#a66f45"), ("parquetBrun2", "#99653d"), ("parquetBrun3", "#b27a4e"), ("parquetBrunJoint", "#6f472c"),
    ("tatami", "#bcbb7c"), ("tatami2", "#b1b271"), ("tatamiBord", "#33503f"), ("tatamiJoint", "#8d8f58"),
    ("marbre", "#ece6da"), ("marbre2", "#e1d9ca"), ("marbreVeine", "#c9bfae"), ("marbreJoint", "#b8ad9a"),
    ("gomme", "#333949"), ("gomme2", "#2c3140"), ("gommeJoint", "#20242f"), ("gommeGrain", "#59607a"),
    ("moquette", "#262d5c"), ("moquette2", "#2d3568"), ("moquetteNuit", "#191a2e"), ("moquetteNuit2", "#20213a"),
    ("terreCuite", "#c9744f"), ("terreCuiteFonce", "#a85a3b"), ("laiton", "#c79a45"), ("washi", "#f6e7c4"),
    ("indigo", "#27386e"), ("mousse", "#7c9a5e"), ("velours", "#a8262f"), ("veloursFonce", "#7d1b25"),
]
CASE_SALLES = 80
assert len(PALETTE) <= CASE_SALLES and CASE_SALLES + len(PALETTE_SALLES) <= 112
IDX.update({n: CASE_SALLES + i for i, (n, _) in enumerate(PALETTE_SALLES)})


# Couleurs de la place centrale (blender/place.py) : cases 60 à 69. Sol ocre de la place Bellecour, pavés
# gris de la promenade, pierre dorée du socle du CV, or sombre pour les ombres du lion.
PALETTE_PLACE = [
    ("ocre", "#cf8c5c"), ("ocre2", "#c68152"), ("ocre3", "#d89b6e"), ("ocreLigne", "#ecd3b2"),
    ("pave", "#9d9fa9"), ("pave2", "#8c8e99"), ("pave3", "#aeb0b8"),
    ("pierreDoree", "#e3be7c"), ("pierreDoreeOmbre", "#c99d5a"), ("orFonce", "#b3832b"),
]
CASE_PLACE = 60
assert len(PALETTE) <= CASE_PLACE and CASE_PLACE + len(PALETTE_PLACE) <= 70
IDX.update({n: CASE_PLACE + i for i, (n, _) in enumerate(PALETTE_PLACE)})


def hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


# Couleurs du personnage (blender/perso.py) : rangées à la fin de la palette, à partir de la case 127 en
# descendant, pour ne jamais décaler les cases du décor quand on en ajoute de ce côté-là.
PALETTE_PERSO = [
    ("sweatRoi", "#3d65bf"), ("sweatCote", "#3155a6"), ("jeanClair", "#86a4ba"), ("jeanOmbre", "#6b89a1"),
    ("peauYani", "#e3a981"), ("laine", "#e6dcc9"), ("oeilBrun", "#3b2417"), ("lin", "#c9b594"),
    ("linOmbre", "#ad9673"), ("daim", "#8a5a3b"), ("ecaille", "#6b4226"),
]
for _i, (_n, _) in enumerate(PALETTE_PERSO):
    IDX[_n] = 127 - _i

# Couleurs des voitures garées (blender/voitures.py) : cases 112 à 116, entre les salles et le personnage.
PALETTE_VOITURES = [
    ("cobalt", "#2b53c6"), ("nacre", "#eef1f6"), ("rougeCourse", "#d62f3a"), ("cyanVif", "#3fd6ec"),
    ("carbone", "#2c2f38"),
]
CASE_VOITURES = 112
assert CASE_VOITURES + len(PALETTE_VOITURES) <= 127 - len(PALETTE_PERSO) + 1
IDX.update({n: CASE_VOITURES + i for i, (n, _) in enumerate(PALETTE_VOITURES)})


# Couleurs de l'archipel (blender/archipel.py : phare, labo IA, îlot) : cases 70 à 79.
PALETTE_ARCHIPEL = [
    ("phareBleu", "#2f5fc0"), ("phareRouge", "#c8463a"), ("betonLabo", "#eceff2"), ("betonLaboOmbre", "#cdd5de"),
    ("chene", "#c8935a"), ("cheneFonce", "#a87644"), ("bleuLabo", "#3d6fd0"), ("serveur", "#2b3550"),
    ("rocheIlot", "#7d8496"), ("lavandeIlot", "#9a86e0"),
]
CASE_ARCHIPEL = 70
assert len(PALETTE) <= CASE_ARCHIPEL and CASE_ARCHIPEL + len(PALETTE_ARCHIPEL) <= 80
IDX.update({n: CASE_ARCHIPEL + i for i, (n, _) in enumerate(PALETTE_ARCHIPEL)})


# Suite de la palette, cases 128 à 255, une plage par chantier du sprint 3 (ajouts seulement, dans sa plage) :
# place-labo 128-159, terrains 160-191, biomes 192-239, conduite 240-255.
PALETTE_SUITE = {}


def ajouter_couleurs(debut, couleurs):
    """couleurs : [(nom, "#rrggbb")] rangées à partir de la case debut (>= 128)"""
    for k, (nom, c) in enumerate(couleurs):
        assert 128 <= debut + k < 256 and debut + k not in PALETTE_SUITE, (nom, debut + k)
        PALETTE_SUITE[debut + k] = c
        IDX[nom] = debut + k


def charger_palettes():
    """importe les modules blender/palette_*.py (un par chantier : ils appellent ajouter_couleurs dans leur plage).
    Ainsi palette.png est complet quel que soit le script qui l'écrit."""
    import glob
    import importlib
    for chemin in sorted(glob.glob(os.path.join(HERE, "palette_*.py"))):
        importlib.import_module(os.path.splitext(os.path.basename(chemin))[0])


def write_palette(path):
    """PNG 128×4 écrit à la main (pas de dépendance)"""
    charger_palettes()
    w, h = 128, 4
    # case -> couleur ; les cases libres restent magenta (une couleur oubliée se voit tout de suite)
    cases = {i: c for i, (_, c) in enumerate(PALETTE)}
    cases.update({CASE_SALLES + i: c for i, (_, c) in enumerate(PALETTE_SALLES)})
    cases.update({CASE_PLACE + i: c for i, (_, c) in enumerate(PALETTE_PLACE)})
    cases.update({127 - i: c for i, (_, c) in enumerate(PALETTE_PERSO)})
    cases.update({CASE_ARCHIPEL + i: c for i, (_, c) in enumerate(PALETTE_ARCHIPEL)})
    cases.update({CASE_VOITURES + i: c for i, (_, c) in enumerate(PALETTE_VOITURES)})
    # Cases 128 à 255 (PALETTE_SUITE) : lignes 0 et 3, lues en v = 0,125. Les cases 0 à 127 restent sur les
    # lignes 1 et 2, lues en v = 0,5 : les modèles déjà exportés ne changent pas, quel que soit le sens de v.
    cases.update(PALETTE_SUITE)
    rows = []
    for ligne in range(h):
        base = 128 if ligne in (0, 3) else 0
        row = bytearray([0])
        for i in range(w):
            row += bytes(hex_rgb(cases[base + i]) if base + i in cases else (255, 0, 255))
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "wb").write(png)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name):
    m = bpy.data.materials.get(name)
    if not m:
        m = bpy.data.materials.new(name)
    return m


def new_object(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def colorize(ob, col=None, mat=None):
    """col : nom de couleur de la palette ; mat : matériau nommé du moteur (lumineux)"""
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    if col:
        i = IDX[col]
        u, v = ((i % 128) + 0.5) / 128, (0.125 if i >= 128 else 0.5)
        for d in me.uv_layers.active.data:
            d.uv = (u, v)
        me.materials.clear()
        me.materials.append(material("yani"))
    else:
        # matériau lumineux : UV au centre du dégradé (couleur pleine)
        for d in me.uv_layers.active.data:
            d.uv = (0.5, 0.5)
        me.materials.clear()
        me.materials.append(material(mat))
    return ob


def add_bevel(ob, width, segments=2, angle=35):
    if width <= 0:
        return ob
    m = ob.modifiers.new("bevel", "BEVEL")
    m.width = width
    m.segments = segments
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(angle)
    return ob


def place(ob, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    ob.location = loc
    ob.rotation_euler = rot
    if parent is not None:
        ob.parent = parent
    return ob


def box(name, size, loc, col=None, mat=None, bevel=0.0, seg=2, rot=(0, 0, 0), parent=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    ob = new_object(name, bm)
    colorize(ob, col, mat)
    add_bevel(ob, bevel, seg)
    return place(ob, loc, rot, parent)


def cyl(name, r, h, loc, col=None, mat=None, axis="Z", verts=16, r2=None, bevel=0.0, seg=2, rot=None, parent=None, caps=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=caps, cap_tris=False, segments=verts, radius1=r, radius2=r if r2 is None else r2, depth=h)
    if axis == "X":
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, "Y"))
    elif axis == "Y":
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, "X"))
    ob = new_object(name, bm)
    colorize(ob, col, mat)
    add_bevel(ob, bevel, seg)
    return place(ob, loc, rot or (0, 0, 0), parent)


def sphere(name, r, loc, col=None, mat=None, subdiv=2, scale=(1, 1, 1), parent=None, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=r)
    bmesh.ops.scale(bm, vec=Vector(scale), verts=bm.verts)
    ob = new_object(name, bm)
    colorize(ob, col, mat)
    if smooth:
        for p in ob.data.polygons:
            p.use_smooth = True
    return place(ob, loc, (0, 0, 0), parent)


def torus(name, R, r, loc, col=None, mat=None, rot=(0, 0, 0), major=24, minor=8, parent=None):
    bm = bmesh.new()
    verts = []
    for i in range(major):
        a = i / major * math.tau
        ring = []
        for j in range(minor):
            b = j / minor * math.tau
            p = Vector(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
            ring.append(bm.verts.new(p))
        verts.append(ring)
    for i in range(major):
        for j in range(minor):
            a, b = verts[i][j], verts[(i + 1) % major][j]
            c, d = verts[(i + 1) % major][(j + 1) % minor], verts[i][(j + 1) % minor]
            bm.faces.new((a, b, c, d))
    ob = new_object(name, bm)
    colorize(ob, col, mat)
    for p in ob.data.polygons:
        p.use_smooth = True
    return place(ob, loc, rot, parent)


def gable(name, w, d, h, loc, col=None, mat=None, overhang=0.0, bevel=0.0, parent=None, rot=(0, 0, 0)):
    """toit à deux pans : faîtage le long de y"""
    bm = bmesh.new()
    hw, hd = w / 2 + overhang, d / 2 + overhang
    v = [bm.verts.new(p) for p in [(-hw, -hd, 0), (hw, -hd, 0), (0, -hd, h), (-hw, hd, 0), (hw, hd, 0), (0, hd, h)]]
    for f in [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (0, 2, 5, 3)]:
        bm.faces.new([v[i] for i in f])
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_object(name, bm)
    colorize(ob, col, mat)
    add_bevel(ob, bevel, 2)
    return place(ob, loc, rot, parent)


def hip(name, w, d, h, loc, col=None, top=0.35, overhang=0.0, parent=None, mat=None):
    """toit en croupe (tronc de pyramide) : le dessus fait « top » fois la base"""
    bm = bmesh.new()
    hw, hd = w / 2 + overhang, d / 2 + overhang
    tw, td = hw * top, max(hd - (hw - tw), hd * top)
    b = [bm.verts.new(p) for p in [(-hw, -hd, 0), (hw, -hd, 0), (hw, hd, 0), (-hw, hd, 0)]]
    t = [bm.verts.new(p) for p in [(-tw, -td, h), (tw, -td, h), (tw, td, h), (-tw, td, h)]]
    bm.faces.new(b[::-1])
    bm.faces.new(t)
    for i in range(4):
        bm.faces.new((b[i], b[(i + 1) % 4], t[(i + 1) % 4], t[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_object(name, bm)
    colorize(ob, col, mat)
    return place(ob, loc, (0, 0, 0), parent)


def arch_window(prefix, x, y, z, w, h, frame_col="pierre", glass_mat="emissiveOrangeRadialGradient", parent=None, depth=0.25):
    """fenêtre en arc sur une façade orientée -y (y = plan de la façade)"""
    parts = []
    parts.append(box(prefix + "Cadre", (w + 0.3, depth, h + 0.2), (x, y - 0.02, z), frame_col, parent=parent))
    parts.append(cyl(prefix + "CadreArc", w / 2 + 0.15, depth, (x, y - 0.02, z + h / 2), frame_col, axis="Y", verts=14, parent=parent))
    parts.append(box(prefix + "Vitre", (w, depth, h), (x, y - 0.06, z), mat=glass_mat, parent=parent))
    parts.append(cyl(prefix + "VitreArc", w / 2, depth, (x, y - 0.06, z + h / 2), mat=glass_mat, axis="Y", verts=14, parent=parent))
    return parts


def empty(name, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), parent=None, kind="PLAIN_AXES", **props):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_type = kind
    ob.empty_display_size = 0.5
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.scale = scale
    ob.rotation_euler = rot
    if parent is not None:
        ob.parent = parent
    for k, v in props.items():
        ob[k] = v
    return ob


def collider(parent, size, loc=(0, 0, 0), rot=(0, 0, 0), name="cuboid"):
    """boîte de collision (échelle = taille), relative au parent"""
    return empty(name, loc, size, rot, parent, kind="CUBE")


def tube(parent, r, h, loc=(0, 0, 0), name="tube"):
    """cylindre de collision vertical : échelle x = diamètre, z (Blender) = hauteur"""
    return empty(name, loc, (2 * r, 2 * r, h), (0, 0, 0), parent, kind="CUBE")


def join(name, objs):
    objs = [o for o in objs if o is not None]
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in objs:
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        for m in list(o.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
        o.select_set(False)
    # garder les parents d'origine hors du calcul : on joint dans le repère monde
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    ob = bpy.context.active_object
    ob.name = name
    ob.data.name = name
    return ob


def polar(angle_deg, r):
    """position au sol (x, z) du jeu pour un angle (0 = nord, sens horaire)"""
    a = math.radians(angle_deg)
    return r * math.sin(a), -r * math.cos(a)


def game_to_blender(x, y, z):
    return (x, -z, y)


def select_tree(roots):
    for o in bpy.context.selected_objects:
        o.select_set(False)

    def rec(o):
        o.select_set(True)
        for c in o.children:
            rec(c)

    for r in roots:
        rec(r)


def export(path, roots):
    select_tree(roots)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_extras=True,
        export_normals=True,
        export_texcoords=True,
        export_materials="EXPORT",
        export_animations=False,
    )
    print("export", os.path.relpath(path, ROOT))


# ---------------------------------------------------------------- assemblage

def put(parts, P=(0, 0, 0), rz=0.0):
    """déplace et tourne (autour de z) une liste de pièces construites autour de l'origine"""
    M = Matrix.Translation(Vector(P)) @ Matrix.Rotation(rz, 4, "Z")
    for o in parts:
        if o.parent is None:
            o.matrix_basis = M @ o.matrix_basis
    return parts


def merge(name, parts):
    """fusionne des pièces (modificateurs appliqués) en un seul maillage placé à l'origine"""
    parts = [o for o in parts if o is not None]
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    mats = []
    for o in parts:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        me.transform(o.matrix_world)
        if o.matrix_world.determinant() < 0:
            me.flip_normals()
        remap = []
        for m in me.materials:
            names = [x.name for x in mats]
            if m.name not in names:
                mats.append(m)
                names.append(m.name)
            remap.append(names.index(m.name))
        for p in me.polygons:
            p.material_index = remap[p.material_index] if remap else 0
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    for o in parts:
        data = o.data
        bpy.data.objects.remove(o)
        if data is not None and data.users == 0:
            bpy.data.meshes.remove(data)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def face_uv(ob):
    """UV 0..1 sur chaque face (pour les dégradés radiaux et les images)"""
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv = me.uv_layers.active.data
    for p in me.polygons:
        n = p.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = [i for i in range(3) if i != ax]
        cs = [me.vertices[me.loops[li].vertex_index].co for li in p.loop_indices]
        lo_a, hi_a = min(c[a] for c in cs), max(c[a] for c in cs)
        lo_b, hi_b = min(c[b] for c in cs), max(c[b] for c in cs)
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co
            u = (c[a] - lo_a) / max(hi_a - lo_a, 1e-6)
            v = (c[b] - lo_b) / max(hi_b - lo_b, 1e-6)
            # la face qui regarde -y (ou +x) doit se lire dans le bon sens
            if (ax == 1 and n[1] > 0) or (ax == 0 and n[0] < 0):
                u = 1 - u
            uv[li].uv = (u, v)
    return ob


def glow(name, size, loc, mat="emissiveOrangeRadialGradient", rot=(0, 0, 0)):
    """boîte lumineuse : dégradé radial centré sur chaque face"""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    ob = new_object(name, bm)
    me = ob.data
    me.materials.append(material(mat))
    face_uv(ob)
    return place(ob, loc, rot)


def texte2(name, fr, en, size, loc, **kw):
    """texte en deux langues au même endroit : chaque objet porte « langue » (Fr ou En) et sort de la
    fusion ; le jeu retire celui de l'autre langue au chargement (sources/yani/Batiments.js)"""
    if fr == en:
        return [texte(name, fr, size, loc, **kw)]
    a, b = texte(name, fr, size, loc, **kw), texte(name, en, size, loc, **kw)
    a["langue"], b["langue"] = "Fr", "En"
    return [a, b]


def langues(listes):
    """retire des listes les objets bilingues et les renvoie"""
    sortis = []
    for liste in listes:
        garde = [o for o in liste if o is None or not o.get("langue")]
        sortis += [o for o in liste if o is not None and o.get("langue")]
        liste[:] = garde
    return sortis


def image_plane(name, w, h, loc, rot=(0, 0, 0), mat="image"):
    """plan vertical (normale -y) avec des UV 0..1, pour une image posée par le code"""
    bm = bmesh.new()
    v = [bm.verts.new(p) for p in [(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)]]
    f = bm.faces.new(v)
    bm.normal_update()
    if f.normal.y > 0:
        f.normal_flip()
    ob = new_object(name, bm)
    me = ob.data
    uvl = me.uv_layers.new(name="UVMap").data
    for li in me.polygons[0].loop_indices:
        co = me.vertices[me.loops[li].vertex_index].co
        uvl[li].uv = (co.x / w + 0.5, co.z / h + 0.5)
    me.materials.append(material(mat))
    return place(ob, loc, rot)


def police():
    """la police grasse de l'interface (static/fonts) : des lettres épaisses, nettes de loin et de nuit"""
    chemin = os.path.join(ROOT, "static", "fonts", "Pally-Bold.ttf")
    for f in bpy.data.fonts:
        if os.path.basename(f.filepath) == "Pally-Bold.ttf":
            return f
    return bpy.data.fonts.load(chemin)


def texte(name, body, size, loc, rot=(math.pi / 2, 0, 0), col=None, mat=None, depth=0.08, align="CENTER"):
    """texte 3D (police intégrée de Blender) converti en maillage ; par défaut il regarde -y"""
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.font = police()
    # courbes peu subdivisées : une lettre ronde tient en quelques segments à l'échelle du jeu, et les textes
    # pesaient à eux seuls des dizaines de milliers de triangles
    cu.resolution_u = 4 if size >= 0.45 else 3
    cu.extrude = depth / 2
    cu.align_x = align
    cu.align_y = "CENTER"
    tmp = bpy.data.objects.new(name + "Tmp", cu)
    bpy.context.scene.collection.objects.link(tmp)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        me.materials.append(material(mat))
        face_uv(ob)
    else:
        colorize(ob, col)
    return place(ob, loc, rot)


def frustum(name, w0, d0, w1, d1, h, loc, col=None, mat=None, ouvert=False):
    """tronc de pyramide : base w0×d0, dessus w1×d1 ; ouvert = sans dessus ni dessous (une jupe de toit
    qu'on ne voit pas depuis l'intérieur du bâtiment)"""
    bm = bmesh.new()
    b = [bm.verts.new(p) for p in [(-w0 / 2, -d0 / 2, 0), (w0 / 2, -d0 / 2, 0), (w0 / 2, d0 / 2, 0), (-w0 / 2, d0 / 2, 0)]]
    t = [bm.verts.new(p) for p in [(-w1 / 2, -d1 / 2, h), (w1 / 2, -d1 / 2, h), (w1 / 2, d1 / 2, h), (-w1 / 2, d1 / 2, h)]]
    if not ouvert:
        bm.faces.new(b[::-1])
        bm.faces.new(t)
    for i in range(4):
        bm.faces.new((b[i], b[(i + 1) % 4], t[(i + 1) % 4], t[i]))
    if not ouvert:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_object(name, bm)
    colorize(ob, col, mat)
    return place(ob, loc)


def ceinture(name, w, d, h, loc, col=None, ep=0.45, bevel=0.0):
    """cadre creux qui fait le tour d'un bâtiment (bandeau, corniche, poutre) : vu de dehors comme une
    boîte pleine, mais l'intérieur de la pièce reste dégagé"""
    x, y, z = loc
    return [
        box(name, (w, ep, h), (x, y - d / 2 + ep / 2, z), col, bevel=bevel),
        box(name, (w, ep, h), (x, y + d / 2 - ep / 2, z), col, bevel=bevel),
        box(name, (ep, d - 2 * ep, h), (x - w / 2 + ep / 2, y, z), col, bevel=bevel),
        box(name, (ep, d - 2 * ep, h), (x + w / 2 - ep / 2, y, z), col, bevel=bevel),
    ]


def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


# ------------------------------------------------------------------ lumières et caméra

# la caméra par défaut regarde depuis le nord-est (View.js : theta = 0,82 π). Une pièce posée avec
# cette rotation autour de z montre sa face avant (-y) à la caméra.
VERS_CAMERA = math.pi * 0.82

# matériaux lumineux unis (sources/yani/Materiaux.js) : enseignes et textes lisibles de nuit
LUMINEUX = {"blanc": "emissiveEnseigneBlanc", "or": "emissiveEnseigneOr", "rose": "emissiveEnseigneRose",
            "cyan": "emissiveEnseigneCyan", "rouge": "emissiveEnseigneRouge", "vert": "emissiveEnseigneVert",
            "ecran": "emissiveEcran", "eau": "eauPiscine"}

# Matériaux reliés au cycle jour/nuit par le jeu (sources/yani/Vitres.js). Le GLB porte une couleur de base :
# si le jeu ne connaît pas le nom, il en fait un matériau éclairé de cette couleur (Materials.getFromName),
# c'est le repli.
#   emissiveVitre, emissiveVitreRose, emissiveVitreBleue : vitres allumées la nuit (crème, rose, bleutée) ;
#   les mêmes noms suivis de B : vitres qui restent éteintes ; emissiveLanterne : lampe du dehors.
VITRES = {"or": "emissiveVitre", "rose": "emissiveVitreRose", "cyan": "emissiveVitreBleue", "ecran": "emissiveVitreBleue"}
REPLI = {"emissiveLanterne": "#e8d3a8"}
for _nom in VITRES.values():
    REPLI[_nom] = REPLI[_nom + "B"] = "#86a9cc"
# lumignons de la Fête des Lumières (sources/yani/FeteLumieres.js)
REPLI["lumignonVerre"] = "#8a5a3a"
REPLI["lumignonFlamme"] = "#ffe7bd"


def materiau_repli(name):
    """matériau nommé du jeu, avec sa couleur de repli dans le GLB"""
    m = material(name)
    if not m.get("repli"):
        r, g, b = (((c / 255) ** 2.2) for c in hex_rgb(REPLI[name]))
        m.use_nodes = True
        bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (r, g, b, 1)
        m.diffuse_color = (r, g, b, 1)
        m["repli"] = 1
    return m

LUMIERES = []


def lumiere(x, z, couleur="chaud", rayon=5.0, force=1.0, salle=None):
    """source de lumière peinte dans la carte des halos (scripts/lumieres.py) ; x, z en coordonnées du jeu.
    salle = identifiant du bâtiment si la source est à l'intérieur (carte des salles)"""
    LUMIERES.append({"x": round(x, 2), "z": round(z, 2), "c": couleur, "r": rayon, "f": force, "salle": salle})


def ecrire_lumieres(nom):
    import json
    json.dump(LUMIERES, open(os.path.join(ROOT, "blender", f"lumieres-{nom}.json"), "w"), separators=(",", ":"))
    print(f"lumieres-{nom}.json : {len(LUMIERES)} sources")


# Sprint 3, biomes : les cases 192 à 239 (blender/palette_biomes.py) sont remplies par tout script qui importe lib,
# pour que write_palette ne les laisse pas en magenta quand un autre script réécrit la palette.
try:
    import palette_biomes  # noqa: E402,F401
except ImportError:
    pass
