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

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from lib import (LAYOUT, LUMINEUX, REPLI, ROOT, VITRES, box, ceinture, collider, colorize, cyl, ecrire_lumieres, empty, export, face_uv,  # noqa: E402
                 frustum, gable, glow, image_plane, langues, lumiere, materiau_repli, merge, new_object, place, polar, put, reset,
                 sphere, texte, texte2, torus, tris, tube, write_palette)
import mobilier as M  # noqa: E402
import enseignes as EN  # noqa: E402

PI = math.pi


def etendue(parts):
    """abscisses extrêmes et haut des pièces d'une enseigne (avant placement)"""
    xs, zs = [], []
    for o in parts:
        for v in o.data.vertices:
            c = o.matrix_basis @ v.co
            xs.append(c.x)
            zs.append(c.z)
    return min(xs), max(xs), max(zs)

# dans une salle, la caméra regarde depuis l'avant droit vers le fond gauche (Salle.js : + 0,22 π) : une pièce
# posée avec cette rotation montre sa face avant à la caméra. Le mur du fond et le mur gauche se voient de
# face ; ce qui est adossé au mur droit se voit de dos.
FACE = 0.22 * PI
R = random.Random(3)
RS = random.Random(11)   # tirages des sols et des détails ajoutés : à part, pour ne pas décaler ceux de R
F = 0.3            # dessus du socle
SOL = 0.02         # dessus du revêtement de sol (lames, dalles, nattes) au-dessus du socle
T = 0.3            # épaisseur des murs
CUT = F + 1.2      # hauteur des murs bas (vue en coupe)
DW, DH = 1.7, 2.7  # porte


def box_v(name, size, loc, col, bevel=0.02):
    """boîte dont seules les arêtes verticales sont adoucies : deux moitiés empilées (bas et haut d'un
    chambranle, d'un battant) se raccordent sans encoche à la hauteur de coupe"""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    aretes = [e for e in bm.edges if abs(e.verts[0].co.x - e.verts[1].co.x) < 1e-6 and abs(e.verts[0].co.y - e.verts[1].co.y) < 1e-6]
    bmesh.ops.bevel(bm, geom=aretes, offset=bevel, segments=1, affect="EDGES", profile=0.5)
    ob = new_object(name, bm)
    colorize(ob, col)
    return place(ob, loc)


def vitre(name, ww, wh, y, mat, arc=False, seg=10):
    """le verre d'une fenêtre : un plan tourné vers -y, avec son demi-disque si la fenêtre est cintrée.
    UV : u de 0 à 1 de gauche à droite, v de 0 (bas) à 1 (haut) sur toute la hauteur, arc compris"""
    bm = bmesh.new()
    pts = [(-ww / 2, -wh / 2), (ww / 2, -wh / 2), (ww / 2, wh / 2)]
    if arc:
        pts += [(math.cos(k / seg * PI) * ww / 2, wh / 2 + math.sin(k / seg * PI) * ww / 2) for k in range(1, seg)]
    pts.append((-ww / 2, wh / 2))
    f = bm.faces.new([bm.verts.new((x, y, z)) for x, z in pts])
    bm.normal_update()
    if f.normal.y > 0:
        f.normal_flip()
    ob = new_object(name, bm)
    me = ob.data
    haut = wh + (ww / 2 if arc else 0)
    uv = me.uv_layers.new(name="UVMap").data
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv[li].uv = (co.x / ww + 0.5, (co.z + wh / 2) / haut)
    me.materials.append(materiau_repli(mat))
    return ob


def arc_cadre(name, r0, r1, y0, y1, z, col, seg=10):
    """demi-couronne (linteau cintré d'une fenêtre) entre les rayons r0 et r1, de y0 (devant) à y1"""
    bm = bmesh.new()
    rangs = []
    for k in range(seg + 1):
        a = k / seg * PI
        c, s_ = math.cos(a), math.sin(a)
        rangs.append([bm.verts.new((c * r, y, z + s_ * r)) for r, y in ((r0, y0), (r1, y0), (r1, y1), (r0, y1))])
    for k in range(seg):
        a, b = rangs[k], rangs[k + 1]
        for j in range(4):
            bm.faces.new((a[j], a[(j + 1) % 4], b[(j + 1) % 4], b[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_object(name, bm)
    colorize(ob, col)
    return ob


class Bat:
    def __init__(self, bid, H, spec=None):
        # spec : pour un bâtiment qui n'est pas dans layout.buildings (le labo de l'îlot du phare, blender/archipel.py)
        spec = spec or next(b for b in LAYOUT["buildings"] if b["id"] == bid)
        self.id, self.w, self.d, self.H = bid, spec["w"], spec["d"], H
        self.angle, self.x, self.z = spec["angle"], spec["x"], spec["z"]
        self.bas, self.haut, self.cols = [], [], []
        # pièces basses posées dehors, contre la façade (bacs, vitrines, statues) : un maillage à part,
        # que le jeu efface quand on est dans la salle
        self.dehors = []
        self.dyn, self.images, self.points = [], [], []
        self.reperes = []   # autres repères lus par le jeu : (nom, position) -> ref<Nom>__id
        self.n = 0
        self.nv = 0     # compteur de vitres : trois sur cinq s'allument la nuit
        self.revetement = []   # quads du sol (M.nappe)

    def monde(self, x, y):
        """point local du bâtiment vers les coordonnées (x, z) du jeu"""
        a = -math.radians(self.angle)
        return (self.x + math.cos(a) * x - math.sin(a) * y, self.z - (math.sin(a) * x + math.cos(a) * y))

    def lum(self, x, y, couleur="or", rayon=4.0, force=1.0):
        """lampe d'intérieur : un halo dans la carte des salles (scripts/lumieres.py)"""
        gx, gz = self.monde(x, y)
        lumiere(gx, gz, couleur, rayon, force, salle=self.id)

    def lum_dehors(self, x, y, couleur="or", rayon=4.5, force=0.9):
        """lumière qui sort d'une fenêtre ou d'une enseigne : un halo sur le parvis, la nuit"""
        gx, gz = self.monde(x, y)
        lumiere(gx, gz, couleur, rayon, force)

    def presentoir(self, kit, P, rz=FACE, lum=None):
        """pose un présentoir (mobilier.presentoir_*) : ses pièces, ses collisions et ses plans d'image"""
        parts, cols, images = kit
        self.add((parts, cols), P, rz)
        P3 = (P[0], P[1], P[2] if len(P) > 2 else F)
        for nom, w, h, loc, rot in images:
            o = image_plane(f"image{nom}__{self.id}", w, h, loc, rot)
            put([o], P3, rz)
            self.images.append(o)
        if lum:
            self.lum(P[0], P[1], *lum)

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

    def repere(self, nom, x, y, z=F + 1.4):
        """repère libre (ref<Nom>) : un point que le jeu traite à sa façon (postes du labo, sources/yani/Archipel.js)"""
        self.reperes.append((nom, (x, y, z)))

    def dynamic(self, nom, parts, size, P, rz=0.0, mass=0.5, shape="cuboid"):
        self.n += 1
        o = merge(f"{nom}{self.n}PhysicalDynamic__{self.id}", parts)
        o["mass"] = mass
        if shape == "ball":
            empty("ball", (0, 0, size[2] / 2), (size[2], size[2], size[2]), parent=o)
        else:
            collider(o, size, (0, 0, size[2] / 2))
        o.location = (P[0], P[1], P[2] if len(P) > 2 else F + SOL)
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
        # fond du sol : la couleur des joints. Le revêtement (lames, dalles, nattes : self.sol_*) vient 1,5 cm
        # au-dessus ; tapis et nattes posés par-dessus dépassent encore (avant, le sol épais de 3 cm les cachait)
        self.bas.append(box("sol", (w - 2 * T + 0.02, d - 2 * T + 0.02, 0.01), (0, 0, F + 0.0), sol))
        self.solid((w + 0.8, d + 0.8, F), (0, 0, F / 2))
        # on marche sur le revêtement, pas dessous
        self.solid((w - 2 * T, d - 2 * T, SOL), (0, 0, F + SOL / 2))
        # seuil de pierre dans l'embrasure de la porte
        self.bas.append(box("seuil", (DW + 0.1, T + 0.1, 0.03), (0, -hd + T / 2, F + 0.012), socle))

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
        # elle reste en retrait d'un centimètre dans l'épaisseur du mur : avant, elle débordait de 2 cm et
        # traçait une ligne claire à mi-hauteur tout autour de la façade
        ea = T - 0.02
        for size, loc in [((w - 0.02, ea, 0.05), (0, hd - T / 2, CUT)), ((ea, d - 2 * T - 0.0, 0.05), (-hw + T / 2, 0, CUT)),
                          ((ea, d - 2 * T - 0.0, 0.05), (hw - T / 2, 0, CUT)),
                          ((hw - DW / 2 - 0.02, ea, 0.05), (-(hw + DW / 2) / 2, -hd + T / 2, CUT)),
                          ((hw - DW / 2 - 0.02, ea, 0.05), ((hw + DW / 2) / 2, -hd + T / 2, CUT))]:
            self.bas.append(box("arase", size, (loc[0], loc[1], CUT - 0.024), "creme"))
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
            # seules les arêtes verticales sont adoucies : le bas et le haut se raccordent sans encoche
            self.bas.append(box_v("chambranle", (0.16, T + 0.14, hb), (xj, -hd + T / 2, F + hb / 2), porte, 0.02))
            self.haut.append(box_v("chambranle", (0.16, T + 0.14, DH - hb), (xj, -hd + T / 2, CUT + (DH - hb) / 2), porte, 0.02))
            xb, yb = sx * (DW / 2 - 0.05), -hd + T + DW / 4
            self.bas.append(box_v("battant", (0.07, DW / 2 - 0.04, hb - 0.04), (xb, yb, F + 0.04 + (hb - 0.04) / 2), porte, 0.015))
            self.haut.append(box_v("battant", (0.07, DW / 2 - 0.04, DH - 0.08 - hb), (xb, yb, CUT + (DH - 0.08 - hb) / 2), porte, 0.015))
            self.bas.append(sphere("poignee", 0.04, (sx * (DW / 2 - 0.1), -hd + T + DW / 2 - 0.1, F + 1.05), "or", subdiv=1))
        self.haut.append(box("chambranle", (DW + 0.32, T + 0.14, 0.18), (0, -hd + T / 2, F + DH + 0.09), porte, bevel=0.02))
        self.bas.append(box("paillasson", (DW, 0.6, 0.02), (0, -hd - 0.3, F + 0.01), "cuir"))
        self.lum_dehors(0, -hd - 1.0, "or", 3.6, 0.7)

    def verre(self, allumee=None, teinte="or"):
        """nom du matériau de la prochaine vitre : emissiveVitre* (allumée la nuit) pour trois vitres sur cinq,
        sinon la variante B (elle reste éteinte). teinte : "or" (crème), "rose" ou "cyan" pour la couleur de nuit"""
        if allumee is None:
            allumee = "ABAAB"[self.nv % 5] == "A"
        self.nv += 1
        return VITRES.get(teinte, VITRES["or"]) + ("" if allumee else "B")

    def window(self, face, u, zc, ww, wh, cadre="blanc", verre=None, arc=False, croisillon=True, appui=True, allumee=None, teinte="or"):
        """fenêtre : un cadre épais qui sort de 13 cm du mur, le verre 9 cm en retrait du cadre (l'embrasure fait
        une ombre), des meneaux devant le verre. Le verre est emissiveVitre* ou sa variante B : le jeu les relie au jour et à la
        nuit (le paramètre « verre » des anciens appels, un matériau lumineux, n'est plus utilisé)."""
        mat = self.verre(allumee, teinte)
        ep, sail = 0.12, 0.13          # largeur du cadre, saillie devant le mur
        yv = -0.04                     # le verre, 4 cm devant le mur (les murs sont pleins) et 9 cm derrière le cadre
        yc = -sail / 2
        p = [vitre("vitre", ww, wh, yv, mat, arc)]
        for sx in (-1, 1):
            p.append(box("cadre", (ep, sail, wh + (0 if arc else 2 * ep)), (sx * (ww + ep) / 2, yc, 0), cadre))
        p.append(box("cadre", (ww + (2 * ep if arc else 0), sail, ep), (0, yc, -(wh + ep) / 2), cadre))
        if arc:
            p.append(arc_cadre("arc", ww / 2, ww / 2 + ep, -sail, 0, wh / 2, cadre))
        else:
            p.append(box("cadre", (ww, sail, ep), (0, yc, (wh + ep) / 2), cadre))
        if appui:
            p.append(box("appui", (ww + 0.5, sail + 0.14, 0.09), (0, -(sail + 0.14) / 2, -wh / 2 - ep - 0.045), cadre, bevel=0.02))
            if self.id in LUMIGNONS and face != "back":
                p += lumignons(ww, -(sail + 0.14) / 2, -wh / 2 - ep)
        if croisillon:
            # meneaux : un montant, une traverse (deux pour une grande baie), 2 cm en retrait du cadre
            ym, em = (yv - sail + 0.02) / 2 - 0.0, sail - 0.02 + yv
            p.append(box("meneau", (0.055, em, wh + (ww / 2 if arc else 0)), (0, ym, (ww / 4 if arc else 0)), cadre))
            p.append(box("traverse", (ww, em, 0.055), (0, ym, wh / 2 if arc else wh * 0.14), cadre))
            if ww > 2.4:
                for sx in (-1, 1):
                    p.append(box("meneau", (0.055, em, wh), (sx * ww / 4, ym, 0), cadre))
        P, rz = self.face(face, u, zc)
        put(p, P, rz)
        self.haut.extend(p)
        # seules les vitres allumées la nuit font un halo sur le parvis
        if not mat.endswith("B"):
            self.lum_dehors(P[0] + math.sin(rz) * 1.5, P[1] - math.cos(rz) * 1.5, teinte, 3.2 + ww * 0.6, 0.6)

    def baie(self, ww, wh, P, cadre="ardoise", allumee=None, meneaux=1, ep=0.07):
        """petite baie hors des murs principaux (lucarne, étage) : le verre et son cadre, face -y, en P"""
        mat = self.verre(allumee)
        p = [vitre("vitre", ww, wh, 0.0, mat)]
        for sx in (-1, 1):
            p.append(box("cadre", (ep, 0.1, wh + 2 * ep), (sx * (ww + ep) / 2, -0.04, 0), cadre))
        for sz in (-1, 1):
            p.append(box("cadre", (ww, 0.1, ep), (0, -0.04, sz * (wh + ep) / 2), cadre))
        for k in range(meneaux):
            p.append(box("meneau", (0.045, 0.06, wh), ((k + 1) * ww / (meneaux + 1) - ww / 2, -0.035, 0), cadre))
        put(p, P, 0)
        self.haut.extend(p)

    def sol_parquet(self, tons, **kw):
        """lames de parquet sur tout le sol de la pièce"""
        hw, hd = self.w / 2 - T, self.d / 2 - T
        self.revetement += M.sol_parquet(-hw, -hd, hw, hd, tons, z=F + SOL, rng=RS, **kw)

    def sol_dalles(self, tons, pas=1.0, joint=0.015):
        hw, hd = self.w / 2 - T, self.d / 2 - T
        self.revetement += M.sol_dalles(-hw, -hd, hw, hd, tons, pas, joint, z=F + SOL)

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

    def sign(self, txt, size, z, style="planche", y=None, face="front", u=0.0, lampes=2, lumiere_=True, **kw):
        """enseigne modélisée (blender/enseignes.py) ; txt peut être (français, anglais). style : planche (bois
        peint), plaque (émaillée), relief (lettres découpées, rétroéclairées la nuit), affiche (encadrée).
        lampes : nombre de lampes col-de-cygne au-dessus, qui l'éclairent la nuit (halo chaud sur la façade)."""
        fr, en = txt if isinstance(txt, tuple) else (txt, txt)
        parts = {"planche": EN.planche, "plaque": EN.plaque, "relief": EN.relief, "affiche": EN.affiche}[style](fr, en, size, **kw)
        x0, x1, z1 = etendue(parts)
        if lampes:
            larg = x1 - x0
            xs = [0.0] if lampes == 1 else [x0 + larg * (0.18 + 0.64 * k / (lampes - 1)) for k in range(lampes)]
            parts += EN.col_de_cygne(xs, z1 + 0.06, y=0.06)
        P, rz = self.face(face, u, z)
        P = (P[0], P[1] if y is None else y, P[2])
        put(parts, P, rz)
        self.haut.extend(parts)
        if lumiere_ and face == "front":
            self.lum_dehors(u, -self.d / 2 - 0.6, "chaud", 3.6, 0.75)

    # ---------- export
    def build(self):
        gx, gz = self.x, self.z
        root = empty(self.id, (gx, -gz, 0))
        # dimensions lues par le jeu (caméra d'intérieur) : extras glTF -> userData
        root["largeur"], root["profondeur"], root["hauteur"] = self.w, self.d, self.H
        root["sol"], root["mur"] = F, T
        rot = Matrix.Rotation(-math.radians(self.angle), 4, "Z")
        textes = langues([self.haut])
        textes_bas = langues([self.bas, self.dehors])
        if self.revetement:
            self.bas.append(M.nappe("revetement", self.revetement))
        bas = merge(f"basPhysicalFixed__{self.id}", self.bas)
        for size, loc, rz in self.cols:
            collider(bas, size, loc, rz if isinstance(rz, tuple) else (0, 0, rz))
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
        for k, o in enumerate(textes_bas):
            o.name = f"langue{o['langue']}Bas{k}__{self.id}"
            tops.append(o)
        if self.dehors:
            tops.append(merge(f"refDehors__{self.id}", self.dehors))
        rb = min(self.w, self.d) / 2 - 0.5
        tops.append(empty(f"refZoneBounding__{self.id}", (0, 0, 1), (rb, rb, rb)))
        rf = math.hypot(self.w, self.d) / 2 + 6
        tops.append(empty(f"refZoneFrustum__{self.id}", (0, 0, 0), (rf, rf, rf)))
        for nom, loc in self.points:
            tops.append(empty(f"refPoint{nom}__{self.id}", loc))
        for nom, loc in self.reperes:
            tops.append(empty(f"ref{nom}__{self.id}", loc))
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


def fut_cannele(name, r, h, loc, col, cannelures=12, creux=0.86):
    """fût de colonne cannelé : un prisme en étoile douce (arêtes vives, creux entre elles), sans dessus ni dessous"""
    bm = bmesh.new()
    n = cannelures * 2
    bas, haut = [], []
    for k in range(n):
        a = k / n * math.tau
        rr = r if k % 2 == 0 else r * creux
        bas.append(bm.verts.new((math.cos(a) * rr, math.sin(a) * rr, -h / 2)))
        haut.append(bm.verts.new((math.cos(a) * rr * 0.94, math.sin(a) * rr * 0.94, h / 2)))
    for k in range(n):
        bm.faces.new((bas[k], bas[(k + 1) % n], haut[(k + 1) % n], haut[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_object(name, bm)
    colorize(ob, col)
    return place(ob, loc)


def column(B, x, y, r, h0, h1, col, base="pierre"):
    """colonne dorique : plinthe carrée, tore, fût cannelé qui s'affine, échine et tailloir"""
    B.bas.append(box("base", (r * 2.7, r * 2.7, 0.16), (x, y, h0 + 0.08), base, bevel=0.03))
    B.bas.append(cyl("tore", r * 1.22, 0.1, (x, y, h0 + 0.21), base, verts=16, bevel=0.03))
    z0, z1 = h0 + 0.26, h1 - 0.34
    # le fût s'affine de bas en haut : les deux moitiés (bas, haut) gardent le même profil à la coupe
    conic = lambda z: 1 - 0.06 * (z - z0) / (z1 - z0)  # noqa: E731
    for partie, za, zb in ((B.bas, z0, CUT), (B.haut, CUT, z1)):
        f = fut_cannele("fut", r * conic(za), zb - za, (x, y, (za + zb) / 2), col)
        k = conic(zb) / conic(za) / 0.94
        for v in f.data.vertices:
            if v.co.z > 0:
                v.co.x *= k
                v.co.y *= k
        partie.append(f)
    B.haut.append(cyl("echine", r * 0.98, 0.14, (x, y, h1 - 0.27), base, verts=16, r2=r * 1.3))
    B.haut.append(box("tailloir", (r * 2.8, r * 2.8, 0.2), (x, y, h1 - 0.1), base, bevel=0.03))
    B.solid((r * 2.2, r * 2.2, h1 - h0), (x, y, (h0 + h1) / 2))


def fleur(x, y, z, col, h=0.2, penche=0.0):
    """fleur sur sa tige : une corolle à six pétales tournée vers la rue, un cœur jaune, une feuille"""
    p = [cyl("tige", 0.012, h, (x, y, z + h / 2), "feuille", verts=4, caps=False),
         cyl("corolle", 0.075, 0.03, (x + penche, y - 0.02, z + h), col, verts=6, r2=0.03, rot=(-0.9, 0, 0)),
         sphere("coeur", 0.028, (x + penche, y - 0.035, z + h + 0.012), "jaune", subdiv=1),
         sphere("feuille", 0.06, (x + 0.04, y, z + h * 0.45), "vert", subdiv=1, scale=(1.2, 0.5, 0.25), smooth=False)]
    return p


def massif(x0, x1, y, z, fleurs=("rose", "jaune", "blanc"), haut=0.26, liste=None):
    """feuillage d'une jardinière : des touffes rondes de deux verts, des fleurs sur tige, du lierre qui retombe"""
    p = []
    n = max(2, int((x1 - x0) / 0.24))
    for k in range(n):
        x = x0 + (k + 0.5) * (x1 - x0) / n
        r = RS.uniform(0.13, 0.17)
        o = sphere("touffe", r, (x, y + RS.uniform(-0.03, 0.03), z + r * 0.55), "vert" if k % 2 else "feuille", subdiv=2, scale=(1.1, 0.95, 0.8))
        p.append(o)
        if fleurs and k % 2 == 0:
            p += fleur(x + RS.uniform(-0.04, 0.04), y - 0.1, z + 0.05, RS.choice(fleurs), haut + RS.uniform(-0.04, 0.05), RS.uniform(-0.02, 0.02))
    for x in (x0 + 0.05, x1 - 0.05):
        p.append(sphere("lierre", 0.1, (x, y - 0.16, z - 0.06), "vertFonce", subdiv=1, scale=(0.9, 0.5, 1.3), smooth=False))
    return p


def planter(B, x, y, w=1.0, d=0.5, col="boisFonce", fleurs=True, teintes=("rose", "jaune", "blanc")):
    """bac de bois à lattes, pieds, terre, et un massif de buis fleuri (ou de buis seul)"""
    B.dehors.append(box("bac", (w, d, 0.4), (x, y, F + 0.25), col, bevel=0.03))
    B.dehors.append(box("rebord", (w + 0.06, d + 0.06, 0.05), (x, y, F + 0.455), col, bevel=0.015))
    B.dehors.append(box("terre", (w - 0.1, d - 0.1, 0.02), (x, y, F + 0.47), "ecorce"))
    for sx in (-1, 1):
        B.dehors.append(box("pied", (0.08, d - 0.06, 0.06), (x + sx * (w / 2 - 0.1), y, F + 0.03), col))
    B.dehors += massif(x - w / 2 + 0.06, x + w / 2 - 0.06, y, F + 0.47, teintes if fleurs else None)
    B.solid((w, d, 0.9), (x, y, F + 0.45))


def wall_lamp(B, face, u, z, mat="emissiveLanterne"):
    """lanterne de façade : une potence de fer, une cage à quatre montants, un verre qui s'allume la nuit
    (emissiveLanterne : éteint le jour), un chapeau et un fleuron"""
    p = [box("platine", (0.14, 0.03, 0.3), (0, -0.015, 0.02), "noir", bevel=0.01),
         box("potence", (0.04, 0.3, 0.04), (0, -0.16, 0.14), "noir"),
         box("jambe", (0.03, 0.22, 0.03), (0, -0.11, 0.05), "noir", rot=(0.75, 0, 0)),
         cyl("anneau", 0.02, 0.08, (0, -0.3, 0.09), "noir", verts=5),
         frustum("chapeau", 0.3, 0.3, 0.08, 0.08, 0.1, (0, -0.3, -0.02), "noir"),
         box("fond", (0.22, 0.22, 0.03), (0, -0.3, -0.36), "noir"),
         sphere("fleuron", 0.03, (0, -0.3, -0.39), "laiton", subdiv=1)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(box("montant", (0.022, 0.022, 0.33), (sx * 0.1, -0.3 + sy * 0.1, -0.185), "noir"))
    p.append(glow("verre", (0.18, 0.18, 0.3), (0, -0.3, -0.185), mat))
    P, rz = B.face(face, u, z)
    put(p, P, rz)
    B.haut.extend(p)
    if face == "front":
        B.lum_dehors(u, -B.d / 2 - 0.9, "chaud", 4.0, 0.9)


def arbre_pot(B, x, y, pot="terreCuite", feuillage=("olive", "vert", "feuille"), h=1.5):
    """arbuste en pot (olivier taillé) : pot de terre cuite évasé, tronc qui se tord, trois boules de feuilles lisses"""
    z = F
    p = [cyl("pot", 0.2, 0.42, (x, y, z + 0.21), pot, r2=0.3, verts=12),
         cyl("col", 0.32, 0.07, (x, y, z + 0.44), "terreCuiteFonce", verts=12, bevel=0.015),
         cyl("terre", 0.27, 0.02, (x, y, z + 0.47), "ecorce", verts=12),
         cyl("soucoupe", 0.26, 0.03, (x, y, z + 0.015), "terreCuiteFonce", verts=12),
         M.tube_courbe("tronc", [(x, y, z + 0.45), (x + 0.04, y, z + 0.75), (x - 0.03, y + 0.02, z + 1.05), (x + 0.01, y, z + h - 0.25)],
                       [0.045, 0.04, 0.035, 0.03], "ecorce", cotes=6)]
    for k, (dx, dy, dz, r) in enumerate(((0, 0, 0, 0.4), (0.24, -0.05, -0.2, 0.26), (-0.22, 0.06, -0.14, 0.28), (0.05, 0.08, 0.3, 0.24))):
        p.append(sphere("feuillage", r, (x + dx, y + dy, z + h + dz), feuillage[k % len(feuillage)], subdiv=2, scale=(1, 1, 0.85)))
    B.dehors += p
    B.solid((0.6, 0.6, 1.6), (x, y, z + 0.8))


GAUCHE, DROITE, FOND, AVANT = PI / 2, -PI / 2, 0.0, PI   # rotation d'un meuble adossé à ce mur (il regarde la pièce)


def devant(P, rz=FACE, d=1.0):
    """le point à d mètres devant un meuble posé en P avec la rotation rz (sa face avant est -y)"""
    return (P[0] + math.sin(rz) * d, P[1] - math.cos(rz) * d)


def applique(B, mur, u, z=F + 1.15, mat="emissiveOrangeRadialGradient", couleur="chaud", rayon=3.2, force=0.9):
    """applique sous la coupe des murs (donc visible dans la salle) ; mur = "gauche", "fond" ou "droite" """
    hw, hd = B.w / 2 - T, B.d / 2 - T
    P, rz = {"gauche": ((-hw + 0.01, u, z), GAUCHE), "droite": ((hw - 0.01, u, z), DROITE), "fond": ((u, hd - 0.01, z), FOND)}[mur]
    parts = M.applique(mat)
    put(parts, P, rz)
    B.bas.extend(parts)
    B.lum(P[0] + math.sin(rz) * 0.5, P[1] - math.cos(rz) * 0.5, couleur, rayon, force)


def lampe(B, x, y, abat="creme", couleur="or", rayon=3.8, force=1.0):
    B.add(M.lampadaire_salon(abat), (x, y))
    B.lum(x, y, couleur, rayon, force)


# =================================================================== bâtiments

def biblio():
    B = Bat("biblio", 4.6)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("brique", "parquetJoint", socle="pierreFonce", plinthe="pierre")
    B.sol_parquet(("parquetMiel", "parquetMiel2", "parquetMiel3"))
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
    # bandeau de bois sombre, lettres découpées crème (sprint 5 : le laiton se fondait dans le bois de jour)
    B.sign(("BIBLIOTHÈQUE", "LIBRARY"), 0.34, F + DH + 0.66, style="relief", col="enseigneCreme", fond="boisPeint", fonte="slab", depth=0.04)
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
    # présentoir du classement : le podium, avec la vraie couverture sur chacun des trois livres
    B.add(M.podium(), (0, 1.9))
    for k, (x, h) in enumerate(((0, 0.9), (-1.05, 0.6), (1.05, 0.4))):
        B.image(f"Podium{k}", 0.56, 0.76, (x, 1.9 - 0.11, F + h + 0.4))
    # deux potelets de part et d'autre du podium, une seule corde basse : plus de poteau devant les chiffres
    B.add(M.potelets(2, 3.7, 0.32), (0, 0.75))
    for sx in (-1, 1):
        B.add(M.table(2.2, 1.0), (sx * 3.4, -1.0))
        B.add(M.lampe_bureau(), (sx * 3.4 + 0.6, -1.0, F + 0.78))
        B.lum(sx * 3.4 + 0.6, -1.0, "or", 3.4, 1.0)
        for dx in (-0.55, 0.55):
            B.add(M.chaise(assise="vertFonce"), (sx * 3.4 + dx, -1.75), PI)
            B.add(M.chaise(assise="vertFonce"), (sx * 3.4 + dx, -0.25), 0)
        for k in range(2):
            B.dynamic("livre", [box("livre", (0.32, 0.24, 0.06), (0, 0, 0.03), R.choice(M.LIVRES), bevel=0.01)], (0.32, 0.24, 0.06),
                      (sx * 3.4 - 0.4 + k * 0.5, -1.0 + R.uniform(-0.2, 0.2), F + 0.79), R.uniform(0, 3), mass=0.2)
    B.add(M.tapis(3.0, 2.0, "velours", "laiton", "veloursFonce"), (-4.6, -3.2))
    B.add(M.tapis(4.4, 2.2, "vertFonce", "laiton", "feuille"), (0, -1.6))
    B.add(M.fauteuil(), (-5.3, -3.1), PI / 2 + 0.3)
    B.add(M.fauteuil(), (-3.9, -3.6), -0.2)
    lampe(B, -5.9, -2.1, "vertFonce")
    B.add(M.globe(), (4.9, -3.4))
    B.add(M.plante(1.5, "bleuPierre", "vertFonce"), (5.9, -0.6))
    B.add(M.echelle(), (-3.0, iy - 0.55, F), 0)
    B.bas[-1].rotation_euler.x = -0.22
    # présentoir des étagères : un lutrin au grand livre ouvert, tourné vers la caméra
    Pl = (3.3, 2.5)
    B.presentoir(M.presentoir_biblio(), Pl, lum=("or", 3.4, 1.0))
    for u in (-5.2, 5.2):
        applique(B, "fond", u, F + 1.2)
    applique(B, "gauche", 1.9)
    B.lum(0, 1.6, "or", 4.5, 0.7)
    B.point("Classement", 0, 0.4)
    B.point("Etageres", *devant(Pl, FACE, 1.05))
    return B


def cine():
    B = Bat("cine", 5.0)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("creme", "moquette", socle="saumon", porte="rouge", plinthe="saumon", mur_haut="creme")
    for z in (H - 0.5, H - 0.9):
        B.haut.extend(ceinture("bandeau", w + 0.12, d + 0.12, 0.14, (0, 0, z), "saumon"))
    for sx in (-1, 1):
        B.split("pilastre", (0.5, 0.4, H - F), (sx * (hw - 0.2), -hd - 0.05, (F + H) / 2), "saumon")
        B.split("pilastre", (0.4, 0.4, H - F), (sx * 1.6, -hd - 0.05, (F + H) / 2), "brique")
    for u in (-4.1, 4.1):
        B.window("front", u, 3.0, 0.9, 2.0, cadre="saumon", teinte="rose")
    for f in ("left", "right"):
        for u in (-3, 0, 3):
            B.window(f, u, 3.2, 0.7, 0.7, cadre="saumon", appui=False, teinte="rose")
    top = B.roof_flat("saumon", "brique", parapet=0.35)
    # tour enseigne art déco
    tz = top + 0.2
    B.haut.append(box("tour", (1.5, 0.9, 4.2), (0, -hd + 0.2, tz + 1.7), "rouge", bevel=0.04))
    B.haut.append(box("gradin", (1.9, 1.0, 0.4), (0, -hd + 0.2, tz - 0.2), "brique", bevel=0.03))
    for k in range(3):
        B.haut.append(box("gradin", (1.2 - k * 0.3, 0.8 - k * 0.15, 0.35), (0, -hd + 0.2, tz + 3.95 + k * 0.35), ["saumon", "brique", "or"][k], bevel=0.03))
    # tour art déco : deux joncs de laiton (avant : deux néons violets) et les lettres CINÉ découpées, crème,
    # rétroéclairées la nuit (planche 15 du pack de concepts)
    for sx in (-1, 1):
        B.haut.append(box("jonc", (0.07, 0.08, 4.0), (sx * 0.8, -hd - 0.27, tz + 1.7), "laitonMat", bevel=0.02))
    # sprint 5 : « CINEMA » en anglais, six lettres plus petites sur la même hauteur (audit, bug 13)
    for mot_, langue_, taille, pas in (("CINÉ", "Fr", 0.8, 0.92), ("CINEMA", "En", 0.56, 0.62)):
        for k, ch in enumerate(mot_):
            zc = tz + 3.2 + (0.8 - taille) / 2 - k * pas
            lr = EN.mot("lettreRetro", ch, taille, (0, -hd - 0.255, zc), "rouge", fonte="pally", depth=0.006, offset=0.06 * taille / 0.8, mat="enseigneRetro")
            le = EN.mot("lettre", ch, taille, (0, -hd - 0.33, zc), "enseigneCreme", fonte="pally", depth=0.08)
            lr["langue"] = le["langue"] = langue_
            B.haut += [lr, le]
    # marquise
    mz = F + DH + 0.5
    B.haut.append(box("marquise", (4.6, 1.8, 0.5), (0, -hd - 0.75, mz), "saumon", bevel=0.05))
    # le programme : un tableau à lettres crème, rainuré, aux lettres noires enfichées, cerné d'ampoules
    B.haut += put(EN.tableau("CE SOIR", "TONIGHT", 0.3, 4.2, 0.5, cadre="laitonMat"), (0, -hd - 1.68, mz + 0.03))
    for k in range(13):
        B.haut.append(sphere("ampoule", 0.06, (-2.2 + k * 0.366, -hd - 1.7, mz - 0.3), mat="emissiveOrangeRadialGradient", subdiv=1))
    for sx in (-1, 1):
        for k in range(5):
            B.haut.append(sphere("ampoule", 0.05, (sx * 2.32, -hd - 0.1 - k * 0.38, mz - 0.3), mat="emissiveOrangeRadialGradient", subdiv=1))
    B.lum_dehors(0, -hd - 1.6, "or", 6.0, 1.0)
    for sx in (-1, 1):
        B.lum_dehors(sx * 0.8, -hd - 0.8, "chaud", 4.0, 0.4)
    # tapis rouge et potelets dorés devant la porte
    B.dehors.append(box("tapisRouge", (DW + 0.5, 2.6, 0.03), (0, -hd - 1.5, 0.165), "rouge"))
    for sx in (-1, 1):
        for y in (-hd - 0.9, -hd - 2.5):
            B.dehors.append(cyl("potelet", 0.035, 0.85, (sx * 1.35, y, 0.57), "or", verts=8))
            B.dehors.append(cyl("piedPotelet", 0.13, 0.04, (sx * 1.35, y, 0.17), "or", verts=10))
            B.dehors.append(sphere("pommeau", 0.06, (sx * 1.35, y, 1.02), "or", subdiv=1))
        B.dehors.append(box("cordon", (0.04, 1.6, 0.04), (sx * 1.35, -hd - 1.7, 0.88), "rouge"))
    # vitrines d'affiches dehors
    for sx in (-1, 1):
        B.dehors.append(box("vitrineAffiche", (1.2, 0.2, 1.75), (sx * 3.2, -hd - 0.3, F + 1.05), "rouge", bevel=0.03))
        B.dehors.append(box("vitrineCadre", (1.06, 0.06, 1.56), (sx * 3.2, -hd - 0.39, F + 1.05), "or"))
        for k in range(5):
            B.dehors.append(sphere("ampoule", 0.04, (sx * 3.2 - 0.5 + k * 0.25, -hd - 0.42, F + 1.98), mat="emissiveOrangeRadialGradient", subdiv=1))
        B.image(f"Affiche{0 if sx < 0 else 1}", 0.95, 1.45, (sx * 3.2, -hd - 0.41, F + 1.05))
        B.solid((1.2, 0.2, 1.75), (sx * 3.2, -hd - 0.3, F + 1.05))
    # intérieur : une salle obscure. Scène basse, écran entier, rideaux et lambrequin, gradins de 15 cm
    sy = hd - T - 0.75
    hs = 0.3                                   # hauteur de la scène
    B.bas.append(box("scene", (w - 1.0, 1.4, hs), (0, sy, F + hs / 2), "boisFonce", bevel=0.03))
    B.solid((w - 1.0, 1.4, hs), (0, sy, F + hs / 2))
    ew, eh = 6.6, 2.8
    ze = F + hs + 0.25 + eh / 2
    B.bas.append(box("ecranCadre", (ew + 0.4, 0.2, eh + 0.4), (0, sy + 0.4, ze), "nuit"))
    B.image("Ecran", ew, eh, (0, sy + 0.29, ze))
    B.solid((ew + 0.4, 0.3, eh + 0.4), (0, sy + 0.4, ze))
    for x0 in (-4.55, 3.75):
        B.add(M.rideaux(3.5), (x0, sy + 0.1, F + hs))
    B.bas.append(box("lambrequin", (9.6, 0.34, 0.5), (0, sy + 0.1, F + hs + 3.55), "rouge", bevel=0.05))
    for k in range(12):
        B.bas.append(box("frange", (0.5, 0.36, 0.14), (-4.4 + k * 0.8, sy + 0.1, F + hs + 3.25), "or", bevel=0.03))
    # rampe lumineuse au pied de la scène
    for k in range(7):
        B.bas.append(glow("rampe", (0.5, 0.08, 0.05), (-3.6 + k * 1.2, sy - 0.74, F + 0.03), "emissiveOrangeRadialGradient"))
    # trois rangées ; les deux du fond montent de 15 cm chacune : on les gravit en marchant, sans sauter
    lg = w - 2 * T - 0.1
    paliers = ((-0.9, 0.5, 0.15), (-2.3, -0.9, 0.30), (-2.9, -2.3, 0.15))
    for (y0, y1, h) in paliers:
        B.bas.append(box("gradin", (lg, y1 - y0, h), (0, (y0 + y1) / 2, F + h / 2), "moquette"))
        B.solid((lg, y1 - y0, h), (0, (y0 + y1) / 2, F + h / 2))

    def niveau(y):
        """hauteur du sol de la salle en y : le plancher, ou le dessus d'un gradin"""
        for (y0, y1, h) in paliers:
            if y0 <= y < y1:
                return F + h
        return F + SOL

    # moquette de cinéma : un semis régulier de losanges, un sur deux piqué d'or, qui suit les gradins
    B.revetement.append(M.rect(-hw + T, -hd + T, hw - T, hd - T, F + SOL, "moquette"))
    for i in range(-8, 9):
        for j in range(0, 12):
            x, y = i * 0.78 + (0.39 if j % 2 else 0), -4.7 + j * 0.74
            if abs(x) < 1.0 or abs(x) > lg / 2 - 0.3 or y > sy - 0.95:
                continue
            z = niveau(y) + 0.012
            if niveau(y - 0.2) != niveau(y + 0.2):
                continue
            B.revetement.append(M.losange(x, y, 0.2, 0.2, z, "moquette2"))
            if (i + j) % 2 == 0:
                B.revetement.append(M.losange(x, y, 0.06, 0.06, z + 0.006, "laiton"))
    # tapis rouge de l'allée : il monte les gradins, bordé de deux filets dorés (avant, une seule plaque au sol,
    # enterrée sous les gradins)
    for (y0, y1) in ((-5.1, -2.9), (-2.9, -2.3), (-2.3, -0.9), (-0.9, 0.5), (0.5, 2.9)):
        z = niveau((y0 + y1) / 2) + 0.014
        B.revetement.append(M.rect(-0.7, y0, 0.7, y1, z, "velours"))
        for sx in (-1, 1):
            B.revetement.append(M.rect(sx * 0.7 - 0.03, y0, sx * 0.7 + 0.03, y1, z + 0.004, "laiton"))
    for y_, h in ((0.5, 0.15), (-0.9, 0.30), (-2.3, 0.30), (-2.9, 0.15)):
        # nez de marche lumineux : on voit où poser le pied dans le noir
        B.bas.append(glow("nez", (lg - 0.4, 0.06, 0.03), (0, y_ + (0.04 if y_ > -1 else -0.04) * (-1), F + h + 0.016), "emissiveOrangeRadialGradient"))
    for i, (y, lift) in enumerate(((1.2, 0.0), (-0.2, 0.15), (-1.6, 0.30))):
        for sx in (-1, 1):
            B.add(M.rangee_sieges(4), (sx * 2.75, y, F + lift), PI)
        # numéro du rang, lumineux, à plat au bord de l'allée (il se lit depuis la caméra)
        B.bas.append(box("plaqueRang", (0.5, 0.46, 0.02), (-1.08, y - 0.05, F + max(lift, SOL) + 0.012), "nuit", bevel=0.008))
        B.bas.append(texte("rang", str(i + 1), 0.36, (-1.08, y - 0.17, F + max(lift, SOL) + 0.024), rot=(0, 0, 0), mat=LUMINEUX["or"], depth=0.012))
    # appliques sur le mur gauche et de part et d'autre de l'écran
    for u in (-3.6, -0.6, 2.4):
        applique(B, "gauche", u, F + 1.2, couleur="chaud", rayon=3.0, force=0.8)
    B.lum(0, sy - 1.6, "ecran", 7.5, 1.0)
    for sx in (-1, 1):
        B.lum(sx * 2.6, sy - 1.0, "ecran", 5.0, 0.6)
    B.add(M.stand_popcorn(), (hw - T - 1.4, -hd + T + 0.7), PI)
    B.lum(hw - T - 1.4, -hd + T + 1.2, "chaud", 3.0, 0.8)
    B.add(M.plante(1.3, "rouge", "vertFonce"), (-hw + T + 0.5, -hd + T + 0.55))
    for k in range(3):
        B.dynamic("popcorn", [cyl("seau", 0.09, 0.22, (0, 0, 0.11), "rouge", r2=0.12, verts=10),
                              cyl("rayure", 0.1, 0.06, (0, 0, 0.12), "blanc", r2=0.11, verts=10)], (0.22, 0.22, 0.22),
                  (2.2 + k * 0.5, -3.9), 0, mass=0.1)
    # présentoir : le totem « à l'affiche », près de l'entrée, tourné vers la caméra
    Pt = (-3.3, -3.75)
    B.presentoir(M.presentoir_cine(), Pt, lum=("or", 3.8, 1.0))
    B.point("Films", *devant(Pt, FACE, 1.05))
    return B


def disques():
    B = Bat("disques", 4.0)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("turquoise", "parquetJoint", socle="pierre", porte="boisClair", plinthe="boisClair")
    B.sol_parquet(("parquetMiel", "parquetMiel2", "parquetMiel3", "parquetMiel"), larg=0.26)
    B.haut.extend(ceinture("bandeau", w + 0.14, d + 0.14, 0.7, (0, 0, H - 0.35), "saumon"))
    for u in (-3.0, 3.0):
        B.window("front", u, 2.45, 2.6, 1.5, cadre="boisClair")
        aw = []
        for k in range(7):
            aw.append(box("store", (0.44, 1.1, 0.06), (-1.32 + k * 0.44, -0.55, 0), "saumon" if k % 2 else "creme"))
        put(aw, (0, 0, 0), 0)
        for o in aw:
            o.matrix_basis = Matrix.Rotation(0.45, 4, "X") @ o.matrix_basis
        put(aw, (u, -hd - 0.05, 3.55), 0)
        B.haut.extend(aw)
    for f in ("left", "right"):
        B.window(f, 0, 2.45, 1.8, 1.3, cadre="boisClair")
    top = B.roof_flat("saumon", "boisClair", parapet=0.3)
    # lettres découpées, rétroéclairées la nuit (planche 16 du pack de concepts). Sprint 5 : crème sur un bandeau
    # rouge brique, comme les stores ; le brun sur crème disparaissait de jour sous la lumière bleutée
    B.sign(("DISQUES", "RECORDS"), 0.44, H - 0.35, style="relief", col="enseigneCreme", fond="emailRouge", larg=4.2, haut=0.66, fonte="pally", y=-hd - 0.06)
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
    # caisses dehors. Sprint 6 (bords) : contre le socle et plus près de la porte (±2,3 m au lieu de ±3 m) : la route
    # sud tourne juste avant le disquaire, une voiture lancée qui élargissait touchait la caisse du sud
    cx_, cy_ = 2.3, -hd - 0.68
    for sx in (-1, 1):
        B.dehors.append(box("caisse", (0.9, 0.55, 0.5), (sx * cx_, cy_, F + 0.25), "bois", bevel=0.02))
        for k in range(6):
            o = box("pochette", (0.8, 0.02, 0.32), (sx * cx_, cy_ - 0.2 + k * 0.07, F + 0.6), R.choice(M.LIVRES))
            o.rotation_euler.x = -0.3
            B.dehors.append(o)
        B.solid((0.9, 0.55, 0.8), (sx * cx_, cy_, F + 0.4))
    # intérieur
    for x, y in ((-2.6, 1.1), (0.2, 1.1)):
        B.add(M.table_bacs(), (x, y))
    B.add(M.tapis(3.4, 2.2, "turquoise", "saumon", "creme"), (1.2, -1.5))
    # mur de pochettes
    wy = hd - T - 0.2
    B.bas.append(box("panneau", (5.2, 0.12, 2.6), (-0.6, wy, F + 1.3), "boisFonce", bevel=0.02))
    B.solid((5.2, 0.2, 2.6), (-0.6, wy, F + 1.3))
    k = 0
    for row in range(3):
        for col in range(6):
            B.image(f"Pochette{k}", 0.62, 0.62, (-2.7 + col * 0.84, wy - 0.07, F + 0.65 + row * 0.8))
            k += 1
    for u in (-3.6, 2.4):
        B.bas.append(glow("spotMur", (0.3, 0.1, 0.06), (u * 0.0 + (-3.3 if u < 0 else 2.1), wy - 0.12, F + 2.72), "emissiveOrangeRadialGradient"))
    B.lum(-0.6, wy - 1.0, "or", 5.0, 0.9)
    # coin écoute : la platine sur son meuble, le casque, deux enceintes, adossés au mur gauche
    B.add(M.table(2.2, 0.7, 1.0, "boisClair", "boisFonce"), (-hw + T + 0.45, -1.2), GAUCHE)
    tt = M.platine(0.9)[0]
    B.add((tt, []), (-hw + T + 0.45, -0.9, F + 1.0), GAUCHE)
    B.add(([torus("casque", 0.14, 0.03, (0, 0, 0.14), "noir", rot=(PI / 2, 0, 0), major=16, minor=5),
            sphere("ecouteur", 0.07, (-0.14, 0, 0.05), "rouge", subdiv=1), sphere("ecouteur", 0.07, (0.14, 0, 0.05), "rouge", subdiv=1)], []),
          (-hw + T + 0.45, -1.9, F + 1.0), GAUCHE)
    for y in (-2.9, 0.4):
        B.add(M.enceinte(1.1), (-hw + T + 0.4, y), GAUCHE)
    applique(B, "gauche", -1.2, F + 1.3)
    B.add(M.jukebox(), (hw - T - 1.0, hd - T - 0.55), FOND)
    B.lum(hw - T - 1.0, hd - T - 1.2, "rose", 3.6, 0.9)
    B.add(M.plante(1.3, "saumon", "vertFonce"), (hw - T - 0.5, -hd + T + 0.5))
    B.add(M.fauteuil("saumon", "creme"), (3.6, -0.3), DROITE - 0.3)
    lampe(B, 4.4, 1.1, "saumon")
    # plus de vinyles qui traînent par terre : une caisse de disques à côté du fauteuil, deux pochettes sorties
    # posées dessus
    cx, cy = 3.0, -1.5
    B.bas.append(box("caisse", (0.7, 0.5, 0.42), (cx, cy, F + 0.23), "bois", bevel=0.02))
    for k in range(7):
        o = box("pochette", (0.62, 0.02, 0.32), (cx, cy - 0.19 + k * 0.055, F + 0.5), M.LIVRES[(k * 3 + 2) % len(M.LIVRES)])
        o.rotation_euler.x = -0.22
        B.bas.append(o)
    B.bas += [cyl("disque", 0.15, 0.012, (cx + 0.02, cy - 0.3, F + 0.58), "noir", axis="Y", verts=16, rot=(-0.22, 0, 0)),
              cyl("label", 0.05, 0.016, (cx + 0.02, cy - 0.3, F + 0.58), "jaune", axis="Y", verts=8, rot=(-0.22, 0, 0))]
    B.solid((0.7, 0.5, 0.7), (cx, cy, F + 0.35))
    # présentoir : le bac des coups de cœur, près de l'entrée, tourné vers la caméra
    Pb = (-2.3, -2.7)
    B.presentoir(M.presentoir_disques(), Pb, lum=("or", 3.4, 1.0))
    B.point("Bacs", *devant(Pb, FACE, 1.0))
    B.point("Platine", *devant((-hw + T + 0.45, -0.9), GAUCHE, 1.1))
    return B


# Fête des Lumières (sprint 6) : des lumignons sur l'appui des fenêtres de ces bâtiments, comme à Lyon le
# 8 décembre. Le jeu les allume la nuit (sources/yani/FeteLumieres.js : lumignonVerre, lumignonFlamme).
LUMIGNONS = {"biblio", "cine", "bureau", "anime", "disques"}  # pas les écrits : leurs jardinières cachent l'appui


def lumignons(ww, y, z):
    """petits verres posés sur un appui de fenêtre (y : milieu de l'appui, z : dessus de l'appui), avec une
    flamme qui dépasse du bord ; deux à quatre selon la largeur de la fenêtre"""
    n = max(2, min(4, int(ww / 0.42)))
    p = []
    for k in range(n):
        x = (k - (n - 1) / 2) * min(0.42, (ww - 0.2) / max(1, n - 1))
        p.append(cyl("lumignon", 0.065, 0.11, (x, y, z + 0.055), mat="lumignonVerre", verts=8, r2=0.075))
        p.append(cyl("flamme", 0.022, 0.06, (x, y, z + 0.135), mat="lumignonFlamme", verts=5, r2=0.0))
    return p


def musee():
    B = Bat("musee", 5.0)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("blanc", "marbreJoint", socle="pierre", porte="boisFonce", plinthe="pierre")
    # dallage de marbre clair en damier doux, quelques dalles veinées
    B.sol_dalles(("marbre", "marbre2"), 1.2, 0.018)
    for i in range(-6, 6):
        for j in range(-5, 5):
            if RS.random() < 0.38:
                x0, y0 = i * 1.2 + 0.1, j * 1.2 + 0.2
                if abs(x0 + 0.5) > hw - T - 0.7 or abs(y0 + 0.4) > hd - T - 0.7:
                    continue
                a, b_ = RS.uniform(0.1, 0.5), RS.uniform(0.5, 0.9)
                B.revetement.append(M.bande(x0 + 0.05, y0 + a * 0.8, x0 + 0.95, y0 + b_ * 0.8, 0.035, F + SOL + 0.006, "marbreVeine"))
                if RS.random() < 0.5:
                    B.revetement.append(M.bande(x0 + 0.4, y0 + 0.05, x0 + 0.7, y0 + (a + b_) * 0.4, 0.022, F + SOL + 0.006, "marbreVeine"))
    # portique : plateforme, colonnes, fronton
    B.bas.append(box("parvis", (w + 0.8, 2.4, F), (0, -hd - 1.2, F / 2), "pierre", bevel=0.04))
    B.solid((w + 0.8, 2.4, F), (0, -hd - 1.2, F / 2))
    for k in range(3):
        B.bas.append(box("marche", (DW + 3.0, 0.45, F * (2 - k) / 3 + 0.02), (0, -hd - 2.6 - 0.0 + k * 0.0 - k * 0.35, (F * (2 - k) / 3 + 0.02) / 2), "pierre"))
    for x in (-5.6, -3.4, -1.3, 1.3, 3.4, 5.6):
        column(B, x, -hd - 1.4, 0.3, F, H, "blanc")
    B.haut.append(box("entablement", (w + 0.9, d + 2.9, 0.55), (0, -1.2, H + 0.27), "pierre", bevel=0.04))
    B.haut.append(gable("fronton", w + 0.9, d + 2.9, 1.7, (0, -1.2, H + 0.55), "blanc", overhang=0.15))
    # la façade sous le portique : un soubassement de pierre, un encadrement de porte à fronton, deux
    # bannières d'exposition (des formes, pas de titre : rien d'inventé) et deux lanternes
    for sx in (-1, 1):
        lg_ = hw - DW / 2 - 0.3
        B.bas.append(box("soubassement", (lg_, 0.08, 0.85), (sx * (DW / 2 + 0.3 + lg_ / 2), -hd - 0.04, F + 0.425), "pierre", bevel=0.02))
        B.split("pilastrePorte", (0.34, 0.16, DH + 0.1), (sx * (DW / 2 + 0.34), -hd - 0.08, F + (DH + 0.1) / 2), "pierre")
        bx = sx * 3.3
        B.haut += [box("banniereTringle", (1.1, 0.06, 0.06), (bx, -hd - 0.08, 4.25), "laiton"),
                   box("banniere", (0.95, 0.03, 2.3), (bx, -hd - 0.06, 3.08), "velours" if sx < 0 else "indigo"),
                   box("banniereBas", (0.95, 0.05, 0.06), (bx, -hd - 0.06, 1.92), "laiton"),
                   cyl("motifRond", 0.26, 0.02, (bx, -hd - 0.085, 3.55), "creme", axis="Y", verts=16),
                   box("motifBarre", (0.6, 0.02, 0.07), (bx, -hd - 0.085, 2.9), "creme"),
                   box("motifBarre", (0.4, 0.02, 0.07), (bx, -hd - 0.085, 2.72), "laiton")]
        wall_lamp(B, "front", sx * 1.75, 2.75)
    B.haut += [box("frontonPorte", (DW + 1.1, 0.2, 0.2), (0, -hd - 0.1, F + DH + 0.28), "pierre", bevel=0.03),
               gable("frontonPorteHaut", DW + 1.0, 0.2, 0.36, (0, -hd - 0.1, F + DH + 0.38), "pierreFonce")]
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
               # sprint 5 : les collines restent dans le cadre (elles débordaient dessous et cachaient l'enseigne)
               sphere("colline", 1.0, (-0.55, fy - 0.0, fz - 0.52), "vert", subdiv=2, scale=(0.95, 0.08, 0.3)),
               sphere("colline", 0.9, (0.65, fy + 0.01, fz - 0.56), "vertFonce", subdiv=2, scale=(0.75, 0.08, 0.26))]
    # lettres de laiton sur une frise bleu de Prusse (sprint 5 : sur la pierre claire, le laiton ne se lisait pas)
    B.sign(("MUSÉE", "MUSEUM"), 0.44, H + 0.27, style="relief", col="laitonMat", fond="emailBleu", larg=3.4, haut=0.6, fonte="slab", depth=0.04, y=-hd - 2.6, lampes=0)
    # sprint 6 : deux lampes col-de-cygne comme les autres enseignes, fixées au nez du fronton (le fronton
    # déborde au-dessus de l'enseigne) et écartées du tableau doré ; la nuit, leur lumière chaude sur la frise
    lampes = EN.col_de_cygne([-1.42, 1.42], 0.0, y=0.0, avance=0.5, monte=0.16)
    put(lampes, (0, -hd - 2.8, H + 0.62), 0)
    B.haut.extend(lampes)
    B.lum_dehors(0, -hd - 3.1, "chaud", 3.4, 0.8)
    # statues dehors
    # sur le parvis, de part et d'autre des marches (les lanternes du parvis sont plus loin, aux angles)
    for sx in (-1, 1):
        B.dehors += [box("piedestal", (0.7, 0.7, 0.9), (sx * 4.5, -hd - 1.95, F + 0.45), "pierre", bevel=0.03),
                     box("tailloir", (0.84, 0.84, 0.1), (sx * 4.5, -hd - 1.95, F + 0.93), "pierreFonce", bevel=0.02),
                     box("buste", (0.5, 0.32, 0.45), (sx * 4.5, -hd - 1.95, F + 1.2), "blanc", bevel=0.08, seg=3),
                     sphere("tete", 0.2, (sx * 4.5, -hd - 1.95, F + 1.6), "blanc", subdiv=2)]
        B.solid((0.7, 0.7, 1.8), (sx * 4.5, -hd - 1.95, F + 0.9))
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
    # trois sculptures dessinées (une flamme torse, un nœud, des galets en équilibre) sur des socles de pierre
    for k, (x, kind, col) in enumerate(((-2.8, "noeud", "turquoise"), (0, "flamme", "laiton"), (2.8, "galets", "ardoise"))):
        B.add(M.socle_sculpture(kind, col), (x, -0.6))
    B.add(M.potelets(4, 1.3), (0, hd - T - 2.1))
    # les bancs ne sont plus dans l'axe de la porte : vu de la rue, le banc sombre barrait l'entrée à mi-hauteur.
    # Ils font face aux cimaises des côtés
    for sx in (-1, 1):
        B.add(M.banc_musee(2.0), (sx * 4.2, 1.0 if sx < 0 else 0.4), PI / 2)
    # deux petits chevalets tournés vers la caméra
    for k, P in enumerate(((-5.0, -1.0), (1.4, -3.6))):
        B.add(M.chevalet(), P, FACE)
        B.image(f"Toile{6 + k}", 0.85, 0.65, (P[0], P[1], F + 1.0), FACE, lift=0.05)
    B.add(M.plante(1.5, "pierreFonce", "vertFonce"), (-hw + T + 0.5, -hd + T + 0.5))
    B.add(M.plante(1.2, "pierreFonce"), (hw - T - 0.5, -hd + T + 0.5))
    # la boule dorée qu'on peut pousser n'est plus orpheline : elle a son socle bas et son coussin, comme une
    # pièce de la collection (elle en tombe si on la bouscule)
    B.bas += [cyl("socleBoule", 0.42, 0.16, (3.9, -2.6, F + 0.08), "pierre", verts=16, bevel=0.02),
              cyl("coussin", 0.3, 0.07, (3.9, -2.6, F + 0.19), "rouge", verts=14, bevel=0.02)]
    B.solid((0.75, 0.75, 0.2), (3.9, -2.6, F + 0.1))
    B.dynamic("boule", [sphere("boule", 0.25, (0, 0, 0.25), "or", subdiv=3)], (0.5, 0.5, 0.5), (3.9, -2.6, F + 0.23), 0, mass=0.6, shape="ball")
    # éclairage de galerie : une rampe au pied de chaque cimaise, un spot sur chaque sculpture
    for x in (-1.05, 1.05):
        B.bas.append(glow("rampe", (1.3, 0.1, 0.05), (x, hd - T - 1.25, F + 0.03), "emissiveWhiteRadialGradient"))
    B.lum(0, hd - T - 1.8, "blanc", 4.2, 0.9)
    for sx in (-1, 1):
        for y in (-0.9, 1.7):
            B.bas.append(glow("rampe", (0.1, 1.3, 0.05), (sx * (hw - T - 0.75), y, F + 0.03), "emissiveWhiteRadialGradient"))
            B.lum(sx * (hw - T - 1.3), y, "blanc", 3.4, 0.8)
    for x in (-2.8, 0, 2.8):
        B.lum(x, -0.6, "or", 2.6, 0.7)
    # présentoir : le chevalet d'atelier avec le dessin du moment, près de l'entrée
    Pc = (-2.6, -2.9)
    B.presentoir(M.presentoir_musee(), Pc, lum=("or", 3.4, 1.0))
    B.point("Dessins", *devant(Pc, FACE, 1.05))
    return B


def gym():
    B = Bat("gym", 4.4)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("bleuPierre", "gommeJoint", socle="pierre", porte="metal", plinthe="ardoise")
    # dalles de caoutchouc d'un mètre, deux gris, mouchetées de grains clairs
    B.sol_dalles(("gomme", "gomme2"), 1.0, 0.02)
    for k in range(170):
        x, y = RS.uniform(-hw + T + 0.1, hw - T - 0.1), RS.uniform(-hd + T + 0.1, hd - T - 0.1)
        g = RS.uniform(0.025, 0.05)
        B.revetement.append(M.losange(x, y, g, g, F + SOL + 0.008, "gommeGrain", RS.uniform(0, 1.5)))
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
    # grande plaque émaillée de club de sport, lettres rouge brique
    B.sign("GYM", 0.8, H - 0.05, style="plaque", larg=2.6, haut=1.15, filet="emailRouge", encre="emailRouge", y=-hd - 0.42, u=0)  # devant les blocs de façade (-hd - 0.35)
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
    for k, y in enumerate((-0.2, 1.3)):
        B.add(M.tapis_course(), (-hw + T + 1.1, y), GAUCHE)
    # tableau des records, adossé au mur gauche : il regarde la salle, son image aussi
    B.add(M.tableau_noir(1.6, 1.1, "nuit"), (-hw + T + 0.5, -1.7), GAUCHE)
    B.image("Records", 1.45, 0.95, (-hw + T + 0.5, -1.7, F + 0.75 + 0.55), GAUCHE, lift=0.05)
    # tapis de sol épais (ils ont un liseré et des bords ronds), deux autres roulés contre le mur
    for k, c in enumerate(("bleuNuit", "vertFonce", "violet")):
        B.add(M.tapis_yoga(c), (0.6 + k * 0.95, -1.0, F + SOL), 0.04 * (k - 1))
    for k, c in enumerate(("turquoise", "orange")):
        B.add(M.tapis_roule(c), (4.6, -1.6 + k * 0.24, F + SOL), 0.06 * k)
    for k in range(3):
        B.dynamic("kettlebell", M.kettlebell(["noir", "rouge", "jaune"][k]), (0.26, 0.26, 0.32), (0.8 + k * 0.5, -2.6), 0, mass=1.2)
    for k in range(2):
        B.dynamic("medecine", [sphere("ballon", 0.2, (0, 0, 0.2), "orange" if k else "vert", subdiv=3),
                               cyl("bande", 0.201, 0.05, (0, 0, 0.2), "noir", verts=20, caps=False)], (0.4, 0.4, 0.4), (3.6 + k * 0.6, -0.4), 0, mass=0.6, shape="ball")
        hal = M.haltere(0.11, "noir", 0.24)
        for o in hal:
            o.location.z += 0.11     # posé sur ses têtes : avant, le maillage était centré et s'enfonçait à moitié
        B.dynamic("haltere", hal, (0.5, 0.22, 0.22), (2.2 + k * 0.6, 1.4), 0.4, mass=0.8)
    # banc bas et fontaine à eau le long du mur droit (vus de dos : des meubles bas)
    B.bas += [box("bancVestiaire", (0.45, 2.0, 0.08), (hw - T - 0.4, 1.0, F + 0.45), "boisClair", bevel=0.02),
              box("piedBanc", (0.4, 0.08, 0.42), (hw - T - 0.4, 0.2, F + 0.21), "ardoise"),
              box("piedBanc", (0.4, 0.08, 0.42), (hw - T - 0.4, 1.8, F + 0.21), "ardoise"),
              box("serviette", (0.3, 0.5, 0.06), (hw - T - 0.4, 1.3, F + 0.52), "blanc", bevel=0.02),
              cyl("gourde", 0.05, 0.24, (hw - T - 0.4, 0.5, F + 0.61), "turquoise", verts=8)]
    B.solid((0.45, 2.0, 0.5), (hw - T - 0.4, 1.0, F + 0.25))
    B.add(M.plante(1.2, "ardoise", "vert"), (hw - T - 0.5, -hd + T + 0.5))
    # rampes de néon blanc au pied des miroirs : la lumière franche d'une salle de sport
    for x in (-2.6, 2.6):
        B.bas.append(glow("rampe", (4.6, 0.08, 0.05), (x, hd - T - 0.22, F + 0.035), "emissiveWhiteRadialGradient"))
        B.lum(x, hd - T - 1.2, "blanc", 5.0, 0.8)
    applique(B, "gauche", 2.6, F + 1.25, mat="emissiveWhiteRadialGradient", couleur="blanc", rayon=3.4, force=0.8)
    B.lum(0.5, -1.0, "blanc", 5.0, 0.5)
    # présentoir : le tableau de scores à l'haltère, près de l'entrée, tourné vers la caméra
    Pg = (-1.9, -3.2)
    B.presentoir(M.presentoir_gym(), Pg, lum=("or", 3.4, 0.9))
    B.point("Machines", *devant(Pg, FACE, 1.05))
    B.point("Records", *devant((-hw + T + 0.5, -1.7), GAUCHE, 1.3))
    return B


def ecrits():
    B = Bat("ecrits", 3.4)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("pierre", "parquetBrunJoint", socle="pierreFonce", porte="bois", plinthe="pierreFonce")
    B.sol_parquet(("parquetBrun", "parquetBrun2", "parquetBrun3"), larg=0.36, long=(1.6, 2.8))
    # pierres d'angle : des blocs alternés, longs puis courts, aux quatre coins
    for sx in (-1, 1):
        for sy in (-1, 1):
            for k in range(8):
                z = F + 0.2 + k * 0.38
                lx, ly = (0.5, 0.34) if k % 2 == 0 else (0.34, 0.5)     # ils restent dans l'épaisseur des murs
                o = box("pierreAngle", (lx, ly, 0.34), (sx * (hw - lx / 2 + 0.05), sy * (hd - ly / 2 + 0.05), z), "creme" if k % 2 else "pierreFonce", bevel=0.025)
                (B.bas if z + 0.17 <= CUT else B.haut).append(o)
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
        # jardinière sous la fenêtre : un bac sur deux consoles, des touffes de feuilles, des fleurs sur tige, du lierre
        B.haut.append(box("jardiniere", (1.4, 0.34, 0.26), (u, -hd - 0.32, 1.52 + 0.13), "boisFonce", bevel=0.03))
        for sx in (-1, 1):
            B.haut.append(box("console", (0.07, 0.26, 0.07), (u + sx * 0.5, -hd - 0.2, 1.56), "boisFonce", rot=(0.7, 0, 0)))
        B.haut += massif(u - 0.62, u + 0.62, -hd - 0.32, 1.78, ("rose", "jaune", "rouge", "lavande"))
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
    B.baie(0.7, 0.6, (-2.2, -hd + 0.19, H + 0.75), cadre="bois", allumee=True)
    # cheminée
    B.haut.append(box("cheminee", (0.9, 0.9, 3.4), (hw - 1.6, 1.2, H + 1.4), "pierreFonce", bevel=0.04))
    B.haut.append(box("chapeau", (1.1, 1.1, 0.18), (hw - 1.6, 1.2, H + 3.15), "ardoise", bevel=0.03))
    # le stylo plume géant, couché le long du faîtage sur deux berceaux de bois cerclés de laiton : il ne
    # traverse plus le toit de la lucarne ni le chaume
    pen = [cyl("corps", 0.34, 4.2, (0, 0, 0), "noir", axis="X", verts=24),
           cyl("bague", 0.36, 0.25, (0.9, 0, 0), "or", axis="X", verts=24),
           cyl("bague", 0.36, 0.12, (-1.9, 0, 0), "or", axis="X", verts=24),
           cyl("bout", 0.34, 0.5, (-2.35, 0, 0), "noir", axis="X", verts=24, r2=0.25),
           cyl("section", 0.3, 0.6, (2.4, 0, 0), "noir", axis="X", verts=24, r2=0.22),
           cyl("plume", 0.22, 1.1, (3.25, 0, 0), "or", axis="X", verts=24, r2=0.02),
           box("fente", (0.7, 0.012, 0.012), (3.3, 0, 0.115), "noir", rot=(0, 0.18, 0)),
           box("agrafe", (2.0, 0.08, 0.1), (-0.8, 0, 0.38), "or")]
    for o in pen[:6]:
        for f in o.data.polygons:
            f.use_smooth = len(f.vertices) == 4
    py, pente = -2.2, -0.1
    toit = lambda y: H - 0.15 + 2.8 * (1 - abs(y) / ((d + 1.6) / 2))  # noqa: E731
    pz = toit(py) + 0.34 + 0.3
    for o in pen:
        o.matrix_basis = Matrix.Rotation(-pente, 4, "Y") @ o.matrix_basis
    put(pen, (1.5, py, pz), 0)
    B.haut.extend(pen)
    for bx in (-1.3, 1.9):
        zb = pz + bx * math.tan(pente)   # hauteur de l'axe du stylo au droit du berceau
        base = toit(py)
        B.haut += [box("berceauPied", (0.5, 1.2, 0.2), (1.5 + bx, py, base + 0.02), "boisFonce", bevel=0.03, rot=(math.atan(2.8 / ((d + 1.6) / 2)), 0, 0)),
                   box("berceauLaiton", (0.52, 0.5, 0.05), (1.5 + bx, py, zb - 0.37), "laiton")]
        for sy in (-1, 1):
            B.haut.append(box("berceauBras", (0.3, 0.12, zb - base + 0.2), (1.5 + bx, py + sy * 0.4, (zb + base) / 2), "boisFonce", bevel=0.02, rot=(sy * 0.12, 0, 0)))
    # enseigne de bois suspendue à une potence, au-dessus de la porte
    B.haut += [box("potence", (0.1, 1.0, 0.1), (1.9, -hd - 0.5, 3.05), "boisFonce"),
               box("jambeDeForce", (0.08, 0.7, 0.08), (1.9, -hd - 0.35, 2.75), "boisFonce", rot=(0.75, 0, 0)),
               box("planche", (1.7, 0.08, 0.56), (1.9, -hd - 0.85, 2.6), "boisPeint", bevel=0.02),
               box("cadrePlanche", (1.78, 0.06, 0.64), (1.9, -hd - 0.85, 2.6), "boisVieilli", bevel=0.02)]
    for sx in (-1, 1):
        B.haut.append(box("chaine", (0.03, 0.03, 0.2), (1.9 + sx * 0.7, -hd - 0.85, 2.95), "noir"))
    for sy_, rot_ in ((-1, (PI / 2, 0, 0)), (1, (PI / 2, 0, PI))):
        B.haut += EN.mots("enseigne", "ÉCRITS", "WRITING", 0.28, (1.9, -hd - 0.85 + sy_ * 0.047, 2.6), "enseigneCreme", rot=rot_, depth=0.012)
    wall_lamp(B, "front", -1.4, 2.5)
    # boîte aux lettres
    # boîte aux lettres : caisson au dos rond, fente, petit drapeau, pied à embase
    B.dehors += [box("poteau", (0.1, 0.1, 1.0), (2.6, -hd - 1.3, 0.5), "bois"),
                 box("embase", (0.3, 0.3, 0.08), (2.6, -hd - 1.3, 0.04), "pierreFonce", bevel=0.02),
                 box("boite", (0.34, 0.5, 0.2), (2.6, -hd - 1.3, 1.08), "rouge", bevel=0.02),
                 cyl("boiteDos", 0.17, 0.5, (2.6, -hd - 1.3, 1.18), "rouge", axis="Y", verts=14),
                 box("fente", (0.22, 0.02, 0.03), (2.6, -hd - 1.555, 1.2), "noir"),
                 box("porteBoite", (0.3, 0.02, 0.14), (2.6, -hd - 1.555, 1.07), "briqueFonce"),
                 box("drapeauTige", (0.02, 0.02, 0.26), (2.78, -hd - 1.2, 1.25), "laiton"),
                 box("drapeau", (0.02, 0.14, 0.09), (2.78, -hd - 1.27, 1.34), "jaune")]
    B.solid((0.4, 0.5, 1.3), (2.6, -hd - 1.3, 0.65))
    # intérieur : le cabinet d'un écrivain, plein et chaud. Bureau au fond, cheminée et coin lecture à gauche
    # (ils regardent la pièce, donc la caméra), grande table de travail au centre
    B.add(M.table(1.7, 0.85, 0.78, "boisFonce", "boisFonce"), (-1.2, hd - T - 0.7))
    B.add(M.machine_a_ecrire(), (-1.2, hd - T - 0.75, F + 0.78))
    B.add(M.lampe_bureau("bleuNuit"), (-1.8, hd - T - 0.5, F + 0.78))
    B.lum(-1.6, hd - T - 0.9, "or", 3.4, 1.0)
    for k in range(5):
        B.bas.append(box("feuille", (0.22, 0.3, 0.012), (-0.6, hd - T - 0.6, F + 0.79 + k * 0.012), "papier", rot=(0, 0, R.uniform(-0.2, 0.2))))
    B.add(M.chaise(assise="cuir"), (-1.2, hd - T - 1.45), PI)
    B.add(M.etagere(2.6, 2.3, 0.4, 5), (2.6, hd - T - 0.22), FOND)
    B.add(M.tableau_noir(1.3, 0.9, "cuir"), (0.55, hd - T - 0.4), 0)
    B.image("Tableau", 1.15, 0.78, (0.55, hd - T - 0.4 - 0.05, F + 0.75 + 0.45))
    # cheminée sur le mur gauche, deux fauteuils et un guéridon devant le feu
    B.add(M.cheminee(), (-hw + T + 0.3, 0.2), GAUCHE)
    B.lum(-hw + T + 1.2, 0.2, "chaud", 4.6, 1.0)
    B.add(M.tapis(2.6, 2.0, "velours", "boisClair", "laiton"), (-2.6, 0.2), PI / 2)
    B.add(M.tapis(3.2, 2.2, "vertFonce", "creme", "feuille"), (1.6, -0.6), 0.12)
    B.add(M.fauteuil("vertFonce", "creme"), (-2.3, 1.2), PI + 0.5)
    B.add(M.fauteuil("cuir", "rouge"), (-2.2, -0.9), -0.5)
    B.add(([cyl("gueridon", 0.3, 0.05, (0, 0, 0.5), "boisFonce", verts=14), cyl("pied", 0.04, 0.5, (0, 0, 0.25), "boisFonce", verts=8),
            cyl("pietement", 0.2, 0.04, (0, 0, 0.02), "boisFonce", verts=10),
            cyl("tasse", 0.05, 0.08, (0.08, 0.05, 0.565), "creme", verts=10),
            box("carnet", (0.2, 0.15, 0.03), (-0.08, -0.05, 0.54), "bleuNuit", rot=(0, 0, 0.4))], [((0.6, 0.6, 0.55), (0, 0, 0.275))]), (-2.9, 0.15))
    for part in M.bougie(0.2):
        part.location = (part.location.x - hw + T + 0.3, part.location.y - 0.5, part.location.z + F + 1.38)
        B.bas.append(part)
    # grande table de travail au centre : manuscrits, livres empilés, une bougie
    B.add(M.table(2.2, 1.1, 0.78, "bois", "boisFonce"), (1.6, -0.6), 0.12)
    for k in range(3):
        B.bas.append(box("pile", (0.26, 0.2, 0.05), (1.0 + 0.02 * k, -0.5, F + 0.805 + k * 0.05), M.LIVRES[(k * 4) % len(M.LIVRES)], rot=(0, 0, 0.2 * k)))
    for k in range(4):
        B.bas.append(box("page", (0.21, 0.29, 0.008), (1.7 + k * 0.16, -0.7 + 0.05 * (k % 2), F + 0.785 + k * 0.004), "papier", rot=(0, 0, 0.25 * (k - 1.5))))
    for part in M.bougie(0.16):
        part.location = (part.location.x + 2.4, part.location.y - 0.3, part.location.z + F + 0.78)
        B.bas.append(part)
    B.lum(1.8, -0.5, "chaud", 3.2, 0.9)
    B.add(M.chaise(assise="cuir"), (1.5, -1.5), PI + 0.12)
    B.add(M.chaise(assise="rouge"), (1.8, 0.3), 0.12)
    # le long du mur droit : une malle et un porte-revues bas (vus de dos)
    B.bas += [box("malle", (0.6, 1.1, 0.5), (hw - T - 0.4, 1.6, F + 0.25), "cuir", bevel=0.04),
              box("ferrure", (0.62, 0.08, 0.52), (hw - T - 0.4, 1.3, F + 0.25), "or"),
              box("ferrure", (0.62, 0.08, 0.52), (hw - T - 0.4, 1.9, F + 0.25), "or")]
    B.solid((0.6, 1.1, 0.5), (hw - T - 0.4, 1.6, F + 0.25))
    B.add(M.plante(1.3, "pierreFonce", "vertFonce"), (hw - T - 0.5, -hd + T + 0.5))
    B.add(M.globe(), (hw - T - 0.6, 3.2))
    # la corbeille déborde de boulettes froissées ; quatre ont raté la cible et traînent à son pied (on peut les pousser)
    Pc_ = (0.1, hd - T - 0.8)
    B.add(M.corbeille(), Pc_)
    for k, (dx, dy) in enumerate(((-0.42, -0.25), (0.3, -0.45), (-0.1, -0.62), (0.52, -0.12))):
        B.dynamic("boulette", M.boule_papier(0.085, k), (0.17, 0.17, 0.17), (Pc_[0] + dx, Pc_[1] + dy), 0.7 * k, mass=0.03, shape="ball")
    # sur le bureau : l'encrier et sa plume, une pile de carnets
    for part in M.encrier_plume():
        part.location = (part.location.x - 0.55, part.location.y + hd - T - 0.45, part.location.z + F + 0.78)
        B.bas.append(part)
    for k in range(3):
        B.bas.append(box("carnet", (0.2, 0.26, 0.03), (-1.75 + 0.01 * k, hd - T - 0.95, F + 0.795 + k * 0.03), ("cuir", "bleuNuit", "vertFonce")[k], rot=(0, 0, 0.12 * k - 0.1)))
    # présentoir : le pupitre au manuscrit, près de l'entrée, tourné vers la caméra
    Pp = (-2.3, -2.9)
    B.presentoir(M.presentoir_ecrits(), Pp, lum=("chaud", 3.2, 1.0))
    B.point("Textes", *devant(Pp, FACE, 1.0))
    return B


def anime():
    B = Bat("anime", 4.2)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("creme", "parquetBrunJoint", socle="pierreFonce", porte="boisFonce", plinthe="boisFonce")
    # des tatamis sur toute la pièce, bordés d'une frise de plancher sombre le long des murs
    ix, iy_ = hw - T, hd - T
    tx, ty = 5.4, 3.6
    B.revetement += M.sol_tatami(-tx, -ty, tx, ty, z=F + SOL)
    for (x0, y0, x1, y1, sens) in ((-ix, -iy_, ix, -ty, "x"), (-ix, ty, ix, iy_, "x"), (-ix, -ty, -tx, ty, "y"), (tx, -ty, ix, ty, "y")):
        B.revetement += M.sol_parquet(x0, y0, x1, y1, ("parquetBrun", "parquetBrun2", "parquetBrun3"), larg=0.3, z=F + SOL, rng=RS, le_long=sens)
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
    # lanternes de papier suspendues par un cordon à une potence de bois : cercles de bambou, coiffes, pompon.
    # Elles s'allument la nuit (emissiveLanterne)
    for x in (-4.5, -2.5, 2.5, 4.5):
        lt = M.lanterne_papier("emissiveLanterne", cordon=0.3)
        put(lt, (x, -hd - 0.85, 2.5), 0)
        B.haut.extend(lt)
        B.haut.append(box("potence", (0.07, 0.95, 0.07), (x, -hd - 0.45, 3.17), "boisFonce"))
    # noren : tringle de bambou, trois pans d'indigo plissés, un emblème blanc
    nr = M.noren(DW - 0.06, 0.74)
    put(nr, (0, -hd - 0.06, F + DH - 0.06), 0)
    B.haut.extend(nr)
    # planche de bois sombre, lettres crème peintes (kanban de boutique)
    B.sign("ANIME & MANGA", 0.32, 3.55, style="planche", y=-hd - 0.95)
    for x in (-4.5, -2.5, 2.5, 4.5):
        B.lum_dehors(x, -hd - 1.2, "chaud", 3.4, 0.6)
    for sx in (-1, 1):
        parts, cols = M.toro("emissiveLanterne")
        put(parts, (sx * 2.4, -hd - 1.3, F), 0)
        B.dehors.extend(parts)
        B.solid(cols[0][0], (sx * 2.4, -hd - 1.3, F + cols[0][1][2]))
    for k, c in enumerate(("rouge", "bleu", "jaune")):
        parts, cols = M.gachapon(c)
        put(parts, (-5.0 + k * 0.6, -hd - 0.8, F), 0)
        B.dehors.extend(parts)
        B.solid(cols[0][0], (-5.0 + k * 0.6, -hd - 0.8, F + cols[0][1][2]))
    # intérieur
    for x in (-3.9, -1.3, 1.3):
        B.add(M.etagere(2.5, 2.2, 0.38, 6, M.MANGAS, "boisFonce"), (x, hd - T - 0.22))
    # vitrine de figurines et télévision adossées au mur gauche : elles regardent la pièce
    B.add(M.vitrine_figurines(), (-hw + T + 0.3, 2.0), GAUCHE)
    B.add(M.tele(), (-hw + T + 0.3, -0.4), GAUCHE)
    # l'écran de la télé montre l'anime du moment
    B.image("Tele", 1.2, 0.68, (-hw + T + 0.3, -0.4, F + 0.95), GAUCHE, lift=0.045)
    B.lum(-hw + T + 1.2, -0.4, "ecran", 3.6, 0.9)
    B.add(M.table_basse_ronde(), (-2.6, -0.4))
    for k in range(4):
        a = k * PI / 2 + PI / 4
        B.dynamic("coussin", M.zabuton(["velours", "indigo", "orange", "violet"][k]),
                  (0.55, 0.55, 0.12), (-2.6 + math.cos(a) * 0.95, -0.4 + math.sin(a) * 0.95), a, mass=0.1)
    # coin manga le long du mur droit : une banquette basse, des piles de tomes (vus de dos)
    B.bas += [box("banquette", (0.6, 2.4, 0.3), (hw - T - 0.4, 0.8, F + 0.15), "boisFonce", bevel=0.03),
              box("matelas", (0.56, 2.3, 0.12), (hw - T - 0.4, 0.8, F + 0.36), "rouge", bevel=0.04)]
    B.solid((0.6, 2.4, 0.42), (hw - T - 0.4, 0.8, F + 0.21))
    for k in range(7):
        B.bas.append(box("tome", (0.2, 0.14, 0.035), (hw - T - 0.4 + 0.02 * (k % 2), -0.9 + 0.01 * k, F + 0.02 + k * 0.035), M.MANGAS[k % len(M.MANGAS)], rot=(0, 0, 0.15 * (k % 3))))
    for k in range(4):
        B.bas.append(box("tome", (0.2, 0.14, 0.035), (hw - T - 0.9, 2.6, F + 0.02 + k * 0.035), M.MANGAS[(k + 3) % len(M.MANGAS)], rot=(0, 0, 0.2 * k)))
    # lanternes de papier posées au sol, et une plante
    for x, y in ((-hw + T + 0.5, 3.4), (hw - T - 0.5, 3.4), (2.2, -3.2)):
        lt = M.lanterne_papier(r=0.22)
        put(lt, (x, y, F + 0.3), 0)
        B.bas.extend(lt)
        B.lum(x, y, "chaud", 3.2, 0.9)
    B.lum(-1.3, hd - T - 1.2, "chaud", 4.5, 0.6)
    B.add(M.plante(1.3, "boisFonce", "vertFonce"), (hw - T - 0.5, -hd + T + 0.5))
    # présentoir : le panneau de sanctuaire qui porte la tier list, face à la caméra près de l'entrée
    Pa = (-3.4, -2.9)
    B.presentoir(M.presentoir_anime(), Pa, lum=("chaud", 3.6, 1.0))
    B.point("Tierlist", *devant(Pa, FACE, 1.05))
    B.point("Mangas", -1.3, 2.4)
    return B


def bureau():
    B = Bat("bureau", 4.0)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("gris", "parquetJoint", socle="pierre", porte="ardoise", plinthe="ardoise", mur_haut="gris")
    B.sol_parquet(("parquetMiel3", "parquetMiel", "boisClair"), larg=0.28)
    B.window("front", -2.6, 2.5, 3.0, 1.8, cadre="ardoise", teinte="ecran")
    B.window("front", 2.8, 2.5, 2.2, 1.8, cadre="ardoise", teinte="ecran")
    for f in ("left", "right"):
        B.window(f, 0, 2.5, 4.0, 1.6, cadre="ardoise", teinte="ecran")
    top = B.roof_flat("ardoise", "gris", parapet=0.3)
    # étage décalé couleur menthe
    B.haut.append(box("etage", (w * 0.62, d * 0.7, 2.0), (-hw * 0.32, 0.5, top + 1.0), "menthe", bevel=0.05))
    for x in (-3.4, -0.8):
        B.baie(2.0, 1.1, (x * 0.95 + 0.4, 0.5 - d * 0.35 - 0.012, top + 1.1), cadre="ardoise", meneaux=2)
    B.haut.append(box("toitEtage", (w * 0.62 + 0.3, d * 0.7 + 0.3, 0.18), (-hw * 0.32, 0.5, top + 2.09), "ardoise"))
    # jardin sur le toit et panneaux solaires
    B.haut.append(box("pelouse", (3.0, d - 0.8, 0.2), (hw - 1.8, 0, top + 0.1), "vert"))
    for k in range(4):
        B.haut.append(sphere("buisson", R.uniform(0.35, 0.5), (hw - 1.0 - (k % 2) * 1.2, -2.5 + k * 1.6, top + 0.5), "vertFonce", subdiv=1, smooth=False))
    for k in range(3):
        o = box("solaire", (1.4, 0.9, 0.06), (-hw * 0.32 - 1.6 + k * 1.6, 0.6, top + 2.45), "bleuNuit", rot=(0.4, 0, 0))
        B.haut.append(o)
        B.haut.append(box("pied", (0.08, 0.08, 0.35), (-hw * 0.32 - 1.6 + k * 1.6, 0.8, top + 2.3), "metal"))
    # plaque émaillée bleu de Prusse sur crème
    B.sign(("BUREAU", "OFFICE"), 0.38, H - 0.3, style="plaque", y=-hd - 0.05, u=2.8)
    # écran de statut géant dehors
    sx_, sy_ = -hw + 0.4, -hd - 2.0
    B.dehors += [box("pied", (0.3, 0.3, 2.5), (sx_, sy_ + 0.3, 1.25), "ardoise"),
                 box("semelle", (1.6, 1.0, 0.2), (sx_, sy_ + 0.3, 0.1), "ardoise", bevel=0.03)]
    B.haut.append(box("ecranCadre", (3.4, 0.3, 2.0), (sx_, sy_, 3.3), "noir", bevel=0.05))
    B.lum_dehors(sx_, sy_ - 1.4, "ecran", 5.0, 0.8)
    B.image("Statut", 3.1, 1.75, (sx_, sy_ - 0.16, 3.3))
    B.solid((1.6, 1.0, 2.5), (sx_, sy_ + 0.3, 1.25))
    # deux oliviers taillés en pot de terre cuite (avant : un icosaèdre vert sur un cube noir)
    for x in (hw - 0.7, 1.7):
        arbre_pot(B, x, -hd - 0.8)
    # intérieur : un espace de travail habité. Poste double au fond, baie de serveurs et bibliothèque à gauche,
    # table de réunion au centre, salon bas près de l'entrée
    B.add(M.bureau_double(), (-1.6, hd - T - 0.6))
    # les deux moniteurs affichent du code
    for k, x in enumerate((-0.42, 0.42)):
        B.image(f"Moniteur{k}", 0.66, 0.36, (-1.6 + x * 0.99, hd - T - 0.6 + 0.19, F + 1.18), 0.18 if x < 0 else -0.18, lift=0.012)
    B.lum(-1.6, hd - T - 1.3, "ecran", 3.6, 1.0)
    B.add(M.chaise_bureau(), (-1.6, hd - T - 1.4), PI)
    B.add(M.tableau_noir(1.8, 1.2, "blanc"), (1.6, hd - T - 0.5), 0)
    B.image("Tableau", 1.7, 1.1, (1.6, hd - T - 0.5 - 0.05, F + 0.75 + 0.6))
    B.add(M.etagere(2.0, 2.2, 0.4, 5), (-hw + T + 0.22, 1.9), GAUCHE)
    # baie de serveurs : une armoire sombre piquée de voyants
    bx, by = -hw + T + 0.4, -0.3
    B.bas += [box("baie", (0.7, 1.1, 1.9), (bx, by, F + 0.95), "nuit", bevel=0.03),
              box("porteBaie", (0.04, 0.95, 1.7), (bx + 0.36, by, F + 0.97), "ardoise")]
    for i in range(6):
        for j in range(4):
            mat = ["emissiveGreenRadialGradient", "emissiveBlueRadialGradient", "emissiveGreenRadialGradient", "emissiveOrangeRadialGradient"][(i * 3 + j) % 4]
            B.bas.append(glow("voyant", (0.02, 0.06, 0.04), (bx + 0.385, by - 0.33 + j * 0.22, F + 0.3 + i * 0.27), mat))
    B.solid((0.7, 1.1, 1.9), (bx, by, F + 0.95))
    B.lum(bx + 0.9, by, "vert", 2.8, 0.7)
    # table de réunion au centre, sur un tapis : ordinateur portable, carnets, tasses
    B.add(M.tapis(3.4, 2.4, "bleuNuit", "menthe", "ciel"), (0.5, -0.3))
    B.add(M.table(2.2, 1.1, 0.76, "blanc", "metal"), (0.5, -0.3))
    B.bas += [box("portable", (0.36, 0.26, 0.02), (0.2, -0.35, F + 0.775), "ardoise", bevel=0.005),
              box("portableEcran", (0.36, 0.02, 0.24), (0.2, -0.21, F + 0.9), "ardoise", rot=(-0.25, 0, 0)),
              glow("portableImage", (0.32, 0.012, 0.2), (0.2, -0.222, F + 0.9), LUMINEUX["ecran"], rot=(-0.25, 0, 0)),
              box("carnet", (0.2, 0.28, 0.02), (0.95, -0.2, F + 0.775), "rouge", rot=(0, 0, 0.3)),
              cyl("tasse", 0.045, 0.09, (-0.3, -0.05, F + 0.81), "menthe", verts=10),
              cyl("tasse", 0.045, 0.09, (1.25, -0.55, F + 0.81), "orange", verts=10)]
    for x, y, rz in ((-0.1, -1.15, PI), (1.1, -1.15, PI), (-0.1, 0.55, 0), (1.1, 0.55, 0)):
        B.add(M.chaise_bureau("menthe" if y > 0 else "bleuNuit"), (x, y), rz)
    B.add(M.machine_cafe(), (hw - T - 0.35, 2.4), DROITE)
    B.add(M.plante(1.5, "blanc", "vertFonce", 0.5), (hw - T - 0.5, 0.9))
    B.add(M.canape(1.9, "bleuNuit", "bleu"), (3.0, -2.9), DROITE)
    B.dynamic("pouf", M.pouf("orange"), (0.8, 0.8, 0.55), (1.5, -3.5), 0, mass=0.3)
    # table basse devant le canapé, sur un petit tapis : un livre, une tasse
    B.add(M.tapis(1.9, 1.5, "menthe", "blanc"), (2.0, -2.75))
    B.add(M.table(0.6, 1.0, 0.36, "blanc", "metal"), (2.05, -2.75))
    B.bas += [box("livre", (0.2, 0.28, 0.03), (2.05, -2.55, F + 0.375), "orange", rot=(0, 0, 0.3)),
              box("livre", (0.18, 0.25, 0.025), (2.06, -2.55, F + 0.403), "bleuNuit", rot=(0, 0, 0.1)),
              cyl("tasse", 0.045, 0.09, (2.0, -3.0, F + 0.405), "blanc", verts=10)]
    lampe(B, hw - T - 0.5, -1.6, "menthe")
    for u in (-3.2, 3.6):
        applique(B, "fond", u, F + 1.25, mat="emissiveWhiteRadialGradient", couleur="blanc", rayon=3.4, force=0.7)
    B.lum(0.5, -0.3, "or", 4.0, 0.6)
    # présentoir : le poste de contrôle qui affiche mon statut, près de l'entrée, tourné vers la caméra
    Pb = (-2.4, -2.9)
    B.presentoir(M.presentoir_bureau(), Pb, lum=("ecran", 3.4, 1.0))
    B.point("Statut", *devant(Pb, FACE, 1.05))
    return B


def arcade():
    B = Bat("arcade", 4.2)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    B.shell("violet", "moquetteNuit", socle="ardoise", porte="nuit", plinthe="nuit", mur_haut="lavande")
    # moquette d'arcade : de grandes dalles sombres de deux tons, semées de confettis géométriques
    B.sol_dalles(("moquetteNuit", "moquetteNuit2"), 1.5, 0.0)
    conf = ("rose", "turquoise", "jaune", "violet", "orange")
    for k in range(120):
        x, y = RS.uniform(-hw + T + 0.2, hw - T - 0.2), RS.uniform(-hd + T + 0.2, hd - T - 0.2)
        a, c, z = RS.uniform(0, PI), conf[k % 5], F + SOL + 0.008
        genre = k % 3
        if genre == 0:      # triangle
            r = RS.uniform(0.09, 0.14)
            B.revetement.append(([(x + r * math.cos(a + j * 2 * PI / 3), y + r * math.sin(a + j * 2 * PI / 3), z) for j in range(3)], c))
        elif genre == 1:    # bâtonnet
            L = RS.uniform(0.2, 0.34)
            B.revetement.append(M.bande(x - L / 2 * math.cos(a), y - L / 2 * math.sin(a), x + L / 2 * math.cos(a), y + L / 2 * math.sin(a), 0.05, z, c))
        else:               # zigzag de trois traits
            L = 0.13
            for j in range(3):
                x0, y0 = x + j * L * math.cos(a), y + j * L * math.sin(a)
                dx, dy = -math.sin(a) * 0.09 * (1 if j % 2 else -1), math.cos(a) * 0.09 * (1 if j % 2 else -1)
                B.revetement.append(M.bande(x0 - dx, y0 - dy, x0 + L * math.cos(a) + dx, y0 + L * math.sin(a) + dy, 0.035, z, c))
    B.haut.extend(ceinture("bandeau", w + 0.16, d + 0.16, 0.5, (0, 0, H - 0.25), "turquoise"))
    for sx in (-1, 1):
        for sy in (-1, 1):
            # baguettes d'angle peintes (avant : néons bleus)
            B.haut.append(box("baguetteCoin", (0.12, 0.12, H - CUT), (sx * (hw + 0.04), sy * (hd + 0.04), (CUT + H) / 2), "peintureBleu", bevel=0.02))
            B.bas.append(box("baguetteCoin", (0.12, 0.12, CUT - F), (sx * (hw + 0.04), sy * (hd + 0.04), (F + CUT) / 2), "peintureBleu", bevel=0.02))
    for sy in (-1, 1):
        B.haut.append(box("corniche", (w + 0.3, 0.1, 0.1), (0, sy * (hd + 0.1), H + 0.02), "peintureMoutarde", bevel=0.02))
    for sx in (-1, 1):
        B.haut.append(box("corniche", (0.1, d + 0.3, 0.1), (sx * (hw + 0.1), 0, H + 0.02), "peintureMoutarde", bevel=0.02))
    for u in (-3.3, 3.3):
        B.window("front", u, 2.5, 1.8, 1.5, cadre="nuit", teinte="rose")
    for f in ("left", "right"):
        B.window(f, 0, 2.5, 2.4, 1.2, cadre="nuit", teinte="cyan")
    top = B.roof_flat("nuit", "violet", parapet=0.3)
    # lettres moutarde découpées sur un caisson bleu, rétroéclairées
    B.sign("ARCADE", 0.6, H + 0.75, style="relief", col="peintureMoutarde", fond="peintureBleu", larg=4.2, haut=0.95, y=-hd - 0.1)
    B.lum_dehors(0, -hd - 1.6, "or", 5.0, 0.7)
    # formes néon sur la façade
    sy0 = -hd - 0.06
    # deux tubes de néon tenus par des pattes de métal : un rond rose, un carré vert d'un seul tube aux coins
    # d'onglet (avant : quatre barres qui se chevauchaient aux coins)
    # (sprint 4 : ce sont des formes de tôle peinte, plus des néons)
    B.haut.append(torus("rond", 0.35, 0.045, (-3.3, sy0 - 0.06, 3.75), "roseFane", rot=(PI / 2, 0, 0), major=24, minor=6))
    B.haut.append(torus("carre", 0.43, 0.045, (3.3, sy0 - 0.06, 3.72), "sauge", rot=(PI / 2, PI / 4, 0), major=4, minor=6))
    for cx_, pts in ((-3.3, ((0, 0.35), (0.3, -0.175), (-0.3, -0.175))), (3.3, ((0, 0.3), (0.3, -0.3), (-0.3, -0.3)))):
        for dx, dz in pts:
            B.haut.append(cyl("patte", 0.022, 0.1, (cx_ + dx, sy0 - 0.02, 3.75 + dz - (0.03 if cx_ > 0 else 0)), "metal", axis="Y", verts=6))
    # marquise au-dessus de la porte, ourlée d'un tube rose, et deux affiches en pixels de part et d'autre
    B.haut += [box("marquise", (2.7, 0.95, 0.14), (0, -hd - 0.47, F + DH + 0.36), "nuit", bevel=0.03),
               box("marquiseTube", (2.74, 0.05, 0.05), (0, -hd - 0.96, F + DH + 0.36), "peintureMoutarde")]
    for sx in (-1, 1):
        B.haut.append(box("marquiseTube", (0.05, 0.95, 0.05), (sx * 1.37, -hd - 0.49, F + DH + 0.36), "peintureMoutarde"))
        B.haut.append(box("tirant", (0.03, 0.03, 0.75), (sx * 1.2, -hd - 0.5, F + DH + 0.75), "metal", rot=(-0.85, 0, 0)))
    envahisseur = ["..X.....X..", "...X...X...", "..XXXXXXX..", ".XX.XXX.XX.", "XXXXXXXXXXX", "X.XXXXXXX.X", "X.X.....X.X", "...XX.XX..."]
    coeur = [".XX...XX.", "XXXX.XXXX", "XXXXXXXXX", "XXXXXXXXX", ".XXXXXXX.", "..XXXXX..", "...XXX...", "....X...."]
    for sx, dessin, c in ((-1, envahisseur, "vertClair"), (1, coeur, "rose")):
        ax_ = sx * 1.68
        B.haut += [box("affiche", (0.98, 0.06, 1.2), (ax_, -hd - 0.03, 2.55), "nuit", bevel=0.015),
                   box("afficheCadre", (1.06, 0.04, 1.28), (ax_, -hd - 0.02, 2.55), "turquoise")]
        sp = M.sprite(dessin, 0.075, {"X": c}, y=-hd - 0.065)
        sp.location = (ax_, 0, 2.62)
        B.haut.append(sp)
        B.haut.append(box("afficheLigne", (0.6, 0.02, 0.05), (ax_, -hd - 0.065, 2.08), "jaune"))
    # joystick géant
    B.haut += [box("socle", (3.4, 2.4, 0.7), (0, 0.6, top + 0.35), "noir", bevel=0.12, seg=3),
               box("liseré", (3.5, 2.5, 0.12), (0, 0.6, top + 0.12), "violet", bevel=0.04),
               cyl("collerette", 0.6, 0.2, (-0.5, 0.6, top + 0.8), "ardoise", verts=18),
               cyl("manche", 0.18, 2.0, (-0.5, 0.6, top + 1.75), "chrome", verts=12),
               sphere("boule", 0.65, (-0.5, 0.6, top + 3.0), "rouge", subdiv=3),
               cyl("bouton", 0.32, 0.2, (0.9, 0.3, top + 0.78), "jaune", verts=16),
               cyl("bouton", 0.32, 0.2, (0.95, 1.2, top + 0.78), "turquoise", verts=16)]
    # intérieur : une salle sombre éclairée par ses écrans et ses néons. Toutes les bornes sont adossées au
    # mur du fond ou au mur gauche : elles montrent leur écran à la caméra, plus aucune ne tourne le dos
    colors = [("violet", "emissiveBlueRadialGradient"), ("rouge", "emissiveGreenRadialGradient"), ("bleu", "emissivePurpleRadialGradient"),
              ("turquoise", "emissiveOrangeRadialGradient")]
    teintes = ["cyan", "vert", "rose", "chaud"]
    for k, y in enumerate((-1.9, -0.6, 0.7, 2.0)):
        c, e = colors[k % 4]
        B.add(M.borne(c, e), (-hw + T + 0.55, y), GAUCHE)
        B.lum(-hw + T + 1.3, y, teintes[k % 4], 2.6, 0.9)
    for k, x in enumerate((-1.6, -0.5, 0.6)):
        c, e = colors[(k + 2) % 4]
        B.add(M.borne(c, e), (x, hd - T - 0.55), FOND)
        B.lum(x, hd - T - 1.3, teintes[(k + 2) % 4], 2.6, 0.9)
    B.add(M.pince(), (-3.6, hd - T - 0.75))
    B.lum(-3.6, hd - T - 1.5, "rose", 3.0, 0.9)
    B.add(M.tapis_danse(), (2.9, 1.9))
    B.lum(2.9, 1.9, "cyan", 3.4, 0.9)
    # au mur du fond, à droite des bornes : trois formes en tôle peinte sur des planches, dans le style des
    # enseignes (sprint 5 : c'étaient trois néons or, cyan et rose). Une applique les éclaire la nuit.
    for forme, col, x, z in (("etoile", "peintureMoutarde", 2.3, F + 0.95), ("eclair", "enseigneCreme", 3.3, F + 0.85), ("coeur", "emailRouge", 4.3, F + 0.95)):
        tubes = M.neon(forme, "fonteNoire", 0.85)
        for o in tubes:
            EN.peindre(o, col)
        planche_ = [box("plancheNeon", (0.95, 0.04, 0.95), (0, 0.035, 0), "boisPeint", bevel=0.015)]
        for sx_ in (-1, 1):
            for sz_ in (-1, 1):
                planche_.append(cyl("clou", 0.014, 0.01, (sx_ * 0.4, 0.01, sz_ * 0.4), "laitonMat", axis="Y", verts=6))
        put(tubes + planche_, (x, hd - T - 0.06, z), 0)
        B.bas.extend(tubes + planche_)
    B.lum(3.3, hd - T - 1.0, "rose", 4.0, 0.7)
    # table de hockey sur coussin d'air le long du mur droit (basse : elle ne cache rien), tabourets, néons au sol
    hx, hy = hw - T - 0.8, -0.6
    B.bas += [box("hockey", (1.1, 2.2, 0.18), (hx, hy, F + 0.72), "bleuNuit", bevel=0.04),
              box("hockeyPlateau", (0.9, 2.0, 0.03), (hx, hy, F + 0.82), "blanc"),
              glow("hockeyLigne", (0.9, 0.04, 0.02), (hx, hy, F + 0.84), "emissiveRedRadialGradient"),
              cyl("palet", 0.06, 0.03, (hx + 0.1, hy + 0.5, F + 0.85), "rouge", verts=10),
              cyl("maillet", 0.08, 0.06, (hx - 0.2, hy - 0.8, F + 0.87), "jaune", verts=10),
              cyl("maillet", 0.08, 0.06, (hx + 0.15, hy + 0.85, F + 0.87), "turquoise", verts=10)]
    for sy_ in (-0.8, 0.8):
        for sx_ in (-0.4, 0.4):
            B.bas.append(box("pied", (0.08, 0.08, 0.64), (hx + sx_, hy + sy_, F + 0.32), "noir"))
    B.solid((1.1, 2.2, 0.9), (hx, hy, F + 0.45))
    B.lum(hx - 0.6, hy, "cyan", 3.0, 0.8)
    for x, y, c in ((1.4, -0.9, "rose"), (2.2, -2.2, "jaune")):
        B.add(([cyl("assise", 0.22, 0.08, (0, 0, 0.6), c, verts=12, bevel=0.02), cyl("pied", 0.04, 0.56, (0, 0, 0.28), "chrome", verts=8),
                cyl("embase", 0.2, 0.03, (0, 0, 0.015), "chrome", verts=12)], [((0.44, 0.44, 0.64), (0, 0, 0.32))]), (x, y))
    for k in range(5):
        # sprint 5 : baguettes de laiton et de peinture au sol (c'étaient des néons violets et bleus)
        B.bas.append(box("baguetteSol", (0.08, 4.4, 0.02), (-2.6 + k * 1.2, 0.0, F + 0.035), "laitonMat" if k % 2 == 0 else "peintureBleu"))
    B.lum(0, 0, "violet", 6.0, 0.6)
    for k in range(3):
        B.dynamic("peluche", [sphere("peluche", 0.18, (0, 0, 0.18), ["jaune", "rose", "turquoise"][k], subdiv=2),
                              sphere("oreille", 0.07, (-0.11, 0, 0.33), ["jaune", "rose", "turquoise"][k], subdiv=1),
                              sphere("oreille", 0.07, (0.11, 0, 0.33), ["jaune", "rose", "turquoise"][k], subdiv=1)],
                  (0.36, 0.36, 0.38), (-3.0 + k * 0.5, 2.4), 0, mass=0.1, shape="ball")
    # présentoir : le tableau des scores aux néons, près de l'entrée, tourné vers la caméra
    Pj = (-2.4, -2.9)
    B.presentoir(M.presentoir_arcade(), Pj, lum=("rose", 3.6, 1.0))
    B.point("Jeux", *devant(Pj, FACE, 1.05))
    return B


def main():
    reset()
    for nom in REPLI:
        materiau_repli(nom)
    write_palette(os.path.join(ROOT, "static", "yani", "palette.png"))
    roots = []
    for fn in (biblio, cine, disques, musee, gym, ecrits, anime, bureau, arcade):
        roots.append(fn().build())
    export(os.path.join(ROOT, "static", "yani", "batiments.glb"), roots)
    ecrire_lumieres("batiments")


# blender/archipel.py importe ce fichier pour bâtir le labo avec la même classe : il ne doit pas relancer l'export
if __name__ == "__main__":
    main()
