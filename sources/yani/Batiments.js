import * as THREE from 'three/webgpu'
import { Game } from '../Game/Game.js'
import { Area } from '../Game/World/Areas/Area.js'
import { InteractivePoints } from '../Game/InteractivePoints.js'
import { remplirImage } from './Affiches.js'

/** texte des points d'interaction, par clé (refPoint<Clé> dans blender/batiments.py) */
const ETIQUETTES = {
    classement: 'Mon classement',
    etageres: 'Les étagères',
    films: 'Les films',
    bacs: 'Les bacs',
    platine: 'La platine',
    dessins: 'Les dessins',
    machines: 'Les machines',
    records: 'Mes records',
    textes: 'Mes textes',
    tierlist: 'Tier list',
    mangas: 'Les mangas',
    statut: 'Ce que je fais',
    jeux: 'Les jeux',
    course: 'La course',
    velo: 'Le vélo',
    natation: 'La natation',
}

class Batiment extends Area
{
    constructor(model, id, options = {})
    {
        // les noms finissent par __id dans Blender (unicité) : on les nettoie
        const images = []
        model.traverse((child) =>
        {
            child.name = child.name.split('__')[0]
            if(child.isMesh && child.name.startsWith('image'))
                images.push(child)
        })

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
        this.setPoints()
        this.setImages()
    }

    /**
     * Dedans, on est vraiment dedans : murs hauts et toit restent en place, la caméra passe à
     * l'intérieur (View.updateInterieur) et le toit cesse de faire de l'ombre pour que la pièce
     * reste éclairée. Pendant le passage de la caméra à travers le toit, le haut est masqué.
     */
    setHaut()
    {
        const haut = this.references.items.get('haut')?.[0]
        const d = this.dimensions
        if(!haut || !this.axeZ || !d.largeur)
            return

        this.haut = haut
        const view = this.game.view
        const info = {
            centre: this.centre.clone().setY(0),
            axeX: this.axeX,
            axeZ: this.axeZ,
            demiL: d.largeur / 2 - d.mur,
            demiP: d.profondeur / 2 - d.mur,
            sol: d.sol,
            plafond: d.plafond ?? d.hauteur
        }
        this.interieur = info
        let dedans = false
        const ombres = (actif) => haut.traverse((o) => { if(o.isMesh) o.castShadow = actif })

        this.game.ticker.events.on('tick', () =>
        {
            const pieton = this.game.pieton
            let maintenant = false
            if(pieton?.actif)
            {
                const rel = pieton.position.clone().sub(info.centre)
                const marge = dedans ? 0.05 : 0.35
                maintenant = Math.abs(rel.dot(info.axeX)) < info.demiL + d.mur - marge
                    && Math.abs(rel.dot(info.axeZ)) < info.demiP + d.mur - marge
                    && pieton.position.y < info.plafond
            }
            if(maintenant !== dedans)
            {
                dedans = maintenant
                if(dedans)
                {
                    view.interieur = info
                    ombres(false)
                }
                else
                {
                    if(view.interieur === info)
                        view.interieur = null
                    ombres(true)
                }
            }

            // toit et murs hauts masqués tant que la caméra, en route vers l'intérieur, est encore dehors
            if(view.interieurDernier === info && view.interieurMix > 0.02)
            {
                const c = view.camera.position.clone().sub(info.centre)
                const dansLaPiece = Math.abs(c.dot(info.axeX)) < info.demiL + 0.05
                    && Math.abs(c.dot(info.axeZ)) < info.demiP + 0.05
                    && view.camera.position.y < info.plafond
                haut.visible = dansLaPiece
            }
            else
                haut.visible = true
        }, 9)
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
        const arriveeDedans = le(3.6, sol + 0.3)
        const arriveeDehors = le(-0.9, 0.3)
        const capDedans = Math.atan2(axe.x, axe.z)
        const boutons = [
            () => { this.game.inputs.interactiveButtons.addItems(['interact']) },
            () => { this.game.inputs.interactiveButtons.removeItems(['interact']) },
            () => { this.game.inputs.interactiveButtons.removeItems(['interact']) }
        ]

        const entrer = this.game.interactivePoints.create(
            le(0, sol + 1.3),
            'Entrer',
            InteractivePoints.ALIGN_RIGHT,
            InteractivePoints.STATE_CONCEALED,
            () =>
            {
                const pieton = this.game.pieton
                this.game.inputs.interactiveButtons.clearItems()
                if(!pieton.actif)
                    pieton.descendre(true)
                pieton.placer(arriveeDedans)
                pieton.cap = capDedans
            },
            ...boutons
        )
        entrer.rayon = 4

        this.game.interactivePoints.create(
            le(2.3, sol + 1.3),
            'Sortir',
            InteractivePoints.ALIGN_RIGHT,
            InteractivePoints.STATE_CONCEALED,
            () =>
            {
                const pieton = this.game.pieton
                if(!pieton.actif)
                    return
                this.game.inputs.interactiveButtons.clearItems()
                pieton.placer(arriveeDehors)
                pieton.cap = capDedans + Math.PI
            },
            ...boutons
        )
    }

    setPoints()
    {
        for(const [ cle, items ] of this.references.getStartingWith('point'))
        {
            this.game.interactivePoints.create(
                items[0].position,
                ETIQUETTES[cle] ?? cle,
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
        // fontaine, arche, piste et piscine : chargés de la même façon, sans compter comme bâtiments
        for(const child of [ ...this.game.resources.yaniDecor.scene.children ])
        {
            const id = child.name
            this.items.set(id, new Batiment(child, id, { decor: true }))
        }
    }
}
