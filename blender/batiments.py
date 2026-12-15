"""
Les neuf bâtiments de l'île, intérieurs compris.

    blender -b --factory-startup --python blender/batiments.py

Écrit static/yani/batiments.glb : une racine par bâtiment (nom = id) placée selon layout.json,
sans rotation. Chaque racine contient :
  basPhysicalFixed__id   socle, murs bas, porte, mobilier (+ boîtes de collision « cuboid »)
  refHaut__id            murs hauts, fenêtres, toit, enseigne : le jeu le soulève quand on entre
  refZoneBounding__id    zone « je suis dedans » (rayon = échelle x)
  refZoneFrustum__id     zone de visibilité
  refPoint<Nom>__id      points d'interaction (contenu)
  image<Nom>__id         plans d'image (affiches, toiles, pochettes...) remplis par le code
  <nom>PhysicalDynamic__id  objets qu'on peut bousculer
Le suffixe __id garde les noms uniques dans Blender ; le jeu le retire au chargement.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from lib import (LAYOUT, ROOT, box, ceinture, collider, colorize, cyl, empty, export, face_uv, frustum, gable, glow,  # noqa: E402
                 image_plane, langues, merge, polar, put, reset, sphere, texte, texte2, torus, tris, tube, write_palette)
import mobilier as M  # noqa: E402

PI = math.pi
R = random.Random(3)
F = 0.3            # dessus du socle
T = 0.3            # épaisseur des murs
CUT = F + 1.2      # hauteur des murs bas (vue en coupe)
DW, DH = 1.7, 2.7  # porte


class Bat:
    def __init__(self, bid, H):
        spec = next(b for b in LAYOUT["buildings"] if b["id"] == bid)
        self.id, self.w, self.d, self.H = bid, spec["w"], spec["d"], H
        self.angle, self.x, self.z = spec["angle"], spec["x"], spec["z"]
        self.bas, self.haut, self.cols = [], [], []
        self.dyn, self.images, self.points = [], [], []
        self.n = 0

    # ---------- ajout
    def add(self, kit, P=(0, 0, 0), rz=0.0, ou="bas"):
        parts, cols = kit if isinstance(kit, tuple) else (kit, [])
        P = (P[0], P[1], P[2] if len(P) > 2 else F)
        put(parts, P, rz)
        (self.bas if ou == "bas" else self.haut).extend(parts)
        Mx = Matrix.Translation(Vector(P)) @ Matrix.Rotation(rz, 4, "Z")
        for size, c in cols:
            self.cols.append((size, tuple(Mx @ Vector(c)), rz))
        return parts

    def solid(self, size, loc, rz=0.0):
        self.cols.append((size, loc, rz))

    def split(self, name, size, loc, col, bevel=0.0):
        """pièce verticale coupée à la hauteur CUT : bas visible toujours, haut soulevé"""
        x, y, z = loc
        z0, z1 = z - size[2] / 2, z + size[2] / 2
        if z1 <= CUT:
            self.bas.append(box(name, size, loc, col, bevel=bevel))
        elif z0 >= CUT:
            self.haut.append(box(name, size, loc, col, bevel=bevel))
        else:
            self.bas.append(box(name, (size[0], size[1], CUT - z0), (x, y, (z0 + CUT) / 2), col))
            self.haut.append(box(name, (size[0], size[1], z1 - CUT), (x, y, (CUT + z1) / 2), col))

    def image(self, nom, w, h, P, rz=0.0, lift=0.0):
        o = image_plane(f"image{nom}__{self.id}", w, h, (0, -lift, 0))
        put([o], P, rz)
        self.images.append(o)
        return o

    def point(self, nom, x, y, z=F + 1.4):
        self.points.append((nom, (x, y, z)))

    def dynamic(self, nom, parts, size, P, rz=0.0, mass=0.5, shape="cuboid"):
        self.n += 1
        o = merge(f"{nom}{self.n}PhysicalDynamic__{self.id}", parts)
        o["mass"] = mass
        if shape == "ball":
            empty("ball", (0, 0, size[2] / 2), (size[2], size[2], size[2]), parent=o)
        else:
            collider(o, size, (0, 0, size[2] / 2))
        o.location = (P[0], P[1], P[2] if len(P) > 2 else F)
        o.rotation_euler.z = rz
        self.dyn.append(o)

    # ---------- enveloppe
    def face(self, face, u, z):
        hw, hd = self.w / 2, self.d / 2
        return {"front": ((u, -hd, z), 0.0), "back": ((-u, hd, z), PI),
                "left": ((-hw, u, z), -PI / 2), "right": ((hw, -u, z), PI / 2)}[face]

    def shell(self, mur, sol, socle="pierre", porte="boisFonce", plinthe=None, mur_haut=None):
        w, d, H = self.w, self.d, self.H
        hw, hd = w / 2, d / 2
        mur_haut = mur_haut or mur
        self.bas.append(box("socle", (w + 0.8, d + 0.8, F), (0, 0, F / 2), socle, bevel=0.05))
        self.bas.append(box("marche", (DW + 1.6, 0.7, F * 0.5), (0, -hd - 0.75, F * 0.25), socle, bevel=0.04))
        self.bas.append(box("sol", (w - 2 * T + 0.02, d - 2 * T + 0.02, 0.03), (0, 0, F + 0.015), sol))
        self.solid((w + 0.8, d + 0.8, F), (0, 0, F / 2))

        def murs(z0, z1, col, partie):
            hz = z1 - z0
            zc = (z0 + z1) / 2
            seg = [
                ((w, T, hz), (0, hd - T / 2, zc)),
                ((T, d - 2 * T, hz), (-hw + T / 2, 0, zc)),
                ((T, d - 2 * T, hz), (hw - T / 2, 0, zc)),
                ((hw - DW / 2, T, hz), (-(hw + DW / 2) / 2, -hd + T / 2, zc)),
                ((hw - DW / 2, T, hz), ((hw + DW / 2) / 2, -hd + T / 2, zc)),
            ]
            for size, loc in seg:
                partie.append(box("mur", size, loc, col))

        murs(F, CUT, mur, self.bas)
        murs(CUT, H, mur_haut, self.haut)
        self.haut.append(box("linteau", (DW, T, H - (F + DH)), (0, -hd + T / 2, (F + DH + H) / 2), mur_haut))
        # dessus des murs bas (la tranche visible quand on est dedans)
        for size, loc in [((w, T + 0.04, 0.05), (0, hd - T / 2, CUT)), ((T + 0.04, d, 0.05), (-hw + T / 2, 0, CUT)),
                          ((T + 0.04, d, 0.05), (hw - T / 2, 0, CUT)),
                          ((hw - DW / 2, T + 0.04, 0.05), (-(hw + DW / 2) / 2, -hd + T / 2, CUT)),
                          ((hw - DW / 2, T + 0.04, 0.05), ((hw + DW / 2) / 2, -hd + T / 2, CUT))]:
            self.bas.append(box("arase", size, loc, "creme"))
        if plinthe:
            for size, loc in [((w + 0.1, T + 0.1, 0.3), (0, hd - T / 2, F + 0.15)),
                              ((T + 0.1, d + 0.1, 0.3), (-hw + T / 2, 0, F + 0.15)),
                              ((T + 0.1, d + 0.1, 0.3), (hw - T / 2, 0, F + 0.15)),
                              ((hw - DW / 2 - 0.1, T + 0.1, 0.3), (-(hw + DW / 2 + 0.1) / 2, -hd + T / 2, F + 0.15)),
                              ((hw - DW / 2 - 0.1, T + 0.1, 0.3), ((hw + DW / 2 + 0.1) / 2, -hd + T / 2, F + 0.15))]:
                self.bas.append(box("plinthe", size, loc, plinthe))
        # collisions : murs pleine hauteur
        for size, loc in [((w, T, H - F), (0, hd - T / 2, (F + H) / 2)), ((T, d, H - F), (-hw + T / 2, 0, (F + H) / 2)),
                          ((T, d, H - F), (hw - T / 2, 0, (F + H) / 2)),
                          ((hw - DW / 2, T, H - F), (-(hw + DW / 2) / 2, -hd + T / 2, (F + H) / 2)),
                          ((hw - DW / 2, T, H - F), ((hw + DW / 2) / 2, -hd + T / 2, (F + H) / 2))]:
            self.solid(size, loc)
        # chambranle et portes ouvertes vers l'intérieur : coupés à la hauteur des murs bas,
        # sinon ils dépassent et bouchent la vue de la pièce
        hb = CUT - F
        for sx in (-1, 1):
            xj = sx * (DW / 2 + 0.08)
            self.bas.append(box("chambranle", (0.16, T + 0.14, hb), (xj, -hd + T / 2, F + hb / 2), porte, bevel=0.02))
            self.haut.append(box("chambranle", (0.16, T + 0.14, DH - hb), (xj, -hd + T / 2, CUT + (DH - hb) / 2), porte, bevel=0.02))
            xb, yb = sx * (DW / 2 - 0.05), -hd + T + DW / 4
            self.bas.append(box("battant", (0.07, DW / 2 - 0.04, hb - 0.04), (xb, yb, F + 0.04 + (hb - 0.04) / 2), porte, bevel=0.015))
            self.haut.append(box("battant", (0.07, DW / 2 - 0.04, DH - 0.08 - hb), (xb, yb, CUT + (DH - 0.08 - hb) / 2), porte, bevel=0.015))
            self.bas.append(sphere("poignee", 0.04, (sx * (DW / 2 - 0.1), -hd + T + DW / 2 - 0.1, F + 1.05), "or", subdiv=1))
        self.haut.append(box("chambranle", (DW + 0.32, T + 0.14, 0.18), (0, -hd + T / 2, F + DH + 0.09), porte, bevel=0.02))
        self.bas.append(box("paillasson", (DW, 0.6, 0.02), (0, -hd - 0.3, F + 0.01), "cuir"))

    def window(self, face, u, zc, ww, wh, cadre="blanc", verre="emissiveOrangeRadialGradient", arc=False, croisillon=True, appui=True):
        p = [box("cadre", (ww + 0.24, T + 0.1, wh + 0.24), (0, 0, 0), cadre, bevel=0.025),
             glow("vitre", (ww, T + 0.16, wh), (0, 0, 0), verre)]
        if appui:
            p.append(box("appui", (ww + 0.45, T + 0.34, 0.1), (0, -0.03, -wh / 2 - 0.15), cadre, bevel=0.02))
        if arc:
            p.append(cyl("arc", ww / 2 + 0.12, T + 0.1, (0, 0, wh / 2), cadre, axis="Y", verts=18))
            g = cyl("vitreArc", ww / 2, T + 0.14, (0, 0, wh / 2), mat=verre, axis="Y", verts=18)
            face_uv(g)
            p.append(g)
        if croisillon:
            for s in (-1, 1):
                p.append(box("meneau", (0.06, 0.04, wh + (ww / 2 if arc else 0)), (0, s * (T / 2 + 0.09), (ww / 4 if arc else 0)), cadre))
                p.append(box("traverse", (ww, 0.04, 0.06), (0, s * (T / 2 + 0.09), wh * 0.12), cadre))
        P, rz = self.face(face, u, zc)
        put(p, P, rz)
        self.haut.extend(p)

    def roof_flat(self, col, bord, h=0.25, parapet=0.45, debord=0.25):
        w, d, H = self.w, self.d, self.H
        self.haut.append(box("toit", (w + 2 * debord, d + 2 * debord, h), (0, 0, H + h / 2), col))
        if parapet:
            for size, loc in [((w + 2 * debord, 0.3, parapet), (0, -(d / 2 + debord) + 0.15, H + h + parapet / 2)),
                              ((w + 2 * debord, 0.3, parapet), (0, (d / 2 + debord) - 0.15, H + h + parapet / 2)),
                              ((0.3, d + 2 * debord, parapet), (-(w / 2 + debord) + 0.15, 0, H + h + parapet / 2)),
                              ((0.3, d + 2 * debord, parapet), ((w / 2 + debord) - 0.15, 0, H + h + parapet / 2))]:
                self.haut.append(box("parapet", size, loc, bord, bevel=0.03))
        return H + h

    def sign(self, txt, size, z, plaque="bleuNuit", lettres="or", pw=None, ph=None, y=None, mat=None, face="front", u=0.0):
        """enseigne ; txt peut être (français, anglais)"""
        hd = self.d / 2
        fr, en = txt if isinstance(txt, tuple) else (txt, txt)
        pw = pw or max(len(fr), len(en)) * size * 0.72 + 0.6
        ph = ph or size * 1.7
        parts = []
        if plaque:
            parts.append(box("enseigne", (pw, 0.14, ph), (0, -0.07, 0), plaque, bevel=0.03))
        parts += texte2("lettres", fr, en, size, (0, -0.16, 0), col=None if mat else lettres, mat=mat, depth=0.07)
        P, rz = self.face(face, u, z)
        P = (P[0], P[1] if y is None else y, P[2])
        put(parts, P, rz)
        self.haut.extend(parts)

    # ---------- export
    def build(self):
        gx, gz = self.x, self.z
        root = empty(self.id, (gx, -gz, 0))
        # dimensions lues par le jeu (caméra d'intérieur) : extras glTF -> userData
        root["largeur"], root["profondeur"], root["hauteur"] = self.w, self.d, self.H
        root["sol"], root["mur"] = F, T
        rot = Matrix.Rotation(-math.radians(self.angle), 4, "Z")
        textes = langues([self.haut, self.bas])
        bas = merge(f"basPhysicalFixed__{self.id}", self.bas)
        for size, loc, rz in self.cols:
            collider(bas, size, loc, (0, 0, rz))
        # plafond réel : le bas de la plus basse pièce du haut qui couvre le milieu de la salle
        # (un rayon vertical tiré depuis quelques points de la salle)
        plafond = self.H
        bpy.context.view_layer.update()
        for o in self.haut:
            inv = o.matrix_world.inverted()
            for sx, sy in ((0.3, 0.2), (-1.5, 1.1), (1.2, -1.4)):
                depart = inv @ Vector((sx, sy, CUT))
                haut_ = inv @ Vector((sx, sy, CUT + 1)) - depart
                ok, loc, _, _ = o.ray_cast(depart, haut_.normalized())
                if ok:
                    plafond = min(plafond, (o.matrix_world @ loc).z)
        root["plafond"] = round(plafond, 3)
        print(f"{self.id:8s} plafond {plafond:.2f} (H {self.H})")
        haut = merge(f"refHaut__{self.id}", self.haut)
        # enseignes en deux langues : enfants du haut (elles disparaissent avec lui), le jeu garde la bonne
        for k, o in enumerate(textes):
            o.name = f"langue{o['langue']}{k}__{self.id}"
            o.parent = haut
            o.matrix_parent_inverse.identity()
        stats = (tris(bas), tris(haut))
        tops = [bas, haut] + self.images + self.dyn
        rb = min(self.w, self.d) / 2 - 0.5
        tops.append(empty(f"refZoneBounding__{self.id}", (0, 0, 1), (rb, rb, rb)))
        rf = math.hypot(self.w, self.d) / 2 + 6
        tops.append(empty(f"refZoneFrustum__{self.id}", (0, 0, 0), (rf, rf, rf)))
        for nom, loc in self.points:
            tops.append(empty(f"refPoint{nom}__{self.id}", loc))
        # porte (pour le jeu : sortir, sonner...)
        tops.append(empty(f"refPorte__{self.id}", (0, -self.d / 2 - 1.2, F)))
        bpy.context.view_layer.update()
        for o in tops:
            o.matrix_basis = rot @ o.matrix_basis
            o.parent = root
            o.matrix_parent_inverse.identity()
        dyn_tris = sum(tris(o) for o in self.dyn)
        print(f"{self.id:8s} bas {stats[0]:6d}  haut {stats[1]:6d}  dyn {dyn_tris:5d}  images {len(self.images)}  points {len(self.points)}  collisions {len(self.cols)}")
        return root


def column(B, x, y, r, h0, h1, col, base="pierre"):
    B.bas.append(box("base", (r * 2.6, r * 2.6, 0.22), (x, y, h0 + 0.11), base, bevel=0.03))
    z0, z1 = h0 + 0.22, h1 - 0.22
    if z0 < CUT:
        B.bas.append(cyl("fut", r, CUT - z0, (x, y, (z0 + CUT) / 2), col, verts=14))
    B.haut.append(cyl("fut", r, z1 - CUT, (x, y, (CUT + z1) / 2), col, verts=14))
    B.haut.append(box("chapiteau", (r * 2.6, r * 2.6, 0.22), (x, y, h1 - 0.11), base, bevel=0.03))
    B.solid((r * 2.2, r * 2.2, h1 - h0), (x, y, (h0 + h1) / 2))


def planter(B, x, y, w=1.0, d=0.5, col="boisFonce", fleurs=True):
    B.bas.append(box("bac", (w, d, 0.45), (x, y, F + 0.225), col, bevel=0.03))
    for k in range(int(w / 0.25)):
        B.bas.append(sphere("buis", R.uniform(0.17, 0.23), (x - w / 2 + 0.15 + k * 0.25, y + R.uniform(-0.05, 0.05), F + 0.55), "vert", subdiv=1, smooth=False))
        if fleurs and k % 2 == 0:
            B.bas.append(sphere("fleur", 0.07, (x - w / 2 + 0.15 + k * 0.25, y - 0.12, F + 0.68), R.choice(["rose", "jaune", "rouge", "blanc"]), subdiv=1))
    B.solid((w, d, 0.9), (x, y, F + 0.45))


def wall_lamp(B, face, u, z, mat="emissiveOrangeRadialGradient"):
    p = [box("support", (0.1, 0.25, 0.1), (0, -0.12, 0), "noir"),
         box("cage", (0.26, 0.26, 0.36), (0, -0.3, -0.1), "noir"),
         glow("lumiere", (0.2, 0.2, 0.3), (0, -0.3, -0.1), mat)]
    P, rz = B.face(face, u, z)
    put(p, P, rz)
    B.haut.extend(p)


# =================================================================== bâtiments

def biblio():
    B = Bat("biblio", 4.6)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("brique", "boisClair", socle="pierreFonce", plinthe="pierre")
    for sx in (-1, 1):
        for sy in (-1, 1):
            B.split("chaine", (0.55, 0.55, H - F), (sx * (hw - 0.2), sy * (hd - 0.2), (F + H) / 2), "pierre")
    for u in (-5.0, -2.8, 2.8, 5.0):
        B.window("front", u, 2.6, 1.1, 1.5, cadre="pierre", arc=True)
    for f in ("left", "right"):
        B.window(f, 0, 2.6, 1.1, 1.5, cadre="pierre", arc=True)
    for u in (-4, 0, 4):
        B.window("back", u, 2.6, 1.1, 1.5, cadre="pierre", arc=True)
    top = B.roof_flat("bleuPierre", "pierre", parapet=0.5)
    B.haut.extend(ceinture("corniche", w + 0.7, d + 0.7, 0.22, (0, 0, H - 0.05), "pierre", ep=0.75, bevel=0.04))
    B.sign(("BIBLIOTHÈQUE", "LIBRARY"), 0.3, F + DH + 0.62, plaque="bleuNuit", lettres="or")
    wall_lamp(B, "front", -1.45, 2.65)
    wall_lamp(B, "front", 1.45, 2.65)
    # le livre géant ouvert sur le toit
    book = []
    for s in (-1, 1):
        a = s * 0.2
        cover = box("couverture", (3.1, 4.4, 0.14), (s * 1.5, 0, 0.0), "rouge", bevel=0.04)
        pages = box("pages", (2.9, 4.2, 0.42), (s * 1.45, 0, 0.27), "papier", bevel=0.05)
        lines = [box("ligne", (2.1 if k % 4 != 3 else 1.3, 0.07, 0.02), (s * 1.45 + (0 if k % 4 != 3 else -0.4 * s), 1.6 - k * 0.32, 0.49), "gris") for k in range(11)]
        grp = [cover, pages] + lines
        put(grp, (0, 0, 0), 0)
        for o in grp:
            o.matrix_basis = Matrix.Rotation(-a, 4, "Y") @ o.matrix_basis
        book += grp
    book.append(cyl("dos", 0.16, 4.4, (0, 0, -0.02), "rouge", axis="Y", verts=10))
    book.append(box("signet", (0.16, 0.03, 1.5), (0.2, -2.15, -0.6), "rouge"))
    for o in book:
        o.location.z += top + 0.9
        o.location.y += 0.3
    B.haut.extend(book)
    for sx in (-1, 1):
        B.haut.append(box("cale", (0.8, 3.6, 0.7), (sx * 2.2, 0.3, top + 0.35), "pierre", bevel=0.04))
    planter(B, -2.4, -hd - 0.75, 1.2, 0.5)
    planter(B, 2.4, -hd - 0.75, 1.2, 0.5)
    # intérieur
    iy = hd - T - 0.26
    for x in (-4.65, -1.55, 1.55, 4.65):
        B.add(M.etagere(3.0, 2.7, 0.48, 6), (x, iy), 0)
    for sy in (-1, 1):
        for x in (-2.6, 2.2):
            B.add(M.etagere(2.3, 2.5, 0.45, 5), (sy * (hw - T - 0.25), x), sy * -PI / 2 if sy > 0 else PI / 2)
    B.add(M.podium(), (0, 1.9))
    B.add(M.potelets(3, 1.4), (0, 0.8))
    for sx in (-1, 1):
        B.add(M.table(2.2, 1.0), (sx * 3.4, -1.0))
        B.add(M.lampe_bureau(), (sx * 3.4 + 0.6, -1.0, F + 0.78))
        for dx in (-0.55, 0.55):
            B.add(M.chaise(assise="vertFonce"), (sx * 3.4 + dx, -1.75), PI)
            B.add(M.chaise(assise="vertFonce"), (sx * 3.4 + dx, -0.25), 0)
        for k in range(2):
            B.dynamic("livre", [box("livre", (0.32, 0.24, 0.06), (0, 0, 0.03), R.choice(M.LIVRES), bevel=0.01)], (0.32, 0.24, 0.06),
                      (sx * 3.4 - 0.4 + k * 0.5, -1.0 + R.uniform(-0.2, 0.2), F + 0.79), R.uniform(0, 3), mass=0.2)
    B.add(M.tapis(3.0, 2.0, "rouge", "or"), (-4.6, -3.2))
    B.add(M.fauteuil(), (-5.3, -3.1), PI / 2 + 0.3)
    B.add(M.fauteuil(), (-3.9, -3.6), -0.2)
    B.add(M.globe(), (4.9, -3.4))
    B.add(M.plante(1.3), (5.8, -0.6))
    B.add(M.echelle(), (-3.0, iy - 0.55, F), 0)
    B.bas[-1].rotation_euler.x = -0.22
    B.point("Classement", 0, 0.4)
    B.point("Etageres", -3.2, 2.9)
    return B


def cine():
    B = Bat("cine", 5.0)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("creme", "bleuNuit", socle="saumon", porte="rouge", plinthe="saumon", mur_haut="creme")
    for z in (H - 0.5, H - 0.9):
        B.haut.extend(ceinture("bandeau", w + 0.12, d + 0.12, 0.14, (0, 0, z), "saumon"))
    for sx in (-1, 1):
        B.split("pilastre", (0.5, 0.4, H - F), (sx * (hw - 0.2), -hd - 0.05, (F + H) / 2), "saumon")
        B.split("pilastre", (0.4, 0.4, H - F), (sx * 1.6, -hd - 0.05, (F + H) / 2), "brique")
    for u in (-4.1, 4.1):
        B.window("front", u, 3.0, 0.9, 2.0, cadre="saumon", verre="emissivePurpleRadialGradient", croisillon=False)
    for f in ("left", "right"):
        for u in (-3, 0, 3):
            B.window(f, u, 3.2, 0.7, 0.7, cadre="saumon", verre="emissivePurpleRadialGradient", croisillon=False, appui=False)
    top = B.roof_flat("saumon", "brique", parapet=0.35)
    # tour enseigne art déco
    tz = top + 0.2
    B.haut.append(box("tour", (1.5, 0.9, 4.2), (0, -hd + 0.2, tz + 1.7), "rouge", bevel=0.04))
    B.haut.append(box("gradin", (1.9, 1.0, 0.4), (0, -hd + 0.2, tz - 0.2), "brique", bevel=0.03))
    for k in range(3):
        B.haut.append(box("gradin", (1.2 - k * 0.3, 0.8 - k * 0.15, 0.35), (0, -hd + 0.2, tz + 3.95 + k * 0.35), ["saumon", "brique", "or"][k], bevel=0.03))
    for sx in (-1, 1):
        B.haut.append(glow("neon", (0.08, 0.1, 4.0), (sx * 0.8, -hd - 0.27, tz + 1.7), "emissivePurpleRadialGradient"))
    for k, ch in enumerate("CINÉ"):
        B.haut.append(texte("lettre", ch, 0.75, (0, -hd - 0.27, tz + 3.2 - k * 0.92), mat="emissiveOrangeRadialGradient", depth=0.1))
    # marquise
    mz = F + DH + 0.5
    B.haut.append(box("marquise", (4.6, 1.8, 0.5), (0, -hd - 0.75, mz), "saumon", bevel=0.05))
    B.haut.append(box("panneau", (4.2, 0.1, 0.42), (0, -hd - 1.68, mz + 0.05), "creme"))
    B.haut += texte2("programme", "CE SOIR", "TONIGHT", 0.26, (0, -hd - 1.76, mz + 0.05), col="nuit", depth=0.04)
    for k in range(13):
        B.haut.append(sphere("ampoule", 0.06, (-2.2 + k * 0.366, -hd - 1.7, mz - 0.3), mat="emissiveWhiteRadialGradient", subdiv=1))
    # vitrines d'affiches dehors
    for sx in (-1, 1):
        B.bas.append(box("vitrineAffiche", (1.2, 0.2, 1.75), (sx * 3.2, -hd - 0.3, F + 1.05), "rouge", bevel=0.03))
        B.image(f"Affiche{0 if sx < 0 else 1}", 0.95, 1.45, (sx * 3.2, -hd - 0.41, F + 1.05))
        B.solid((1.2, 0.2, 1.75), (sx * 3.2, -hd - 0.3, F + 1.05))
    # intérieur : scène, écran, rideaux
    sy = hd - T - 0.75
    B.bas.append(box("scene", (w - 1.0, 1.4, 0.45), (0, sy, F + 0.225), "boisFonce", bevel=0.03))
    B.solid((w - 1.0, 1.4, 0.45), (0, sy, F + 0.225))
    B.bas.append(box("ecranCadre", (8.0, 0.2, 3.6), (0, sy + 0.4, F + 0.45 + 1.95), "nuit"))
    B.image("Ecran", 7.6, 3.2, (0, sy + 0.29, F + 0.45 + 1.95))
    B.solid((8.0, 0.3, 3.6), (0, sy + 0.4, F + 0.45 + 1.95))
    for sx in (-1, 1):
        B.add(M.rideaux(3.9), (sx * 4.9 - (0.4 if sx > 0 else -0.4) * 0 - (0.8 if sx > 0 else 0), sy + 0.1, F + 0.45))
    for i, y in enumerate((0.8, -0.6, -2.0)):
        lift = (2 - i) * 0.0 + i * 0.18
        if i:
            B.bas.append(box("gradin", (w - 1.6, 1.3, lift), (0, y, F + lift / 2), "bleuNuit"))
            B.solid((w - 1.6, 1.3, lift), (0, y, F + lift / 2))
        for sx in (-1, 1):
            B.add(M.rangee_sieges(4), (sx * 2.55, y, F + lift), PI)
    B.add(M.stand_popcorn(), (-hw + T + 1.3, -hd + T + 0.65), PI)
    B.add(M.plante(1.2, "rouge"), (hw - T - 0.5, -hd + T + 0.6))
    for k in range(3):
        B.dynamic("popcorn", [cyl("seau", 0.09, 0.22, (0, 0, 0.11), "rouge", r2=0.12, verts=10),
                              cyl("rayure", 0.1, 0.06, (0, 0, 0.12), "blanc", r2=0.11, verts=10)], (0.22, 0.22, 0.22),
                  (-1.0 + k * 0.6, -3.4), 0, mass=0.1)
    B.point("Films", 0, -0.0 + 2.0)
    return B


def disques():
    B = Bat("disques", 4.0)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("turquoise", "creme", socle="pierre", porte="boisClair", plinthe="boisClair")
    B.haut.extend(ceinture("bandeau", w + 0.14, d + 0.14, 0.7, (0, 0, H - 0.35), "saumon"))
    for u in (-3.0, 3.0):
        B.window("front", u, 2.45, 2.6, 1.5, cadre="boisClair", croisillon=False)
        aw = []
        for k in range(7):
            aw.append(box("store", (0.44, 1.1, 0.06), (-1.32 + k * 0.44, -0.55, 0), "saumon" if k % 2 else "creme"))
        put(aw, (0, 0, 0), 0)
        for o in aw:
            o.matrix_basis = Matrix.Rotation(0.45, 4, "X") @ o.matrix_basis
        put(aw, (u, -hd - 0.05, 3.55), 0)
        B.haut.extend(aw)
    for f in ("left", "right"):
        B.window(f, 0, 2.45, 1.8, 1.3, cadre="boisClair", croisillon=False)
    top = B.roof_flat("saumon", "boisClair", parapet=0.3)
    B.sign(("DISQUES", "RECORDS"), 0.42, H - 0.35, plaque=None, lettres="nuit", y=-hd - 0.06)
    # platine géante sur le toit
    s = 6.0
    tt = M.platine(s, "boisClair")[0]
    for o in tt:
        o.location.z += top
    B.haut.extend(tt)
    for k in range(4):
        B.haut.append(torus("sillon", 1.05 + k * 0.17 * 1, 0.012, (-0.6, 0, top + 1.08 + 0.12), "sombre", major=40, minor=3))
    for k in range(2):
        B.haut.append(cyl("bouton", 0.18, 0.15, (1.9 + k * 0.5, -1.6, top + 0.9), "creme", verts=12))
    # caisses dehors
    for sx in (-1, 1):
        B.bas.append(box("caisse", (0.9, 0.55, 0.5), (sx * 3.0, -hd - 0.75, F + 0.25), "bois", bevel=0.02))
        for k in range(6):
            o = box("pochette", (0.8, 0.02, 0.32), (sx * 3.0, -hd - 0.95 + k * 0.07, F + 0.6), R.choice(M.LIVRES))
            o.rotation_euler.x = -0.3
            B.bas.append(o)
        B.solid((0.9, 0.55, 0.8), (sx * 3.0, -hd - 0.75, F + 0.4))
    # intérieur
    for x in (-2.3, 2.3):
        B.add(M.table_bacs(), (x, -0.6))
    B.add(M.tapis(3.0, 2.0, "turquoise", "saumon"), (0, 1.8))
    # mur de pochettes
    wy = hd - T - 0.2
    B.bas.append(box("panneau", (5.2, 0.12, 2.6), (0, wy, F + 1.3), "boisFonce", bevel=0.02))
    B.solid((5.2, 0.2, 2.6), (0, wy, F + 1.3))
    k = 0
    for row in range(3):
        for col in range(6):
            B.image(f"Pochette{k}", 0.62, 0.62, (-2.1 + col * 0.84, wy - 0.07, F + 0.65 + row * 0.8))
            k += 1
    B.add(M.table(2.2, 0.7, 1.0, "boisClair", "boisFonce"), (hw - T - 0.45, 0.6), PI / 2)
    tt = M.platine(0.9)[0]
    B.add((tt, []), (hw - T - 0.45, 0.3, F + 1.0), PI / 2)
    B.add(([torus("casque", 0.14, 0.03, (0, 0, 0.14), "noir", rot=(PI / 2, 0, 0), major=16, minor=5),
            sphere("ecouteur", 0.07, (-0.14, 0, 0.05), "rouge", subdiv=1), sphere("ecouteur", 0.07, (0.14, 0, 0.05), "rouge", subdiv=1)], []),
          (hw - T - 0.45, 1.3, F + 1.0), PI / 2)
    for y in (-1.6, 2.6):
        B.add(M.enceinte(1.1), (hw - T - 0.4, y), PI / 2)
    B.add(M.jukebox(), (-hw + T + 0.5, 1.6), -PI / 2)
    B.add(M.plante(1.2, "saumon"), (-hw + T + 0.45, -hd + T + 0.5))
    for k in range(2):
        B.dynamic("vinyle", [cyl("disque", 0.16, 0.012, (0, 0, 0.006), "noir", verts=18), cyl("label", 0.05, 0.014, (0, 0, 0.007), "jaune", verts=10)],
                  (0.32, 0.32, 0.02), (-1.0 + k * 1.6, 1.6, F + 0.03), 0, mass=0.05)
    B.point("Bacs", 0, -0.6)
    B.point("Platine", hw - T - 1.5, 0.6)
    return B


def musee():
    B = Bat("musee", 5.0)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("blanc", "pierre", socle="pierre", porte="boisFonce", plinthe="pierre")
    # portique : plateforme, colonnes, fronton
    B.bas.append(box("parvis", (w + 0.8, 2.4, F), (0, -hd - 1.2, F / 2), "pierre", bevel=0.04))
    B.solid((w + 0.8, 2.4, F), (0, -hd - 1.2, F / 2))
    for k in range(3):
        B.bas.append(box("marche", (DW + 3.0, 0.45, F * (2 - k) / 3 + 0.02), (0, -hd - 2.6 - 0.0 + k * 0.0 - k * 0.35, (F * (2 - k) / 3 + 0.02) / 2), "pierre"))
    for x in (-5.6, -3.4, -1.3, 1.3, 3.4, 5.6):
        column(B, x, -hd - 1.4, 0.3, F, H, "blanc")
    B.haut.append(box("entablement", (w + 0.9, d + 2.9, 0.55), (0, -1.2, H + 0.27), "pierre", bevel=0.04))
    B.haut.append(gable("fronton", w + 0.9, d + 2.9, 1.7, (0, -1.2, H + 0.55), "blanc", overhang=0.15))
    for sx in (-1, 1):
        for u in (-2.2, 2.2):
            B.window("left" if sx < 0 else "right", u, 2.8, 1.0, 2.0, cadre="pierre", croisillon=True)
    for u in (-3.5, 0, 3.5):
        B.window("back", u, 2.8, 1.0, 2.0, cadre="pierre")
    # grand tableau doré sur le fronton
    fz = H + 1.6
    fy = -hd - 1.2 - 1.45 - 0.2
    frame = M.cadre_dore(2.6, 1.6, 0.16)
    put(frame, (0, fy, fz), 0)
    B.haut.extend(frame)
    B.haut += [box("ciel", (2.6, 0.08, 1.6), (0, fy + 0.04, fz), "ciel"),
               sphere("soleil", 0.25, (0.7, fy - 0.0, fz + 0.4), "jaune", subdiv=1, scale=(1, 0.2, 1)),
               sphere("colline", 1.0, (-0.6, fy - 0.0, fz - 0.95), "vert", subdiv=2, scale=(1.2, 0.08, 0.6)),
               sphere("colline", 0.9, (0.8, fy + 0.01, fz - 1.0), "vertFonce", subdiv=2, scale=(1.1, 0.08, 0.55))]
    B.sign(("MUSÉE", "MUSEUM"), 0.4, H + 0.27, plaque=None, lettres="ardoise", y=-hd - 2.67)
    # statues dehors
    for sx in (-1, 1):
        B.bas += [box("piedestal", (0.7, 0.7, 1.1), (sx * 5.9, -hd - 3.1, 0.55), "pierre", bevel=0.03),
                  box("buste", (0.5, 0.32, 0.45), (sx * 5.9, -hd - 3.1, 1.32), "blanc", bevel=0.08, seg=3),
                  sphere("tete", 0.2, (sx * 5.9, -hd - 3.1, 1.72), "blanc", subdiv=2)]
        B.solid((0.7, 0.7, 1.9), (sx * 5.9, -hd - 3.1, 0.95))
    # intérieur
    B.add(M.cimaise(4.2, 2.5), (0, hd - T - 1.0))
    for k, x in enumerate((-1.05, 1.05)):
        B.image(f"Toile{k}", 1.5, 1.1, (x, hd - T - 1.0 - 0.115, F + 1.45))
        fr = M.cadre_dore(1.5, 1.1)
        put(fr, (x, hd - T - 1.0 - 0.1, F + 1.45), 0)
        B.bas.extend(fr)
    for i, sx in enumerate((-1, 1)):
        x = sx * (hw - T - 0.4)
        B.add(M.cimaise(5.0, 2.5), (x, 0.4), sx * PI / 2 * -1 if sx > 0 else PI / 2)
        rz = PI / 2 if sx < 0 else -PI / 2
        for j, y in enumerate((-0.9, 1.7)):
            n = 2 + i * 2 + j
            P = (x + 0.12 * -sx, y, F + 1.45)
            B.image(f"Toile{n}", 1.5, 1.1, (x + 0.115 * -sx, y, F + 1.45), rz)
            fr = M.cadre_dore(1.5, 1.1)
            put(fr, (x + 0.1 * -sx, y, F + 1.45), rz)
            B.bas.extend(fr)
    for k, (x, kind, col) in enumerate(((-2.8, "boule", "or"), (0, "anneau", "rose"), (2.8, "pile", "bleu"))):
        B.add(M.socle_sculpture(kind, col), (x, -0.6))
    B.add(M.potelets(4, 1.3), (0, hd - T - 2.1))
    B.add(M.banc_musee(2.2), (0, -2.4))
    B.add(M.chevalet(), (-4.8, -3.1), 0.5)
    B.image("Toile6", 0.85, 0.65, (-4.8, -3.1 - 0.05, F + 1.0), 0.5)
    B.add(M.chevalet(), (4.8, -3.1), -0.5)
    B.image("Toile7", 0.85, 0.65, (4.8, -3.1 - 0.05, F + 1.0), -0.5)
    B.add(M.plante(1.4, "pierreFonce"), (-hw + T + 0.5, -hd + T + 0.5))
    B.add(M.plante(1.4, "pierreFonce"), (hw - T - 0.5, -hd + T + 0.5))
    B.dynamic("boule", [sphere("boule", 0.25, (0, 0, 0.25), "or", subdiv=3)], (0.5, 0.5, 0.5), (1.4, -1.6), 0, mass=0.6, shape="ball")
    B.point("Dessins", 0, 0.6)
    return B


def gym():
    B = Bat("gym", 4.4)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("bleuPierre", "ardoise", socle="pierre", porte="metal", plinthe="ardoise")
    # blocs corail sur la droite
    for k, (x, wd) in enumerate(((hw - 0.9, 1.9), (hw - 2.6, 1.3))):
        B.split("bloc", (wd, 0.5, H - F + 0.6 - k * 0.5), (x, -hd - 0.1, F + (H - F + 0.6 - k * 0.5) / 2), "saumon")
    B.split("bloc", (1.6, 0.5, H - F + 0.4), (-hw + 0.8, -hd - 0.1, F + (H - F + 0.4) / 2), "brique")
    for u in (-3.5, 1.9):
        B.window("front", u, 2.65, 2.6 if u < 0 else 1.6, 1.9, cadre="bleuNuit", croisillon=True)
    for f in ("left", "right"):
        B.window(f, -1.5, 2.65, 3.2, 1.6, cadre="bleuNuit")
    B.window("back", 0, 2.65, 5.0, 1.6, cadre="bleuNuit")
    top = B.roof_flat("bleu", "bleuNuit", parapet=0.35)
    B.sign("GYM", 0.8, H - 0.05, plaque="bleuNuit", lettres="blanc", pw=2.6, ph=1.1, y=-hd - 0.05, u=0)
    # haltère géante
    bz = top + 1.6
    B.haut.append(cyl("barre", 0.17, 9.5, (0, 0.2, bz), "chrome", axis="X", verts=14))
    for s in (-1, 1):
        for k, (r, t, c) in enumerate(((1.4, 0.45, "noir"), (1.05, 0.35, "rouge"), (0.7, 0.3, "noir"))):
            B.haut.append(cyl("disque", r, t, (s * (3.4 + k * 0.42), 0.2, bz), c, axis="X", verts=24, bevel=0.03))
        B.haut.append(cyl("collier", 0.3, 0.3, (s * 4.6, 0.2, bz), "metal", axis="X", verts=12))
        B.haut.append(box("support", (0.35, 0.6, 1.4), (s * 2.0, 0.2, top + 0.7), "noir", bevel=0.04))
        B.haut.append(box("crochet", (0.45, 0.7, 0.25), (s * 2.0, 0.2, bz - 0.28), "jaune", bevel=0.04))
    planter(B, -1.9, -hd - 0.75, 1.2, 0.5, "ardoise", fleurs=False)
    # intérieur
    B.add(M.miroir(5.0, 2.0), (-2.6, hd - T - 0.1))
    B.add(M.miroir(5.0, 2.0), (2.6, hd - T - 0.1))
    B.add(M.banc_developpe(), (-3.8, 1.9), PI)
    B.add(M.rack_squat(), (-0.2, 2.6), PI)
    B.add(M.rack_halteres(), (3.4, 3.4), 0)
    for k, x in enumerate((hw - T - 0.6, hw - T - 1.7)):
        B.add(M.tapis_course(), (x, -1.6), 0)
    B.add(M.tableau_noir(1.6, 1.1, "nuit"), (-hw + T + 0.5, -0.6), PI / 2)
    B.image("Records", 1.45, 0.95, (-hw + T + 0.5 + 0.05, -0.6, F + 0.75 + 0.55), -PI / 2)
    for k in range(4):
        B.bas.append(box("tapisSol", (1.0, 2.0, 0.04), (-2.6 + k * 1.05, -1.4, F + 0.02), "vertFonce" if k % 2 else "bleuNuit"))
    for k in range(3):
        B.dynamic("kettlebell", M.kettlebell(["noir", "rouge", "jaune"][k]), (0.26, 0.26, 0.32), (-1.0 + k * 0.5, -3.0), 0, mass=1.2)
    for k in range(2):
        B.dynamic("medecine", [sphere("ballon", 0.2, (0, 0, 0.2), "orange" if k else "vert", subdiv=2)], (0.4, 0.4, 0.4), (1.2 + k * 0.6, -0.4), 0, mass=0.6, shape="ball")
        B.dynamic("haltere", M.haltere(0.09, "noir"), (0.42, 0.18, 0.18), (1.2 + k * 0.5, 1.4, F + 0.09), 0.4, mass=0.8)
    B.point("Machines", -1.6, 0.4)
    B.point("Records", -hw + T + 1.6, -0.6)
    return B


def ecrits():
    B = Bat("ecrits", 3.4)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("pierre", "bois", socle="pierreFonce", porte="bois", plinthe="pierreFonce")
    # pierres apparentes
    for k in range(40):
        f = R.choice(("front", "left", "right", "back"))
        u = R.uniform(-hw + 0.6, hw - 0.6) if f in ("front", "back") else R.uniform(-hd + 0.6, hd - 0.6)
        if f == "front" and abs(u) < DW / 2 + 0.3:
            continue
        z = R.uniform(F + 0.3, H - 0.2)
        P, rz = B.face(f, u, z)
        o = box("pierre", (R.uniform(0.3, 0.6), 0.06, R.uniform(0.18, 0.3)), (0, -0.02, 0), R.choice(("pierreFonce", "creme")), bevel=0.02)
        put([o], P, rz)
        (B.bas if z < CUT - 0.2 else B.haut).append(o)
    for u in (-2.8, 2.8):
        B.window("front", u, 2.35, 1.1, 1.0, cadre="bois")
        B.haut.append(box("jardiniere", (1.3, 0.35, 0.3), (u, -hd - 0.3, 1.6), "boisFonce"))
        for k in range(5):
            B.haut.append(sphere("fleur", 0.11, (u - 0.5 + k * 0.25, -hd - 0.32, 1.82), R.choice(("rose", "jaune", "rouge", "lavande")), subdiv=1))
    for f in ("left", "right"):
        B.window(f, 1.0, 2.35, 1.0, 1.0, cadre="bois")
    B.window("back", -2, 2.35, 1.0, 1.0, cadre="bois")
    # chaume
    B.haut.append(gable("chaume", d + 1.6, w + 1.3, 2.8, (0, 0, H - 0.15), "chaume", rot=(0, 0, PI / 2)))
    B.haut.append(cyl("faitage", 0.3, w + 1.5, (0, 0, H + 2.6), "boisClair", axis="X", verts=10))
    B.haut.append(box("pignon", (w - 0.1, d - 0.2, 0.2), (0, 0, H - 0.1), "pierre"))
    # lucarne
    B.haut.append(box("lucarne", (1.5, 1.4, 1.1), (-2.2, -hd + 0.9, H + 0.75), "pierre"))
    B.haut.append(gable("lucarneToit", 1.9, 1.9, 0.8, (-2.2, -hd + 0.75, H + 1.3), "chaume"))
    B.haut.append(glow("lucarneVitre", (0.7, 0.1, 0.6), (-2.2, -hd + 0.18, H + 0.75)))
    B.haut.append(box("lucarneCadre", (0.85, 0.08, 0.75), (-2.2, -hd + 0.2, H + 0.75), "bois"))
    # cheminée
    B.haut.append(box("cheminee", (0.9, 0.9, 3.4), (hw - 1.6, 1.2, H + 1.4), "pierreFonce", bevel=0.04))
    B.haut.append(box("chapeau", (1.1, 1.1, 0.18), (hw - 1.6, 1.2, H + 3.15), "ardoise", bevel=0.03))
    # le stylo plume géant sur le toit
    pen = [cyl("corps", 0.34, 4.2, (0, 0, 0), "noir", axis="X", verts=16),
           cyl("bague", 0.36, 0.25, (0.9, 0, 0), "or", axis="X", verts=16),
           cyl("bague", 0.36, 0.12, (-1.9, 0, 0), "or", axis="X", verts=16),
           cyl("bout", 0.34, 0.5, (-2.35, 0, 0), "noir", axis="X", verts=16, r2=0.25),
           cyl("section", 0.3, 0.6, (2.4, 0, 0), "noir", axis="X", verts=16, r2=0.22),
           cyl("plume", 0.22, 1.1, (3.25, 0, 0), "or", axis="X", verts=16, r2=0.02),
           box("agrafe", (2.0, 0.08, 0.1), (-0.8, 0, 0.38), "or")]
    for o in pen:
        o.matrix_basis = Matrix.Rotation(-0.25, 4, "Y") @ o.matrix_basis
    put(pen, (0.6, -1.6, H + 1.75), 0.32)
    B.haut.extend(pen)
    # boîte aux lettres
    B.bas += [box("poteau", (0.1, 0.1, 1.0), (2.6, -hd - 1.3, 0.5), "bois"),
              box("boite", (0.35, 0.5, 0.35), (2.6, -hd - 1.3, 1.15), "rouge", bevel=0.05)]
    B.solid((0.4, 0.5, 1.3), (2.6, -hd - 1.3, 0.65))
    # intérieur
    B.add(M.table(1.7, 0.85, 0.78, "boisFonce", "boisFonce"), (-1.4, hd - T - 0.7))
    B.add(M.machine_a_ecrire(), (-1.4, hd - T - 0.75, F + 0.78))
    B.add(M.lampe_bureau("bleuNuit"), (-2.0, hd - T - 0.5, F + 0.78))
    for k in range(5):
        B.bas.append(box("feuille", (0.22, 0.3, 0.012), (-0.8, hd - T - 0.6, F + 0.79 + k * 0.012), "papier", rot=(0, 0, R.uniform(-0.2, 0.2))))
    B.add(M.chaise(assise="cuir"), (-1.4, hd - T - 1.45), PI)
    B.add(M.cheminee(), (hw - T - 0.3, 0.3), PI / 2)
    B.add(M.tapis(2.2, 1.6, "rouge", "boisClair"), (2.2, 0.3))
    B.add(M.fauteuil("vertFonce", "creme"), (1.6, -0.7), PI / 2 + 0.6)
    B.add(M.etagere(2.4, 2.2, 0.4, 5), (-hw + T + 0.22, -0.4), PI / 2)
    B.add(M.tableau_noir(1.3, 0.9, "cuir"), (0.9, hd - T - 0.5), 0)
    B.image("Tableau", 1.15, 0.78, (0.9, hd - T - 0.5 - 0.05, F + 0.75 + 0.45))
    B.add(([cyl("corbeille", 0.18, 0.35, (0, 0, 0.175), "boisClair", r2=0.22, verts=12)], [((0.4, 0.4, 0.35), (0, 0, 0.175))]), (-0.2, hd - T - 0.8))
    for k in range(6):
        B.dynamic("boulette", M.boule_papier(), (0.18, 0.18, 0.18), (R.uniform(-2.5, 0.8), R.uniform(-1.8, 1.8)), 0, mass=0.03, shape="ball")
    B.point("Textes", -1.4, 1.6)
    return B


def anime():
    B = Bat("anime", 4.2)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("creme", "olive", socle="pierreFonce", porte="boisFonce", plinthe="boisFonce")
    for x in (-hw + 0.15, -DW / 2 - 0.3, DW / 2 + 0.3, hw - 0.15):
        B.split("poteau", (0.3, 0.42, H - F), (x, -hd - 0.02, (F + H) / 2), "boisFonce")
    for x in (-hw + 0.15, hw - 0.15):
        B.split("poteau", (0.3, 0.42, H - F), (x, hd + 0.02, (F + H) / 2), "boisFonce")
    B.haut.extend(ceinture("poutre", w + 0.1, d + 0.1, 0.25, (0, 0, 2.9), "boisFonce"))
    for u in (-3.6, 3.6):
        B.window("front", u, 2.2, 1.8, 0.9, cadre="boisFonce", croisillon=True)
    for f in ("left", "right"):
        B.window(f, 0, 2.2, 1.6, 0.9, cadre="boisFonce")
    # toit à deux étages, coins relevés
    B.haut.append(frustum("auvent", w + 2.4, d + 2.4, w + 0.1, d + 0.1, 0.75, (0, 0, 2.95), "ardoise", ouvert=True))
    B.haut.append(box("etage", (w - 1.2, d - 1.2, 0.7), (0, 0, H + 0.1), "creme"))
    B.haut.append(frustum("toit", w + 1.8, d + 1.8, w * 0.35, 0.5, 2.0, (0, 0, H + 0.4), "ardoise"))
    B.haut.append(box("faitage", (w * 0.35 + 0.6, 0.6, 0.3), (0, 0, H + 2.5), "nuit", bevel=0.05))
    for sx in (-1, 1):
        B.haut.append(box("oni", (0.4, 0.7, 0.6), (sx * (w * 0.175 + 0.35), 0, H + 2.7), "nuit", bevel=0.06))
        for sy in (-1, 1):
            for z, ext in ((2.95, 1.2), (H + 0.4, 0.9)):
                o = box("corne", (0.9, 0.3, 0.2), (sx * (w / 2 + ext - 0.1), sy * (d / 2 + ext - 0.1), z + 0.15), "nuit", bevel=0.04)
                o.rotation_euler = (0, -sx * 0.5, sx * sy * PI / 4)
                B.haut.append(o)
    # lanternes sous l'avant-toit
    for x in (-4.5, -2.5, 2.5, 4.5):
        lt = M.lanterne_papier()
        put(lt, (x, -hd - 0.85, 2.5), 0)
        B.haut.extend(lt)
        B.haut.append(cyl("fil", 0.01, 0.4, (x, -hd - 0.85, 3.0), "noir", verts=4))
    # noren
    for k in range(3):
        B.haut.append(box("noren", (DW / 3 - 0.04, 0.03, 0.7), (-DW / 3 + k * DW / 3, -hd - 0.05, F + DH - 0.35), "bleuNuit"))
    B.sign("ANIME & MANGA", 0.28, 3.55, plaque="boisFonce", lettres="creme", y=-hd - 0.95)
    for sx in (-1, 1):
        B.add(M.toro(), (sx * 2.4, -hd - 1.3, F))
    for k, c in enumerate(("rouge", "bleu", "jaune")):
        B.add(M.gachapon(c), (-5.0 + k * 0.6, -hd - 0.8, F))
    # intérieur
    for i in range(6):
        x = -4.6 + (i % 3) * 1.85 + 0.92 - 0.92
        y = -1.8 + (i // 3) * 0.92
        B.add(M.tatami(1.8, 0.9), (-1.85 + (i % 3) * 1.85, -0.5 + (i // 3) * 0.92), 0)
    for x in (-3.9, -1.3, 1.3):
        B.add(M.etagere(2.5, 2.2, 0.38, 6, M.MANGAS, "boisFonce"), (x, hd - T - 0.22))
    B.add(M.vitrine_figurines(), (hw - T - 0.3, 1.2), PI / 2)
    B.add(M.tele(), (-hw + T + 0.3, 0.2), -PI / 2 * -1 if False else PI / 2)
    B.add(M.table_basse_ronde(), (-0.1, 0.0))
    for k in range(4):
        a = k * PI / 2 + PI / 4
        B.dynamic("coussin", [box("zabuton", (0.55, 0.55, 0.1), (0, 0, 0.05), ["rouge", "bleuNuit", "orange", "violet"][k], bevel=0.04)],
                  (0.55, 0.55, 0.1), (-0.1 + math.cos(a) * 0.95, 0.0 + math.sin(a) * 0.95), a, mass=0.1)
    B.add(M.tableau_noir(2.0, 1.4, "nuit"), (3.6, -2.3), -0.5)
    B.image("Tierlist", 1.85, 1.28, (3.6 + 0.05 * math.sin(-0.5) * 0, -2.3 - 0.05, F + 0.75 + 0.7), -0.5)
    B.add(M.plante(1.3, "boisFonce", "vertFonce"), (-hw + T + 0.5, -hd + T + 0.5))
    B.point("Tierlist", 2.6, -1.4)
    B.point("Mangas", -1.3, 2.4)
    return B


def bureau():
    B = Bat("bureau", 4.0)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("gris", "boisClair", socle="pierre", porte="ardoise", plinthe="ardoise", mur_haut="gris")
    B.window("front", -2.6, 2.5, 3.0, 1.8, cadre="ardoise", croisillon=False)
    B.window("front", 2.8, 2.5, 2.2, 1.8, cadre="ardoise", croisillon=False)
    for f in ("left", "right"):
        B.window(f, 0, 2.5, 4.0, 1.6, cadre="ardoise", croisillon=False)
    top = B.roof_flat("ardoise", "gris", parapet=0.3)
    # étage décalé couleur menthe
    B.haut.append(box("etage", (w * 0.62, d * 0.7, 2.0), (-hw * 0.32, 0.5, top + 1.0), "menthe", bevel=0.05))
    for x in (-3.4, -0.8):
        B.haut.append(glow("vitreEtage", (2.0, 0.1, 1.1), (x * 0.95 + 0.4, 0.5 - d * 0.35 - 0.03, top + 1.1)))
        B.haut.append(box("cadreEtage", (2.2, 0.08, 1.3), (x * 0.95 + 0.4, 0.5 - d * 0.35, top + 1.1), "ardoise"))
    B.haut.append(box("toitEtage", (w * 0.62 + 0.3, d * 0.7 + 0.3, 0.18), (-hw * 0.32, 0.5, top + 2.09), "ardoise"))
    # jardin sur le toit et panneaux solaires
    B.haut.append(box("pelouse", (3.0, d - 0.8, 0.2), (hw - 1.8, 0, top + 0.1), "vert"))
    for k in range(4):
        B.haut.append(sphere("buisson", R.uniform(0.35, 0.5), (hw - 1.0 - (k % 2) * 1.2, -2.5 + k * 1.6, top + 0.5), "vertFonce", subdiv=1, smooth=False))
    for k in range(3):
        o = box("solaire", (1.4, 0.9, 0.06), (-hw * 0.32 - 1.6 + k * 1.6, 0.6, top + 2.45), "bleuNuit", rot=(0.4, 0, 0))
        B.haut.append(o)
        B.haut.append(box("pied", (0.08, 0.08, 0.35), (-hw * 0.32 - 1.6 + k * 1.6, 0.8, top + 2.3), "metal"))
    B.sign(("BUREAU", "OFFICE"), 0.36, H - 0.3, plaque="ardoise", lettres="menthe", y=-hd - 0.05, u=2.8)
    # écran de statut géant dehors
    sx_, sy_ = -hw + 0.4, -hd - 2.0
    B.bas += [box("pied", (0.3, 0.3, 2.5), (sx_, sy_ + 0.3, 1.25), "ardoise"),
              box("semelle", (1.6, 1.0, 0.2), (sx_, sy_ + 0.3, 0.1), "ardoise", bevel=0.03),
              box("ecranCadre", (3.4, 0.3, 2.0), (sx_, sy_, 3.3), "noir", bevel=0.05)]
    B.image("Statut", 3.1, 1.75, (sx_, sy_ - 0.16, 3.3))
    B.solid((1.6, 1.0, 2.5), (sx_, sy_ + 0.3, 1.25))
    for k in range(2):
        B.bas.append(box("bac", (0.6, 0.6, 0.5), (hw - 0.7 - k * 4.4 + 4.4 * 0, -hd - 0.8, F + 0.25), "ardoise", bevel=0.03) if k == 0 else
                     box("bac", (0.6, 0.6, 0.5), (1.7, -hd - 0.8, F + 0.25), "ardoise", bevel=0.03))
    for x in (hw - 0.7, 1.7):
        B.bas.append(cyl("tronc", 0.06, 1.0, (x, -hd - 0.8, F + 1.0), "ecorce", verts=6))
        B.bas.append(sphere("arbuste", 0.45, (x, -hd - 0.8, F + 1.65), "vert", subdiv=1, smooth=False))
        B.solid((0.6, 0.6, 1.5), (x, -hd - 0.8, F + 0.75))
    # intérieur
    B.add(M.bureau_double(), (-1.6, hd - T - 0.6))
    B.add(M.chaise_bureau(), (-1.6, hd - T - 1.4), PI)
    B.add(M.tableau_noir(1.8, 1.2, "blanc"), (2.4, hd - T - 0.6), 0)
    B.image("Tableau", 1.7, 1.1, (2.4, hd - T - 0.6 - 0.05, F + 0.75 + 0.6))
    B.add(M.etagere(2.0, 2.2, 0.4, 5), (-hw + T + 0.22, -1.2), PI / 2)
    B.add(M.machine_cafe(), (hw - T - 0.35, -1.6), -PI / 2)
    B.add(M.plante(1.5, "blanc", "vertFonce", 0.5), (hw - T - 0.5, 1.2))
    B.add(M.canape(1.9, "bleuNuit", "bleu"), (0.4, -2.4), 0)
    B.dynamic("pouf", M.pouf("orange"), (0.8, 0.8, 0.55), (-1.6, -1.3), 0, mass=0.3)
    B.point("Statut", -1.6, 1.4)
    return B


def arcade():
    B = Bat("arcade", 4.2)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("violet", "nuit", socle="ardoise", porte="nuit", plinthe="nuit", mur_haut="lavande")
    B.haut.extend(ceinture("bandeau", w + 0.16, d + 0.16, 0.5, (0, 0, H - 0.25), "turquoise"))
    for sx in (-1, 1):
        for sy in (-1, 1):
            B.haut.append(glow("neonCoin", (0.12, 0.12, H - CUT), (sx * (hw + 0.04), sy * (hd + 0.04), (CUT + H) / 2), "emissiveBlueRadialGradient"))
            B.bas.append(glow("neonCoin", (0.12, 0.12, CUT - F), (sx * (hw + 0.04), sy * (hd + 0.04), (F + CUT) / 2), "emissiveBlueRadialGradient"))
    for sy in (-1, 1):
        B.haut.append(glow("neonToit", (w + 0.3, 0.1, 0.1), (0, sy * (hd + 0.1), H + 0.02), "emissivePurpleRadialGradient"))
    for sx in (-1, 1):
        B.haut.append(glow("neonToit", (0.1, d + 0.3, 0.1), (sx * (hw + 0.1), 0, H + 0.02), "emissivePurpleRadialGradient"))
    for u in (-3.3, 3.3):
        B.window("front", u, 2.5, 1.8, 1.5, cadre="nuit", verre="emissivePurpleRadialGradient", croisillon=False)
    for f in ("left", "right"):
        B.window(f, 0, 2.5, 2.4, 1.2, cadre="nuit", verre="emissiveBlueRadialGradient", croisillon=False)
    top = B.roof_flat("nuit", "violet", parapet=0.3)
    B.sign("ARCADE", 0.55, H + 0.75, plaque="nuit", mat="emissiveBlueRadialGradient", pw=4.2, ph=0.95, y=-hd - 0.1)
    # formes néon sur la façade
    sy0 = -hd - 0.06
    B.haut.append(torus("rond", 0.35, 0.05, (-3.3, sy0, 3.75), mat="emissivePurpleRadialGradient", rot=(PI / 2, 0, 0), major=24, minor=6))
    B.haut.append(glow("carre", (0.6, 0.08, 0.08), (3.3, sy0, 3.45), "emissiveGreenRadialGradient"))
    B.haut.append(glow("carre", (0.6, 0.08, 0.08), (3.3, sy0, 4.0), "emissiveGreenRadialGradient"))
    B.haut.append(glow("carre", (0.08, 0.08, 0.6), (3.0, sy0, 3.72), "emissiveGreenRadialGradient"))
    B.haut.append(glow("carre", (0.08, 0.08, 0.6), (3.6, sy0, 3.72), "emissiveGreenRadialGradient"))
    # joystick géant
    B.haut += [box("socle", (3.4, 2.4, 0.7), (0, 0.6, top + 0.35), "noir", bevel=0.12, seg=3),
               box("liseré", (3.5, 2.5, 0.12), (0, 0.6, top + 0.12), "violet", bevel=0.04),
               cyl("collerette", 0.6, 0.2, (-0.5, 0.6, top + 0.8), "ardoise", verts=18),
               cyl("manche", 0.18, 2.0, (-0.5, 0.6, top + 1.75), "chrome", verts=12),
               sphere("boule", 0.65, (-0.5, 0.6, top + 3.0), "rouge", subdiv=3),
               cyl("bouton", 0.32, 0.2, (0.9, 0.3, top + 0.78), "jaune", verts=16),
               cyl("bouton", 0.32, 0.2, (0.95, 1.2, top + 0.78), "turquoise", verts=16)]
    # intérieur
    colors = [("violet", "emissiveBlueRadialGradient"), ("rouge", "emissiveGreenRadialGradient"), ("bleu", "emissivePurpleRadialGradient")]
    for k, y in enumerate((-2.2, -0.8, 0.6)):
        c, e = colors[k % 3]
        B.add(M.borne(c, e), (-hw + T + 0.55, y), -PI / 2)
        c, e = colors[(k + 1) % 3]
        B.add(M.borne(c, e), (hw - T - 0.55, y + 0.6), PI / 2)
    B.add(M.pince(), (-2.6, hd - T - 0.7))
    B.add(M.tapis_danse(), (1.6, hd - T - 1.0))
    B.add(M.borne("bleuNuit", "emissiveGreenRadialGradient"), (1.6, hd - T - 0.15 + 0.1), 0)
    for k in range(5):
        B.bas.append(glow("neonSol", (0.08, 3.2, 0.02), (-2.0 + k * 1.0, -1.0, F + 0.035), "emissivePurpleRadialGradient"))
    for k in range(3):
        B.dynamic("peluche", [sphere("peluche", 0.18, (0, 0, 0.18), ["jaune", "rose", "turquoise"][k], subdiv=2),
                              sphere("oreille", 0.07, (-0.11, 0, 0.33), ["jaune", "rose", "turquoise"][k], subdiv=1),
                              sphere("oreille", 0.07, (0.11, 0, 0.33), ["jaune", "rose", "turquoise"][k], subdiv=1)],
                  (0.36, 0.36, 0.38), (-1.4 + k * 0.5, 1.2), 0, mass=0.1, shape="ball")
    B.point("Jeux", 0, -0.6)
    return B


def main():
    reset()
    write_palette(os.path.join(ROOT, "static", "yani", "palette.png"))
    roots = []
    for fn in (biblio, cine, disques, musee, gym, ecrits, anime, bureau, arcade):
        roots.append(fn().build())
    export(os.path.join(ROOT, "static", "yani", "batiments.glb"), roots)


main()
