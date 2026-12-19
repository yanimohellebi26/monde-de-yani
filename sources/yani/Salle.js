import * as THREE from 'three/webgpu'
import { mix, screenUV, uniform } from 'three/tsl'
import { Game } from '../Game/Game.js'
import './salle.css'
import { t } from './langue.js'

/**
 * Entrer dans un bâtiment, c'est changer de page : un fondu au noir, puis seule la pièce reste à
 * l'écran, sans toit, posée sur un fond à sa couleur. L'île, le ciel et la voiture disparaissent.
 *
 * Technique : la caméra ne voit plus que le calque CALQUE, et on met sur ce calque tout ce qui se
 * trouve dans l'emprise du bâtiment (murs, meubles, objets, présentoirs), le personnage et la
 * lumière. Les ombres suivent les calques de la caméra (ShadowNode), donc les arbres du dehors
 * n'en projettent plus dans la pièce.
 *
 * Chaque salle a sa lumière : couleur et force de l'éclairage général, couleur des ombres, et force
 * des halos peints autour de ses lampes, écrans et néons (Halos.js, moitié « salles » de la carte).
 * Une salle obscure (cinéma, arcade) baisse l'éclairage général et laisse ses sources faire l'image.
 */

const CALQUE = 7

// haut, bas : dégradé du fond. lumiere, intensite, ombre : éclairage général de la pièce.
// halos : force de la lumière peinte autour des lampes de la salle.
const SALLES = {
    biblio: { nom: t({ fr: 'Bibliothèque', en: 'Library' }), haut: '#4a3128', bas: '#1d1210', lumiere: '#ffe1b4', intensite: 1.0, ombre: '#5b3a2e', halos: 0.75 },
    cine: { nom: t({ fr: 'Cinéma', en: 'Cinema' }), haut: '#2a1530', bas: '#0c060f', lumiere: '#9a86d8', intensite: 0.55, ombre: '#1b1040', halos: 1.15 },
    disques: { nom: t({ fr: 'Disquaire', en: 'Record shop' }), haut: '#164a4a', bas: '#081a1c', lumiere: '#ffe8cc', intensite: 1.05, ombre: '#2a5660', halos: 0.65 },
    musee: { nom: t({ fr: 'Musée', en: 'Museum' }), haut: '#3a3c4c', bas: '#14151c', lumiere: '#fff3e2', intensite: 1.1, ombre: '#4b5070', halos: 0.6 },
    gym: { nom: t({ fr: 'Salle de sport', en: 'Gym' }), haut: '#4a2c16', bas: '#1a0f08', lumiere: '#f3f6ff', intensite: 1.15, ombre: '#474a68', halos: 0.5 },
    bureau: { nom: t({ fr: 'Bureau', en: 'Office' }), haut: '#22345a', bas: '#0b1222', lumiere: '#e4ecff', intensite: 1.0, ombre: '#32457c', halos: 0.7 },
    ecrits: { nom: t({ fr: 'Écrits', en: 'Writing' }), haut: '#4a3e22', bas: '#1a160b', lumiere: '#ffd8a4', intensite: 0.85, ombre: '#4a2d1e', halos: 0.95 },
    anime: { nom: 'Anime & manga', haut: '#4c1f2c', bas: '#1a0a0f', lumiere: '#ffd5be', intensite: 0.9, ombre: '#5a2539', halos: 0.85 },
    arcade: { nom: 'Arcade', haut: '#22124a', bas: '#090518', lumiere: '#8273ff', intensite: 0.55, ombre: '#180b48', halos: 1.2 },
    // sur l'îlot du phare (blender/archipel.py) : chargé à la demande par Archipel.js
    labo: { nom: t({ fr: 'Labo IA', en: 'AI lab' }), haut: '#173c58', bas: '#07141f', lumiere: '#e6f2ff', intensite: 1.0, ombre: '#2d4f7a', halos: 0.85 },
}

export class Salle
{
    constructor()
    {
        this.game = Game.getInstance()
        this.batiment = null
        this.occupe = false
        this.objets = []

        this.couleurHaut = uniform(new THREE.Color('#22345a'))
        this.couleurBas = uniform(new THREE.Color('#0b1222'))
        this.fond = mix(this.couleurHaut, this.couleurBas, screenUV.y)

        this.voile = document.createElement('div')
        this.voile.className = 'yani-voile'
        document.body.appendChild(this.voile)

        this.bandeau = document.createElement('div')
        this.bandeau.className = 'yani-salle'
        this.bandeau.innerHTML = `<button class="sortir" type="button">${t({ fr: 'Sortir', en: 'Exit' })}</button><h2 class="nom"></h2>`
        this.bandeau.querySelector('.sortir').addEventListener('click', () => this.batiment?.sortie?.())
        this.bandeau.inert = true    // caché hors des salles : hors de portée de Tab
        document.body.appendChild(this.bandeau)
    }

    /** fondu au noir, action pendant le noir, puis retour de l'image */
    transition(action)
    {
        if(this.occupe)
            return
        this.occupe = true
        this.voile.classList.add('visible')
        setTimeout(() =>
        {
            try
            {
                action()
            }
            finally
            {
                // « Entrer » et « Sortir » changent de disponibilité : on refait le test de proximité
                this.game.interactivePoints.needsTest = true
                // deux images pour que la nouvelle scène soit dessinée avant de lever le voile
                requestAnimationFrame(() => requestAnimationFrame(() =>
                {
                    this.voile.classList.remove('visible')
                    setTimeout(() => { this.occupe = false }, 250)
                }))
            }
        }, 260)
    }

    entrer(batiment, placement)
    {
        if(this.batiment === batiment && !placement)
            return
        this.transition(() =>
        {
            placement?.()
            this.recadrer()
            if(this.batiment && this.batiment !== batiment)
                this.desactiver()
            if(this.batiment !== batiment)
                this.activer(batiment)
        })
    }

    sortir(placement)
    {
        if(!this.batiment)
            return
        this.transition(() =>
        {
            this.desactiver()
            placement?.()
            this.presDeLaVoiture()
            this.recadrer()
            // troisième personne : la caméra repart dans le dos du personnage, qui regarde dehors
            if(this.game.view.tpsVoulu?.())
                this.game.view.recalerDerriere()
        })
    }

    /** pendant le noir, la caméra saute directement sur le personnage au lieu de glisser */
    /**
     * En sortant, la voiture garée devant la porte (entrée en voiture : Batiment.garer, à 5 m) était à
     * 4,1 m du personnage, hors de portée de F (3,5 m), sans indice (bug 3 de l'audit). Si elle est tout
     * près, on ressort à côté d'elle, du côté libre : « F Conduire » s'affiche aussitôt.
     */
    presDeLaVoiture()
    {
        const g = this.game
        const pieton = g.pieton
        const voiture = g.physicalVehicle
        if(!pieton?.actif || !voiture)
            return
        const v = voiture.position
        const d = Math.hypot(v.x - pieton.position.x, v.z - pieton.position.z)
        if(d <= 2.6 || d > 7.5)
            return
        const place = pieton.placeLibre(v, voiture.forward)
        if(place)
            pieton.placer(place.position)
    }

    recadrer()
    {
        const view = this.game.view
        const p = this.game.pieton?.actif ? this.game.pieton.position : this.game.player.position
        for(const v of [ view.focusPoint.trackedPosition, view.focusPoint.position, view.focusPoint.smoothedPosition ])
        {
            v.x = p.x
            v.z = p.z
        }
        view.optimalArea.needsUpdate = true
    }

    activer(batiment)
    {
        const game = this.game
        const info = batiment.interieur
        const d = batiment.dimensions
        const scene = game.scene
        scene.updateMatrixWorld(true)

        // le labo de l'îlot n'est pas dans Batiments.items (chargé à la demande) : il compte ici dans
        // « Le tour du propriétaire », le dixième bâtiment (les neuf autres comptent en passant leur porte)
        if(batiment.id === 'labo')
            game.achievements?.setProgress('areas', 'labo')

        // on retire les patins en entrant (audit, chapitre 13, § 1.4)
        const pieton = game.pieton
        if(pieton?.patins)
        {
            pieton.patins = false
            pieton.p.patinG.visible = pieton.p.patinD.visible = false
        }

        // tout ce dont le centre est dans l'emprise du bâtiment (hors très grands objets : sol, herbe, eau)
        const boite = new THREE.Box3()
        const centre = new THREE.Vector3()
        const taille = new THREE.Vector3()
        const limite = Math.max(d.largeur, d.profondeur) * 1.6
        const ajouter = (o) =>
        {
            o.layers.enable(CALQUE)
            this.objets.push(o)
        }
        // la voiture garée devant la porte reste dehors
        const voiture = new Set()
        const vv = game.world.visualVehicle
        for(const racine of [ vv?.parts?.chassis, vv?.antenna?.head ])
            racine?.traverse((o) => voiture.add(o))
        // pas de vent dans une pièce : les traits de vent restent sur le calque du dehors
        for(const trait of game.world.windLines?.pool ?? [])
            voiture.add(trait.mesh)
        // l'icône de la touche passe d'un point à l'autre : elle doit toujours être visible dans la pièce
        const touche = game.interactivePoints.keyIcon
        if(touche)
        {
            ajouter(touche)
            voiture.add(touche)
        }
        scene.traverse((o) =>
        {
            if(o.isLight)
            {
                ajouter(o)
                return
            }
            if(voiture.has(o))
                return
            if(!o.isMesh || o.isInstancedMesh || o.isLine2 || o.isLineSegments2 || !o.geometry?.attributes?.position)
                return
            if(!o.geometry.boundingBox)
            {
                // certaines géométries du moteur (traînées pas encore remplies) contiennent des NaN :
                // on les écarte sans laisser three.js remplir la console
                const erreur = console.error
                console.error = () => {}
                try { o.geometry.computeBoundingBox() } finally { console.error = erreur }
            }
            const b = o.geometry.boundingBox
            if(!b || [ b.min.x, b.min.y, b.min.z, b.max.x, b.max.y, b.max.z ].some(Number.isNaN))
                return
            boite.copy(b).applyMatrix4(o.matrixWorld)
            boite.getCenter(centre)
            boite.getSize(taille)
            if(Math.max(taille.x, taille.z) > limite)
                return
            const rel = centre.clone().sub(info.centre)
            const u = Math.abs(rel.dot(info.axeX))
            const v = Math.abs(rel.dot(info.axeZ))
            if(u >= info.demiL + d.mur + 0.4 || v >= info.demiP + d.mur + 0.4 || centre.y >= info.plafond + 6 || centre.y <= -2)
                return
            // rien de ce qui est dehors, même contre la façade : bancs, lanternes, caisses et bacs flottaient
            // dans le vide autour de la pièce
            if(u > info.demiL + d.mur - 0.05 || v > info.demiP + d.mur - 0.05)
                return
            ajouter(o)
        })
        game.pieton?.model?.traverse(ajouter)

        game.view.camera.layers.set(CALQUE)

        // la caméra regarde la pièce depuis le côté de la porte, de biais
        const view = game.view
        this.thetaAvant = view.spherical.theta
        // (en troisième personne, droit dans le dos du personnage qui entre)
        view.spherical.theta = Math.atan2(- info.axeZ.x, - info.axeZ.z) + (view.tpsVoulu?.() ? 0 : Math.PI * 0.22)
        this.recadrer()

        if(batiment.haut)
            batiment.haut.visible = false
        // les pièces basses du bâtiment posées dehors (bacs, vitrines, statues du parvis)
        if(batiment.dehors)
            batiment.dehors.visible = false

        const ambiance = SALLES[batiment.id] ?? {}
        this.couleurHaut.value.set(ambiance.haut ?? '#22345a')
        this.couleurBas.value.set(ambiance.bas ?? '#0b1222')
        this.fondDehors = scene.backgroundNode
        scene.backgroundNode = this.fond

        // dedans, l'heure ne compte plus : chaque pièce a sa lumière (la nuit bleue de l'île les rendait illisibles)
        const cycle = game.dayCycles
        this.cycleAvant = { strength: cycle.override.strength, progress: cycle.override.progress }
        const lumiere = { progress: 0.06 }
        if(ambiance.lumiere)
            lumiere.lightColor = new THREE.Color(ambiance.lumiere)
        if(ambiance.intensite !== undefined)
            lumiere.lightIntensity = ambiance.intensite
        if(ambiance.ombre)
            lumiere.shadowColor = new THREE.Color(ambiance.ombre)
        cycle.override.start(lumiere, 0)
        game.halos?.entrer(ambiance.halos ?? 0.8)

        // pas de flou en haut et en bas de l'écran : la pièce tient entière dans l'image, tout doit être net
        const flou = game.rendering.cheapDOFPass
        if(flou?.start && flou?.end)
        {
            this.flouAvant = { start: flou.start.value, end: flou.end.value }
            flou.start.value = 0.6
            flou.end.value = 0.7
        }

        this.bandeau.querySelector('.nom').textContent = ambiance.nom ?? batiment.id
        this.bandeau.classList.add('visible')
        this.bandeau.inert = false
        document.documentElement.classList.add('yani-dans-salle')
        this.batiment = batiment
        game.sons?.entrerSalle(batiment.id)
    }

    desactiver()
    {
        const game = this.game
        for(const o of this.objets)
            o.layers.disable(CALQUE)
        this.objets = []
        game.view.camera.layers.set(0)
        if(this.thetaAvant !== undefined)
        {
            game.view.spherical.theta = this.thetaAvant
            this.thetaAvant = undefined
        }
        if(this.batiment?.haut)
            this.batiment.haut.visible = true
        if(this.batiment?.dehors)
            this.batiment.dehors.visible = true
        if(this.flouAvant)
        {
            const flou = game.rendering.cheapDOFPass
            flou.start.value = this.flouAvant.start
            flou.end.value = this.flouAvant.end
            this.flouAvant = null
        }
        game.halos?.sortir()
        if(this.fondDehors)
            game.scene.backgroundNode = this.fondDehors
        if(this.cycleAvant)
        {
            const cycle = game.dayCycles
            for(const cle of [ 'lightColor', 'lightIntensity', 'shadowColor' ])
            {
                if(cycle.properties[cle])
                    cycle.properties[cle].overrideValue = null
            }
            cycle.override.progress = this.cycleAvant.progress
            if(this.cycleAvant.strength > 0)
                cycle.override.strength = this.cycleAvant.strength
            else
                cycle.override.end(0)
            this.cycleAvant = null
        }
        this.bandeau.classList.remove('visible')
        this.bandeau.inert = true
        document.documentElement.classList.remove('yani-dans-salle')
        this.batiment = null
        game.sons?.sortirSalle()
    }
}
