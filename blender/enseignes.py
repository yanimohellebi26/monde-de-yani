"""
Enseignes et écritures du Monde de Yani (sprint 4) : de vraies enseignes modélisées, plus de lettres fluo.

Yani : « les couleurs fluo un peu partout, surtout pour les écritures et les noms des bâtiments, ça rend vraiment
mal ». Chaque nom de bâtiment, panneau ou écriteau passe par ce module, qui fabrique une enseigne adaptée au lieu :

- planche()        planche de bois peinte, lattes, cadre, clous, lettres peintes ;
- plaque()         plaque émaillée : fond crème, filet et lettres bleu de Prusse (ou rouge), rivets de laiton ;
- relief()         lettres découpées en relief, fixées devant un mur ou un bandeau, avec un léger
                   rétroéclairage la nuit (un contour plus large derrière chaque lettre) ;
- affiche()        affiche encadrée : cadre, papier, lettres imprimées, filets ;
- auvent()         auvent de toile rayée, lettres peintes sur le lambrequin ;
- tableau()        tableau à lettres de cinéma (marquise) : fond crème, rainures, lettres noires ;
- col_de_cygne()   petites lampes col-de-cygne qui éclairent une enseigne la nuit.

Couleurs mates et chaudes (cases 167 à 191, blender/palette_enseignes.py). Deux matériaux nommés, faits par le jeu
(sources/yani/Materiaux.js) :
- enseigneLettre : la couleur de la palette, éclairée comme le reste le jour ; la nuit, un peu de lumière chaude
  d'applique s'y ajoute (sous le seuil du bloom), pour que le texte reste lisible ;
- enseigneRetro / enseigneRetroFroid : de jour la couleur du support (invisible) ; la nuit, une lueur douce
  derrière les lettres en relief.

Toutes les pièces sont construites autour de l'origine, face avant vers -y (comme lib.texte), et l'appelant les
place avec lib.put. Les textes bilingues portent « langue » (lib.texte2) et le jeu retire l'autre langue.
"""
import math
import os

import bmesh
import bpy

import palette_enseignes  # noqa: F401  (cases 167 à 191)
from formes import tuyau
from lib import HERE, IDX, ROOT, box, cyl, face_uv, frustum, material, new_object, place, sphere

POLICES = {
    # police d'enseigne peinte : Alfa Slab One (SIL OFL 1.1, blender/polices/OFL-AlfaSlabOne.txt)
    "slab": os.path.join(HERE, "polices", "AlfaSlabOne-Regular.ttf"),
    # police de l'interface : lettres découpées modernes
    "pally": os.path.join(ROOT, "static", "fonts", "Pally-Bold.ttf"),
}
FACE = (math.pi / 2, 0, 0)


def police(nom):
    chemin = POLICES[nom]
    for f in bpy.data.fonts:
        if os.path.normpath(bpy.path.abspath(f.filepath)) == os.path.normpath(chemin):
            return f
    return bpy.data.fonts.load(chemin)


def peindre(ob, col, mat="enseigneLettre"):
    """UV sur la case « col » de la palette, matériau nommé « mat » (le jeu lit la palette avec ces UV)"""
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    i = IDX[col]
    u, v = ((i % 128) + 0.5) / 128, (0.125 if i >= 128 else 0.5)
    for d in me.uv_layers.active.data:
        d.uv = (u, v)
    me.materials.clear()
    me.materials.append(material(mat))
    return ob


def mot(name, body, size, loc, col, mat="enseigneLettre", fonte="slab", depth=0.03, rot=FACE, offset=0.0, align="CENTER", espace=1.0):
    """un texte en maillage ; offset épaissit le contour (pour le rétroéclairage)"""
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.font = police(fonte)
    cu.resolution_u = 3 if size < 0.45 else 4
    cu.extrude = depth / 2
    cu.offset = offset
    cu.space_character = espace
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
    if mat is None:
        from lib import colorize
        colorize(ob, col)
    else:
        peindre(ob, col, mat)
    return place(ob, loc, rot)


def mots(name, fr, en, size, loc, col, **kw):
    """texte en deux langues au même endroit (propriété « langue »), comme lib.texte2"""
    if fr == en:
        return [mot(name, fr, size, loc, col, **kw)]
    a, b = mot(name, fr, size, loc, col, **kw), mot(name, en, size, loc, col, **kw)
    a["langue"], b["langue"] = "Fr", "En"
    return [a, b]


def largeur(fr, en, size, fonte="slab"):
    """largeur approchée du plus long des deux textes (Alfa Slab est large, Pally plus serrée)"""
    k = 0.74 if fonte == "slab" else 0.66
    return max(len(fr), len(en)) * size * k


def lettres(fr, en, size, col, y=0.0, z=0.0, fonte="slab", depth=0.02, retro=None, froid=False, nom="lettres", dos=False):
    """lettres posées en y (vers -y), centrées en z. retro = couleur du support : un contour plus large, collé
    derrière les lettres, s'allume doucement la nuit. dos = écrire aussi la face arrière (+y)."""
    if not (fr or en):
        return []
    p = []
    faces = [(-1, FACE)] + ([(1, (math.pi / 2, 0, math.pi))] if dos else [])
    for s, rot in faces:
        p += mots(nom, fr, en, size, (0, s * (abs(y) + depth / 2), z), col, fonte=fonte, depth=depth, rot=rot)
        if retro:
            p += mots(nom + "Retro", fr, en, size, (0, s * (abs(y) + 0.004), z), retro, fonte=fonte, depth=0.006, rot=rot,
                      offset=size * 0.07, mat="enseigneRetroFroid" if froid else "enseigneRetro")
    return p


# ------------------------------------------------------------------ enseignes


def planche(fr, en, size, larg=None, haut=None, bois="boisPeint", cadre="boisVieilli", encre="enseigneCreme",
            lattes=3, dos=False, ep=0.07, fonte="slab"):
    """planche de bois peinte : lattes horizontales un peu irrégulières, cadre, quatre clous, lettres peintes"""
    larg = larg or largeur(fr, en, size, fonte) + 0.5
    haut = haut or size * 1.9
    p = []
    h = haut / lattes
    for k in range(lattes):
        zc = -haut / 2 + (k + 0.5) * h
        p.append(box("latte", (larg - 0.04, ep, h - 0.018), (0, 0.004 * ((k % 2) * 2 - 1), zc), bois if k % 2 == 0 else bois, bevel=0.01))
    # cadre
    c = 0.07
    p += [box("cadre", (larg + c, ep + 0.025, c), (0, 0, haut / 2), cadre, bevel=0.012),
          box("cadre", (larg + c, ep + 0.025, c), (0, 0, -haut / 2), cadre, bevel=0.012),
          box("cadre", (c, ep + 0.025, haut), (-larg / 2, 0, 0), cadre, bevel=0.012),
          box("cadre", (c, ep + 0.025, haut), (larg / 2, 0, 0), cadre, bevel=0.012)]
    for sx in (-1, 1):
        for sz in (-1, 1):
            for sy in ((-1, 1) if dos else (-1,)):
                p.append(cyl("clou", 0.018, 0.012, (sx * (larg / 2 - 0.12), sy * (ep / 2 + 0.004), sz * (haut / 2 - 0.1)), "fonteNoire", axis="Y", verts=6))
    p += lettres(fr, en, size, encre, y=ep / 2 + 0.002, fonte=fonte, depth=0.012, dos=dos)
    return p


def plaque(fr, en, size, larg=None, haut=None, fond="emailFond", filet="emailBleu", encre="emailBleu", dos=False, ep=0.05, fonte="slab"):
    """plaque émaillée bombée : bords arrondis, filet intérieur, rivets de laiton, lettres émaillées"""
    larg = larg or largeur(fr, en, size, fonte) + 0.45
    haut = haut or size * 1.8
    p = [box("plaque", (larg, ep, haut), (0, 0, 0), fond, bevel=min(0.06, haut * 0.18), seg=3)]
    i = min(0.06, haut * 0.12)
    f = max(0.018, size * 0.05)
    for s in ((-1, 1) if dos else (-1,)):
        y = s * (ep / 2 + 0.003)
        p += [box("filet", (larg - 2 * i, 0.006, f), (0, y, haut / 2 - i), filet),
              box("filet", (larg - 2 * i, 0.006, f), (0, y, -haut / 2 + i), filet),
              box("filet", (f, 0.006, haut - 2 * i), (-larg / 2 + i, y, 0), filet),
              box("filet", (f, 0.006, haut - 2 * i), (larg / 2 - i, y, 0), filet)]
        for sx in (-1, 1):
            p.append(sphere("rivet", 0.022, (sx * (larg / 2 - i * 0.5), y, 0), "laitonMat", subdiv=1, scale=(1, 0.5, 1)))
    p += lettres(fr, en, size, encre, y=ep / 2 + 0.002, fonte=fonte, depth=0.01, dos=dos)
    return p


def relief(fr, en, size, col="laitonMat", fond=None, larg=None, haut=None, fonte="pally", froid=False, depth=0.06, ecart=0.05, contour=0.08):
    """lettres découpées en relief, à « ecart » du support ; fond = couleur d'un bandeau derrière elles (sinon
    rien : les lettres se posent sur le mur de l'appelant). Rétroéclairage doux la nuit ; contour = épaisseur de
    la lueur autour des lettres, en part de leur hauteur (0,08 ; l'arche, vue de près, prend moins)."""
    p = []
    ep = 0.06
    if fond:
        larg = larg or largeur(fr, en, size, fonte) + 0.5
        haut = haut or size * 1.6
        p.append(box("bandeau", (larg, ep, haut), (0, 0, 0), fond, bevel=0.02))
    y0 = ep / 2 if fond else 0.0
    # la lueur, collée au bandeau ; les lettres, détachées devant
    p += mots("lettresRetro", fr, en, size, (0, -(y0 + 0.004), 0), fond or col, fonte=fonte, depth=0.006,
              offset=size * contour, mat="enseigneRetroFroid" if froid else "enseigneRetro")
    p += mots("lettres", fr, en, size, (0, -(y0 + ecart + depth / 2), 0), col, fonte=fonte, depth=depth)
    return p


def affiche(fr, en, size, larg=None, haut=None, cadre="laitonMat", papier="papierAffiche", encre="encre", filet="peintureRouge", fonte="slab", ep=0.05):
    """affiche encadrée : cadre mouluré, papier, deux filets de couleur, titre imprimé"""
    larg = larg or largeur(fr, en, size, fonte) + 0.5
    haut = haut or size * 2.4
    c = 0.06
    p = [box("fondAffiche", (larg, ep, haut), (0, 0, 0), papier),
         box("cadre", (larg + c, ep + 0.03, c), (0, 0, haut / 2), cadre, bevel=0.01),
         box("cadre", (larg + c, ep + 0.03, c), (0, 0, -haut / 2), cadre, bevel=0.01),
         box("cadre", (c, ep + 0.03, haut), (-larg / 2, 0, 0), cadre, bevel=0.01),
         box("cadre", (c, ep + 0.03, haut), (larg / 2, 0, 0), cadre, bevel=0.01)]
    y = -(ep / 2 + 0.003)
    for z in (haut / 2 - 0.12, -haut / 2 + 0.12):
        p.append(box("filet", (larg - 0.24, 0.005, 0.025), (0, y, z), filet))
    p += lettres(fr, en, size, encre, y=ep / 2 + 0.002, fonte=fonte, depth=0.008)
    return p


def tableau(fr, en, size, larg, haut, fond="papierAffiche", encre="encre", cadre="peintureRouge", ep=0.1):
    """tableau à lettres de cinéma : fond crème, rainures horizontales, lettres noires enfichées"""
    p = [box("tableau", (larg, ep, haut), (0, 0, 0), fond),
         box("cadre", (larg + 0.12, ep + 0.04, 0.08), (0, 0, haut / 2), cadre, bevel=0.015),
         box("cadre", (larg + 0.12, ep + 0.04, 0.08), (0, 0, -haut / 2), cadre, bevel=0.015),
         box("cadre", (0.08, ep + 0.04, haut), (-larg / 2 - 0.02, 0, 0), cadre, bevel=0.015),
         box("cadre", (0.08, ep + 0.04, haut), (larg / 2 + 0.02, 0, 0), cadre, bevel=0.015)]
    n = 4
    for k in range(1, n):
        p.append(box("rainure", (larg - 0.06, 0.004, 0.008), (0, -(ep / 2 + 0.002), -haut / 2 + k * haut / n), "enseigneCremeOmbre"))
    p += lettres(fr, en, size, encre, y=ep / 2 + 0.002, fonte="pally", depth=0.012)
    return p


def auvent(fr, en, size, larg, prof=0.9, chute=0.5, rayures=("toileRayure", "toileCreme"), encre="enseigneCreme", n=None):
    """auvent de toile : pan incliné à rayures, lambrequin festonné où le nom est peint ; le haut de l'auvent
    est en (0, 0, 0) contre le mur, il avance vers -y et descend de « chute »"""
    n = n or max(5, int(larg / 0.36) | 1)
    lb = larg / n
    p = []
    pente = math.atan2(chute, prof)
    L = math.hypot(chute, prof)
    for k in range(n):
        x = -larg / 2 + (k + 0.5) * lb
        p.append(box("toile", (lb + 0.002, L, 0.02), (x, -prof / 2, -chute / 2), rayures[k % 2], rot=(-pente, 0, 0)))
    hl = size * 1.6
    yl, zl = -prof - 0.01, -chute - hl / 2 + 0.02
    p.append(box("lambrequin", (larg, 0.02, hl), (0, yl, zl), rayures[0]))
    for k in range(n):
        x = -larg / 2 + (k + 0.5) * lb
        p.append(cyl("feston", lb / 2, 0.02, (x, yl, zl - hl / 2), rayures[0], axis="Y", verts=10))
    for sx in (-1, 1):
        p.append(box("joue", (0.02, prof, chute), (sx * larg / 2, -prof / 2, -chute / 2), rayures[0]))
        p.append(box("bras", (0.025, L, 0.025), (sx * (larg / 2 - 0.05), -prof / 2, -chute / 2 - 0.03), "fonteNoire", rot=(-pente, 0, 0)))
    p += mots("lettres", fr, en, size, (0, yl - 0.012, zl), encre, depth=0.006)
    return p


# ------------------------------------------------------------------ éclairage de nuit


def col_de_cygne(xs, z, y=0.0, avance=0.45, monte=0.25, couleur="fonteNoire"):
    """lampes col-de-cygne posées au-dessus d'une enseigne : platine au mur (y), bras recourbé, abat-jour conique
    tourné vers l'enseigne, ampoule emissiveLanterne (éteinte le jour). xs : abscisses des lampes."""
    p = []
    for x in xs:
        pts = []
        for i in range(9):
            t = i / 8
            a = t * math.pi * 0.62
            pts.append((x, y - math.sin(a) * avance, z + (1 - math.cos(a)) * 0 + math.sin(t * math.pi) * monte * 0.6 + t * monte))
        p.append(tuyau("cou", pts, 0.016, col=couleur, seg=5))
        p.append(box("platine", (0.09, 0.02, 0.14), (x, y - 0.01, z), couleur, bevel=0.006))
        bx, by, bz = pts[-1]
        abat = frustum("abatJour", 0.05, 0.05, 0.2, 0.2, 0.13, (0, 0, 0), couleur, ouvert=True)
        abat.modifiers.new("ep", "SOLIDIFY").thickness = 0.008
        place(abat, (bx, by, bz - 0.11), (-0.55, 0, 0))
        p.append(abat)
        p.append(cyl("capot", 0.03, 0.04, (bx, by, bz - 0.005), couleur, verts=8))
        ampoule = cyl("ampoule", 0.07, 0.012, (0, 0, 0), mat="emissiveLanterne", verts=10)
        face_uv(ampoule)
        place(ampoule, (bx, by + 0.035, bz - 0.12), (-0.55, 0, 0))
        p.append(ampoule)
    return p


def potence(long_=1.0, h=0.0, couleur="fonteNoire"):
    """potence de fer forgé pour une planche suspendue (face avant vers -y : la planche pend sous le bras, le long
    de -y) ; renvoie les pièces et la position d'accroche de la planche (milieu du bras)"""
    p = [box("platine", (0.1, 0.03, 0.42), (0, -0.015, h), couleur, bevel=0.01),
         box("bras", (0.04, long_, 0.04), (0, -long_ / 2, h + 0.15), couleur),
         box("jambe", (0.03, long_ * 0.75, 0.03), (0, -long_ * 0.36, h - 0.02), couleur, rot=(0.42, 0, 0)),
         sphere("bouton", 0.03, (0, -long_ - 0.01, h + 0.15), "laitonMat", subdiv=1)]
    return p, (0, -long_ * 0.55, h + 0.15)
