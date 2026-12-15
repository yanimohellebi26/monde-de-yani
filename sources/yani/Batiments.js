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

        super(model)

        this.id = id
        this.centre = centre
        this.images = images
        if(!options.decor)
            this.events.on('boundingIn', () => this.game.achievements.setProgress('areas', id))

        this.setHaut()
        this.setPorte()
        this.setPoints()
        this.setImages()
    }

    setHaut()
    {
        const haut = this.references.items.get('haut')?.[0]
        if(!haut)
            return

        this.haut = haut
        const y = haut.position.y
        let levee = 0
        let vitesse = 0

        // on entre : le toit et les murs hauts s'envolent ; on sort : ils retombent avec un rebond
        this.game.ticker.events.on('tick', () =>
        {
            const cible = this.isIn ? 1 : 0
            const dt = Math.min(this.game.ticker.delta, 1 / 20)
            if(cible === 1)
            {
                vitesse += dt * 3.2
                levee = Math.min(1, levee + vitesse * dt)
                if(levee >= 1) vitesse = 0
            }
            else
            {
                // ressort amorti
                vitesse += (-levee * 90 - vitesse * 9) * dt
                levee = Math.max(-0.02, levee + vitesse * dt)
                if(Math.abs(levee) < 0.0005 && Math.abs(vitesse) < 0.01) { levee = 0; vitesse = 0 }
            }
            haut.position.y = y + levee * 24
            haut.visible = levee < 0.98
        })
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
