import * as THREE from 'three/webgpu'
import { Fn, mix, texture as echantillon, uv, vec4 } from 'three/tsl'
import { Game } from '../Game/Game.js'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'
import { langue, anglais, t, mot, decimal } from './langue.js'
import { films } from './contenu/films.ts'
import { albums } from './contenu/musique.ts'
import { dessins } from './contenu/dessins.ts'
import { machines } from './contenu/gym.ts'
import { oeuvres } from './contenu/anime.ts'
import { cover } from './contenu/covers.ts'
import { loadStatus, texte } from './contenu/statut.ts'

/**
 * Remplit les plans « image… » des bâtiments : pochettes, affiches, toiles, tableaux.
 * Les UV viennent d'un glTF : texture.flipY = false.
 */

const POLICE = '"Nunito", "Segoe UI", system-ui, sans-serif'
const NUIT = '#141a2e'
const CREME = '#f6ecd8'
const OR = '#f2c14e'

const loader = new THREE.TextureLoader()
const photos = new Map()

/** une image de static/ posée telle quelle (affiches du CV et des projets) ; chargée une fois pour les deux faces */
function photo(mesh, src)
{
    if(!photos.has(src))
        photos.set(src, loader.loadAsync(src))
    photos.get(src).then((texture) => materiauDehors(mesh, texture)).catch(() => {})
}

function ecriteauPeche(mesh)
{
    materiauDehors(mesh, toile(580, 240, (ctx, w, h) =>
    {
        ctx.fillStyle = '#2a3f7a'
        ctx.fillRect(0, 0, w, h)
        ctx.strokeStyle = OR
        ctx.lineWidth = 8
        ctx.strokeRect(10, 10, w - 20, h - 20)
        // un poisson stylisé à gauche
        ctx.fillStyle = '#6fc3ff'
        ctx.beginPath()
        ctx.ellipse(118, 120, 62, 34, 0, 0, Math.PI * 2)
        ctx.fill()
        ctx.beginPath()
        ctx.moveTo(170, 120)
        ctx.lineTo(214, 88)
        ctx.lineTo(214, 152)
        ctx.closePath()
        ctx.fill()
        ctx.fillStyle = NUIT
        ctx.beginPath()
        ctx.arc(88, 110, 7, 0, Math.PI * 2)
        ctx.fill()
        ctx.fillStyle = CREME
        ctx.textAlign = 'left'
        ctx.textBaseline = 'alphabetic'
        ctx.font = `900 72px ${POLICE}`
        ctx.fillText(anglais ? 'FISHING' : 'PÊCHE', 240, 122)
        ctx.font = `700 30px ${POLICE}`
        ctx.fillStyle = OR
        ctx.fillText(anglais ? 'catch my projects' : 'mes projets à pêcher', 242, 172)
    }))
}

function preparer(texture)
{
    texture.flipY = false
    texture.colorSpace = THREE.SRGBColorSpace
    texture.anisotropy = 4
}

/** dans les salles : l'image telle quelle */
function materiau(mesh, texture)
{
    preparer(texture)
    mesh.material = new THREE.MeshBasicNodeMaterial({ map: texture })
    mesh.material.userData.prevent = true
}

/**
 * dehors (CV, projets, écriteau de la pêche, chrono) : l'image suit la lumière du jour et de la nuit,
 * se fond dans le brouillard et apparaît avec le cercle de l'intro, comme le reste de l'île.
 * Une part de l'image reste telle quelle pour que le texte se lise encore la nuit.
 */
const LISIBLE = 0.4

function materiauDehors(mesh, texture)
{
    preparer(texture)
    const game = Game.getInstance()
    const m = new THREE.MeshBasicNodeMaterial()
    m.outputNode = Fn(() =>
    {
        const brut = echantillon(texture, uv()).rgb
        // la teinte de la lumière, plafonnée à 1 : la nuit très bleue (intensité 3,4) ne fait pas briller l'affiche
        const teinte = game.lighting.colorUniform.mul(game.lighting.intensityUniform).mul(0.8).min(1)
        const eclaire = brut.mul(teinte)
        const couleur = mix(eclaire, brut, LISIBLE).toVar()
        couleur.assign(game.fog.strength.mix(couleur, game.fog.color))
        couleur.assign(MeshDefaultMaterial.revealDiscardNodeBuilder(game, couleur))
        return vec4(couleur, 1)
    })()
    m.userData.prevent = true
    mesh.material = m
}

// les affiches sont dessinées sur canvas : si Nunito n'est pas encore chargée, le texte sort dans la
// police de secours et y reste. On redessine chaque toile une fois la police arrivée.
const policesPretes = document.fonts?.load
    ? Promise.all([ 400, 700, 900 ].map((graisse) => document.fonts.load(`${graisse} 32px "Nunito"`))).catch(() => {})
    : Promise.resolve()
let policesChargees = false
policesPretes.then(() => { policesChargees = true })

function toile(largeur, hauteur, dessiner)
{
    const canvas = document.createElement('canvas')
    canvas.width = largeur
    canvas.height = hauteur
    const ctx = canvas.getContext('2d')
    dessiner(ctx, largeur, hauteur)
    const texture = new THREE.CanvasTexture(canvas)
    texture.userData.redessiner = () =>
    {
        dessiner(ctx, largeur, hauteur)
        texture.needsUpdate = true
    }
    if(!policesChargees)
        policesPretes.then(() => texture.userData.redessiner())
    return texture
}

function image(src)
{
    return new Promise((resolve, reject) =>
    {
        const img = new Image()
        img.onload = () => resolve(img)
        img.onerror = reject
        img.src = src
    })
}

function lignes(ctx, texte, x, y, largeurMax, hauteurLigne)
{
    const mots = texte.split(' ')
    let ligne = ''
    for(const mot of mots)
    {
        const essai = ligne ? `${ligne} ${mot}` : mot
        if(ctx.measureText(essai).width > largeurMax && ligne)
        {
            ctx.fillText(ligne, x, y)
            ligne = mot
            y += hauteurLigne
        }
        else
            ligne = essai
    }
    ctx.fillText(ligne, x, y)
    return y + hauteurLigne
}

function etoiles(note)
{
    const pleines = Math.floor(note)
    return '★'.repeat(pleines) + (note - pleines >= 0.5 ? '½' : '')
}

function couverture(mesh, src, titre, sousTitre, fond = NUIT)
{
    if(src)
    {
        loader.load(src, (texture) => materiau(mesh, texture))
        return
    }
    materiau(mesh, toile(512, 512, (ctx, w, h) =>
    {
        ctx.fillStyle = fond
        ctx.fillRect(0, 0, w, h)
        ctx.fillStyle = CREME
        ctx.font = `800 46px ${POLICE}`
        ctx.textAlign = 'center'
        const y = lignes(ctx, titre, w / 2, h * 0.42, w * 0.8, 54)
        ctx.font = `500 30px ${POLICE}`
        ctx.fillStyle = OR
        ctx.fillText(sousTitre ?? '', w / 2, y + 12)
    }))
}

// ------------------------------------------------------------------ cinéma

const filmsTries = [ ...films ].sort((a, b) => (b.coupDeCoeur ? 1 : 0) - (a.coupDeCoeur ? 1 : 0) || b.note - a.note)

let ecran = null
let ecranToile = null    // une seule toile (texture et matériau) pour l'écran : on la redessine à chaque film
let ecranFilm = null
let ecranImage = null    // l'affiche du film à l'écran, gardée pour pouvoir redessiner la toile

/** met un film à l'écran du cinéma (appelé par le panneau « Programmation ») */
export function afficherFilm(film)
{
    if(ecran)
        ecranCine(ecran, film)
}

function dessinerFilm(ctx, w, h, film, img = null)
{
    const g = ctx.createLinearGradient(0, 0, w, h)
    g.addColorStop(0, '#0d1226')
    g.addColorStop(1, '#2a1f4f')
    ctx.fillStyle = g
    ctx.fillRect(0, 0, w, h)
    ctx.textAlign = 'left'
    ctx.fillStyle = OR
    ctx.font = `700 34px ${POLICE}`
    ctx.fillText(anglais ? 'NOW SHOWING' : 'À L\'AFFICHE', 400, 110)
    ctx.fillStyle = CREME
    ctx.font = `800 76px ${POLICE}`
    const y = lignes(ctx, anglais && film.titreEn ? film.titreEn : film.titre, 400, 200, 760, 80)
    ctx.font = `500 34px ${POLICE}`
    ctx.fillStyle = '#c9cfe8'
    ctx.fillText(`${film.realisateur}, ${film.annee}`, 400, y + 10)
    ctx.fillStyle = OR
    ctx.font = `700 52px ${POLICE}`
    ctx.fillText(etoiles(film.note), 400, y + 80)
    if(img)
    {
        const hh = 440
        ctx.drawImage(img, 40, 36, hh * img.width / img.height, hh)
    }
}

function ecranCine(mesh, film = filmsTries[0])
{
    ecranFilm = film
    ecranImage = null
    if(ecran !== mesh || !ecranToile)
    {
        ecran = mesh
        ecranToile = toile(1216, 512, (ctx, w, h) => dessinerFilm(ctx, w, h, ecranFilm, ecranImage))
        materiau(mesh, ecranToile)
    }
    else
        ecranToile.userData.redessiner()
    const src = film.affiche ?? cover('film', film.titre, String(film.annee))?.img
    if(src)
    {
        image(src).then((img) =>
        {
            // un autre film a pu être choisi pendant le chargement de l'affiche
            if(ecranFilm !== film)
                return
            ecranImage = img
            ecranToile.userData.redessiner()
        }).catch(() => {})
    }
}

// ------------------------------------------------------------------ musée

function toileMusee(mesh, index)
{
    const dessin = dessins[index]
    if(dessin?.image)
    {
        loader.load(dessin.image, (texture) => materiau(mesh, texture))
        return
    }
    // cadre encore vide : une toile claire au cadre pointillé, sans faux titre
    materiau(mesh, toile(512, 380, (ctx, w, h) =>
    {
        ctx.fillStyle = '#efe6d2'
        ctx.fillRect(0, 0, w, h)
        ctx.strokeStyle = '#b9ad94'
        ctx.lineWidth = 3
        ctx.setLineDash([ 14, 10 ])
        ctx.strokeRect(28, 28, w - 56, h - 56)
        ctx.setLineDash([])
        ctx.fillStyle = '#8c7f66'
        ctx.textAlign = 'center'
        ctx.font = `700 34px ${POLICE}`
        ctx.fillText(anglais ? 'Empty frame' : 'Cadre libre', w / 2, h / 2 + 12)
    }))
}

// ------------------------------------------------------------------ salle de sport

function tableauRecords(mesh)
{
    materiau(mesh, toile(768, 504, (ctx, w, h) =>
    {
        ctx.fillStyle = '#12182b'
        ctx.fillRect(0, 0, w, h)
        ctx.fillStyle = OR
        ctx.font = `800 44px ${POLICE}`
        ctx.fillText('RECORDS', 40, 70)
        ctx.font = `600 32px ${POLICE}`
        let y = 132
        for(const m of machines.filter((m) => m.pr).slice(0, 6))
        {
            ctx.fillStyle = CREME
            ctx.fillText(mot(m.nom), 40, y)
            ctx.fillStyle = m.favori ? OR : '#8fd8c0'
            ctx.textAlign = 'right'
            ctx.fillText(`${m.pr.kg} kg × ${m.pr.reps}`, w - 40, y)
            ctx.textAlign = 'left'
            y += 60
        }
    }))
}

// ------------------------------------------------------------------ anime

function tierList(mesh)
{
    const couleurs = { S: '#ff6b6b', A: '#ffb347', B: '#f2e06b', C: '#8fd8c0' }
    materiau(mesh, toile(900, 620, (ctx, w, h) =>
    {
        ctx.fillStyle = '#1b2033'
        ctx.fillRect(0, 0, w, h)
        const tiers = [ 'S', 'A', 'B', 'C' ]
        const rh = h / tiers.length
        tiers.forEach((tier, i) =>
        {
            const y = i * rh
            ctx.fillStyle = couleurs[tier]
            ctx.fillRect(0, y + 4, 110, rh - 8)
            ctx.fillStyle = '#1b2033'
            ctx.font = `900 72px ${POLICE}`
            ctx.textAlign = 'center'
            ctx.fillText(tier, 55, y + rh / 2 + 26)
            ctx.textAlign = 'left'
            ctx.fillStyle = CREME
            ctx.font = `700 28px ${POLICE}`
            const titres = oeuvres.filter((o) => o.tier === tier).map((o) => o.titre)
            lignes(ctx, titres.join(' · '), 136, y + 50, w - 160, 36)
        })
    }))
}

// ------------------------------------------------------------------ bureau

// même source que le panneau du bureau (contenu/statut.ts) : l'écran et le panneau disent la même chose
let live = null
const ecransBureau = []

function redessinerBureau()
{
    for(const texture of ecransBureau)
        texture.userData.redessiner?.()
}

function suivreStatut()
{
    if(ecransBureau.length > 1)
        return
    const charger = () =>
    {
        if(document.hidden)
            return
        loadStatus().then((l) =>
        {
            live = l
            redessinerBureau()
        })
    }
    charger()
    // statut.ts garde la réponse 5 minutes ; onglet caché : on ne demande rien
    setInterval(charger, 5 * 60000)
    document.addEventListener('visibilitychange', charger)
}

function ecranStatut(mesh)
{
    const texture = toile(1024, 576, (ctx, w, h) =>
    {
        const s = live?.view ?? { titre: live ? (anglais ? 'Status unknown' : 'Statut inconnu') : '…', couleur: '#6f7688', glyphe: '…' }
        ctx.fillStyle = '#0b1020'
        ctx.fillRect(0, 0, w, h)
        ctx.fillStyle = s.couleur
        ctx.beginPath()
        ctx.arc(110, 120, 26, 0, Math.PI * 2)
        ctx.fill()
        ctx.font = `800 40px ${POLICE}`
        ctx.fillText(anglais ? 'LIVE' : 'EN DIRECT', 160, 134)
        ctx.font = `900 150px ${POLICE}`
        ctx.fillText(s.glyphe, 80, 340)
        ctx.fillStyle = CREME
        ctx.font = `800 84px ${POLICE}`
        ctx.fillText(s.titre, 80, 450)
        ctx.font = `500 40px ${POLICE}`
        ctx.fillStyle = '#c9cfe8'
        const detail = texte(live?.s?.detail)
        if(detail)
            ctx.fillText(detail, 80, 515)
    })
    materiau(mesh, texture)
    ecransBureau.push(texture)
    suivreStatut()
}

function tableauBureau(mesh)
{
    const texture = toile(800, 520, (ctx, w, h) =>
    {
        ctx.fillStyle = '#f7f7f2'
        ctx.fillRect(0, 0, w, h)
        ctx.fillStyle = '#2a3f7a'
        ctx.font = `800 46px ${POLICE}`
        ctx.fillText(anglais ? 'This week' : 'Cette semaine', 40, 72)
        ctx.font = `600 32px ${POLICE}`
        const m = live?.s?.maintenant ?? {}
        // seules les lignes remplies dans statut.json ; rien de rempli : le tableau le dit simplement
        const lignesTexte = [
            [ 'apprend', t({ fr: 'J\'apprends', en: 'Learning' }) ], [ 'lit', t({ fr: 'Je lis', en: 'Reading' }) ], [ 'ecoute', t({ fr: 'J\'écoute', en: 'Listening to' }) ], [ 'regarde', t({ fr: 'Je regarde', en: 'Watching' }) ],
        ].map(([ cle, label ]) => [ label, texte(m[cle]) ]).filter(([ , v ]) => v)
        let y = 150
        if(!lignesTexte.length)
        {
            ctx.fillStyle = '#7a8296'
            ctx.fillText(live ? (anglais ? 'Nothing pinned up yet.' : 'Rien d\'épinglé pour l\'instant.') : '…', 40, y)
            return
        }
        for(const [ label, valeur ] of lignesTexte)
        {
            ctx.fillStyle = '#e0483f'
            ctx.fillText('•', 40, y)
            ctx.fillStyle = '#1f2536'
            ctx.fillText(anglais ? `${label}: ${valeur}` : `${label} : ${valeur}`, 76, y)
            y += 70
        }
    })
    materiau(mesh, texture)
    ecransBureau.push(texture)
    suivreStatut()
}

// ------------------------------------------------------------------ piste : tableau du chrono

const chrono = { texture: null, meilleur: null, dernier: null, cible: 24 }

function dessinerChrono(ctx, w, h)
{
    const f = (s) => s ? `${decimal(s)} s` : (anglais ? '--.-- s' : '--,-- s')
    ctx.fillStyle = '#0b1020'
    ctx.fillRect(0, 0, w, h)
    // petites lampes du tableau
    ctx.fillStyle = '#16203a'
    for(let x = 12; x < w; x += 24)
        for(let y = 12; y < h; y += 24)
            ctx.fillRect(x - 3, y - 3, 6, 6)
    ctx.textAlign = 'left'
    ctx.fillStyle = '#8fb8ff'
    ctx.font = `800 38px ${POLICE}`
    ctx.fillText(anglais ? 'BEST LAP' : 'MEILLEUR TOUR', 50, 80)
    ctx.fillStyle = OR
    ctx.font = `900 150px ${POLICE}`
    ctx.fillText(f(chrono.meilleur), 44, 228)
    ctx.fillStyle = '#c9cfe8'
    ctx.font = `700 40px ${POLICE}`
    ctx.fillText(anglais ? `Last: ${f(chrono.dernier)}` : `Dernier : ${f(chrono.dernier)}`, 50, 320)
    ctx.textAlign = 'right'
    ctx.fillText(anglais ? `To beat: ${chrono.cible} s` : `À battre : ${chrono.cible} s`, w - 50, 320)
}

/** met à jour le tableau d'affichage de la piste (appelé par Piste.js) */
export function majChrono(meilleur, dernier, cible)
{
    chrono.meilleur = meilleur
    chrono.dernier = dernier
    chrono.cible = cible ?? chrono.cible
    chrono.texture?.userData.redessiner()
}

function tableauChrono(mesh)
{
    chrono.texture = toile(1024, 412, dessinerChrono)
    materiauDehors(mesh, chrono.texture)
}

// ------------------------------------------------------------------ aiguillage

export function remplirImage(piece, slot, mesh)
{
    if(piece === 'cv')
        return photo(mesh, `yani/affiches/cv-${langue}.webp`)
    if(piece.startsWith('projet-'))
        return photo(mesh, `yani/affiches/${piece.slice(7)}-${langue}.webp`)
    if(piece === 'peche' && slot === 'Panneau')
        return ecriteauPeche(mesh)
    if(piece === 'sport' && slot === 'Chrono')
        return tableauChrono(mesh)
    if(piece === 'cine')
    {
        if(slot === 'Ecran')
            return ecranCine(mesh)
        const film = filmsTries[slot === 'Affiche0' ? 0 : 1]
        return couverture(mesh, film.affiche ?? cover('film', film.titre, String(film.annee))?.img, anglais && film.titreEn ? film.titreEn : film.titre, String(film.annee))
    }
    if(piece === 'disques')
    {
        const album = albums[Number(slot.replace('Pochette', ''))]
        if(album)
            return couverture(mesh, album.pochette ?? cover('album', album.artiste, album.titre)?.img, album.titre, album.artiste, '#2c3e6b')
        return couverture(mesh, null, '♪', '', '#2c3e6b')
    }
    if(piece === 'musee')
        return toileMusee(mesh, Number(slot.replace('Toile', '')))
    if(piece === 'gym' && slot === 'Records')
        return tableauRecords(mesh)
    if(piece === 'anime' && slot === 'Tierlist')
        return tierList(mesh)
    if(piece === 'bureau' && slot === 'Statut')
        return ecranStatut(mesh)
    if(piece === 'bureau' && slot === 'Tableau')
        return tableauBureau(mesh)
    if(piece === 'ecrits' && slot === 'Tableau')
    {
        return materiau(mesh, toile(640, 440, (ctx, w, h) =>
        {
            ctx.fillStyle = '#b98a5a'
            ctx.fillRect(0, 0, w, h)
            const notes = [ [ 60, 60, -0.06 ], [ 330, 80, 0.05 ], [ 120, 250, 0.04 ], [ 380, 260, -0.05 ] ]
            for(const [ x, y, a ] of notes)
            {
                ctx.save()
                ctx.translate(x + 100, y + 70)
                ctx.rotate(a)
                ctx.fillStyle = '#fff6df'
                ctx.fillRect(-100, -70, 200, 140)
                ctx.fillStyle = '#e0483f'
                ctx.beginPath()
                ctx.arc(0, -58, 9, 0, Math.PI * 2)
                ctx.fill()
                ctx.fillStyle = '#9aa3b5'
                for(let k = 0; k < 4; k++)
                    ctx.fillRect(-78, -30 + k * 24, k === 3 ? 90 : 156, 6)
                ctx.restore()
            }
        }))
    }
}
