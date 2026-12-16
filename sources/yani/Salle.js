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
 */

const CALQUE = 7

const SALLES = {
    biblio: { nom: t({ fr: 'Bibliothèque', en: 'Library' }), haut: '#4a3128', bas: '#1d1210' },
    cine: { nom: t({ fr: 'Cinéma', en: 'Cinema' }), haut: '#3a1d3f', bas: '#120914' },
    disques: { nom: t({ fr: 'Disquaire', en: 'Record shop' }), haut: '#164a4a', bas: '#081a1c' },
    musee: { nom: t({ fr: 'Musée', en: 'Museum' }), haut: '#3a3c4c', bas: '#14151c' },
    gym: { nom: t({ fr: 'Salle de sport', en: 'Gym' }), haut: '#4a2c16', bas: '#1a0f08' },
    bureau: { nom: t({ fr: 'Bureau', en: 'Office' }), haut: '#22345a', bas: '#0b1222' },
    ecrits: { nom: t({ fr: 'Écrits', en: 'Writing' }), haut: '#4a3e22', bas: '#1a160b' },
    anime: { nom: 'Anime & manga', haut: '#4c1f2c', bas: '#1a0a0f' },
    arcade: { nom: 'Arcade', haut: '#2c1a5a', bas: '#0d0820' },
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
            this.recadrer()
        })
    }

    /** pendant le noir, la caméra saute directement sur le personnage au lieu de glisser */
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
            // dehors, contre la façade (enseignes, panneaux, bacs) : seulement ce qui ne dépasse pas les murs coupés
            const dehors = u > info.demiL + d.mur - 0.05 || v > info.demiP + d.mur - 0.05
            if(dehors && boite.max.y > info.coupe + 0.25)
                return
            ajouter(o)
        })
        game.pieton?.model?.traverse(ajouter)

        game.view.camera.layers.set(CALQUE)

        // la caméra regarde la pièce depuis le côté de la porte, de biais
        const view = game.view
        this.thetaAvant = view.spherical.theta
        view.spherical.theta = Math.atan2(- info.axeZ.x, - info.axeZ.z) + Math.PI * 0.22
        this.recadrer()

        if(batiment.haut)
            batiment.haut.visible = false

        const ambiance = SALLES[batiment.id] ?? {}
        this.couleurHaut.value.set(ambiance.haut ?? '#22345a')
        this.couleurBas.value.set(ambiance.bas ?? '#0b1222')
        this.fondDehors = scene.backgroundNode
        scene.backgroundNode = this.fond

        // dedans, il fait toujours jour : la nuit bleue de l'île rendait les pièces illisibles
        const cycle = game.dayCycles
        this.cycleAvant = { strength: cycle.override.strength, progress: cycle.override.progress }
        cycle.override.start({ progress: 0.06 }, 0)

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
        if(this.fondDehors)
            game.scene.backgroundNode = this.fondDehors
        if(this.cycleAvant)
        {
            const cycle = game.dayCycles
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
