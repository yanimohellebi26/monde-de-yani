"""génère blender/layout.json (v3) : à modifier ici puis relancer"""
import json, os
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
old = json.load(open(os.path.join(ROOT, "blender", "layout.json")))
dims = {b["id"]: (b["w"], b["d"]) for b in old["buildings"]}

def B(id, x, z, angle):
    w, d = dims[id]
    return {"id": id, "x": x, "z": z, "angle": angle, "w": w, "d": d}

PADDOCK_L = 2.75  # largeur d'une place de parking

L = {
 "_doc": ("Disposition de l'île, partagée par scripts/ile.py et scripts/reseau.py (terrain, décor, carte), "
          "les scripts Blender et le jeu. Mètres, nord = -z, angles en degrés dans le sens horaire vu du dessus (0 = nord). "
          "Île : carré arrondi (demi-côtés, exposant n) qui ondule ; baies = disques de mer ; lagunes = contours fermés lissés ; "
          "canaux = polylignes d'eau de largeur w. Bâtiment : x, z = centre ; angle = direction de son fond, la porte regarde à l'opposé. "
          "Route : polyligne lissée (Catmull-Rom) ; type route = goudron, chemin = terre battue. Un pont est posé là où une route croise l'eau. "
          "Circuit : boucle lissée, sens horaire vu du dessus, départ = indice du point de contrôle de la ligne."),
 "worldSize": 192,
 "ile": {"demi": [84, 81], "n": 4.2, "vagues": [[2.4, 5, 0.7], [1.5, 9, 2.1], [0.9, 13, 0.4]],
         "baies": [[-99, 4, 16], [30, 99, 17], [99, 36, 12]], "plage": 5, "plageLagune": 3},
 "herbe": {"graine": 5, "taille": 6.5, "seuil": -1.0},
 "lagunes": [
   {"id": "paddock", "pts": [[34, -50], [42, -57], [54, -56], [58, -47], [56, -36], [47, -31], [37, -34], [32, -42]]},
   {"id": "lettres", "pts": [[-62, -36], [-56, -42], [-46, -41], [-42, -33], [-47, -25], [-57, -23], [-63, -28]]},
   {"id": "sud", "pts": [[34, 38], [42, 33], [52, 35], [55, 43], [49, 50], [38, 50]]},
   {"id": "etang", "pts": [[-2, 30], [6, 27], [13, 31], [11, 38], [2, 40], [-3, 36]]},
 ],
 "canaux": [
   {"id": "riviere-ouest", "w": 8, "pts": [[-96, -4], [-80, -8], [-68, -16], [-58, -28]]},
   {"id": "riviere-sud", "w": 8, "pts": [[44, 48], [41, 60], [36, 74], [30, 92]]},
 ],
 "circuit": {"w": 8, "depart": 1, "pts": [
   [7, -71.2], [22, -71.5], [48, -71], [64, -65], [71, -50], [70, -30], [63, -16], [49, -9.5],
   [33, -10], [19, -15], [10, -27], [7, -42], [-2, -52], [-5, -57.7], [-4.3, -64], [-0.4, -68.9]]},
 # place centrale, façon Bellecour : une esplanade rectangulaire sans rien au milieu. x, z = centre ; demiX, demiZ =
 # demi-côtés ; bordure = largeur de la promenade pavée (ouest, sud, est ; au nord, la place touche la route) ;
 # r = rayon du cercle qui l'entoure, pour les scripts qui veulent seulement savoir où elle est.
 "place": {"x": 4, "z": 8.25, "demiX": 18.5, "demiZ": 8.25, "bordure": 2.5, "r": 20.5},
 # quatre places de parking côte à côte au sud-est de la place, nez au nord. La première (la plus à l'est) est
 # celle du départ : tout droit, on traverse la route et on arrive sur l'accès au circuit.
 "paddock": {"largeur": PADDOCK_L, "longueur": 5.5,
             "places": [{"x": round(20 - PADDOCK_L * (k + 0.5), 2), "z": 11.1, "angle": 0} for k in range(4)]},
 "bowling": {"x": 21, "z0": -53, "z1": -33, "w": 3},
 # le CV : grand panneau au bord nord de la place, face au sud (angle 0), lisible des deux côtés.
 # Pour les kiosques : 148 = face à la caméra par défaut (View.js : theta = 0,82 π), −32 = dos à la caméra
 "affiches": {"cv": {"x": 4, "z": 2.8, "angle": 0},
              "projets": [{"id": "hemicycle-12", "x": -11.9, "z": -50.3, "angle": -40},
                          {"id": "course-assistant-m1", "x": -73.4, "z": -39.7, "angle": 140},
                          {"id": "lyon", "x": 60.8, "z": 3.6, "angle": -36},
                          {"id": "xai-graph", "x": -37.1, "z": 46.6, "angle": 156},
                          {"id": "ais", "x": 19.7, "z": 56.4, "angle": -28}]},
 # poteaux indicateurs : flèches (texte, couleur, sens : 1 = pointe à droite vue de la caméra)
 "panneaux": [{"x": 25.6, "z": -5.2, "fleches": [["BOWLING", "violet", 1], ["CIRCUIT", "rouge", 1]]},
              {"x": 13.2, "z": -30.5, "fleches": [["BOWLING", "violet", 1]]}],
 # boucle du circuit : belvédère des étoiles sur la lagune (rive = distance du centre du ponton à la rive nord,
 # flottantes = lanternes sur l'eau, en mètres depuis le centre, +y vers le nord) et bivouac dans le pré
 "observatoire": {"x": 45, "z": -51, "rive": 8.6,
                  "flottantes": [[-5.6, 1.4], [5.9, 2.0], [-6.6, -4.2], [6.9, -3.6], [-3.4, -7.6], [3.2, -8.6],
                                 [0.4, -12.2], [-7.0, -10.6], [8.0, -9.6]]},
 "bivouac": {"x": 12, "z": -53},
 "peche": {"x0": 16.5, "x1": 8.6, "z": 34, "w": 2.4},
 "portal": {"x": 4, "z": 18, "rot": 0},
 # départ : la première place du paddock
 "spawn": {"x": round(20 - PADDOCK_L * 0.5, 2), "z": 11.1, "angle": 0},
 "track": {"x": -50, "z": 56, "straight": 16, "r": 9, "w": 3},
 "pool": {"x": -50, "z": 56, "w": 14, "d": 6},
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
      [4, -4], [-6, -20], [-12, -36], [-18, -48], [-32, -53], [-48, -50], [-62, -45], [-71, -30],
      [-72, -12], [-64, -2], [-46, -5], [-26, -4], [-10, -3]]},
   {"id": "route-sud", "w": 6, "pts": [
      [4, -4], [20, -1], [36, 2], [54, 6], [61, 16], [59, 30], [60, 44], [58, 54], [48, 62],
      [30, 67], [14, 60], [2, 50], [-14, 46], [-30, 42], [-48, 38], [-64, 32], [-72, 18], [-70, 4], [-64, -2]]},
   {"id": "traverse", "w": 5, "pts": [[4, 16.5], [4, 22], [-4, 30], [-8, 40], [-12, 46]]},
   {"id": "acces-circuit", "w": 6, "pts": [[22, -1], [21, -6], [20, -12]]},
   {"id": "vers-sport", "w": 4, "type": "chemin", "pts": [[-50, 39], [-50, 44]]},
 ],
}
json.dump(L, open(os.path.join(ROOT, "blender", "layout.json"), "w"), ensure_ascii=False, indent=1)
print("ok")
