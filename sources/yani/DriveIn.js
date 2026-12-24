import * as THREE from 'three/webgpu'
import { Fn, mix, texture as echantillon, uv, vec4 } from 'three/tsl'
import { Game } from '../Game/Game.js'
import { InteractivePoints } from '../Game/InteractivePoints.js'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'
import { anglais, t } from './langue.js'
import { films } from './contenu/films.ts'
import { cover } from './contenu/covers.ts'
import layout from '../../blender/layout.json'

/**
 * Le drive-in à l'est du cinéma : la toile de l'écran (le portique est dans blender/biomes.py) montre l'affiche
 * d'un film de la liste du cinéma (contenu/films.ts, une liste d'exemple). Deux coups de klaxon rapprochés près
 * de l'esplanade (événement window « yani:klaxon », envoyé par la conduite), ou E à pied au pied de l'écran,
 * passent au film suivant. La toile brille la nuit, avec les lampadaires.
 */

const POLICE = '"Nunito", "Segoe UI", system-ui, sans-serif'
const OR = '#f2c14e'
const CREME = '#f6ecd8'
const DOUBLE = 1.6          // deux klaxons à moins de 1,6 s d'écart
const RAYON = 24            // klaxon entendu à moins de 24 m du centre de l'esplanade
const FONDS = {
    'Science-fiction': [ '#0b1640', '#3a2a7a' ],
    'Animation': [ '#103a4a', '#2f8a7a' ],
    'Drame': [ '#2a1420', '#6a2a3a' ],
    'Thriller': [ '#101418', '#4a1e1e' ],
    'Action': [ '#141a2e', '#5a3a14' ],
    'Comédie': [ '#2a2010', '#8a5a1a' ],
    'Fantasy': [ '#142a18', '#4a6a2a' ],
}

const filmsTries = [ ...films ].sort((a, b) => (b.coupDeCoeur ? 1 : 0) - (a.coupDeCoeur ? 1 : 0) || b.note - a.note)

export class DriveIn
{
    constructor()
    {
        this.game = Game.getInstance()
        this.S = layout.spots?.drivein
        if(!this.S?.ecran || !filmsTries.length)
            return

        this.index = 0
        this.image = null
        this.dernierKlaxon = - Infinity

        this.setEcran()
        this.afficher(0)
        this.setKlaxon()
        this.setPoint()
    }

    setEcran()
    {
        const E = this.S.ecran
        const canvas = document.createElement('canvas')
        canvas.width = 1024
        canvas.height = 576
        this.ctx = canvas.getContext('2d')
        this.texture = new THREE.CanvasTexture(canvas)
        this.texture.colorSpace = THREE.SRGBColorSpace
        this.texture.anisotropy = 8

        // la toile éclairée par le jour, puis lumineuse la nuit (le projecteur), dans le brouillard comme le reste
        const game = this.game
        const allumage = game.halos?.allumage
        const material = new THREE.MeshBasicNodeMaterial()
        material.outputNode = Fn(() =>
        {
            const brut = echantillon(this.texture, uv()).rgb
            const teinte = game.lighting.colorUniform.mul(game.lighting.intensityUniform).mul(0.8).min(1)
            const couleur = mix(brut.mul(teinte), brut, 0.45).toVar()
            if(allumage)
                couleur.assign(mix(couleur, brut.mul(1.25), allumage))
            couleur.assign(game.fog.strength.mix(couleur, game.fog.color))
            couleur.assign(MeshDefaultMaterial.revealDiscardNodeBuilder(game, couleur))
            return vec4(couleur, 1)
        })()
        material.userData.prevent = true

        const geometry = new THREE.PlaneGeometry(E.largeur, E.hauteur)
        this.ecran = new THREE.Mesh(geometry, material)
        // angle de Blender (sens antihoraire vu du dessus, 0 = face au sud) = rotation y de three
        this.ecran.rotation.y = THREE.MathUtils.degToRad(E.angle)
        this.ecran.position.set(E.x, E.bas + E.hauteur / 2, E.z)
        this.ecran.translateZ(0.06)
        this.game.scene.add(this.ecran)
    }

    film()
    {
        return filmsTries[this.index % filmsTries.length]
    }

    afficher(index)
    {
        this.index = index
        this.image = null
        const film = this.film()
        this.dessiner()
        const src = film.affiche ?? cover('film', film.titre, String(film.annee))?.img
        if(src)
        {
            const img = new Image()
            img.crossOrigin = 'anonymous'
            img.onload = () =>
            {
                if(this.film() !== film)
                    return
                this.image = img
                this.dessiner()
            }
            img.src = src
        }
        // la police de l'interface peut arriver après le premier dessin
        document.fonts?.load?.(`800 64px "Nunito"`).then(() => this.dessiner()).catch(() => {})
    }

    dessiner()
    {
        const ctx = this.ctx
        const w = ctx.canvas.width, h = ctx.canvas.height
        const film = this.film()
        const [ a, b ] = FONDS[film.genre] ?? [ '#0d1226', '#2a1f4f' ]
        const g = ctx.createLinearGradient(0, 0, w, h)
        g.addColorStop(0, a)
        g.addColorStop(1, b)
        ctx.fillStyle = g
        ctx.fillRect(0, 0, w, h)
        // halo du projecteur
        const r = ctx.createRadialGradient(w * 0.62, h * 0.45, 20, w * 0.62, h * 0.45, w * 0.6)
        r.addColorStop(0, 'rgba(255, 240, 200, 0.16)')
        r.addColorStop(1, 'rgba(255, 240, 200, 0)')
        ctx.fillStyle = r
        ctx.fillRect(0, 0, w, h)

        let x0 = 70
        if(this.image)
        {
            const hh = h - 120
            const ww = hh * this.image.width / this.image.height
            ctx.drawImage(this.image, 60, 60, ww, hh)
            x0 = 60 + ww + 50
        }
        ctx.textAlign = 'left'
        ctx.fillStyle = OR
        ctx.font = `800 30px ${POLICE}`
        ctx.fillText(anglais ? 'TONIGHT AT THE DRIVE-IN' : 'CE SOIR AU DRIVE-IN', x0, 110)
        ctx.fillStyle = CREME
        ctx.font = `900 66px ${POLICE}`
        const titre = anglais && film.titreEn ? film.titreEn : film.titre
        let y = 190
        let ligne = ''
        for(const mot of titre.split(' '))
        {
            const essai = ligne ? `${ligne} ${mot}` : mot
            if(ctx.measureText(essai).width > w - x0 - 50 && ligne)
            {
                ctx.fillText(ligne, x0, y)
                y += 70
                ligne = mot
            }
            else
                ligne = essai
        }
        ctx.fillText(ligne, x0, y)
        ctx.font = `600 30px ${POLICE}`
        ctx.fillStyle = '#d3d8ee'
        ctx.fillText(`${film.realisateur} · ${film.annee}`, x0, y + 56)
        ctx.fillStyle = OR
        ctx.font = `700 44px ${POLICE}`
        const plein = Math.floor(film.note)
        ctx.fillText('★'.repeat(plein) + (film.note - plein >= 0.5 ? '½' : ''), x0, y + 116)
        ctx.font = `600 24px ${POLICE}`
        ctx.fillStyle = 'rgba(246, 236, 216, 0.7)'
        ctx.fillText(anglais ? 'Honk twice for the next film' : 'Deux coups de klaxon : film suivant', x0, h - 50)
        this.texture.needsUpdate = true
    }

    suivant()
    {
        this.afficher(this.index + 1)
        this.game.sons?.jouer('bobine')
    }

    setKlaxon()
    {
        const S = this.S
        window.addEventListener('yani:klaxon', (e) =>
        {
            const { x, z } = e.detail ?? {}
            if(x === undefined || Math.hypot(x - S.x, z - S.z) > RAYON)
                return
            const maintenant = performance.now() / 1000
            if(maintenant - this.dernierKlaxon < DOUBLE)
            {
                this.dernierKlaxon = - Infinity
                this.suivant()
            }
            else
                this.dernierKlaxon = maintenant
        })
    }

    /** à pied : E au pied de l'écran */
    setPoint()
    {
        const E = this.S.ecran
        const a = THREE.MathUtils.degToRad(E.angle)
        // 3 m devant l'écran, du côté des voitures
        const position = new THREE.Vector3(E.x + Math.sin(a) * 3, 0.6, E.z + Math.cos(a) * 3)
        const boutons = this.game.inputs.interactiveButtons
        const point = this.game.interactivePoints.create(
            position,
            t({ fr: 'Film suivant', en: 'Next film' }),
            InteractivePoints.ALIGN_RIGHT,
            InteractivePoints.STATE_CONCEALED,
            () =>
            {
                boutons.clearItems()
                this.suivant()
                boutons.addItems(['interact'])
            },
            () => { boutons.addItems(['interact']) },
            () => { boutons.removeItems(['interact']) },
            () => { boutons.removeItems(['interact']) }
        )
        point.rayon = 2.4
        point.disponible = () => !!this.game.pieton?.actif
    }
}
