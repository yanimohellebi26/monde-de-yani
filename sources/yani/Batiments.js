import * as THREE from 'three/webgpu'
import { Game } from '../Game/Game.js'
import { Area } from '../Game/World/Areas/Area.js'
import { InteractivePoints } from '../Game/InteractivePoints.js'
import { remplirImage } from './Affiches.js'
import { t, anglais } from './langue.js'


/** texte des points d'interaction, par clé (refPoint<Clé> dans blender/batiments.py et decor.py) */
const ETIQUETTES = {
    classement: { fr: 'Mon classement', en: 'My ranking' },
    etageres: { fr: 'Les étagères', en: 'The shelves' },
    films: { fr: 'Les films', en: 'The films' },
    bacs: { fr: 'Les bacs', en: 'The crates' },
    platine: { fr: 'La platine', en: 'The turntable' },
    dessins: { fr: 'Les dessins', en: 'The drawings' },
    machines: { fr: 'Les machines', en: 'The machines' },
    records: { fr: 'Mes records', en: 'My records' },
    textes: { fr: 'Mes textes', en: 'My writing' },
    tierlist: { fr: 'Tier list', en: 'Tier list' },
    mangas: { fr: 'Les mangas', en: 'The manga' },
    statut: { fr: 'Ce que je fais', en: 'What I\'m up to' },
    jeux: { fr: 'Les jeux', en: 'The games' },
    course: { fr: 'La course', en: 'Running' },
    velo: { fr: 'Le vélo', en: 'Cycling' },
    natation: { fr: 'La natation', en: 'Swimming' },
    circuit: { fr: 'Lancer une course', en: 'Start a race' },
    bowling: { fr: 'Remettre les quilles', en: 'Reset the pins' },
    carfoot: { fr: 'Remettre le ballon au centre', en: 'Put the ball back on the centre spot' },
    cv: { fr: 'Lire mon CV', en: 'Read my CV' },
    projet: { fr: 'Voir le projet', en: 'See the project' },
    peche: { fr: 'Pêcher', en: 'Go fishing' },
}

export class Batiment extends Area
{
    constructor(model, id, options = {})
    {
        // les noms finissent par __id dans Blender (unicité) : on les nettoie
        const images = []
        const autreLangue = anglais ? 'langueFr' : 'langueEn'
        const horsLangue = []
        model.traverse((child) =>
        {
            child.name = child.name.split('__')[0]
            if(child.isMesh && child.name.startsWith('image'))
                images.push(child)
            // enseignes en deux langues (blender/lib.py, texte2) : on garde celle du jeu
            if(child.name.startsWith(autreLangue))
                horsLangue.push(child)
        })
        for(const child of horsLangue)
            child.removeFromParent()

        // les plans d'image gardent leur propre matériau
        for(const mesh of images)
        {
            mesh.material = new THREE.MeshBasicNodeMaterial({ color: '#1b2236' })
            mesh.material.userData.prevent = true
        }

        // centre du bâtiment (l'empty racine), avant qu'Area ne range ses enfants
        const centre = model.position.clone()
        const dimensions = { ...model.userData }

        super(model)

        this.id = id
        this.centre = centre
        this.dimensions = dimensions
        this.images = images
        if(!options.decor)
            this.events.on('boundingIn', () => this.game.achievements.setProgress('areas', id))

        this.setPorte()
        this.setHaut()
        this.setRangee()
        this.setPoints()
        this.setImagesAuBesoin()
    }

    /**
     * Yani : affiches, pochettes et toiles ne sont chargées qu'à l'approche du bâtiment (à moins
     * de 30 m de ses murs), et non plus toutes au démarrage. Le plan reste bleu nuit d'ici là.
     */
    setImagesAuBesoin()
    {
        if(!this.images.length)
            return
        const d = this.dimensions
        // le livre du CV se voit de loin : son image arrive plus tôt (elle est déjà là au départ)
        const rayon = this.id === 'cv' ? 80 : Math.max(d.largeur ?? 10, d.profondeur ?? 10) * 0.5 + 30
        let compte = 0
        this.game.ticker.events.on('tick', () =>
        {
            if(this.imagesChargees || ++compte % 20)
                return
            const game = this.game
            const p = game.pieton?.actif ? game.pieton.position : game.player?.position
            if(!p)
                return
            const dx = p.x - this.centre.x
            const dz = p.z - this.centre.z
            if(dx * dx + dz * dz < rayon * rayon || game.salle?.batiment === this)
            {
                this.imagesChargees = true
                this.setImages()
            }
        })
    }

    /**
     * Passer la porte change de page (Salle.js) : on détecte le personnage dans l'emprise du
     * bâtiment, avec un peu d'hystérésis pour ne pas clignoter sur le seuil.
     */
    setHaut()
    {
        const haut = this.references.items.get('haut')?.[0]
        const d = this.dimensions
        if(!haut || !this.axeZ || !d.largeur)
            return

        this.haut = haut
        // pièces basses posées dehors contre la façade (blender/batiments.py, B.dehors) : cachées en salle
        this.dehors = this.references.items.get('dehors')?.[0] ?? null
        const info = {
            centre: this.centre.clone().setY(0),
            axeX: this.axeX,
            axeZ: this.axeZ,
            demiL: d.largeur / 2 - d.mur,
            demiP: d.profondeur / 2 - d.mur,
            sol: d.sol,
            // hauteur (monde) du dessus des murs bas, cf. CUT dans blender/batiments.py
            coupe: this.centre.y + d.sol + 1.2,
            plafond: d.plafond ?? d.hauteur
        }
        this.interieur = info
        const rel = new THREE.Vector3() // réutilisé à chaque image

        this.game.ticker.events.on('tick', () =>
        {
            const salle = this.game.salle
            if(!salle || salle.occupe)
                return
            const pieton = this.game.pieton
            const ici = salle.batiment === this
            let dedans = false
            if(pieton?.actif)
            {
                rel.copy(pieton.position).sub(info.centre)
                const marge = ici ? -0.15 : 0.45
                dedans = Math.abs(rel.dot(info.axeX)) < info.demiL + d.mur - marge
                    && Math.abs(rel.dot(info.axeZ)) < info.demiP + d.mur - marge
                    && pieton.position.y < info.plafond
            }
            if(dedans && !ici)
                salle.entrer(this)
            else if(!dedans && ici)
                salle.sortir()
        }, 9)

        // quand la zone rentre dans le champ, le moteur réaffiche tout ce qu'elle contient : si on est dans
        // la pièce à ce moment-là (arrivée par téléportation), le toit et le parvis restent cachés
        this.events.on('frustumIn', () =>
        {
            if(this.game.salle?.batiment !== this)
                return
            this.haut.visible = false
            if(this.dehors)
                this.dehors.visible = false
        })

        this.setOcclusion(info)
    }

    /**
     * Rangées de maisons de la place (blender/bellecour.py) : on n'y entre pas, mais leurs étages s'effacent
     * comme ceux des bâtiments quand ils passent entre la caméra et le joueur.
     */
    setRangee()
    {
        const d = this.dimensions
        const haut = this.references.items.get('haut')?.[0]
        // leur ombre garde la couleur des crépis et du bronze (Materials.js)
        if(d.facade)
        {
            const yani = this.game.materials.getFromName('yani')
            const facade = this.game.materials.getFromName('yaniFacade')
            for(const objet of [ haut, ...this.objects.items.map((o) => o.visual?.object3D) ])
                objet?.traverse((child) => { if(child.isMesh && child.material === yani) child.material = facade })
        }
        if(!d.rangee || !haut)
            return
        this.haut = haut
        const c = Math.cos(d.rotation), s = Math.sin(d.rotation)
        // Blender (x, y) → jeu (x, -z) ; l'origine de la rangée est au milieu de sa façade
        const axeX = new THREE.Vector3(c, 0, - s)
        const axeZ = new THREE.Vector3(- s, 0, - c)
        this.setOcclusion({
            centre: this.centre.clone().setY(0).addScaledVector(axeZ, d.profondeur / 2),
            axeX,
            axeZ,
            demiL: d.largeur / 2,
            demiP: d.profondeur / 2
        })
    }

    /**
     * Les bâtiments font 6 à 8 m : vus de biais, ils cachent souvent la voiture ou le personnage.
     * Quand le bâtiment est entre la caméra et le joueur, on enlève son étage et son toit
     * (les murs bas restent, comme dans la vue de la pièce). On le remet après un court délai.
     */
    setOcclusion(info)
    {
        const d = this.dimensions
        const demiX = info.demiL + d.mur + 0.2
        const demiZ = info.demiP + d.mur + 0.2
        const bas = this.centre.y + d.sol + 1.3
        const haut = this.centre.y + (d.hauteur ?? 6) + 3
        const origine = new THREE.Vector3()
        const cible = new THREE.Vector3()
        let cacheJusqua = 0

        this.game.ticker.events.on('tick', () =>
        {
            const salle = this.game.salle
            if(!this.haut)
                return
            // dans sa propre salle, le toit reste caché : le test de champ d'Area (priorité 10)
            // réaffichait tous les objets du bâtiment, toit compris, en revenant dans le champ
            if(salle?.batiment === this)
            {
                if(this.haut.visible)
                    this.haut.visible = false
                return
            }
            if(salle?.batiment)
                return

            const pieton = this.game.pieton
            cible.copy(pieton?.actif ? pieton.position : this.game.player.position)
            cible.y += 0.8
            origine.copy(this.game.view.camera.position)

            // segment caméra → joueur, dans le repère du bâtiment
            const o = origine.sub(info.centre)
            const v = cible.sub(info.centre).sub(o)
            const ox = o.dot(info.axeX), oz = o.dot(info.axeZ), oy = o.y + info.centre.y
            const vx = v.dot(info.axeX), vz = v.dot(info.axeZ), vy = v.y
            let t0 = 0, t1 = 1
            for(const [p, dv, min, max] of [ [ ox, vx, - demiX, demiX ], [ oz, vz, - demiZ, demiZ ], [ oy, vy, bas, haut ] ])
            {
                if(Math.abs(dv) < 1e-6)
                {
                    if(p < min || p > max)
                    {
                        t0 = 2
                        break
                    }
                    continue
                }
                let a = (min - p) / dv, b = (max - p) / dv
                if(a > b)
                    [ a, b ] = [ b, a ]
                t0 = Math.max(t0, a)
                t1 = Math.min(t1, b)
            }
            const maintenant = this.game.ticker.elapsed
            if(t0 <= t1)
                cacheJusqua = maintenant + 0.6
            // hors champ, Area a tout caché : on ne remet pas le toit seul
            const visible = maintenant > cacheJusqua && this.frustum?.isIn !== false
            if(this.haut.visible !== visible)
                this.haut.visible = visible
        }, 14)
    }

    /**
     * Entrer et sortir d'un appui : « Entrer » devant la porte (même en voiture, on descend tout seul),
     * « Sortir » juste derrière. La porte fait 1,7 m : trop étroite pour la voiture, facile à rater à pied.
     */
    setPorte()
    {
        const porte = this.references.items.get('porte')?.[0]
        if(!porte)
            return

        const dehors = porte.position.clone()
        const axe = this.centre.clone().sub(dehors).setY(0).normalize()
        this.axeZ = axe
        this.axeX = new THREE.Vector3(axe.z, 0, - axe.x)
        const sol = dehors.y
        const le = (d, y) => dehors.clone().addScaledVector(axe, d).setY(y)
        const arriveeDedans = le(4.4, sol + 0.3)
        // sol : hauteur de la porte (avant, 0,3 absolu : on tombait ou on se coinçait devant une porte surélevée)
        const arriveeDehors = le(-0.9, sol + 0.3)
        const capDedans = Math.atan2(axe.x, axe.z)
        const boutons = [
            () => { this.game.inputs.interactiveButtons.addItems(['interact']) },
            () => { this.game.inputs.interactiveButtons.removeItems(['interact']) },
            () => { this.game.inputs.interactiveButtons.removeItems(['interact']) }
        ]

        const entrer = this.game.interactivePoints.create(
            le(0, sol + 1.3),
            t({ fr: 'Entrer', en: 'Enter' }),
            InteractivePoints.ALIGN_RIGHT,
            InteractivePoints.STATE_CONCEALED,
            () =>
            {
                const pieton = this.game.pieton
                const garer = this.contact === this && !pieton.actif
                this.game.inputs.interactiveButtons.clearItems()
                this.game.salle.entrer(this, () =>
                {
                    // arrivé en fonçant sur une façade : la voiture est garée devant la porte
                    if(garer)
                        this.garer()
                    if(!pieton.actif)
                        pieton.descendre(true)
                    pieton.placer(this.arriveeLibre())
                    pieton.cap = capDedans
                })
            },
            ...boutons
        )
        entrer.rayon = 4
        entrer.disponible = () => this.game.salle.batiment !== this
        // contre une façade en voiture, le point est proposé où qu'on soit (Batiments.surveillerContacts)
        entrer.proche = () => this.contact === this
        this.pointEntrer = entrer
        this.positionEntrer = le(0, sol + 1.3)

        // Au cinéma, 4,4 m après la porte tombait dans les gradins et les sièges : on cherche la première
        // place où le personnage tient, en revenant vers la porte puis de part et d'autre.
        this.arriveeLibre = () =>
        {
            const pieton = this.game.pieton
            for(const d of [ 4.4, 3.6, 2.8, 2.0, 1.4 ])
                for(const cote of [ 0, 1, -1, 2, -2 ])
                {
                    const p = le(d, sol).addScaledVector(this.axeX, cote * 0.9)
                    const pose = pieton.poserSur(p.x, p.z, sol + 1.8, sol + 0.6)
                    if(pose)
                        return pose
                }
            return arriveeDedans
        }

        // à 5 m de la porte, le nez vers l'extérieur
        const place = le(-5, sol + 1.25)
        const rotation = Math.atan2(axe.z, - axe.x)
        this.garer = () =>
        {
            const voiture = this.game.physicalVehicle
            voiture.moveTo(place, rotation)
        }

        const sortir = this.game.interactivePoints.create(
            le(2.3, sol + 1.3),
            t({ fr: 'Sortir', en: 'Exit' }),
            InteractivePoints.ALIGN_RIGHT,
            InteractivePoints.STATE_CONCEALED,
            () =>
            {
                this.game.inputs.interactiveButtons.clearItems()
                this.sortie()
            },
            ...boutons
        )
        sortir.disponible = () => this.game.salle.batiment === this
        // on arrive à 4,4 m de la porte : avec le rayon par défaut (2,5), « Sortir » était proposé d'emblée
        sortir.rayon = 1.7
        // à distance presque égale, le présentoir voisin passe avant « Sortir » (N-08, revue du 17)
        sortir.retrait = 0.6
        this.sortie = () =>
        {
            if(this.game.salle.batiment !== this)
                return
            const pieton = this.game.pieton
            this.game.salle.sortir(() =>
            {
                if(!pieton.actif)
                    return
                pieton.placer(arriveeDehors)
                pieton.cap = capDedans + Math.PI
            })
        }
    }

    setPoints()
    {
        // les présentoirs n'existent que dans la pièce : de dehors (toit effacé), on ne voit pas leurs lueurs
        const interieurs = []
        this.game.ticker.events.on('tick', () =>
        {
            const dedans = this.game.salle?.batiment === this
            for(const item of interieurs)
                item.group.visible = dedans
        }, 15)
        // un point par repère : le livre du CV en a deux du même nom, un devant chaque face
        for(const [ cle, items ] of this.references.getStartingWith('point'))
        for(const repere of items)
        {
            const item = this.game.interactivePoints.create(
                repere.position,
                t(ETIQUETTES[cle] ?? cle),
                InteractivePoints.ALIGN_RIGHT,
                InteractivePoints.STATE_CONCEALED,
                () =>
                {
                    this.game.inputs.interactiveButtons.clearItems()
                    window.dispatchEvent(new CustomEvent('yani:contenu', { detail: { piece: this.id, cle } }))
                },
                () => { this.game.inputs.interactiveButtons.addItems(['interact']) },
                () => { this.game.inputs.interactiveButtons.removeItems(['interact']) },
                () => { this.game.inputs.interactiveButtons.removeItems(['interact']) }
            )
            // le livre du CV fait 6 m de large : on peut le lire sans se coller au milieu
            if(this.id === 'cv')
            {
                item.rayon = 4.5
                // en repartant vers le passage, la caméra frôle le point : le losange remplirait l'écran
                item.disponible = () => this.game.view.camera.position.distanceTo(item.group.position) > 3
                this.game.ticker.events.on('tick', () => { item.group.visible = item.disponible() }, 15)
            }
            // pendant la pêche, c'est Peche.js qui écoute la touche : le point se retire tout à fait
            if(this.id === 'peche')
            {
                item.disponible = () => !this.game.peche || this.game.peche.etat === 'repos'
                this.game.ticker.events.on('tick', () => { item.group.visible = item.disponible() }, 15)
            }
            // le circuit et le bowling sont dehors : leurs points restent toujours visibles
            if(this.interieur)
            {
                item.disponible = () => this.game.salle?.batiment === this
                interieurs.push(item)
            }
        }
    }

    setImages()
    {
        for(const mesh of this.images)
            remplirImage(this.id, mesh.name.replace(/^image/, ''), mesh)
    }
}

export class Batiments
{
    constructor()
    {
        this.game = Game.getInstance()
        this.items = new Map()

        for(const child of [ ...this.game.resources.yaniBatiments.scene.children ])
        {
            const id = child.name
            this.items.set(id, new Batiment(child, id))
        }
        // place, piste et piscine : chargés de la même façon, sans compter comme bâtiments
        // et le tour de la place, dans son propre fichier (blender/bellecour.py)
        for(const child of [ ...this.game.resources.yaniDecor.scene.children, ...this.game.resources.yaniBellecour.scene.children ])
        {
            const id = child.name
            this.items.set(id, new Batiment(child, id, { decor: true }))
        }
        this.eteindreLeJour()

        this.surveillerContacts()
    }

    /**
     * Lampes du décor (ponts, ponton, kiosques des projets, belvédère) : elles partagent le
     * dégradé orange des fenêtres et des clignotants, toujours allumé. On leur donne le matériau
     * emissiveLanterne, éteint le jour et allumé avec les lampadaires (audit, chapitre 13, capture 28).
     * Le feu du bivouac et les fenêtres des bâtiments gardent leur lumière.
     */
    eteindreLeJour()
    {
        const materials = this.game.materials
        const orange = materials.getFromName('emissiveOrangeRadialGradient')
        const lanterne = materials.list.get('emissiveLanterne')
        if(!lanterne)
            return
        const lampes = /^(pont|peche|projet-|observatoire|sport)/
        for(const [ id, batiment ] of this.items)
        {
            if(!lampes.test(id))
                continue
            for(const objet of batiment.objects.items)
                objet.visual?.object3D.traverse((child) =>
                {
                    if(child.isMesh && child.material === orange)
                        child.material = lanterne
                })
        }
    }

    /**
     * Foncer sur un bâtiment propose d'entrer (demande de Yani) : la voiture touche une façade (choc),
     * ou reste arrêtée contre un mur une demi-seconde. Le point « Entrer » de la porte s'affiche alors
     * au-dessus de la voiture ; l'accepter gare la voiture devant la porte et fait entrer à pied.
     */
    surveillerContacts()
    {
        // le labo de l'îlot arrive plus tard (Archipel.js) : il s'ajoute à cette liste par suivreContact()
        const batiments = this.contacts = [ ...this.items.values() ].filter((b) => b.interieur && b.pointEntrer)
        const rel = new THREE.Vector3()
        let actuel = null
        let arret = 0
        let vitessePrecedente = 0

        const proposer = (batiment) =>
        {
            if(actuel === batiment)
                return
            if(actuel)
                retirer()
            actuel = batiment
            batiment.contact = batiment
            this.game.interactivePoints.needsTest = true
        }
        const retirer = () =>
        {
            if(!actuel)
                return
            actuel.contact = null
            actuel.pointEntrer.group.position.copy(actuel.positionEntrer)
            actuel = null
            this.game.interactivePoints.needsTest = true
        }

        this.game.ticker.events.on('tick', () =>
        {
            const game = this.game
            const voiture = game.physicalVehicle
            if(!voiture || !game.pieton || game.pieton.actif || game.salle?.batiment || game.player.state !== 1)
            {
                retirer()
                arret = 0
                return
            }

            // le bâtiment le plus proche, et la distance du centre de la voiture à sa façade
            let meilleur = null
            let distance = Infinity
            for(const b of batiments)
            {
                if(b.absent)
                    continue
                const i = b.interieur
                rel.copy(voiture.position).sub(i.centre)
                const dx = Math.max(0, Math.abs(rel.dot(i.axeX)) - (i.demiL + b.dimensions.mur))
                const dz = Math.max(0, Math.abs(rel.dot(i.axeZ)) - (i.demiP + b.dimensions.mur))
                const d = Math.hypot(dx, dz)
                if(d < distance)
                {
                    distance = d
                    meilleur = b
                }
            }

            const vitesse = voiture.xzSpeed
            const dt = game.ticker.delta
            const contre = meilleur && distance < 2
            // choc : la voiture perd d'un coup sa vitesse contre la façade
            const choc = contre && vitessePrecedente > 2.5 && vitessePrecedente - vitesse > 2
            vitessePrecedente = vitesse
            arret = contre && vitesse < 0.8 ? arret + dt : 0

            if(contre && (choc || arret > 0.5))
                proposer(meilleur)
            else if(actuel && (actuel !== meilleur || distance > 2.8 || vitesse > 3.5))
                retirer()

            // l'étiquette suit la voiture
            if(actuel)
                actuel.pointEntrer.group.position.set(voiture.position.x, voiture.position.y + 1.9, voiture.position.z)
        }, 8)
    }

    /**
     * Un bâtiment créé après le démarrage (le labo, sur l'îlot chargé à la demande) : foncer dessus propose
     * aussi d'entrer. Il ne rejoint pas `items` : il ne compte ni dans le guide ni dans le succès des visites.
     */
    suivreContact(batiment)
    {
        if(batiment.interieur && batiment.pointEntrer && !this.contacts.includes(batiment))
            this.contacts.push(batiment)
    }
}
