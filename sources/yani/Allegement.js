import * as THREE from 'three/webgpu'
import { Game } from '../Game/Game.js'

const CENTRE = new THREE.Vector3()

/**
 * Allègement du dessin (sprint 6 « vue-meteo » pour la vue lointaine, sprint 7 « fluidité » pour le téléphone).
 *
 * Chaque maillage coûte un appel de dessin, deux s'il porte une ombre ; sur un téléphone lent, c'est ce qui
 * limite les images par seconde (le processeur prépare chaque appel). Les objets sortent de la couche de la
 * caméra (layers), sans toucher à `visible` que gèrent les zones (Area.js) et les salles ; l'ombre suit, la
 * caméra de l'ombre prenant les couches de la caméra.
 *
 * - Vue lointaine (colline, phare, jumelles : View.loin > 0), toutes qualités : rayon de l'objet inférieur à
 *   `angle` × sa distance à la caméra, au-delà de `debut` mètres (quelques pixels à l'écran).
 * - Qualité basse (téléphones), le reste du temps :
 *   - un objet de moins d'un mètre de rayon (haltère, quille, livre, banc, affiche…) n'est plus dessiné au-delà
 *     des trois cinquièmes du brouillard, où il ne fait plus qu'une tache presque effacée en haut de l'écran ;
 *   - les objets de moins de 0,6 m de rayon et les plans (affiches, toiles) ne portent plus d'ombre : sur la
 *     carte d'ombre de 512 px de la qualité basse (0,22 m par texel), elle tenait en deux ou trois texels, et
 *     celle d'une affiche tombe sur le mur qui la porte ;
 *   - la carte d'ombre est refaite une image sur deux (les ombres fixes ne bougent pas : la carte et sa
 *     matrice changent ensemble ; celle de la voiture suit à 30 i/s au lieu de 60).
 *   Le personnage et la voiture conduite gardent tout. En qualité haute (ordinateur), rien ne change hors de
 *   la vue lointaine.
 *
 * La liste des maillages est refaite toutes les 4 s (îlots chargés à la demande, voitures garées, dégommables
 * remis en place) ; le test passe sur une tranche de la liste à chaque image, pour ne pas charger une image
 * plus qu'une autre.
 */
export class Allegement
{
    static PETIT = 1            // rayon (m) en dessous duquel un objet disparaît au loin, en qualité basse
    static PETIT_OMBRE = 0.6    // rayon (m) en dessous duquel il ne porte plus d'ombre, en qualité basse
    static MI_BRUME = 0.6       // au-delà de cette part du brouillard, plus de petits objets (qualité basse)
    static TRANCHES = 12        // la liste entière est passée en 12 images (0,2 s à 60 i/s)

    constructor()
    {
        this.game = Game.getInstance()
        this.liste = []             // { o, rayon, centre } : centre et rayon de la sphère englobante locale
        this.caches = new Set()     // sortis de la couche 0
        this.sansOmbre = new Set()  // castShadow retiré en qualité basse
        this.listeA = - Infinity
        this.curseur = 0
        this.image = 0
        this.reglages = [
            { debut: 70, angle: 0.012 },   // qualité haute
            { debut: 45, angle: 0.05 },    // qualité basse (téléphones) : mesuré, voir Fog.js
        ]

        this.game.quality.events.on('change', () => this.ombres())
    }

    /** maillages candidats : ni instanciés, ni animés par os, ni hors du test de champ */
    lister()
    {
        this.liste.length = 0
        // le personnage et la voiture conduite gardent toutes leurs pièces et leurs ombres
        const heros = [ this.game.pieton?.model, this.game.world?.visualVehicle?.model ]
        const parcourir = (o) =>
        {
            if(heros.includes(o))
                return
            this.ajouter(o)
            for(const enfant of o.children)
                parcourir(enfant)
        }
        parcourir(this.game.scene)
        // ce qui a quitté la scène depuis la dernière liste reprend sa couche (s'il revient, il sera dessiné)
        if(this.caches.size)
        {
            const presents = new Set(this.liste.map((item) => item.o))
            for(const o of [ ...this.caches ])
                if(!presents.has(o))
                    this.montrer(o)
        }
        this.curseur = 0
        this.ombres()
    }

    ajouter(o)
    {
        if(!o.isMesh || o.isInstancedMesh || o.isSkinnedMesh || o.frustumCulled === false || o.userData.allegementNon)
            return
        const g = o.geometry
        if(!g)
            return
        if(!g.boundingSphere)
            g.computeBoundingSphere?.()
        const bs = g.boundingSphere
        if(!bs || !isFinite(bs.radius))
            return
        this.liste.push({ o, rayon: bs.radius * o.matrixWorld.getMaxScaleOnAxis(), centre: bs.center })
    }

    /** qualité basse : les petits objets ne portent plus d'ombre ; qualité haute : on rend tout */
    ombres()
    {
        const basse = this.game.quality.level !== 0
        if(!basse)
        {
            for(const o of this.sansOmbre)
                o.castShadow = true
            this.sansOmbre.clear()
            return
        }
        for(const item of this.liste)
        {
            if((item.rayon < Allegement.PETIT_OMBRE || item.plan) && item.o.castShadow)
            {
                item.o.castShadow = false
                this.sansOmbre.add(item.o)
            }
        }
    }

    montrer(o)
    {
        o.layers.enable(0)
        this.caches.delete(o)
    }

    toutMontrer()
    {
        for(const o of this.caches)
            o.layers.enable(0)
        this.caches.clear()
    }

    /** qualité basse : carte d'ombre refaite une image sur deux */
    demiOmbre(basse)
    {
        const ombre = this.game.lighting?.light?.shadow
        if(!ombre)
            return
        if(basse)
        {
            ombre.autoUpdate = false
            this.image = (this.image + 1) % 2
            if(this.image === 0)
                ombre.needsUpdate = true
        }
        else if(!ombre.autoUpdate)
            ombre.autoUpdate = true
    }

    update(loin)
    {
        const game = this.game
        const basse = game.quality.level !== 0
        this.demiOmbre(basse)
        const actif = loin > 0.01 || basse
        if(!actif)
        {
            if(this.caches.size)
                this.toutMontrer()
            this.listeA = - Infinity
            return
        }

        const maintenant = game.ticker.elapsed
        if(maintenant - this.listeA > 4)
        {
            this.listeA = maintenant
            this.lister()
        }

        const camera = game.view.camera.position
        const R = this.reglages[basse ? 1 : 0]
        // qualité basse, vue normale : distance à la caméra au-delà de laquelle un petit objet disparaît
        const brume = game.fog
        const limite = brume ? brume.near.value + (brume.far.value - brume.near.value) * Allegement.MI_BRUME : Infinity

        const n = this.liste.length
        const pas = Math.ceil(n / Allegement.TRANCHES)
        const fin = Math.min(n, this.curseur + pas)
        for(let i = this.curseur; i < fin; i++)
        {
            const { o, rayon, centre } = this.liste[i]
            // géométrie remplacée, libérée ou objet retiré de la scène depuis la liste : on le laisse dessiné
            if(o.geometry?.boundingSphere?.center !== centre || !o.parent)
            {
                if(this.caches.has(o))
                    this.montrer(o)
                continue
            }
            CENTRE.copy(centre).applyMatrix4(o.matrixWorld)
            const distance = CENTRE.distanceTo(camera)
            const cacher = loin > 0.01
                ? distance > R.debut && rayon < distance * R.angle
                : rayon < Allegement.PETIT && distance > limite
            if(cacher && !this.caches.has(o) && o.layers.isEnabled(0))
            {
                o.layers.disable(0)
                this.caches.add(o)
            }
            else if(!cacher && this.caches.has(o))
                this.montrer(o)
        }
        this.curseur = fin >= n ? 0 : fin
    }
}
