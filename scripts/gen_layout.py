"""génère blender/layout.json (v3) : à modifier ici puis relancer"""
import json, math, os
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
old = json.load(open(os.path.join(ROOT, "blender", "layout.json")))
dims = {b["id"]: (b["w"], b["d"]) for b in old["buildings"]}

def B(id, x, z, angle):
    w, d = dims[id]
    return {"id": id, "x": x, "z": z, "angle": angle, "w": w, "d": d}


# Archipel (sprint 2) : deux zones de bord deviennent des îlots. Elles sont décalées en bloc vers le large pour
# laisser la place d'un bras d'eau, sans changer leur dessin.
NE = (14, -16)    # circuit, bowling, belvédère des étoiles, bivouac, lagune du paddock
SO = (-14, 26)    # piste et piscine


def dec(pts, d):
    return [[round(x + d[0], 2), round(z + d[1], 2)] for x, z in pts]

# Sprint 6 (bords) : tracé fait de droites raccordées par des arcs de cercle, échantillonné tous les ~3 m. La
# Catmull-Rom de reseau.py passe par ces points et suit les arcs : on choisit le rayon d'un virage et la longueur
# de ligne droite au bout d'un pont, au lieu de les subir. Caps en degrés, sens horaire vu du dessus, 0 = nord (−z).
def _dir(cap_):
    a = math.radians(cap_)
    return math.sin(a), -math.cos(a)


def cap(p, q):
    return math.degrees(math.atan2(q[0] - p[0], -(q[1] - p[1]))) % 360


def droites_et_arcs(lignes, pas=3.0):
    """lignes : [(point, cap, rayon)], chaque droite passe par son point dans la direction du cap ; deux droites
    voisines sont raccordées par un arc du rayon donné avec la première. Renvoie les points de la première droite
    (son point) jusqu'au point de la dernière."""
    out, prec = [lignes[0][0]], lignes[0][0]

    def segment(p, q):
        n = max(1, int(math.dist(p, q) / pas))
        return [(p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n) for k in range(1, n)]

    for (P, t1, R), (Q, t2, _) in zip(lignes, lignes[1:]):
        (ax, az), (bx, bz) = _dir(t1), _dir(t2)
        det = -ax * bz + az * bx
        t = (-(Q[0] - P[0]) * bz + (Q[1] - P[1]) * bx) / det
        X = (P[0] + ax * t, P[1] + az * t)                       # croisement des deux droites
        d = ((t2 - t1 + 180) % 360) - 180                         # > 0 : virage à droite
        T = R * math.tan(math.radians(abs(d)) / 2)
        T1, T2 = (X[0] - ax * T, X[1] - az * T), (X[0] + bx * T, X[1] + bz * T)
        sgn = 1 if d > 0 else -1
        cx, cz = T1[0] - sgn * az * R, T1[1] + sgn * ax * R         # centre de l'arc
        n = max(2, int(abs(math.radians(d)) * R / pas))
        arc = []
        for k in range(1, n):
            ux, uz = _dir(t1 + d * k / n)
            arc.append((cx + sgn * uz * R, cz - sgn * ux * R))
        out += segment(prec, T1) + [T1] + arc + [T2]
        prec = T2
    out += segment(prec, lignes[-1][0]) + [lignes[-1][0]]
    return [[round(x, 2), round(z, 2)] for x, z in out]


# pont de la route sud (sur la rivière du sud) : une droite d'environ 5 m de chaque côté du tablier, puis un
# virage de 11 m de rayon vers l'est et de 14 m vers l'ouest. Avant, les virages commençaient sur le tablier (à
# l'ouest) ou juste avant (à l'est) : une voiture lancée élargissait et frottait le garde-corps sud. Le virage ouest
# ne peut pas être plus large : la route mordrait sur la grande dune, que terrain.py abaisserait (2,7 m au lieu de
# 2,9 m ici ; 1,9 m avec un rayon de 16 m et la même droite) ; la droite suivante passe entre la dune et le
# socle du gymnase (1,2 m du goudron)
PONT_SUD = (45.84, 63.13), (32.68, 67.16)       # bouts du tablier (genere.json), d'est en ouest
ROUTE_SUD_PONT = droites_et_arcs([((60, 44), cap((60, 44), (58, 54)), 11), (PONT_SUD[0], cap(*PONT_SUD), 14),
                                  ((7.5, 52.8), 327, 26), ((-14, 46), cap((7.5, 52.8), (-14, 46)), 0)])

PADDOCK_L = 2.75  # largeur d'une place de parking

# Biomes et spots (sprint 3). Centre du bassin koï : au sud de la boutique d'anime.
ZEN = (67.6, 57.4)

L = {
 "_doc": ("Disposition de l'île, partagée par scripts/ile.py et scripts/reseau.py (terrain, décor, carte), "
          "les scripts Blender et le jeu. Mètres, nord = -z, angles en degrés dans le sens horaire vu du dessus (0 = nord). "
          "Île : carré arrondi (demi-côtés, exposant n) qui ondule ; baies = disques de mer ; lagunes = contours fermés lissés ; "
          "canaux = polylignes d'eau de largeur w. Bâtiment : x, z = centre ; angle = direction de son fond, la porte regarde à l'opposé. "
          "Route : polyligne lissée (Catmull-Rom) ; type route = goudron, chemin = terre battue. Un pont est posé là où une route croise l'eau. "
          "Circuit : boucle lissée, sens horaire vu du dessus, départ = indice du point de contrôle de la ligne. "
          "Archipel : chaque îlot est un contour fermé lissé ; autour de lui, un chenal (largeur en mètres) est creusé dans l'île "
          "principale. pont = identifiant de la route qui y mène. charge : depart = décor chargé avec le jeu, demande = modèle "
          "complet chargé à l'approche du pont (sources/yani/Archipel.js), silhouette d'ici là."),
 # le monde s'élargit de 192 à 264 m (176 mailles de 1,5 m) : la place des bras d'eau et de l'îlot du phare.
 # Les coordonnées ne changent pas, l'origine reste au centre.
 "worldSize": 264,
 "ile": {"demi": [84, 81], "n": 4.2, "vagues": [[2.4, 5, 0.7], [1.5, 9, 2.1], [0.9, 13, 0.4]],
         "baies": [[-99, 4, 16], [30, 99, 17], [99, 36, 12]], "plage": 5, "plageLagune": 3},
 "herbe": {"graine": 5, "taille": 6.5, "seuil": -1.0},
 "lagunes": [
   {"id": "paddock", "pts": dec([[34, -50], [42, -57], [54, -56], [58, -47], [56, -36], [47, -31], [37, -34], [32, -42]], NE)},
   {"id": "lettres", "pts": [[-62, -36], [-56, -42], [-46, -41], [-42, -33], [-47, -25], [-57, -23], [-63, -28]]},
   {"id": "sud", "pts": [[34, 38], [42, 33], [52, 35], [55, 43], [49, 50], [38, 50]]},
   {"id": "etang", "pts": [[-2, 30], [6, 27], [13, 31], [11, 38], [2, 40], [-3, 36]]},
   # bassin koï du jardin zen (sprint 3, biomes) : plage = largeur de la berge (1 m au lieu de 3), banc = pas de
   # banc de série sur sa rive
   {"id": "koi", "plage": 1.0, "banc": False,
    "pts": [[ZEN[0] - 3.6, ZEN[1] + 0.2], [ZEN[0] - 2.0, ZEN[1] - 1.8], [ZEN[0] + 0.9, ZEN[1] - 2.1], [ZEN[0] + 3.4, ZEN[1] - 0.8],
            [ZEN[0] + 3.1, ZEN[1] + 1.5], [ZEN[0] + 0.3, ZEN[1] + 2.2], [ZEN[0] - 2.5, ZEN[1] + 1.9]]},
 ],
 "canaux": [
   {"id": "riviere-ouest", "w": 8, "pts": [[-96, -4], [-80, -8], [-68, -16], [-58, -28]]},
   {"id": "riviere-sud", "w": 8, "pts": [[44, 48], [41, 60], [36, 74], [30, 92]]},
 ],
 "circuit": {"w": 8, "depart": 1, "pts": dec([
   [7, -71.2], [22, -71.5], [48, -71], [64, -65], [71, -50], [70, -30], [63, -16], [49, -9.5],
   [33, -10], [19, -15], [10, -27], [7, -42], [-2, -52], [-5, -57.7], [-4.3, -64], [-0.4, -68.9]], NE),
   # circuit v2 (sprint 3). Distances en mètres le long de la piste, comptées depuis la ligne (négatif = avant).
   # stands : voie des stands du côté intérieur. ecart = distance de son axe à l'axe de la piste ; entree et
   # sortie = début et fin de chaque raccord ; box = où l'on s'arrête ; garages = centre de chaque garage.
   # drs : zones marquées de chevrons, où Circuit.js pousse la voiture pendant un tour chronométré.
   "stands": {"ecart": 7.8, "w": 3.6, "entree": [-19, -8.5], "sortie": [13.5, 24], "box": 4.0,
              "garages": [-2, 4, 10], "garage": {"largeur": 6, "profondeur": 3.2, "hauteur": 2.3}, "arret": 2.0},
   "drs": [{"debut": 110, "fin": 136}]},
 # place centrale, façon Bellecour : une esplanade rectangulaire sans rien au milieu. x, z = centre ; demiX, demiZ =
 # demi-côtés ; bordure = largeur de la promenade pavée (ouest, sud, est ; au nord, la place touche la route) ;
 # r = rayon du cercle qui l'entoure, pour les scripts qui veulent seulement savoir où elle est.
 "place": {"x": 4, "z": 8.25, "demiX": 18.5, "demiZ": 8.25, "bordure": 2.5, "r": 20.5},
 # quatre places de parking côte à côte au sud-est de la place, nez au nord. La première (la plus à l'est) est
 # celle du départ.
 "paddock": {"largeur": PADDOCK_L, "longueur": 5.5,
             "places": [{"x": round(17.25 - PADDOCK_L * (k + 0.5), 2), "z": 11.1, "angle": 0} for k in range(4)]},
 "bowling": {"x": 21 + NE[0], "z0": -53 + NE[1], "z1": -33 + NE[1], "w": 3},
 # le CV : grand panneau au nord de la place, de l'autre côté de la route, parallèle à elle et face à la place,
 # lisible des deux côtés. L'esplanade reste libre, et il ne cache pas la place quand la caméra regarde au sud.
 # Affiches (CV et kiosques) : angle = rotation de Blender, sens antihoraire vu du dessus ; 0 = face au sud.
 # Pour les kiosques : 148 = face à la caméra par défaut (View.js : theta = 0,82 π), −32 = dos à la caméra
 "affiches": {"cv": {"x": 19.1, "z": 6, "angle": 80},
              "projets": [{"id": "hemicycle-12", "x": -11.9, "z": -50.3, "angle": -40},
                          {"id": "course-assistant-m1", "x": -73.4, "z": -39.7, "angle": 140},
                          {"id": "lyon", "x": 60.8, "z": 3.6, "angle": -36},
                          {"id": "xai-graph", "x": -37.1, "z": 46.6, "angle": 156},
                          {"id": "ais", "x": 19.7, "z": 56.4, "angle": -28}]},
 # poteaux indicateurs : flèches (texte, couleur, sens : 1 = pointe à droite vue de la caméra)
 # le premier est à l'entrée du pont du circuit, le second dans la boucle (il suit l'îlot)
 "panneaux": [{"x": 43.4, "z": -2.6, "fleches": [["BOWLING", "violet", 1], ["CIRCUIT", "rouge", 1]]},
              {"x": 13.2 + NE[0], "z": -30.5 + NE[1], "fleches": [["BOWLING", "violet", 1]]}],
 # boucle du circuit : belvédère des étoiles sur la lagune (rive = distance du centre du ponton à la rive nord,
 # flottantes = lanternes sur l'eau, en mètres depuis le centre, +y vers le nord) et bivouac dans le pré
 "observatoire": {"x": 45 + NE[0], "z": -51 + NE[1], "rive": 8.6,
                  "flottantes": [[-5.6, 1.4], [5.9, 2.0], [-6.6, -4.2], [6.9, -3.6], [-3.4, -7.6], [3.2, -8.6],
                                 [0.4, -12.2], [-7.0, -10.6], [8.0, -9.6]]},
 "bivouac": {"x": 12 + NE[0], "z": -53 + NE[1]},
 "peche": {"x0": 16.5, "x1": 8.6, "z": 34, "w": 2.4},
 "portal": {"x": 4, "z": 18, "rot": 0},
 # départ : sur la route, le long de la place, face au livre du CV ; tout droit, la voie est libre
 "spawn": {"x": 5, "z": -2.6, "angle": 100},
 "track": {"x": -50 + SO[0], "z": 56 + SO[1], "straight": 16, "r": 9, "w": 3},
 "pool": {"x": -50 + SO[0], "z": 56 + SO[1], "w": 14, "d": 6},
 # Car-Foot (sprint 3) : mini-stade à l'ouest de la piste, grand axe nord-sud. x, z = centre du terrain ; demiX,
 # demiZ = demi-côtés du terrain de jeu (murs compris dehors) ; coin = pan coupé des angles ; mur = hauteur des
 # parois (muret de bois puis vitre). Une cage au milieu de chaque petit côté. entrees = ouvertures du mur est,
 # côté piste. Le ballon est posé au centre. Lu par blender/terrains.py, sources/yani/CarFoot.js, terrain.py,
 # placements.py et carte.py.
 "carfoot": {"x": -103, "z": 83, "demiX": 10, "demiZ": 16, "coin": 3, "mur": 2.4,
             "but": {"largeur": 7, "hauteur": 3.2, "profondeur": 2.6},
             "entrees": [{"z": 75, "largeur": 6.5}, {"z": 91, "largeur": 6.5}],
             "ballon": {"rayon": 1.0}},
 "buildings": [
   B("arcade", -28, -38, 270),
   B("biblio", -60, -59, 315),
   B("musee", -34, -63, 0),
   B("ecrits", -26, -20, 0),
   B("bureau", -40, 6, 180),
   B("cine", 34, 15, 180),
   B("disques", 70, 26, 90),
   B("anime", 71, 45, 90),
   B("gym", -14, 58, 180),
 ],
 "roads": [
   {"id": "boucle-ouest", "w": 6, "closed": True, "pts": [
      # sprint 6 (bords) : 1,5 m plus au sud devant le musée (son perron, ses statues et ses colonnes étaient à
      # moins de 1 m du goudron), 0,5 m plus loin de la bibliothèque, 0,3 m plus au nord devant le bureau
      [4, -4], [-6, -20], [-12, -36], [-18, -48], [-32, -51.5], [-48, -49.6], [-62.7, -44.2], [-71, -30],
      [-72, -12], [-64, -2], [-46, -5.3], [-26, -4.3], [-10, -3]]},
   {"id": "route-sud", "w": 6, "pts": [
      # sprint 6 (bords) : 1,2 m plus à l'ouest devant le disquaire (sa caisse de disques était à 0,94 m du goudron
      # et une voiture lancée qui élargissait dans le virage d'avant la touchait encore à 1,5 m)
      [4, -4], [20, -1], [36, 2], [54, 6], [59.8, 16], [57.8, 30], *ROUTE_SUD_PONT,
      [-30, 42], [-48, 38], [-64, 32], [-72, 18], [-70, 4], [-64, -2]]},
   {"id": "traverse", "w": 5, "pts": [[4, 16.5], [4, 22], [-4, 30], [-8, 40], [-12, 46]]},
   # les trois ponts de l'archipel : des routes droites qui croisent un bras d'eau (tablier = largeur + 1 m)
   {"id": "acces-circuit", "w": 6, "pts": [[36, 2], [38, -3], [40, -8], [44, -18], [47.2, -26]]},
   {"id": "pont-sport", "w": 5.5, "pts": [[-64, 32], [-64, 40], [-64, 48], [-64, 56], [-64, 61.5]]},
   {"id": "pont-phare", "w": 5.5, "pts": [[-71, -30], [-78, -31.47], [-88, -33.57], [-98, -35.67], [-104, -36.93]]},
   # du pont des sports au Car-Foot : terre battue, le long du rivage nord de l'îlot puis du mur est du stade
   {"id": "vers-carfoot", "w": 3.6, "type": "chemin", "pts": [[-64, 61.2], [-74, 60.2], [-84, 60.6], [-89.6, 64],
                                                             [-91.2, 70], [-91.2, 78], [-91.2, 86], [-91.2, 93]]},
 ],

 # ------------------------------------------------------------------ sprint 3 : biomes, relief, spots
 # Cinq biomes. Hors du centre, chaque point prend le biome de la graine la plus proche (frontières ondulées,
 # fondues sur « fondu » mètres ; 5 m depuis le sprint 4, pour qu'on voie où l'on entre) ; le centre est une ellipse (rayon = demi-axes) autour de la place ; un îlot
 # prend en entier le biome qui le cite. sol = couleur de la terre nue, herbe = couleur de l'herbe,
 # seuil = décalage du seuil des taches d'herbe (positif : moins d'herbe), dalles = teinte des dalles.
 # Lus par scripts/ile.py (biomes()), terrain.py (static/terrain/biomes.webp), placements.py (essences) et carte.py.
 "biomes": {
   "fondu": 5, "ondulation": 7,
   "liste": [
     {"id": "centre", "nom": {"fr": "Bellecour", "en": "Bellecour"}, "graine": [4, 8.25], "rayon": [27, 17],
      "sol": "#d9a964", "herbe": "#7aad4c", "seuil": 0.0},
     {"id": "pinede", "nom": {"fr": "Pinède et étoiles", "en": "Pines and stars"}, "graine": [48, -58], "ilots": ["ne"],
      "sol": "#7d5c42", "herbe": "#3b7746", "seuil": 0.05},
     {"id": "sakura", "nom": {"fr": "Sakura et culture", "en": "Sakura and culture"}, "graine": [58, 36],
      "sol": "#e7bcb2", "herbe": "#a3cd6c", "seuil": -0.35},
     {"id": "automne", "nom": {"fr": "Campus d'automne", "en": "Autumn campus"}, "graine": [-45, -46], "ilots": ["no"],
      "sol": "#b7683f", "herbe": "#c8973d", "seuil": 0.08},
     {"id": "crique", "nom": {"fr": "Crique et sport", "en": "Cove and sport"}, "graine": [-45, 42], "ilots": ["so"],
      "sol": "#f1deaa", "herbe": "#97c267", "seuil": 0.18},
   ]},
 # Relief (scripts/terrain.py) : hauteurMax = hauteur codée par 255 dans static/terrain/relief.png ; penteMax =
 # pente codée par 0 et 255 (canaux G et B). Le relief est nul sur les routes, les bâtiments, la place, les
 # îlots (sauf celui de la pinède, hors circuit), les spots à plat et à moins de « rive » mètres de l'eau (marge =
 # distance gardée à plat autour d'une route ou d'un mur, raccord = largeur de la montée d'une butte ou d'un talus).
 # pente = la plus forte pente praticable (24°) ; penteFalaise = celle des secteurs en falaise des buttes.
 # collines = chaque poche libre se bombe, jusqu'à « hauteur » à « portee » mètres de tout ce qui est à plat ;
 # talus = bourrelet le long des berges ; buttes = collines dessinées, avec un plateau de rayon « plat » à la
 # hauteur h (0 = sommet rond) ; r = rayon d'est en ouest, rz = rayon du nord au sud s'il diffère ;
 # crete = la butte s'allonge le long de points [x, z, hauteur] (on y monte par là) ; falaise = secteur [de, a]
 # (degrés, 0 = nord, sens horaire) où la butte tombe à pic à « rayon » mètres du centre (rochers à collisions) ;
 # rochers = blocs posés sur le rebord, côté falaise ; acces = couloir sans arbre sur le versant doux [angle, largeur]. dunes = ondulations de la crique près de l'eau ; pinede = bosses
 # douces sur l'îlot de la pinède (recul = distance gardée à plat autour du circuit et de la voie des stands).
 "relief": {
   "hauteurMax": 9.0, "penteMax": 2.0, "marge": 1.8, "raccord": 4.0, "rive": 2.0, "pente": 0.45, "penteFalaise": 1.8,
   "collines": {"graine": 9, "taille": 11, "hauteur": 2.1, "portee": 13},
   "talus": {"hauteur": 0.7, "debut": 3.0, "crete": 7.5, "fin": 14.0},
   "buttes": [
     # l'arbre géant sur la colline de la crique (6 m) : on y monte par la crête de l'ouest (rampe), le reste
     # tombe en rochers. La pente maximale (enveloppe) dessine le pied des collines.
     {"id": "arbre", "x": -27, "z": 25, "r": 24, "h": 6.0, "plat": 3.6, "rCrete": 10,
      "crete": [[-40, 20.5, 4.4], [-56, 15.5, 2.4]], "falaise": {"rayon": 8}, "rampe": {"angle": 289, "largeur": 8},
      "rochers": 2},
     # le belvédère, point haut de l'île : un éperon rocheux ; on y monte par une rampe au sud
     {"id": "belvedere", "x": 74.4, "z": 0.0, "r": 12, "rz": 14, "h": 7.0, "plat": 2.6,
      "falaise": {"rayon": 4.5}, "rampe": {"angle": 185, "largeur": 7}, "rochers": 1},
     {"id": "ouest", "x": -56, "z": 15.5, "r": 10, "h": 2.4, "plat": 0},
     {"id": "etang", "x": 24.6, "z": 44.6, "r": 14, "h": 3.0, "plat": 0},
     # le campus d'automne : une butte rocheuse au nord-est du musée, en falaise côté routes, en pente douce au nord
     {"id": "campus", "x": -17.4, "z": -62.4, "r": 16, "h": 5.0, "plat": 1.5, "falaise": {"rayon": 7, "de": 40, "a": 330},
      "rochers": 3, "acces": {"angle": 15, "largeur": 6}},
     # les cerisiers : une colline ronde entre le cinéma et l'étang, en pente douce
     {"id": "cerisiers", "x": 28.7, "z": 29.8, "r": 16, "h": 3.6, "plat": 0},
     # la grande dune, au sud, du côté de la crique
     {"id": "dune", "x": 2.6, "z": 68.0, "r": 14, "h": 3.0, "plat": 0},
   ],
   "dunes": {"biome": "crique", "amplitude": 1.5, "longueur": 11, "angle": 30, "eau": 22, "pente": 0.35},
   "pinede": {"ilot": "ne", "hauteur": 3.0, "pente": 0.3, "taille": 13, "graine": 4, "recul": 6.0}},
 # Spots : x, z = centre ; angle = rotation de Blender (sens antihoraire vu du dessus, 0 = face au sud, comme les
 # affiches) ; emprise = disques [x, z, r] et rectangles [x0, z0, x1, z1] gardés à plat et sans arbre ;
 # sol = « nu » (pas d'herbe dans l'emprise), « dalles » (dallage du moteur) ou absent (l'herbe reste).
 "spots": {
   # jardin zen au sud de la boutique d'anime : bassin koï (lagune « koi »), pont rouge, lanterne, bambou
   "zen": {"x": ZEN[0], "z": ZEN[1], "angle": 0, "emprise": [[ZEN[0] - 5.8, ZEN[1] - 4.8, ZEN[0] + 7.6, ZEN[1] + 5.0]]},
   # drive-in à l'est du cinéma : écran au sud, tourné vers le nord-est (la caméra), esplanade pavée
   "drivein": {"x": 48.4, "z": 20.4, "angle": 0, "demiX": 5.8, "demiZ": 9.6, "sol": "nu",
               "emprise": [[42.2, 10.2, 54.6, 31.2]],
               "ecran": {"x": 47.6, "z": 30.0, "angle": 168, "largeur": 7.2, "hauteur": 4.05, "bas": 1.5},
               "places": {"x": 47.9, "z": 22.6, "largeur": 3.0, "longueur": 5.0, "nombre": 3},
               "popcorn": {"x": 50.6, "z": 15.2}},
   # quai des bouquinistes sur la rive sud de la lagune des lettres, kiosque à musique et table d'échecs ;
   # parapet : la ligne du bord de l'eau, d'ouest en est
   "quai": {"x": -46.5, "z": -17.5, "angle": 0, "sol": "dalles", "emprise": [[-55.5, -22.6, -36.5, -11.2]],
            "parapet": [[-55.4, -19.6], [-52.2, -20.9], [-49.9, -21.8], [-47.4, -22.6], [-37.0, -22.8]],
            "kiosque": {"x": -41.2, "z": -15.6, "rayon": 2.6}, "echecs": {"x": -48.6, "z": -14.2}},
   # petit moulin à eau sur le canal de l'ouest, près du pont de la boucle : la roue est au nord, dans l'eau
   # roue : centre dans l'eau, courant = sens du canal (riviere-ouest), axe = distance de la roue à l'axe du canal,
   # largeur = longueur du seuil de la cascade, en travers du canal
   "moulin": {"x": -59.6, "z": -17.6, "emprise": [[-59.6, -17.6, 4.0]],
              "roue": {"x": -61.1, "z": -18.9, "courant": [0.64, -0.768], "axe": 3.0, "largeur": 9.0}},
   # crique à l'ouest : hamac, barque, parasol, feu de bois flotté (le centre est sur le haut de la plage)
   "crique": {"x": -80.0, "z": 31.5, "angle": 0, "sol": "nu", "emprise": [[-80.0, 31.5, 7.5]],
              "details": {"hamac": [[-76.4, 28.4], [-76.0, 32.7]], "barque": [-82.4, 34.6, 168], "parasol": [-79.3, 27.4],
                          "feu": [-77.4, 36.0]}},
   # arbre géant et balançoire, sur la butte « arbre » ; feuillage : boules [dx, hauteur, dz, taille] autour du
   # tronc (le même feuillage que les arbres du moteur, posé par sources/yani/Biomes.js)
   "arbre": {"x": -27, "z": 25, "butte": "arbre", "balancoire": {"dx": 3.1, "dz": 1.2, "hauteur": 4.7},
             "feuillage": [[0.0, 10.6, 0.0, 2.3], [2.6, 9.3, 1.0, 2.0], [-2.5, 9.0, -1.2, 2.0], [0.8, 8.9, -2.8, 1.9],
                           [-1.0, 9.2, 2.7, 1.9], [4.4, 7.4, 1.6, 1.6], [-4.3, 7.2, 0.6, 1.6], [1.6, 7.0, -4.3, 1.5],
                           [-1.8, 7.3, 4.2, 1.5], [3.0, 7.6, -2.6, 1.5], [-3.2, 7.4, -3.0, 1.4], [0.2, 12.3, 0.4, 1.5]]},
   # belvédère aux jumelles, sur la butte « belvedere » : on regarde vers le nord (îlot du circuit)
   # couloir : la crête reste libre d'arbres de bout en bout pour y monter en voiture (placements.py)
   "belvedere": {"x": 74.4, "z": 0.0, "butte": "belvedere", "jumelles": {"dx": 0.6, "dz": -1.7},
                 "couloir": [[69.5, 1.0, 79.5, 19.0]]},
   # observatoire v2 : constellations dorées incrustées dans l'herbe au nord de la lagune (de part et d'autre de la
   # passerelle), deux transats sur la rive ouest tournés vers l'observatoire
   "etoiles": {"x": 58.5, "z": -76.3, "centres": [[48.5, -76.3], [53.6, -76.2], [64.0, -76.2], [68.8, -76.4]],
               "transats": [[41.3, -60.6, 90], [41.3, -57.6, 90]],
               "emprise": [[45.6, -77.8, 71.4, -74.8], [41.3, -59.1, 2.8]]},
   # potager, serre et ruches entre la place et le bureau
   "potager": {"x": -24.6, "z": 5.4, "angle": 0, "sol": "nu", "emprise": [[-30.6, 1.4, -18.6, 9.6]]},
 },
 # route musicale : 12 dalles en travers de la route devant le disquaire (positions calculées par terrain.py,
 # dans genere.json). notes = demi-tons au-dessus du do central (Hymne à la joie, domaine public).
 "routeMusicale": {"route": "route-sud", "batiment": "disques", "dalles": 12, "pas": 1.5, "longueur": 1.25,
                   "notes": [4, 4, 5, 7, 7, 5, 4, 2, 0, 0, 2, 4]},
 "archipel": {
   "chenal": 10,
   "streaming": {"charger": 65, "cacher": 110},
   "ilots": [
     {"id": "ne", "nom": {"fr": "Îlot du circuit", "en": "Circuit islet"}, "pont": "acces-circuit", "charge": "depart",
      "centre": [50, -58], "rayon": 56,
      "contour": [[4, -90], [20, -96], [40, -96.5], [62, -96], [84, -91], [95, -76], [97, -60], [95, -44], [88, -28],
                  [72, -18], [56, -16.5], [44, -17], [30, -21], [17, -36], [13, -52], [4, -62], [0, -75]]},
     {"id": "so", "nom": {"fr": "Îlot des sports", "en": "Sports islet"}, "pont": "pont-sport", "charge": "depart",
      # agrandi vers l'ouest au sprint 3 pour le Car-Foot ; la piste et la piscine n'ont pas bougé
      "centre": [-80, 82], "rayon": 51,
      "contour": [[-120, 59.5], [-104, 56.5], [-84, 55.5], [-64, 55], [-46, 57], [-36, 66], [-35, 80], [-40, 93],
                  [-52, 100], [-68, 101], [-82, 101.5], [-93, 108], [-108, 110.5], [-120, 107], [-123.5, 92],
                  [-123.5, 72]]},
     {"id": "no", "nom": {"fr": "Îlot du phare", "en": "Lighthouse islet"}, "pont": "pont-phare", "charge": "demande",
      "centre": [-109, -39], "rayon": 26, "plage": 2.6, "herbe": 0.95,
      "contour": [[-108, -60], [-98, -55], [-94.5, -44], [-94.5, -32], [-98, -22], [-108, -18], [-118, -22],
                  [-123, -34], [-122, -48], [-116, -57]],
      "esplanade": {"x": -104.5, "z": -37.2, "r": 5.2},
      "phare": {"x": -107.5, "z": -25.5},
      "labo": {"x": -114.5, "z": -38.5, "angle": 270, "w": 10, "d": 8}},
   ],
 },
}
json.dump(L, open(os.path.join(ROOT, "blender", "layout.json"), "w"), ensure_ascii=False, indent=1)
print("ok")
