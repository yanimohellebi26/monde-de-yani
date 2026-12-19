"""
Formes arrondies pour le personnage, la voiture et le décor : surfaces de révolution, tuyaux qui suivent
une ligne, lissage par angle. Complète blender/lib.py (boîtes, cylindres, sphères) sans y toucher.
"""
import math

import bmesh
from mathutils import Vector

from lib import colorize, new_object, place


def lisser(ob, angle=45):
    """ombrage lisse, arêtes vives gardées au-delà de « angle » degrés (le réglage survit à lib.merge)"""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    lim = math.radians(angle)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0.0) < lim
    bm.to_mesh(me)
    bm.free()
    return ob


def tour(nom, profil, loc=(0, 0, 0), col=None, mat=None, seg=10, rot=(0, 0, 0), bouts=(True, True), parent=None, phase=0.0, lisse=None):
    """surface de révolution autour de z. profil = [(rayon, z)] ou [(rayon, z, cx, cy)] du bas vers le haut ;
    (cx, cy) décale le centre de l'anneau (membre qui penche). Un rayon nul ferme la forme en pointe."""
    bm = bmesh.new()
    anneaux = []
    for p in profil:
        r, z = p[0], p[1]
        cx, cy = (p[2], p[3]) if len(p) > 2 else (0.0, 0.0)
        if r < 1e-6:
            anneaux.append([bm.verts.new((cx, cy, z))])
        else:
            anneaux.append([bm.verts.new((cx + r * math.cos(phase + k * math.tau / seg), cy + r * math.sin(phase + k * math.tau / seg), z))
                            for k in range(seg)])
    for a, b in zip(anneaux, anneaux[1:]):
        for k in range(seg):
            j = (k + 1) % seg
            if len(a) == 1 and len(b) == 1:
                continue
            if len(a) == 1:
                bm.faces.new((a[0], b[j], b[k]))
            elif len(b) == 1:
                bm.faces.new((a[k], a[j], b[0]))
            else:
                bm.faces.new((a[k], a[j], b[j], b[k]))
    if bouts[0] and len(anneaux[0]) > 1:
        bm.faces.new(anneaux[0][::-1])
    if bouts[1] and len(anneaux[-1]) > 1:
        bm.faces.new(anneaux[-1])
    bm.normal_update()
    ob = new_object(nom, bm)
    colorize(ob, col, mat)
    if lisse:
        lisser(ob, lisse)
    return place(ob, loc, rot, parent)


def balle(nom, r, loc, col=None, mat=None, seg=10, anneaux=6, scale=(1, 1, 1), phase=0.0, lisse=None):
    """sphère en tranches, facettes alignées sur celles d'un « tour » de même nombre de segments"""
    profil = []
    for i in range(anneaux + 1):
        t = math.pi * i / anneaux
        profil.append((0.0 if i in (0, anneaux) else r * math.sin(t), -r * math.cos(t)))
    ob = tour(nom, profil, loc, col, mat, seg=seg, phase=phase, lisse=lisse)
    ob.scale = scale
    return ob


def tuyau(nom, pts, r, col=None, mat=None, seg=6, bouts=True, ferme=False, phase=0.0, lisse=None):
    """tuyau qui suit une ligne brisée ; r = rayon, ou un rayon par point. ferme = boucle ; phase tourne la
    section (seg=4, phase=π/4 : section carrée posée à plat)"""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    rs = list(r) if isinstance(r, (list, tuple)) else [r] * n
    tangentes = []
    for i in range(n):
        if ferme:
            t = pts[(i + 1) % n] - pts[i - 1]
        else:
            t = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]
        tangentes.append(t.normalized())
    # repère transporté le long de la ligne : pas de vrille
    ref = Vector((0, 0, 1)) if abs(tangentes[0].z) < 0.9 else Vector((1, 0, 0))
    u = tangentes[0].cross(ref).normalized()
    bm = bmesh.new()
    anneaux = []
    for i in range(n):
        t = tangentes[i]
        u = (u - t * u.dot(t)).normalized()
        v = t.cross(u)
        anneaux.append([bm.verts.new(pts[i] + (u * math.cos(phase + k * math.tau / seg) + v * math.sin(phase + k * math.tau / seg)) * rs[i]) for k in range(seg)])
    for i in range(n if ferme else n - 1):
        a, b = anneaux[i], anneaux[(i + 1) % n]
        for k in range(seg):
            j = (k + 1) % seg
            bm.faces.new((a[k], a[j], b[j], b[k]))
    if bouts and not ferme:
        bm.faces.new(anneaux[0][::-1])
        bm.faces.new(anneaux[-1])
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_object(nom, bm)
    colorize(ob, col, mat)
    if lisse:
        lisser(ob, lisse)
    return ob


def arc(p0, p1, fleche, n=8, axe=(0, 0, 1)):
    """n + 1 points de p0 à p1 sur une parabole qui monte de « fleche » au milieu (le long de « axe »)"""
    p0, p1, axe = Vector(p0), Vector(p1), Vector(axe)
    return [p0.lerp(p1, i / n) + axe * (fleche * 4 * (i / n) * (1 - i / n)) for i in range(n + 1)]
