import * as THREE from 'three/webgpu'
import { color, vec4, uniform } from 'three/tsl'
import { Game } from '../Game/Game.js'
import { Player } from '../Game/Player.js'
import layout from '../../blender/layout.json'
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
const ARRIVEE = 4.5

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
                    this.arreter(t({ fr: 'Tu reprends le volant', en: 'You have the wheel' }))
            })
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
     * (trois rayons Rapier à hauteur de capot, au milieu et à 1,5 m de chaque côté : la voiture coupe un peu les virages).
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
        const corps = g.physicalVehicle.chassis.physical.body
        const fixe = (collider) => collider.parent()?.isFixed() && collider.shapeType() !== RAPIER.ShapeType.HeightField
        const coupe = (a, b) =>
        {
            const dx = b.x - a.x
            const dz = b.z - a.z
            const longueur = Math.hypot(dx, dz)
            const ux = dx / longueur
            const uz = dz / longueur
            for(const decalage of [ 0, - 1.5, 1.5 ])
            {
                const ox = a.x - uz * decalage
                const oz = a.z + ux * decalage
                for(const y of [ 0.45, 1.1 ])
                {
                    const rayon = new RAPIER.Ray({ x: ox, y, z: oz }, { x: ux, y: 0, z: uz })
                    if(g.physics.world.castRay(rayon, longueur, true, RAPIER.QueryFilterFlags.EXCLUDE_SENSORS, undefined, undefined, corps, fixe))
                        return true
                }
            }
            return false
        }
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

    plusProche(x, z, cap = null)
    {
        let meilleur = -1
        let score = Infinity
        for(let i = 0; i < this.noeuds.length; i++)
        {
            const n = this.noeuds[i]
            if(!n.voisins.length)
                continue
            let d = Math.hypot(n.x - x, n.z - z)
            // au départ, on préfère un nœud devant la voiture
            if(cap && d > 0.5)
            {
                const c = ((n.x - x) * cap.x + (n.z - z) * cap.z) / d
                d += (1 - c) * 3
            }
            if(d < score)
            {
                score = d
                meilleur = i
            }
        }
        return meilleur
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
    }

    majCarte()
    {
        if(!this.bascule)
            return
        const enVoiture = this.disponible()
        this.bascule.hidden = !enVoiture
        this.bascule.textContent = this.permis
            ? t({ fr: 'Pilote auto : la voiture t\'y conduit', en: 'Autopilot: the car drives you there' })
            : t({ fr: 'Pilote auto coupé : téléportation', en: 'Autopilot off: teleport' })
        this.bascule.setAttribute('aria-pressed', String(this.permis))
        const consigne = this.game.modals.items.get('map')?.element.querySelector('.consigne')
        if(consigne && enVoiture && this.permis)
            consigne.textContent = t({ fr: 'Choisis un lieu : la voiture t\'y emmène par la route', en: 'Pick a place: the car takes you there by road' })
    }

    disponible()
    {
        const g = this.game
        return !g.pieton?.actif && !g.salle?.batiment && g.player.state === Player.STATE_DEFAULT
    }

    /** appelé par la carte (Map.js) : true si la voiture part en pilote automatique */
    versLieu(nomRespawn, nom)
    {
        if(!this.permis || !this.disponible())
            return false
        const respawn = this.game.respawns.getByName(nomRespawn)
        if(!respawn)
            return false
        return this.partir(respawn.position.x, respawn.position.z, nom)
    }

    partir(x, z, nom = '')
    {
        const v = this.game.physicalVehicle
        const cap = { x: v.forward.x, z: v.forward.z }
        const n = Math.hypot(cap.x, cap.z) || 1
        cap.x /= n
        cap.z /= n
        this.degagerPlace()
        const a = this.plusProche(v.position.x, v.position.z, cap)
        const b = this.plusProche(x, z)
        const indices = this.astar(a, b)
        if(!indices)
            return false
        const points = indices.map((i) => new THREE.Vector2(this.noeuds[i].x, this.noeuds[i].z))
        // le dernier bout, hors route (lieu un peu à l'écart) : tout droit s'il est court
        if(Math.hypot(points.at(-1).x - x, points.at(-1).y - z) < 30)
            points.push(new THREE.Vector2(x, z))
        // on saute les premiers points derrière la voiture
        while(points.length > 2)
        {
            const p = points[0]
            const dx = p.x - v.position.x
            const dz = p.y - v.position.z
            if(dx * cap.x + dz * cap.z < 0 || Math.hypot(dx, dz) < 2)
                points.shift()
            else
                break
        }
        this.chemin = points
        this.progres = 0
        this.nom = nom
        this.actif = true
        this.bloque = { depuis: 0, marcheArriere: 0, essais: 0 }
        this.annonce(t({ fr: `Pilote auto vers ${nom} · une commande pour reprendre la main`, en: `Autopilot to ${nom} · any control to take over` }))
        return true
    }

    arreter(message = null)
    {
        if(!this.actif)
            return
        this.actif = false
        this.chemin = null
        this.annonce(null)
        if(message)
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
            this.arreter()
            return
        }
        // le joueur touche une commande : il reprend la main
        const tactile = g.inputs.tactile
        if(joueur.accelerating !== 0 || joueur.steering !== 0 || joueur.braking || joueur.boosting || g.inputs.actions.get('drift')?.active || tactile?.actif)
        {
            this.arreter(t({ fr: 'Tu reprends le volant', en: 'You have the wheel' }))
            return
        }

        const pos = v.position
        const chemin = this.chemin
        const fin = chemin.at(-1)
        const resteFin = Math.hypot(fin.x - pos.x, fin.y - pos.z)
        const vitesse = v.xzSpeed ?? 0

        if(resteFin < ARRIVEE)
        {
            joueur.braking = 1
            if(vitesse < 0.6)
                this.arreter(t({ fr: `Arrivé : ${this.nom}`, en: `Arrived: ${this.nom}` }))
            return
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
        const visee = this.pointDevant(pos.x, pos.z, 4.5 + vitesse * 0.55)

        // angle vers le point visé (positif = à droite)
        const f = v.forward
        const dx = visee.x - pos.x
        const dz = visee.y - pos.z
        const angle = Math.atan2(f.x * dz - f.z * dx, f.x * dx + f.z * dz)
        let volant = -angle / Math.max(0.2, v.steeringAmplitude)

        // LiDAR : un obstacle droit devant fait ralentir et passer du côté le plus libre
        const lidar = this.lidar.mesure
        let prudence = 1
        if(lidar.devant < 6)
        {
            prudence = Math.max(0.2, (lidar.devant - 1.5) / 4.5)
            volant += (lidar.gauche > lidar.droite ? 1 : -1) * (1 - prudence) * 0.9
        }

        // vitesse : plus lente dans les virages serrés et en arrivant
        const virage = Math.abs(angle)
        const cible = Math.min(7.5, 2.8 + resteFin * 0.35) * (virage > 0.6 ? 0.5 : virage > 0.3 ? 0.75 : 1) * prudence

        // coincé : petite marche arrière, puis on réessaie ; au bout de trois fois, on rend la main
        const b = this.bloque
        const maintenant = g.ticker.elapsed
        if(maintenant < b.marcheArriere)
        {
            joueur.accelerating = -0.8
            joueur.steering = Math.max(-1, Math.min(1, -volant))
            return
        }
        if(vitesse < 0.5)
        {
            b.depuis = b.depuis || maintenant
            if(maintenant - b.depuis > 2.2)
            {
                b.essais++
                b.depuis = 0
                if(b.essais > 3)
                {
                    this.arreter(t({ fr: 'Le pilote auto est bloqué : à toi de jouer', en: 'The autopilot is stuck: your turn' }))
                    return
                }
                b.marcheArriere = maintenant + 1.1
            }
        }
        else
            b.depuis = 0

        joueur.steering = Math.max(-1, Math.min(1, volant))
        if(vitesse < cible)
            joueur.accelerating = vitesse < cible - 1.5 ? 1 : 0.6
        else if(vitesse > cible + 1.5)
            joueur.braking = 0.6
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
        const N = 13
        const positions = new Float32Array((N + 1) * 3)
        const indices = []
        for(let i = 1; i < N; i++)
            indices.push(0, i, i + 1)
        const geometrie = new THREE.BufferGeometry()
        geometrie.setAttribute('position', new THREE.BufferAttribute(positions, 3))
        geometrie.setIndex(indices)
        const opacite = uniform(0.2)
        const materiau = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending })
        materiau.outputNode = vec4(color('#4fe6ff').mul(1.4), opacite)
        materiau.fog = false
        const eventail = new THREE.Mesh(geometrie, materiau)
        eventail.frustumCulled = false
        eventail.visible = false

        const lignes = new Float32Array(N * 2 * 3)
        const geoLignes = new THREE.BufferGeometry()
        geoLignes.setAttribute('position', new THREE.BufferAttribute(lignes, 3))
        const matLignes = new THREE.LineBasicNodeMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending })
        matLignes.outputNode = vec4(color('#7cf2ff').mul(2), opacite.mul(3).min(1))
        const traits = new THREE.LineSegments(geoLignes, matLignes)
        traits.frustumCulled = false
        traits.visible = false

        this.game.scene.add(eventail, traits)
        this.lidar = { N, eventail, traits, opacite, mesure: { devant: Infinity, gauche: Infinity, droite: Infinity }, balayage: 0 }
    }

    apresPhysique()
    {
        const L = this.lidar
        const montrer = this.actif
        L.eventail.visible = montrer
        L.traits.visible = montrer
        if(!montrer)
        {
            L.mesure.devant = L.mesure.gauche = L.mesure.droite = Infinity
            return
        }

        const g = this.game
        const v = g.physicalVehicle
        const buggy = g.garage?.active?.id === 'buggy'
        const portee = buggy ? 16 : 12
        const ouverture = buggy ? 0.85 : 0.7
        L.opacite.value = buggy ? 0.3 : 0.17
        L.balayage += g.ticker.delta * 3

        const RAPIER = g.RAPIER
        const corps = v.chassis.physical.body
        const cap = Math.atan2(v.forward.z, v.forward.x)
        const ox = v.position.x + v.forward.x * 1.3
        const oz = v.position.z + v.forward.z * 1.3
        const oy = v.position.y - 0.2
        const pos = L.eventail.geometry.attributes.position
        const lignes = L.traits.geometry.attributes.position
        pos.setXYZ(0, ox, oy - 0.45, oz)
        let devant = Infinity, gauche = Infinity, droite = Infinity
        for(let i = 0; i < L.N; i++)
        {
            const k = i / (L.N - 1) * 2 - 1
            // un léger balayage, comme un capteur qui tourne
            const a = cap + k * ouverture + Math.sin(L.balayage + i) * 0.02
            const dx = Math.cos(a)
            const dz = Math.sin(a)
            const rayon = new RAPIER.Ray({ x: ox, y: oy, z: oz }, { x: dx, y: 0, z: dz })
            const touche = g.physics.world.castRay(rayon, portee, true, RAPIER.QueryFilterFlags.EXCLUDE_SENSORS, undefined, undefined, corps)
            const d = touche ? touche.timeOfImpact : portee
            // le sol en pente compte comme libre
            const libre = touche && touche.collider.parent()?.isFixed() && touche.collider.shapeType?.() === RAPIER.ShapeType.HeightField ? portee : d
            if(Math.abs(k) < 0.3)
                devant = Math.min(devant, libre)
            else if(k > 0)
                droite = Math.min(droite, libre)
            else
                gauche = Math.min(gauche, libre)
            const px = ox + dx * libre
            const pz = oz + dz * libre
            pos.setXYZ(i + 1, px, oy - 0.45, pz)
            lignes.setXYZ(i * 2, ox, oy, oz)
            lignes.setXYZ(i * 2 + 1, px, oy, pz)
        }
        pos.needsUpdate = true
        lignes.needsUpdate = true
        // l'angle croît vers +z, c'est-à-dire vers la droite de la voiture : k > 0 à droite
        L.mesure.devant = devant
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
