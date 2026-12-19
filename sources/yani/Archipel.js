import * as THREE from 'three/webgpu'
import { color, float, Fn, uv, vec4 } from 'three/tsl'
import { Game } from '../Game/Game.js'
import { InteractivePoints } from '../Game/InteractivePoints.js'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'
import { Batiment } from './Batiments.js'
import { t } from './langue.js'
import layout from '../../blender/layout.json'
import genere from '../../blender/genere.json'

/**
 * L'îlot du phare (blender/archipel.py), chargé à la demande.
 *
 * Au démarrage, seule une silhouette de 200 triangles est chargée (phare et labo en quelques volumes, sans
 * collision). Le modèle complet et ses collisions arrivent quand le joueur passe à moins de `charger` mètres
 * du pont de l'îlot ; au-delà de `cacher` mètres, ils sont retirés de la scène et de la physique, et la
 * silhouette revient. Les distances sont dans blender/layout.json (archipel.streaming).
 *
 * Le labo est un bâtiment comme ceux de l'île (classe Batiment) : « Entrer » devant sa porte ouvre sa salle
 * (Salle.js), ses quatre bornes y ouvrent la fiche d'un projet publié. Il naît après le démarrage : ses points
 * sont montrés à la main et il s'inscrit auprès de Batiments pour la proposition d'entrer en voiture.
 * Il ne compte pas dans les bâtiments visités : le guide et le succès restent à neuf, îlot chargé ou non.
 */
const POSTES = {
    graphe: { projet: 'xai-graph', nom: { fr: 'Graphes et explicabilité', en: 'Graphs and explainability' } },
    hemicycle: { projet: 'hemicycle-12', nom: { fr: 'Hémicycle 12', en: 'Hémicycle 12' } },
    nuage: { projet: 'point-cloud-3d', nom: { fr: 'Nuages de points 3D', en: '3D point clouds' } },
    rag: { projet: 'course-assistant-m1', nom: { fr: 'Assistant de cours RAG', en: 'RAG course assistant' } },
}

// hauteur de la lanterne du phare (H_FUT + 1,45 dans blender/archipel.py)
const HAUTEUR_FEU = 12.45

export class Archipel
{
    constructor()
    {
        this.game = Game.getInstance()

        const ilot = layout.archipel?.ilots.find((i) => i.charge === 'demande')
        const pont = genere.ponts.find((p) => p.route === ilot?.pont)
        if(!ilot || !pont)
            return

        this.ilot = ilot
        this.pont = pont
        this.distances = layout.archipel.streaming
        // leger : silhouette seule ; chargement ; complet : modèle et collisions ; cache : modèle chargé mais retiré
        this.etat = 'leger'
        this.zones = new Map()
        this.points = []
        this.distance = Infinity

        this.setMateriaux()
        this.setSilhouette()
        this.setFeu()

        let compte = 0
        this.game.ticker.events.on('tick', () =>
        {
            if(this.feu?.visible)
                this.feu.rotation.y += this.game.ticker.delta * 0.45
            if(++compte % 10 === 0)
                this.surveiller()
            this.updatePostes()
        }, 15)
    }

    /** position du joueur (à pied ou en voiture) */
    joueur()
    {
        const game = this.game
        return game.pieton?.actif ? game.pieton.position : game.player?.position
    }

    setMateriaux()
    {
        // cylindre de verre autour du nuage de points
        const verre = new MeshDefaultMaterial({
            colorNode: color('#cfeefa'),
            alphaNode: float(0.26),
            transparent: true,
            hasWater: false,
            hasCoreShadows: false,
            hasLightBounce: false,
        })
        verre.depthWrite = false
        this.game.materials.save('verreLabo', verre)
    }

    setSilhouette()
    {
        const url = `yani/ilot-no-silhouette-draco.glb?cb=${__EMPREINTE__}`
        this.game.resourcesLoader.load([ [ 'silhouette', url, 'gltf' ] ]).then(({ silhouette }) =>
        {
            this.silhouette = this.game.objects.add({ model: silhouette.scene }, null).visual.object3D
            this.silhouette.visible = this.etat !== 'complet'
        }).catch(() => {})
    }

    /** deux faisceaux qui tournent en haut du phare, allumés avec les lampadaires */
    setFeu()
    {
        const allumage = this.game.halos.allumage
        const longueur = 26
        const geometry = new THREE.CylinderGeometry(0.3, 1.7, longueur, 10, 1, true)
        geometry.rotateZ(Math.PI * 0.5)
        geometry.translate(longueur / 2, 0, 0)

        const material = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending })
        material.outputNode = Fn(() => vec4(color('#ffd9a0').mul(1.3), uv().y.pow(1.8).mul(0.22).mul(allumage)))()
        material.fog = false

        this.feu = new THREE.Group()
        this.feu.position.set(this.ilot.phare.x, HAUTEUR_FEU, this.ilot.phare.z)
        for(const angle of [ 0, Math.PI ])
        {
            const faisceau = new THREE.Mesh(geometry, material)
            faisceau.rotation.order = 'YXZ'
            faisceau.rotation.set(0, angle, - 0.05)
            this.feu.add(faisceau)
        }
        this.feu.visible = false
        this.game.scene.add(this.feu)
    }

    /** distance du joueur au tablier du pont de l'îlot, puis chargement, retrait ou retour du modèle */
    surveiller()
    {
        const p = this.joueur()
        if(!p)
            return
        const [ ax, az ] = this.pont.a
        const [ bx, bz ] = this.pont.b
        const ux = bx - ax, uz = bz - az
        const k = Math.max(0, Math.min(1, ((p.x - ax) * ux + (p.z - az) * uz) / (ux * ux + uz * uz)))
        this.distance = Math.hypot(p.x - (ax + ux * k), p.z - (az + uz * k))

        if(this.feu)
            this.feu.visible = this.game.halos.allumage.value > 0.01

        if(this.distance < this.distances.charger)
        {
            if(this.etat === 'leger')
                this.charger()
            else if(this.etat === 'cache')
                this.montrer(true)
        }
        else if(this.distance > this.distances.cacher && this.etat === 'complet')
            this.montrer(false)
    }

    charger()
    {
        this.etat = 'chargement'
        const url = `yani/ilot-no-draco.glb?cb=${__EMPREINTE__}`
        this.game.resourcesLoader.load([ [ 'ilot', url, 'gltf' ] ]).then(({ ilot }) =>
        {
            const points = this.game.interactivePoints
            const avant = points.items.length
            for(const child of [ ...ilot.scene.children ])
                this.zones.set(child.name, new Batiment(child, child.name, { decor: true }))
            this.setLabo()
            // un point créé après l'ouverture du jeu naît caché (« Entrer », « Sortir », les bornes) :
            // on le montre comme le fait Reveal pour les autres
            if(!points.temporaryHidden)
                for(const item of points.items.slice(avant))
                    item.show()
            // les points se tournent vers la caméra seulement quand elle bouge : ceux-ci arrivent après
            for(const item of points.items.slice(avant))
                item.group.rotation.y = this.game.view.spherical.theta
            this.etat = 'complet'
            if(this.silhouette)
                this.silhouette.visible = false
        }).catch(() =>
        {
            // réseau coupé : la silhouette reste, on réessaiera au prochain passage
            this.etat = 'leger'
        })
    }

    montrer(oui)
    {
        for(const zone of this.zones.values())
            for(const object of zone.objects.items)
            {
                if(oui)
                    this.game.objects.enable(object)
                else
                    this.game.objects.disable(object)
            }
        this.etat = oui ? 'complet' : 'cache'
        if(this.silhouette)
            this.silhouette.visible = !oui
        if(this.labo)
            this.labo.absent = !oui
        this.game.interactivePoints.needsTest = true
    }

    setLabo()
    {
        const zone = this.zones.get('labo')
        if(!zone)
            return
        this.labo = zone
        this.game.world.batiments?.suivreContact(zone)

        for(const [ cle, items ] of zone.references.getStartingWith('expo'))
        {
            const poste = POSTES[cle]
            if(!poste)
                continue
            const item = this.game.interactivePoints.create(
                items[0].position,
                t(poste.nom),
                InteractivePoints.ALIGN_RIGHT,
                InteractivePoints.STATE_CONCEALED,
                () =>
                {
                    this.game.inputs.interactiveButtons.clearItems()
                    window.dispatchEvent(new CustomEvent('yani:contenu', { detail: { piece: `projet-${poste.projet}`, cle: 'projet' } }))
                },
                () => { this.game.inputs.interactiveButtons.addItems(['interact']) },
                () => { this.game.inputs.interactiveButtons.removeItems(['interact']) },
                () => { this.game.inputs.interactiveButtons.removeItems(['interact']) }
            )
            item.rayon = 1.9
            // comme les présentoirs des autres salles : proposé seulement dans la pièce
            item.disponible = () => this.etat === 'complet' && this.game.salle?.batiment === zone
            this.points.push(item)
        }
    }

    /** les bornes n'existent que dans la pièce : de dehors (toit effacé), on ne voit pas leurs lueurs */
    updatePostes()
    {
        if(!this.points.length)
            return
        const dedans = this.etat === 'complet' && this.game.salle?.batiment === this.labo
        for(const item of this.points)
            if(item.group.visible !== dedans)
                item.group.visible = dedans
    }
}
