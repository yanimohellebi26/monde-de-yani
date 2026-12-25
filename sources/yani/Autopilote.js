import * as THREE from 'three/webgpu'
import { color, float, texture, uniform, uv, vec4 } from 'three/tsl'
import { Game } from '../Game/Game.js'
import { Player } from '../Game/Player.js'
import layout from '../../blender/layout.json'
import genere from '../../blender/genere.json'
import { t } from './langue.js'

/**
 * Pilote automatique « IA » (plan directeur, page 6, interaction 1).
 *
 * En voiture, un clic sur un lieu de la carte lance la voiture vers ce lieu en suivant les routes : graphe tiré
 * de layout.roads (polylignes lissées en Catmull-Rom, échantillonnées tous les 3 m, carrefours là où deux routes
 * se touchent), plus une grille sur la place centrale, puis A*. Devant la voiture, un éventail LiDAR cyan
 * (rayons Rapier) ralentit et contourne ce qui barre la route. Toucher une commande (gaz, volant, frein, turbo,
 * drift) rend la main. Le buggy IA a un éventail plus large et plus lumineux.
 *
 * À pied, ou si le joueur coupe l'option sur la carte, un clic sur un lieu y téléporte comme avant.
 */

const PAS = 3
const ARRIVEE = 3
const VITESSE_MAX = 8.5

function catmull(points, ferme, pas)
{
    const courbe = new THREE.CatmullRomCurve3(points.map(([ x, z ]) => new THREE.Vector3(x, 0, z)), ferme, 'catmullrom', 0.5)
    const n = Math.max(2, Math.ceil(courbe.getLength() / pas))
    return courbe.getSpacedPoints(n).slice(0, ferme ? n : n + 1).map((p) => ({ x: p.x, z: p.z }))
}

export class Autopilote
{
    constructor()
    {
        this.game = Game.getInstance()
        this.actif = false
        this.chemin = null
        try
        {
            this.permis = localStorage.getItem('yaniPiloteAuto') !== '0'
        }
        catch(e)
        {
            this.permis = true
        }

        this.setGraphe()
        this.setDom()
        this.setLidar()
        this.setCarte()

        this.game.ticker.events.on('tick', () => this.apresPhysique(), 6)

        // une touche de conduite, même brève, rend la main
        for(const nom of [ 'forward', 'backward', 'left', 'right', 'brake', 'boost', 'drift' ])
            this.game.inputs.events.on(nom, (action) =>
            {
                if(action.active && this.actif)
                    this.arreter(t({ fr: 'Tu reprends le volant', en: 'You have the wheel' }), 'joueur')
            })

        // R (revenir sur la route) et G (rappel au paddock) : arrêt immédiat, avant même le fondu (bug 16 de
        // l'audit : la voiture repartait seule vers l'ancien chemin depuis le point de réapparition)
        for(const nom of [ 'respawn', 'paddock' ])
            this.game.inputs.events.on(nom, (action) =>
            {
                if(action.active && this.actif)
                    this.arreter(t({ fr: 'Pilote auto arrêté', en: 'Autopilot stopped' }), 'joueur')
            })
    }

    /**
     * Toute transition en fondu arrête le pilote : « Revenir » du menu, rappel au paddock, téléportation de la
     * carte, retour du large, entrée dans une salle. L'overlay est créé après le pilote (Game.js) : on se
     * branche sur son show() à la première image.
     */
    brancherFondu()
    {
        const overlay = this.game.overlay
        if(this.fonduBranche || !overlay)
            return
        this.fonduBranche = true
        const montrer = overlay.show.bind(overlay)
        overlay.show = (...args) =>
        {
            this.arreter(null, 'fondu')
            return montrer(...args)
        }
    }

    // ------------------------------------------------------------------ graphe des routes

    setGraphe()
    {
        const noeuds = this.noeuds = []
        const lier = (a, b) =>
        {
            if(a === b || noeuds[a].voisins.some((v) => v.i === b))
                return
            const cout = Math.hypot(noeuds[a].x - noeuds[b].x, noeuds[a].z - noeuds[b].z)
            noeuds[a].voisins.push({ i: b, cout })
            noeuds[b].voisins.push({ i: a, cout })
        }
        const ajouter = (x, z, route) =>
        {
            noeuds.push({ x, z, route, voisins: [] })
            return noeuds.length - 1
        }

        // routes
        for(const route of layout.roads ?? [])
        {
            const points = catmull(route.pts, !!route.closed, PAS)
            let precedent = null
            let premier = null
            for(const p of points)
            {
                const i = ajouter(p.x, p.z, route.id)
                if(precedent !== null)
                    lier(precedent, i)
                else
                    premier = i
                precedent = i
            }
            if(route.closed && premier !== null)
                lier(precedent, premier)
        }

        // le circuit automobile (genere.json, boucle fermée) : le bout d'acces-circuit le touche, il mène au
        // départ du circuit et au bowling
        const circuit = genere.circuit?.pts
        if(circuit?.length > 10)
        {
            let precedent = null
            let premier = null
            for(let k = 0; k < circuit.length; k += 3)
            {
                const i = ajouter(circuit[k][0], circuit[k][1], 'circuit')
                if(precedent !== null)
                    lier(precedent, i)
                else
                    premier = i
                precedent = i
            }
            lier(precedent, premier)
        }
        // la voie des stands, ouverte : ses deux bouts rejoignent le circuit (carrefours plus bas)
        const stands = genere.circuit?.stands?.pts
        if(stands?.length > 4)
        {
            let precedent = null
            for(const p of catmull(stands, false, PAS))
            {
                const i = ajouter(p.x, p.z, 'stands')
                if(precedent !== null)
                    lier(precedent, i)
                precedent = i
            }
        }

        // Car-Foot : de chaque entrée, une allée droite jusqu'au chemin vers-carfoot, et une allée intérieure
        // qui relie les deux entrées (pour ressortir d'où que l'on soit dans le stade)
        const cf = layout.carfoot
        if(cf?.entrees?.length)
        {
            const xMur = cf.x + cf.demiX
            const xIn = xMur - 7
            let precedentInterieur = null
            for(const [ k, e ] of cf.entrees.entries())
            {
                let precedent = null
                for(let x = xIn; x <= xMur + 1.81; x += (xMur + 1.8 - xIn) / 4)
                {
                    const i = ajouter(x, e.z, `carfoot-entree-${k}`)
                    if(precedent !== null)
                        lier(precedent, i)
                    else
                    {
                        if(precedentInterieur !== null)
                        {
                            // allée intérieure, nœuds tous les 4 m environ
                            const a = noeuds[precedentInterieur]
                            const n = Math.max(1, Math.round(Math.abs(e.z - a.z) / 4))
                            let p = precedentInterieur
                            for(let j = 1; j < n; j++)
                            {
                                const q = ajouter(xIn, a.z + (e.z - a.z) * j / n, 'carfoot-interieur')
                                lier(p, q)
                                p = q
                            }
                            lier(p, i)
                        }
                        precedentInterieur = i
                    }
                    precedent = i
                }
            }
        }

        // carrefours : deux routes qui se touchent
        for(let a = 0; a < noeuds.length; a++)
            for(let b = a + 1; b < noeuds.length; b++)
                if(noeuds[a].route !== noeuds[b].route && Math.hypot(noeuds[a].x - noeuds[b].x, noeuds[a].z - noeuds[b].z) < 4)
                    lier(a, b)

        // la place centrale se traverse en tous sens : une grille de 4 m, reliée aux routes qui la bordent
        const place = layout.place
        if(place)
        {
            const nbRoutes = noeuds.length
            const grille = new Map()
            const pas = 4
            const nx = Math.floor(place.demiX * 2 / pas)
            const nz = Math.floor(place.demiZ * 2 / pas)
            for(let ix = 0; ix <= nx; ix++)
                for(let iz = 0; iz <= nz; iz++)
                {
                    const x = place.x - place.demiX + ix * (place.demiX * 2 / nx)
                    const z = place.z - place.demiZ + iz * (place.demiZ * 2 / nz)
                    grille.set(`${ix},${iz}`, ajouter(x, z, 'place'))
                }
            for(const [ cle, i ] of grille)
            {
                const [ ix, iz ] = cle.split(',').map(Number)
                for(const [ dx, dz ] of [ [ 1, 0 ], [ 0, 1 ], [ 1, 1 ], [ 1, -1 ] ])
                {
                    const j = grille.get(`${ix + dx},${iz + dz}`)
                    if(j !== undefined)
                        lier(i, j)
                }
                for(let r = 0; r < nbRoutes; r++)
                    if(Math.hypot(noeuds[i].x - noeuds[r].x, noeuds[i].z - noeuds[r].z) < 5)
                        lier(i, r)
            }
        }
    }

    /**
     * La place est garnie (kiosque, charrette, lampadaires, jardinières : blender/place.py) : au premier départ,
     * quand les collisions du décor existent, on retire de la grille les liaisons qu'un obstacle fixe coupe
     * (cinq rayons Rapier à hauteur de capot, du milieu à 1,5 m de chaque côté, espacés de 0,75 m pour ne pas laisser passer
     * un lampadaire entre deux rayons : la voiture coupe un peu les virages).
     */
    degagerPlace()
    {
        if(this.placeDegagee)
            return
        const g = this.game
        const RAPIER = g.RAPIER
        if(!RAPIER || !g.physics?.world)
            return
        this.placeDegagee = true
        // la place est plate : hauteurs absolues, au milieu et à 1,5 m de chaque côté
        const coupe = (a, b) => !this.ligneLibre(a, b, [ 0, - 0.75, 0.75, - 1.5, 1.5 ], [ 0.45, 1.1 ], false)
        let retirees = 0
        for(const n of this.noeuds)
        {
            if(n.route !== 'place')
                continue
            for(const voisin of [ ...n.voisins ])
            {
                const m = this.noeuds[voisin.i]
                if(coupe(n, m))
                {
                    n.voisins = n.voisins.filter((w) => w !== voisin)
                    m.voisins = m.voisins.filter((w) => this.noeuds[w.i] !== n)
                    retirees++
                }
            }
        }
        this.liaisonsRetirees = retirees
    }

    /**
     * true si rien de fixe (décor, culée, barrière en dur) ne coupe le trajet de a vers b : des rayons Rapier
     * horizontaux, décalés sur les côtés de `decalages` mètres, à chacune des hauteurs `hauteurs` (y absolus).
     * Le relief (heightfield) et les objets qu'on renverse ne comptent pas.
     */
    ligneLibre(a, b, decalages = [ 0, - 0.55, 0.55, - 1.1, 1.1 ], hauteurs = null, lourds = true)
    {
        const g = this.game
        const RAPIER = g.RAPIER
        if(!RAPIER || !g.physics?.world)
            return true
        const dx = b.x - a.x
        const dz = (b.z ?? b.y) - (a.z ?? a.y)
        const longueur = Math.hypot(dx, dz)
        if(longueur < 0.3)
            return true
        const ux = dx / longueur
        const uz = dz / longueur
        const corps = g.physicalVehicle.chassis.physical.body
        // le décor fixe, et les corps lourds (voitures garées : 5 kg dans Rapier, les cônes 0,1)
        const fixe = (collider) =>
        {
            const corpsTouche = collider.parent()
            if(!corpsTouche || collider.shapeType() === RAPIER.ShapeType.HeightField)
                return false
            return corpsTouche.isFixed() || (lourds && corpsTouche.isDynamic() && corpsTouche.isEnabled() && corpsTouche.mass() >= 1)
        }
        // à 0,35 m et 0,9 m du sol (l'origine du châssis est à 1,09 m du sol) : les murets bas comptent
        const ys = hauteurs ?? [ g.physicalVehicle.position.y - 0.75, g.physicalVehicle.position.y - 0.2 ]
        for(const decalage of decalages)
        {
            const ox = a.x - uz * decalage
            const oz = (a.z ?? a.y) + ux * decalage
            for(const y of ys)
            {
                const rayon = new RAPIER.Ray({ x: ox, y, z: oz }, { x: ux, y: 0, z: uz })
                if(g.physics.world.castRay(rayon, longueur, true, RAPIER.QueryFilterFlags.EXCLUDE_SENSORS, g.physics.categories.object, undefined, corps, fixe))
                    return false
            }
        }
        return true
    }

    plusProche(x, z, cap = null, voir = false, exclure = null)
    {
        const scores = []
        for(let i = 0; i < this.noeuds.length; i++)
        {
            const n = this.noeuds[i]
            if(!n.voisins.length || exclure?.(n))
                continue
            let d = Math.hypot(n.x - x, n.z - z)
            // au départ, on préfère un nœud devant la voiture
            if(cap && d > 0.5)
            {
                const c = ((n.x - x) * cap.x + (n.z - z) * cap.z) / d
                d += (1 - c) * 3
            }
            scores.push([ d, i ])
        }
        if(!scores.length)
            return -1
        scores.sort((p, q) => p[0] - q[0])
        // au départ, le nœud doit se voir depuis la voiture : sinon elle fonce droit dans une barrière ou une culée
        // pour le rejoindre (Car-Foot : la barrière du stade d'athlétisme était entre la voiture et le chemin)
        // à l'arrivée aussi : le dernier bout, hors route, se fait tout droit depuis un nœud d'où l'on voit le lieu
        if(cap || voir)
            for(const [ , i ] of scores)
                if(Math.hypot(this.noeuds[i].x - x, this.noeuds[i].z - z) < 40 && this.ligneLibre({ x, z }, this.noeuds[i]))
                    return i
        return scores[0][1]
    }

    /** A* du nœud a au nœud b : liste d'indices, ou null */
    astar(a, b)
    {
        const N = this.noeuds
        const h = (i) => Math.hypot(N[i].x - N[b].x, N[i].z - N[b].z)
        const g = new Map([ [ a, 0 ] ])
        const venu = new Map()
        const ouverts = new Set([ a ])
        const f = new Map([ [ a, h(a) ] ])
        while(ouverts.size)
        {
            let courant = -1
            let meilleur = Infinity
            for(const i of ouverts)
                if(f.get(i) < meilleur)
                {
                    meilleur = f.get(i)
                    courant = i
                }
            if(courant === b)
            {
                const chemin = [ b ]
                while(venu.has(chemin[0]))
                    chemin.unshift(venu.get(chemin[0]))
                return chemin
            }
            ouverts.delete(courant)
            for(const v of N[courant].voisins)
            {
                if(this.interdits?.has(v.i) || this.liensInterdits?.has(courant < v.i ? `${courant}-${v.i}` : `${v.i}-${courant}`))
                    continue
                const essai = g.get(courant) + v.cout
                if(essai < (g.get(v.i) ?? Infinity))
                {
                    venu.set(v.i, courant)
                    g.set(v.i, essai)
                    f.set(v.i, essai + h(v.i))
                    ouverts.add(v.i)
                }
            }
        }
        return null
    }

    // ------------------------------------------------------------------ carte

    setCarte()
    {
        const modal = this.game.modals.items.get('map')
        if(!modal)
            return
        // une bascule sur la carte : en voiture, le clic sur un lieu conduit ou téléporte
        const bouton = this.bascule = document.createElement('button')
        bouton.type = 'button'
        bouton.className = 'yani-pilote-bascule'
        bouton.style.cssText = 'position: absolute; left: 50%; top: 14px; transform: translateX(-50%); z-index: 3; padding: 8px 16px; border: 2px solid #7cecff; border-radius: 999px; background: rgba(10, 22, 48, 0.86); color: #e8fbff; font: 700 14px/1.2 Nunito, system-ui, sans-serif; cursor: pointer; transition: background 0.15s ease-in;'
        bouton.addEventListener('click', (event) =>
        {
            event.stopPropagation()
            this.permis = !this.permis
            try
            {
                localStorage.setItem('yaniPiloteAuto', this.permis ? '1' : '0')
            }
            catch(e) {}
            this.majCarte()
        })
        const conteneur = modal.element.querySelector('.js-map-container')
        ;(conteneur?.parentElement ?? modal.element).append(bouton)
        modal.events.on('open', () => this.majCarte())
        // son texte vient à l'ouverture de la carte (majCarte) : vide, il reste caché
        bouton.hidden = true
    }

    majCarte()
    {
        if(!this.bascule)
            return
        // seul le Buggy IA conduit tout seul ; avec une autre voiture, à pied ou en patins, le clic téléporte
        const buggy = this.disponible()
        this.bascule.hidden = !buggy
        this.bascule.textContent = this.permis
            ? t({ fr: 'Pilote auto : le buggy t\'y conduit', en: 'Autopilot: the buggy drives you there' })
            : t({ fr: 'Pilote auto coupé : téléportation', en: 'Autopilot off: teleport' })
        this.bascule.setAttribute('aria-pressed', String(this.permis))
        const consigne = this.game.modals.items.get('map')?.element.querySelector('.consigne')
        if(consigne)
            consigne.textContent = buggy && this.permis
                ? t({ fr: 'Choisis un lieu : le buggy t\'y emmène par la route', en: 'Pick a place: the buggy takes you there by road' })
                : t({ fr: 'Choisis un lieu : tu y es téléporté', en: 'Pick a place: you\'ll be teleported there' })
    }

    /** le pilote auto n'existe qu'au volant du Buggy IA */
    disponible()
    {
        const g = this.game
        return !g.pieton?.actif && !g.salle?.batiment && g.player.state === Player.STATE_DEFAULT && g.garage?.active?.id === 'buggy'
    }

    /** appelé par la carte (Map.js) : true si le buggy part en pilote automatique */
    versLieu(nomRespawn, nom)
    {
        if(!this.permis || !this.disponible())
            return false
        const respawn = this.game.respawns.getByName(nomRespawn)
        if(!respawn)
            return false
        // la place : devant les pages du livre du CV, pas au point de départ (sur la route, le livre au loin)
        const cv = nomRespawn === 'landing' ? this.game.map?.arrivees?.cible('landing') : null
        const parti = cv
            ? this.partir(cv.x + cv.dx * 5, cv.z + cv.dz * 5, nom)
            : this.partir(respawn.position.x, respawn.position.z, nom)
        if(parti)
            this.nomRespawn = nomRespawn
        return parti
    }

    /**
     * Téléportation depuis la carte (toute voiture sauf le buggy en pilote auto, à pied, en patins) : un fondu
     * court, puis la voiture posée sur le sol au point de réapparition, roues en bas, tournée vers le lieu.
     */
    teleporter(nomRespawn, apres = null)
    {
        const g = this.game
        const respawn = g.respawns.getByName(nomRespawn)
        if(!respawn)
            return false
        this.arreter(null, 'fondu')
        g.overlay.show(() =>
        {
            const pose = this.poseArrivee(nomRespawn, respawn)
            g.physicalVehicle.moveTo(pose.position, pose.rotation)
            g.pieton?.teleporter(pose.position, pose.rotation)
            g.player.state = Player.STATE_DEFAULT
            if(apres)
                apres()
            g.overlay.hide()
        })
        return true
    }

    poseArrivee(nomRespawn, respawn)
    {
        const g = this.game
        const x = respawn.position.x
        const z = respawn.position.z
        // tournée vers le bâtiment quand il est tout près ; sinon le cap prévu par placements.py
        let rotation = respawn.rotation
        const centre = g.world.batiments?.items.get(nomRespawn)?.centre
        if(centre && Math.hypot(centre.x - x, centre.z - z) < 40)
            rotation = Math.atan2(- (centre.z - z), centre.x - x)
        // hauteur : le sol (relief, ponts, dalles, îlots) sous le point, plus la garde de la voiture
        let y = respawn.position.y
        let px = x
        let pz = z
        const RAPIER = g.RAPIER
        if(RAPIER && g.physics?.world)
        {
            const corps = g.physicalVehicle.chassis.physical.body
            const fixe = (collider) => !!collider.parent()?.isFixed()
            const sol = (sx, sz) =>
            {
                const touche = g.physics.world.castRay(new RAPIER.Ray({ x: sx, y: 60, z: sz }, { x: 0, y: - 1, z: 0 }), 120, true, RAPIER.QueryFilterFlags.EXCLUDE_SENSORS, g.physics.categories.object, undefined, corps, fixe)
                return touche ? 60 - touche.timeOfImpact : null
            }
            // sous les quatre roues : la voiture se posait sur 3 roues aux Écrits (son pare-chocs sur un cône du
            // slalom) et, à « Place et CV », sur le toit du 4×4 garé. Si le sol est inégal ou la place occupée
            // (voiture garée, objet renversable, banc, mur), on cherche tout près une place plate et libre, au même cap.
            const fx = Math.cos(rotation), fz = - Math.sin(rotation)
            const boite = new RAPIER.Cuboid(1.5, 0.6, 1.0)
            const cap = { x: 0, y: Math.sin(rotation / 2), z: 0, w: Math.cos(rotation / 2) }
            const libre = (cx, cy, cz) =>
            {
                let occupe = false
                // de 0,3 m à 1,5 m au-dessus du sol : ni le relief ni les dalles ne comptent
                g.physics.world.intersectionsWithShape({ x: cx, y: cy + 0.9, z: cz }, cap, boite, (c) =>
                {
                    occupe = c.shapeType() !== RAPIER.ShapeType.HeightField
                    return !occupe
                }, RAPIER.QueryFilterFlags.EXCLUDE_SENSORS, undefined, undefined, corps)
                return !occupe
            }
            const roues = (cx, cz) =>
            {
                const h = []
                for(const [ a, b ] of [ [ 0, 0 ], [ 0.9, 0.75 ], [ 0.9, - 0.75 ], [ - 0.9, 0.75 ], [ - 0.9, - 0.75 ] ])
                {
                    const hy = sol(cx + fx * a - fz * b, cz + fz * a + fx * b)
                    // rien dessous, ou un auvent, un toit, un mur : pas une place pour une voiture
                    if(hy === null || (h.length && Math.abs(hy - h[0]) > 0.9))
                        return null
                    h.push(hy)
                }
                if(!libre(cx, Math.max(...h), cz))
                    return null
                return { ecart: Math.max(...h) - Math.min(...h), haut: Math.max(...h) }
            }
            let meilleur = roues(x, z)
            if(!meilleur || meilleur.ecart > 0.08)
                for(const r of [ 0.75, 1.5, 2.5, 3.5, 4.5 ])
                {
                    // la plus proche d'abord : on s'arrête au premier anneau qui donne une place plate
                    if(meilleur && meilleur.ecart <= 0.08)
                        break
                    for(let k = 0; k < 8; k++)
                    {
                        const cx = x + Math.cos(k * Math.PI / 4) * r
                        const cz = z + Math.sin(k * Math.PI / 4) * r
                        const essai = roues(cx, cz)
                        if(essai && (!meilleur || essai.ecart < meilleur.ecart - 0.04))
                        {
                            meilleur = essai
                            px = cx
                            pz = cz
                        }
                    }
                }
            if(meilleur)
                y = meilleur.haut + 1.0
            else
            {
                const centre = sol(x, z)
                if(centre !== null)
                    y = centre + 1.0
            }
        }
        return { position: new THREE.Vector3(px, y, pz), rotation }
    }

    /**
     * discret (la visite express, Visite.js) : ni bandeau ni message ; la visite affiche les siens et lit
     * this.raison quand le pilote s'arrête ('arrive', 'joueur', 'bloque', 'fondu', 'saut', 'indispo').
     */
    partir(x, z, nom = '', { discret = false } = {})
    {
        if(!this.planifier(x, z))
            return false
        this.discret = discret
        this.raison = null
        this.dest = { x, z }
        this.dernierePos = null
        this.nomRespawn = null
        this.volantLisse = 0
        this.approche = false
        this.nom = nom
        this.actif = true
        this.bloque = { essais: 0, marcheArriere: 0, record: - Infinity, depuis: this.game.ticker.elapsed, replanifier: false }
        this.demiTour = { teste: false, jusqua: 0 }
        if(!discret)
            this.annonce(t({ fr: `Pilote auto vers ${nom} · une commande pour reprendre la main`, en: `Autopilot to ${nom} · any control to take over` }))
        return true
    }

    /**
     * Pour la visite express : le point du chemin vers (x, z) situé `reste` mètres avant la fin, avec le cap de
     * la route à cet endroit ({ x, z, dx, dz }). null si le trajet est court (moins de `reste` + `marge` m) ou
     * impossible. Ne lance rien : le chemin calculé est oublié.
     */
    pointAvant(x, z, reste, marge = 15)
    {
        if(this.actif || !this.planifier(x, z))
            return null
        const chemin = this.chemin
        const abscisses = this.abscisses
        this.chemin = null
        const total = abscisses.at(-1)
        if(!(total > reste + marge))
            return null
        // le dernier bout peut couper à travers champs (jusqu'à 40 m, lieu hors route : la pêche) : le point
        // reste sur la route, avant ce dernier bout
        const finRoute = chemin.length > 2 && chemin.at(-1).distanceTo(chemin.at(-2)) > 6 ? abscisses.at(-2) : total
        const point = (d) =>
        {
            const cible = Math.min(total - d, finRoute)
            let i = 0
            while(i < chemin.length - 2 && abscisses[i + 1] < cible)
                i++
            const a = chemin[i]
            const b = chemin[i + 1]
            const l = a.distanceTo(b) || 1
            const k = Math.max(0, Math.min(1, (cible - abscisses[i]) / l))
            return { x: a.x + (b.x - a.x) * k, z: a.y + (b.y - a.y) * k, dx: (b.x - a.x) / l, dz: (b.y - a.y) / l, total, reste: total - cible }
        }
        // de ce point, le chemin recalculé doit rester court : sinon on recule le point le long de la route
        // (de l'autre côté de l'étang, le pilote faisait le tour par la place)
        let premier = null
        for(const d of [ reste, reste + 10, reste + 22, reste + 36 ])
        {
            if(d > total - 5)
                break
            const p = point(d)
            premier ??= p
            if(this.planifier(x, z, { x: p.x, z: p.z, cap: { x: p.dx, z: p.dz } }))
            {
                p.trajet = this.abscisses.at(-1)
                this.chemin = null
                if(p.trajet < p.reste * 1.5 + 8)
                    return p
            }
        }
        this.chemin = null
        return premier
    }

    /**
     * calcule le chemin de la voiture jusqu'à (x, z) ; false s'il n'y en a pas. `depart` ({ x, z, cap: { x, z } }) :
     * un autre point de départ que la voiture (essai de la visite express)
     */
    planifier(x, z, depart = null)
    {
        const vehicule = this.game.physicalVehicle
        const v = depart ? { position: { x: depart.x, z: depart.z }, forward: depart.cap } : vehicule
        const cap = { x: v.forward.x, z: v.forward.z }
        const n = Math.hypot(cap.x, cap.z) || 1
        cap.x /= n
        cap.z /= n
        this.degagerPlace()
        // les voitures garées (au paddock, ou là où on les a laissées) bouchent les nœuds à moins de 3 m d'elles :
        // une voiture qui passe sur un tel nœud frôle leur capot (le paddock est à 2,85 m d'une rangée de la grille)
        const garees = (this.game.garage?.fiches ?? [])
            .filter((f) => f !== this.game.garage.active && f.objet?.physical.body.isEnabled())
            .map((f) => f.objet.physical.body.translation())
        const presGaree = (n) => garees.some((p) => Math.hypot(n.x - p.x, n.z - p.z) < 3)
        let a = this.plusProche(v.position.x, v.position.z, cap)
        this.interdits = new Set()
        this.noeuds.forEach((n, i) =>
        {
            if(presGaree(n))
                this.interdits.add(i)
        })
        // et les liaisons qui passent contre elles : au paddock, la diagonale de la grille de la place passait
        // entre deux voitures garées (2,75 m d'axe à axe) et le pilote reculait trois fois avant de s'en sortir
        this.liensInterdits = new Set()
        if(garees.length)
            this.noeuds.forEach((n, i) =>
            {
                const p = garees.find((q) => Math.hypot(n.x - q.x, n.z - q.z) < 7)
                if(!p)
                    return
                // à hauteur de la voiture garée (la voiture conduite peut être ailleurs, en haut d'une butte)
                const hauteurs = [ p.y - 0.75, p.y - 0.2 ]
                for(const voisin of n.voisins)
                {
                    const cle = i < voisin.i ? `${i}-${voisin.i}` : `${voisin.i}-${i}`
                    if(!this.liensInterdits.has(cle) && !this.ligneLibre(n, this.noeuds[voisin.i], [ 0, - 0.8, 0.8, - 1.25, 1.25 ], hauteurs))
                        this.liensInterdits.add(cle)
                }
            })
        // le nœud d'arrivée : parmi ceux qu'on atteint sans frôler une voiture garée (la pêche ne se voyait que
        // d'un nœud derrière le paddock, relié par la seule place 1 : le pilote passait à travers le 4×4)
        const atteindre = (depart) =>
        {
            const atteints = new Set([ depart ])
            const file = [ depart ]
            while(file.length)
            {
                const i = file.pop()
                for(const voisin of this.noeuds[i].voisins)
                {
                    const j = voisin.i
                    const cle = i < j ? `${i}-${j}` : `${j}-${i}`
                    if(!atteints.has(j) && !this.interdits.has(j) && !this.liensInterdits.has(cle))
                    {
                        atteints.add(j)
                        file.push(j)
                    }
                }
            }
            return atteints
        }
        const indexDe = new Map(this.noeuds.map((n, i) => [ n, i ]))
        const versLieu = (i) => i < 0 ? Infinity : Math.hypot(this.noeuds[i].x - x, this.noeuds[i].z - z)
        const arrivee = (atteints) => this.plusProche(x, z, null, true, (n) => !atteints.has(indexDe.get(n)))
        let atteints = atteindre(a)
        let b = arrivee(atteints)
        // sprint 6 : le nœud de départ peut être un cul-de-sac dont la seule liaison frôle une voiture garée.
        // Depuis le ponton de pêche, c'était le coin de la place derrière le 4×4 : le chemin vers l'arcade
        // tenait en un seul point et la voiture restait sur place. On prend alors un autre nœud visible depuis
        // la voiture, d'où l'on rejoint le lieu sans frôler les voitures garées.
        const libre = this.plusProche(x, z, null, true)
        if(versLieu(b) > versLieu(libre) + 10)
        {
            const pos = v.position
            const candidats = this.noeuds
                .map((n, i) => [ Math.hypot(n.x - pos.x, n.z - pos.z), i ])
                .filter(([ d, i ]) => d < 40 && i !== a && !this.interdits.has(i) && this.noeuds[i].voisins.length)
                .sort((p, q) => p[0] - q[0])
            let essais = 0
            for(const [ , i ] of candidats)
            {
                if(essais >= 12)
                    break
                if(!this.ligneLibre({ x: pos.x, z: pos.z }, this.noeuds[i]))
                    continue
                essais++
                const autres = atteindre(i)
                if(autres.size < 8)
                    continue
                const c = arrivee(autres)
                if(versLieu(c) <= versLieu(libre) + 10)
                {
                    a = i
                    atteints = autres
                    b = c
                    break
                }
            }
        }
        this.interdits.delete(a)
        if(b < 0)
            b = libre
        this.interdits.delete(b)
        let indices = this.astar(a, b)
        if(!indices && (this.interdits.size || this.liensInterdits.size))
        {
            // pas de chemin sans frôler une voiture garée : on passe quand même, le LiDAR la contourne
            this.interdits.clear()
            this.liensInterdits.clear()
            indices = this.astar(a, b)
        }
        if(!indices)
            return false
        const points = indices.map((i) => new THREE.Vector2(this.noeuds[i].x, this.noeuds[i].z))
        // le dernier bout, hors route (lieu un peu à l'écart) : tout droit s'il est court
        if(Math.hypot(points.at(-1).x - x, points.at(-1).y - z) < 40)
            points.push(new THREE.Vector2(x, z))
        // on saute les premiers points derrière la voiture, mais seulement les proches, et seulement si le
        // point suivant se voit : sinon la voiture coupait tout droit à travers ce qui sépare de la route
        // (au Car-Foot, elle allait se coller à la barrière du stade d'athlétisme, une fois sur deux selon son cap)
        const pos = { x: v.position.x, z: v.position.z }
        while(points.length > 2)
        {
            const p = points[0]
            const dx = p.x - pos.x
            const dz = p.y - pos.z
            const d = Math.hypot(dx, dz)
            const derriere = dx * cap.x + dz * cap.z < 0
            if((d < 2 || (derriere && d < 7)) && this.ligneLibre(pos, points[1]))
                points.shift()
            else
                break
        }
        // le chemin repart aussitôt en arrière (nœud de départ choisi devant, le suivant derrière) : on laisse le
        // premier, la manœuvre de départ fait le demi-tour sur place (au paddock, vers la pêche, derrière les voitures)
        const devant = (p) => (p.x - pos.x) * cap.x + (p.y - pos.z) * cap.z
        if(points.length > 2 && devant(points[0]) > 0 && devant(points[0]) < 5 && devant(points[1]) < 0)
            points.shift()
        // garée entre deux voitures (paddock) : on sort tout droit de la place avant de tourner, sinon l'arrière
        // balaie la voisine au premier virage
        const f = cap
        const voisine = garees.some((p) => Math.hypot(p.x - pos.x, p.z - pos.z) < 3.6)
        if(voisine && devant(points[0]) > 0 && this.ligneLibre(pos, { x: pos.x + f.x * 4.5, z: pos.z + f.z * 4.5 }, [ 0, - 0.85, 0.85 ]))
        {
            const sortie = new THREE.Vector2(pos.x + f.x * 4.5, pos.z + f.z * 4.5)
            if(points.length && sortie.distanceTo(points[0]) > 1)
                points.unshift(new THREE.Vector2(pos.x + f.x * 2.5, pos.z + f.z * 2.5), sortie)
        }
        this.chemin = points
        this.progres = 0
        // abscisse (mètres) du début de chaque segment : sert à mesurer l'avancée
        this.abscisses = [ 0 ]
        for(let i = 1; i < points.length; i++)
            this.abscisses.push(this.abscisses[i - 1] + points[i].distanceTo(points[i - 1]))
        return true
    }

    arreter(message = null, raison = 'autre')
    {
        if(!this.actif)
            return
        this.actif = false
        this.raison = raison
        this.chemin = null
        this.dernierePos = null
        this.annonce(null)
        if(message && !this.discret)
            this.game.pieton?.montrerIndice?.(message, 2.5)
    }

    // ------------------------------------------------------------------ conduite (appelée par Conduite.avantPhysique)

    avantPhysique()
    {
        if(!this.actif)
            return
        const g = this.game
        const joueur = g.player
        const v = g.physicalVehicle

        if(!this.disponible())
        {
            this.arreter(null, 'indispo')
            return
        }
        // la voiture a été déplacée d'un coup (moveTo, quel qu'en soit l'auteur) : le chemin ne vaut plus rien
        const p = v.position
        const saut = this.dernierePos ? Math.hypot(p.x - this.dernierePos.x, p.z - this.dernierePos.z) : 0
        this.dernierePos = { x: p.x, z: p.z }
        if(saut > 4)
        {
            this.arreter(null, 'saut')
            return
        }
        // le joueur touche une commande : il reprend la main
        const tactile = g.inputs.tactile
        if(joueur.accelerating !== 0 || joueur.steering !== 0 || joueur.braking || joueur.boosting || g.inputs.actions.get('drift')?.active || tactile?.actif)
        {
            this.arreter(t({ fr: 'Tu reprends le volant', en: 'You have the wheel' }), 'joueur')
            return
        }

        const pos = v.position
        const chemin = this.chemin
        const fin = chemin.at(-1)
        const resteFin = Math.hypot(fin.x - pos.x, fin.y - pos.z)
        const vitesse = v.xzSpeed ?? 0

        // arrivée : la vitesse est déjà presque nulle (profil de freinage plus bas), on finit de s'arrêter
        if(resteFin < ARRIVEE)
        {
            joueur.braking = 1
            joueur.steering = this.volantLisse = (this.volantLisse ?? 0) * 0.8
            if(vitesse < 0.4)
                this.arreter(t({ fr: `Arrivé : ${this.nom}`, en: `Arrived: ${this.nom}` }), 'arrive')
            return
        }

        // le décor d'un lieu (ses murs) ne se charge qu'à l'approche : à 45 m, on recalcule la fin du trajet
        // avec ses collisions (au bowling, le dernier bout passait à travers le mur du bâtiment des stands)
        if(!this.approche && Math.hypot(this.dest.x - pos.x, this.dest.z - pos.z) < 45)
        {
            this.approche = true
            if(this.planifier(this.dest.x, this.dest.z))
            {
                this.bloque.record = - Infinity
                this.bloque.depuis = g.ticker.elapsed
                return
            }
        }

        // avancer sur le chemin : le segment le plus proche, puis un point visé devant
        let meilleur = this.progres
        let dMin = Infinity
        for(let i = this.progres; i < Math.min(chemin.length - 1, this.progres + 6); i++)
        {
            const d = this.distanceSegment(pos.x, pos.z, chemin[i], chemin[i + 1])
            if(d < dMin)
            {
                dMin = d
                meilleur = i
            }
        }
        this.progres = meilleur

        // coincé : petite marche arrière, puis on recalcule le chemin d'où l'on est ; au bout de quatre fois, on rend la main
        const b = this.bloque
        const maintenant = g.ticker.elapsed

        // départ à contresens (garée face à un bâtiment, au paddock, après une téléportation) : demi-tour en
        // plusieurs coups avant de suivre le chemin. Avant, la voiture tournait en grand en marche avant et
        // accrochait les lanternes et le chêne devant le musée.
        if(this.manoeuvreDepart(pos, v, maintenant))
            return
        if(maintenant < b.marcheArriere)
        {
            joueur.accelerating = - 0.8
            joueur.steering = b.volantArriere
            return
        }
        if(b.replanifier)
        {
            b.replanifier = false
            if(!this.planifier(this.dest.x, this.dest.z))
            {
                this.arreter(t({ fr: 'Le pilote auto est bloqué : à toi de jouer', en: 'The autopilot is stuck: your turn' }), 'bloque')
                return
            }
            b.record = - Infinity
            b.depuis = maintenant
            return
        }
        // l'avancée se mesure le long du chemin : à l'arrêt, ou en frottant contre un obstacle sans progresser
        // (la voiture glissait le long d'une barrière à 0,5 m/s, sous le seuil de vitesse d'avant), c'est un blocage
        const avancee = this.abscisses[this.progres] + this.projection(pos.x, pos.z, chemin[this.progres], chemin[this.progres + 1])
        if(avancee > b.record + 1)
        {
            b.record = avancee
            b.depuis = maintenant
        }
        else if(maintenant - b.depuis > (vitesse < 0.5 ? 2.5 : 4.5))
        {
            b.essais++
            if(b.essais > 4)
            {
                // cinq dégagements ratés : plutôt que de laisser le joueur coincé, un fondu court jusqu'au lieu
                const nom = this.nom
                const respawn = this.nomRespawn
                const discret = this.discret
                this.arreter(null, 'bloque')
                // la visite express pose elle-même la voiture au lieu
                if(discret)
                    return
                if(respawn)
                {
                    this.teleporter(respawn)
                    g.pieton?.montrerIndice?.(t({ fr: `Route bouchée : te voilà à ${nom}`, en: `Road blocked: here you are at ${nom}` }), 2.5)
                }
                else
                    g.pieton?.montrerIndice?.(t({ fr: 'Le pilote auto est bloqué : à toi de jouer', en: 'The autopilot is stuck: your turn' }), 2.5)
                return
            }
            // on recule en braquant à l'opposé de la route visée : le nez revient vers elle
            const visee = this.pointDevant(pos.x, pos.z, 5)
            const f = v.forward
            const angle = Math.atan2(f.x * (visee.y - pos.z) - f.z * (visee.x - pos.x), f.x * (visee.x - pos.x) + f.z * (visee.y - pos.z))
            b.volantArriere = Math.sign(angle) || 1
            b.marcheArriere = maintenant + 1.3
            b.replanifier = true
            b.depuis = maintenant
            return
        }

        // le point visé, devant sur le chemin ; s'il est caché par un obstacle fixe (un virage serré contre une
        // culée de pont), on vise plus près, jusqu'à le voir
        let avance = 4.5 + vitesse * 0.55
        let visee = this.pointDevant(pos.x, pos.z, avance)
        while(avance > 2.5 && !this.ligneLibre(pos, visee, [ 0, - 0.5, 0.5, - 1.05, 1.05 ]))
        {
            avance -= 1.5
            visee = this.pointDevant(pos.x, pos.z, avance)
        }

        // angle vers le point visé (positif = à droite)
        const f = v.forward
        const angleVers = (p) => Math.atan2(f.x * (p.y - pos.z) - f.z * (p.x - pos.x), f.x * (p.x - pos.x) + f.z * (p.y - pos.z))
        const angle = angleVers(visee)
        let volant = -angle / Math.max(0.2, v.steeringAmplitude)

        // LiDAR : un obstacle droit devant fait ralentir et passer du côté le plus libre ; les objets qu'on
        // renverse (cônes, barrières légères) ne font que ralentir un peu
        const lidar = this.lidar.mesure
        let prudence = 1
        if(lidar.devant < 6)
        {
            const dur = Math.max(0.2, (lidar.devantDur - 1.5) / 4.5)
            const leger = Math.max(0.65, (lidar.devant - 1.5) / 4.5)
            prudence = Math.min(1, dur, leger)
            volant += (lidar.gauche > lidar.droite ? 1 : -1) * (1 - prudence) * 0.9
        }

        // vitesse : celle qui passe le virage à venir sans dépasser ~4,5 m/s² d'accélération latérale
        // (courbure estimée sur l'angle du point du chemin à 11 m), et celle qui permet de s'arrêter au lieu
        // en décélérant doucement (~2,2 m/s²) : la voiture freine avant l'arrivée au lieu de piler dessus
        const dLoin = 11
        const angleLoin = Math.abs(angleVers(this.pointDevant(pos.x, pos.z, dLoin)))
        const courbure = Math.max(Math.abs(Math.sin(angle)) * 2 / avance, Math.sin(Math.min(angleLoin, 1.5)) * 2 / dLoin)
        const vVirage = Math.sqrt(4.5 / Math.max(courbure, 1e-3))
        const vArret = Math.sqrt(2 * 2.2 * Math.max(0, resteFin - ARRIVEE + 0.6))
        const cible = Math.max(1.2, Math.min(VITESSE_MAX, vVirage, vArret) * prudence)

        // le volant suit la consigne sans à-coups : pas de zigzag sur les lignes droites
        const dt = Math.min(0.05, g.ticker.delta || 0.016)
        const consigne = Math.max(-1, Math.min(1, volant))
        this.volantLisse = (this.volantLisse ?? consigne) + (consigne - (this.volantLisse ?? consigne)) * Math.min(1, dt * 9)
        joueur.steering = this.volantLisse
        if(vitesse < cible)
            joueur.accelerating = vitesse < cible - 1.5 ? 1 : 0.6
        else if(vitesse > cible + 0.8)
            joueur.braking = Math.min(1, 0.3 + (vitesse - cible) * 0.25)
    }

    /**
     * Départ à contresens : la route est derrière (plus de 100°). Demi-tour en plusieurs coups, comme on le
     * ferait : en avant, braqué vers la route, tant qu'il y a de la place devant et de ce côté ; puis en arrière,
     * braqué de l'autre côté, tant qu'il y a de la place derrière ; au plus cinq coups. On commence par où il y a
     * la place (au musée, la façade est devant : on recule d'abord ; au paddock, les voitures garées sont à côté).
     * true tant que la manœuvre tient les commandes.
     */
    manoeuvreDepart(pos, v, maintenant)
    {
        const d = this.demiTour
        if(!d)
            return false
        const f = v.forward
        const visee = this.pointDevant(pos.x, pos.z, 6)
        const angle = Math.atan2(f.x * (visee.y - pos.z) - f.z * (visee.x - pos.x), f.x * (visee.x - pos.x) + f.z * (visee.y - pos.z))
        const cote = Math.sign(angle) || 1
        // place libre dans le sens de marche (1 en avant, -1 en arrière), tout droit et en biais du côté où
        // part le nez (en avant) ou l'arrière (en arrière, braqué à l'opposé) ; à droite de f : (-f.z, f.x)
        const place = (sens, m) =>
        {
            const biais = sens > 0 ? cote : - cote
            const droit = { x: pos.x + f.x * sens * m, z: pos.z + f.z * sens * m }
            const travers = { x: pos.x + f.x * sens * m * 0.75 - f.z * biais * m * 0.6, z: pos.z + f.z * sens * m * 0.75 + f.x * biais * m * 0.6 }
            return this.ligneLibre(pos, droit, [ 0, - 0.85, 0.85 ]) && this.ligneLibre(pos, travers, [ 0, - 0.85, 0.85 ])
        }
        const finir = () =>
        {
            this.demiTour = null
            this.bloque.record = - Infinity
            this.bloque.depuis = maintenant
            this.volantLisse = 0
            return false
        }
        if(!d.teste)
        {
            d.teste = true
            if(Math.abs(angle) < 1.75)
            {
                this.demiTour = null
                return false
            }
            const devant = place(1, 5)
            const derriere = place(- 1, 3.8)
            if(!devant && !derriere && !(Math.abs(angle) > 2.5 && this.ligneLibre(pos, { x: pos.x - f.x * 5, z: pos.z - f.z * 5 }, [ 0, - 0.85, 0.85 ])))
            {
                this.demiTour = null
                return false
            }
            // la cible presque pile derrière (paddock → pêche) : on recule d'abord, si on peut
            // (tout droit seulement : on sort de la place sans braquer, le virage se fait une fois dehors)
            const reculDroit = Math.abs(angle) > 2.5 && this.ligneLibre(pos, { x: pos.x - f.x * 5, z: pos.z - f.z * 5 }, [ 0, - 0.85, 0.85 ])
            d.sens = devant && !reculDroit ? 1 : - 1
            // garée contre une autre voiture : on sort de la place tout droit avant de braquer
            const garees = (this.game.garage?.fiches ?? [])
                .filter((fiche) => fiche !== this.game.garage.active && fiche.objet?.physical.body.isEnabled())
                .map((fiche) => fiche.objet.physical.body.translation())
            d.droitJusqua = (reculDroit && d.sens < 0) || garees.some((p) => Math.hypot(p.x - pos.x, p.z - pos.z) < 3.6) ? maintenant + 1.3 : 0
            d.depuis = maintenant
            d.coups = 1
            d.jusqua = maintenant + 14
        }
        if(Math.abs(angle) < 1.0 || maintenant > d.jusqua)
            return finir()
        // fin d'un coup : plus de place, ou assez longtemps ; on repart dans l'autre sens
        const bout = maintenant < d.droitJusqua
            ? !this.ligneLibre(pos, { x: pos.x + f.x * d.sens * 2.6, z: pos.z + f.z * d.sens * 2.6 }, [ 0, - 0.85, 0.85 ])
            : !place(d.sens, d.sens > 0 ? 2.9 : 3.0)
        if(bout || maintenant - d.depuis > (d.sens > 0 ? 3.2 : 2.6) + (d.droitJusqua > d.depuis ? 1.3 : 0))
        {
            if(d.coups >= 5)
                return finir()
            d.sens = - d.sens
            d.coups++
            d.depuis = maintenant
        }
        // en avant, on braque vers la cible ; en arrière, de l'autre côté : dans les deux cas le nez vient vers elle
        const joueur = this.game.player
        joueur.steering = maintenant < d.droitJusqua ? 0 : d.sens > 0 ? - cote : cote
        const vitesse = v.xzSpeed ?? 0
        joueur.accelerating = vitesse < 2.2 ? 0.8 * d.sens : 0
        return true
    }

    /** distance (m) de a à la projection de (x, z) sur le segment ab */
    projection(x, z, a, b)
    {
        if(!b)
            return 0
        const abx = b.x - a.x
        const abz = b.y - a.y
        const l = Math.hypot(abx, abz) || 1
        return Math.max(0, Math.min(l, ((x - a.x) * abx + (z - a.y) * abz) / l))
    }

    distanceSegment(x, z, a, b)
    {
        const abx = b.x - a.x
        const abz = b.y - a.y
        const l = abx * abx + abz * abz || 1
        const k = Math.max(0, Math.min(1, ((x - a.x) * abx + (z - a.y) * abz) / l))
        return Math.hypot(a.x + abx * k - x, a.y + abz * k - z)
    }

    /** point du chemin à `avance` mètres devant la projection de (x, z) */
    pointDevant(x, z, avance)
    {
        const chemin = this.chemin
        let i = this.progres
        const a = chemin[i]
        const b = chemin[i + 1] ?? a
        const abx = b.x - a.x
        const abz = b.y - a.y
        const l = Math.hypot(abx, abz) || 1
        let k = Math.max(0, Math.min(1, ((x - a.x) * abx + (z - a.y) * abz) / (l * l)))
        let reste = avance + k * l
        while(i < chemin.length - 1)
        {
            const s = Math.hypot(chemin[i + 1].x - chemin[i].x, chemin[i + 1].y - chemin[i].y)
            if(reste <= s)
                return new THREE.Vector2().lerpVectors(chemin[i], chemin[i + 1], s ? reste / s : 0)
            reste -= s
            i++
        }
        return chemin.at(-1).clone()
    }

    // ------------------------------------------------------------------ éventail LiDAR

    setLidar()
    {
        // sprint 4 : l'éventail lit la planche de balayage rendue dans Blender (static/yani/effets/lidar.webp,
        // blender/effets.py) : u = le rayon, v = la distance. Mélange normal, teinte sarcelle douce, sous le seuil
        // du bloom ; chaque impact porte une petite lueur (Effets.js, lidarImpacts). Avant : un éventail cyan
        // additif à 1,4 et des traits à 2.
        const N = 13
        const positions = new Float32Array(N * 2 * 3)
        const uvs = new Float32Array(N * 2 * 2)
        const indices = []
        for(let i = 0; i < N; i++)
        {
            // chaque rayon a son propre point de départ (sommet 2i) et son bout (2i + 1)
            uvs[i * 4] = i / (N - 1)
            uvs[i * 4 + 1] = 0
            uvs[i * 4 + 2] = i / (N - 1)
            uvs[i * 4 + 3] = 1
            if(i < N - 1)
                indices.push(i * 2, i * 2 + 1, i * 2 + 3, i * 2, i * 2 + 3, i * 2 + 2)
        }
        const geometrie = new THREE.BufferGeometry()
        geometrie.setAttribute('position', new THREE.BufferAttribute(positions, 3))
        geometrie.setAttribute('uv', new THREE.BufferAttribute(uvs, 2))
        geometrie.setIndex(indices)
        const opacite = uniform(0.5)
        const carte = this.game.effets?.textures.lidar
        const materiau = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide })
        // les points de mesure de la planche, plus un voile qui s'efface avec la distance (vu de loin et en biais,
        // la texture filtrée ne garde que la moyenne de ses points)
        const masque = carte ? texture(carte, uv()).r : float(0.3)
        const voile = uv().y.oneMinus().mul(0.22)
        materiau.outputNode = vec4(color('#9ed6d2'), masque.mul(0.8).add(voile).mul(opacite).mul(uv().y.oneMinus().mul(0.5).add(0.5)))
        materiau.fog = false
        const eventail = new THREE.Mesh(geometrie, materiau)
        eventail.frustumCulled = false
        eventail.visible = false
        eventail.renderOrder = 3

        this.game.scene.add(eventail)
        this.lidarImpacts = Array.from({ length: N }, () => Object.assign(new THREE.Vector3(), { taille: 0.4, force: 0 }))
        this.lidar = { N, eventail, opacite, mesure: { devant: Infinity, devantDur: Infinity, gauche: Infinity, droite: Infinity }, balayage: 0 }
    }

    apresPhysique()
    {
        this.brancherFondu()
        const L = this.lidar
        const montrer = this.actif
        L.eventail.visible = montrer
        if(!montrer)
        {
            L.mesure.devant = L.mesure.devantDur = L.mesure.gauche = L.mesure.droite = Infinity
            return
        }

        const g = this.game
        const v = g.physicalVehicle
        const buggy = g.garage?.active?.id === 'buggy'
        const portee = buggy ? 16 : 12
        const ouverture = buggy ? 0.85 : 0.7
        L.opacite.value = buggy ? 0.75 : 0.5
        L.balayage += g.ticker.delta * 3

        const RAPIER = g.RAPIER
        const corps = v.chassis.physical.body
        const cap = Math.atan2(v.forward.z, v.forward.x)
        const ox = v.position.x + v.forward.x * 1.3
        const oz = v.position.z + v.forward.z * 1.3
        // à 0,5 m du sol : le muret des stands (0,7 m) passait sous les rayons
        const oy = v.position.y - 0.6
        const pos = L.eventail.geometry.attributes.position
        const uvs = L.eventail.geometry.attributes.uv
        let devant = Infinity, devantDur = Infinity, gauche = Infinity, droite = Infinity
        for(let i = 0; i < L.N; i++)
        {
            const k = i / (L.N - 1) * 2 - 1
            // un léger balayage, comme un capteur qui tourne
            const a = cap + k * ouverture + Math.sin(L.balayage + i) * 0.02
            const dx = Math.cos(a)
            const dz = Math.sin(a)
            const rayon = new RAPIER.Ray({ x: ox, y: oy, z: oz }, { x: dx, y: 0, z: dz })
            const touche = g.physics.world.castRay(rayon, portee, true, RAPIER.QueryFilterFlags.EXCLUDE_SENSORS, g.physics.categories.object, undefined, corps)
            const d = touche ? touche.timeOfImpact : portee
            // le sol en pente compte comme libre
            const libre = touche && touche.collider.parent()?.isFixed() && touche.collider.shapeType?.() === RAPIER.ShapeType.HeightField ? portee : d
            // ce qu'on renverse : un corps dynamique léger (cônes, barrières, caisses pèsent 0,1 ou moins)
            const corpsTouche = touche?.collider.parent()
            const leger = corpsTouche?.isDynamic() && corpsTouche.mass() < 1
            if(Math.abs(k) < 0.3)
            {
                devant = Math.min(devant, libre)
                if(!leger)
                    devantDur = Math.min(devantDur, libre)
            }
            else if(k > 0)
                droite = Math.min(droite, libre)
            else
                gauche = Math.min(gauche, libre)
            const px = ox + dx * libre
            const pz = oz + dz * libre
            pos.setXYZ(i * 2, ox, oy - 0.05, oz)
            pos.setXYZ(i * 2 + 1, px, oy - 0.05, pz)
            // v du bout = part de la portée parcourue : les points de mesure gardent leur espacement
            uvs.setY(i * 2 + 1, libre / portee)
            // la lueur d'impact : nette sur un obstacle proche, rien au bout d'un rayon libre
            const imp = this.lidarImpacts[i]
            imp.set(px, oy, pz)
            imp.force = libre < portee - 0.05 ? 0.4 * (1 - libre / portee) + 0.12 : 0
            imp.taille = buggy ? 0.55 : 0.45
        }
        pos.needsUpdate = true
        uvs.needsUpdate = true
        // l'angle croît vers +z, c'est-à-dire vers la droite de la voiture : k > 0 à droite
        L.mesure.devant = devant
        L.mesure.devantDur = devantDur
        L.mesure.gauche = gauche
        L.mesure.droite = droite
    }

    // ------------------------------------------------------------------ bandeau

    setDom()
    {
        const el = this.bandeau = document.createElement('div')
        el.className = 'yani-autopilote'
        el.setAttribute('role', 'status')
        el.style.cssText = 'position: fixed; left: 50%; top: calc(env(safe-area-inset-top, 0px) + 18px); transform: translateX(-50%); z-index: 5; max-width: calc(100vw - 32px); padding: 9px 18px; border-radius: 999px; border: 2px solid #4fe6ff; background: rgba(8, 20, 44, 0.84); color: #e8fbff; font: 700 15px/1.3 Nunito, system-ui, sans-serif; text-align: center; pointer-events: none; opacity: 0; transition: opacity 0.2s ease-in;'
        document.body.append(el)
    }

    annonce(texte)
    {
        if(texte)
            this.bandeau.textContent = texte
        this.bandeau.style.opacity = texte ? '1' : '0'
    }
}
