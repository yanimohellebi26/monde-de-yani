import * as THREE from 'three/webgpu'
import { Fn, mix, texture as echantillon, uv, vec3, vec4 } from 'three/tsl'
import { Game } from '../Game/Game.js'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'
import { langue, anglais, t, mot, decimal } from './langue.js'
import { films } from './contenu/films.ts'
import { albums } from './contenu/musique.ts'
import { dessins } from './contenu/dessins.ts'
import { machines } from './contenu/gym.ts'
import { oeuvres } from './contenu/anime.ts'
import { livres } from './contenu/livres.ts'
import { mesJeux } from './contenu/jeux.ts'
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

/** une image de static/ posée telle quelle (pages du livre du CV, affiches des projets) ; chargée une fois pour les deux faces */
function photo(mesh, src, poser = materiauDehors)
{
    if(!photos.has(src))
        photos.set(src, loader.loadAsync(src))
    photos.get(src).then((texture) => poser(mesh, texture)).catch(() => {})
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

/**
 * dans les salles : l'image telle quelle. Elle suit quand même le cercle de l'intro : sans lui, une affiche
 * de salle (12 Angry Men, au cinéma) flottait seule sur le fond quadrillé, hors du cercle (audit, bug 7).
 */
function materiau(mesh, texture)
{
    preparer(texture)
    const game = Game.getInstance()
    const m = new THREE.MeshBasicNodeMaterial()
    m.outputNode = Fn(() =>
    {
        const couleur = echantillon(texture, uv()).rgb.toVar()
        couleur.assign(MeshDefaultMaterial.revealDiscardNodeBuilder(game, couleur))
        return vec4(couleur, 1)
    })()
    m.userData.prevent = true
    mesh.material = m
}

/**
 * dehors (CV, projets, écriteau de la pêche, chrono) : l'image suit la lumière du jour et de la nuit,
 * se fond dans le brouillard et apparaît avec le cercle de l'intro, comme le reste de l'île.
 * Une part de l'image reste telle quelle pour que le texte se lise encore la nuit.
 */
const LISIBLE = 0.4

function materiauDehors(mesh, texture, eclairage = null)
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
        // lumière propre à l'affiche (lampes du livre du CV), avant le brouillard
        if(eclairage)
            couleur.assign(eclairage(couleur, brut))
        couleur.assign(game.fog.strength.mix(couleur, game.fog.color))
        couleur.assign(MeshDefaultMaterial.revealDiscardNodeBuilder(game, couleur))
        return vec4(couleur, 1)
    })()
    m.userData.prevent = true
    mesh.material = m
}

/**
 * le livre du CV, au centre de la place (blender/bellecour.py) : comme les autres affiches du dehors, plus la
 * lumière de ses deux lampes de lecture. Ils s'allument avec les lampadaires (game.halos.allumage) et posent
 * chacun une tache chaude qui descend du haut de l'affiche ; entre les taches, l'image reste dans la nuit.
 */
function materiauPanneauCv(mesh, texture)
{
    const game = Game.getInstance()
    const allumage = game.halos?.allumage
    const tache = (centre) =>
    {
        const d = uv().x.sub(centre).mul(3.4)
        return d.mul(d).negate().exp()
    }
    // v = 0 en haut de l'affiche (UV d'un glTF) : la lumière faiblit vers le bas
    const projecteurs = allumage
        ? tache(0.25).add(tache(0.75)).min(1).mul(uv().y.mul(-0.35).add(1)).mul(allumage).mul(0.95)
        : null
    materiauDehors(mesh, texture, projecteurs ? (couleur, brut) => mix(couleur, brut.mul(vec3(1.06, 0.93, 0.7)), projecteurs) : null)
    // lu de loin et de biais depuis la voiture : filtrage anisotrope plus fort que pour les petites affiches
    texture.anisotropy = 8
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
        img.crossOrigin = 'anonymous' // les couvertures viennent d'autres sites : sans ça, la toile ne peut pas devenir une texture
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
    // image absente ou site injoignable : une couverture dessinée, avec le titre
    if(src)
    {
        loader.load(src, (texture) => materiau(mesh, texture), undefined, () => couverture(mesh, null, titre, sousTitre, fond))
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

let textureStatut = null

function ecranStatut(mesh)
{
    // l'écran géant du dehors et le poste de contrôle de la salle montrent la même image
    if(textureStatut)
        return materiau(mesh, textureStatut)
    const texture = textureStatut = toile(1024, 576, (ctx, w, h) =>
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

// ------------------------------------------------------------------ présentoirs des salles

const livresTries = [ ...livres ].sort((a, b) => b.note - a.note || (b.coupDeCoeur ? 1 : 0) - (a.coupDeCoeur ? 1 : 0))
const albumsTries = [ ...albums ].sort((a, b) => (b.coupDeCoeur ? 1 : 0) - (a.coupDeCoeur ? 1 : 0) || b.note - a.note)

/** dessine une image dans un cadre en la recadrant (remplit le cadre, coupe ce qui dépasse) */
function recadree(ctx, img, x, y, w, h)
{
    const r = Math.max(w / img.width, h / img.height)
    const sw = w / r
    const sh = h / r
    ctx.drawImage(img, (img.width - sw) / 2, (img.height - sh) / 2, sw, sh, x, y, w, h)
}

/** une toile dessinée tout de suite, puis redessinée quand ses images sont arrivées */
function toileAvecImages(mesh, largeur, hauteur, sources, dessiner)
{
    const images = sources.map(() => null)
    const texture = toile(largeur, hauteur, (ctx, w, h) => dessiner(ctx, w, h, images))
    materiau(mesh, texture)
    sources.forEach((src, i) =>
    {
        if(!src)
            return
        image(src).then((img) =>
        {
            images[i] = img
            texture.userData.redessiner()
        }).catch(() => {})
    })
}

/** le grand livre ouvert du lutrin : la couverture du livre préféré à gauche, sa fiche à droite */
function lutrin(mesh)
{
    const livre = livresTries[0]
    const src = livre.couverture ?? cover('livre', livre.titre, livre.auteur)?.img
    toileAvecImages(mesh, 1024, 584, [ src ], (ctx, w, h, [ img ]) =>
    {
        ctx.fillStyle = '#f4ead2'
        ctx.fillRect(0, 0, w, h)
        // la pliure
        const g = ctx.createLinearGradient(w / 2 - 60, 0, w / 2 + 60, 0)
        g.addColorStop(0, 'rgba(120, 90, 50, 0)')
        g.addColorStop(0.5, 'rgba(120, 90, 50, 0.45)')
        g.addColorStop(1, 'rgba(120, 90, 50, 0)')
        ctx.fillStyle = g
        ctx.fillRect(w / 2 - 60, 0, 120, h)
        if(img)
            recadree(ctx, img, 110, 52, 320, 480)
        else
        {
            ctx.fillStyle = '#2a3f7a'
            ctx.fillRect(110, 52, 320, 480)
        }
        ctx.strokeStyle = '#8a6a3a'
        ctx.lineWidth = 4
        ctx.strokeRect(110, 52, 320, 480)
        ctx.textAlign = 'left'
        ctx.fillStyle = '#8a6a3a'
        ctx.font = `800 30px ${POLICE}`
        ctx.fillText(anglais ? 'FAVOURITE BOOK' : 'LIVRE PRÉFÉRÉ', 570, 110)
        ctx.fillStyle = '#2a2118'
        ctx.font = `800 52px ${POLICE}`
        const y = lignes(ctx, livre.titre, 570, 200, 400, 58)
        ctx.font = `600 32px ${POLICE}`
        ctx.fillStyle = '#5a4a36'
        ctx.fillText(livre.auteur, 570, y + 6)
        ctx.fillStyle = '#c9862a'
        ctx.font = `700 54px ${POLICE}`
        ctx.fillText(etoiles(livre.note), 570, y + 84)
        ctx.fillStyle = '#b9ad94'
        for(let k = 0; k < 4; k++)
            ctx.fillRect(570, y + 130 + k * 30, k === 3 ? 210 : 370, 6)
    })
}

/** le tableau de scores de la salle de sport : chaque machine et sa barre de charge */
function tableauMachines(mesh)
{
    materiau(mesh, toile(1024, 620, (ctx, w, h) =>
    {
        ctx.fillStyle = '#10151f'
        ctx.fillRect(0, 0, w, h)
        ctx.fillStyle = '#ffb347'
        ctx.textAlign = 'left'
        ctx.font = `900 58px ${POLICE}`
        ctx.fillText(anglais ? 'MY MACHINES' : 'MES MACHINES', 44, 84)
        ctx.fillRect(44, 104, w - 88, 6)
        const liste = machines.filter((m) => m.pr).slice(0, 6)
        const max = Math.max(...liste.map((m) => m.pr.kg), 1)
        let y = 176
        for(const m of liste)
        {
            ctx.fillStyle = CREME
            ctx.font = `700 34px ${POLICE}`
            ctx.textAlign = 'left'
            ctx.fillText(mot(m.nom), 44, y)
            ctx.fillStyle = '#263046'
            ctx.fillRect(470, y - 28, 360, 30)
            ctx.fillStyle = m.favori ? '#ffb347' : '#8fd8c0'
            ctx.fillRect(470, y - 28, 360 * m.pr.kg / max, 30)
            ctx.textAlign = 'right'
            ctx.font = `800 34px ${POLICE}`
            ctx.fillText(`${m.pr.kg} kg`, w - 44, y)
            y += 76
        }
    }))
}

/** la page de manuscrit du pupitre : une page de papier, le titre du dernier texte s'il y en a un */
function manuscrit(mesh)
{
    materiau(mesh, toile(768, 528, (ctx, w, h) =>
    {
        ctx.fillStyle = '#f6ecd4'
        ctx.fillRect(0, 0, w, h)
        ctx.fillStyle = '#e9dcbc'
        ctx.fillRect(0, 0, w, 14)
        ctx.fillRect(0, h - 14, w, 14)
        ctx.fillStyle = '#3a2d1e'
        ctx.textAlign = 'center'
        ctx.font = `italic 700 54px Georgia, serif`
        ctx.fillText(anglais ? 'My writing' : 'Mes textes', w / 2, 96)
        ctx.strokeStyle = '#8a6a3a'
        ctx.lineWidth = 3
        ctx.beginPath()
        ctx.moveTo(w / 2 - 130, 122)
        ctx.lineTo(w / 2 + 130, 122)
        ctx.stroke()
        // les lignes d'écriture : des traits à la plume, de longueurs inégales
        ctx.strokeStyle = '#4a3b2a'
        ctx.lineWidth = 4
        ctx.lineCap = 'round'
        const longueurs = [ 0.92, 0.86, 0.95, 0.6, 0, 0.9, 0.97, 0.82, 0.9, 0.45 ]
        longueurs.forEach((l, k) =>
        {
            if(!l)
                return
            const y = 176 + k * 34
            ctx.beginPath()
            ctx.moveTo(70 + (k === 0 || k === 5 ? 40 : 0), y)
            ctx.lineTo(70 + (w - 140) * l, y)
            ctx.stroke()
        })
    }))
}

/** le tableau des scores de l'arcade : mes jeux, chacun à sa couleur */
function tableauJeux(mesh)
{
    materiau(mesh, toile(900, 660, (ctx, w, h) =>
    {
        ctx.fillStyle = '#0c0820'
        ctx.fillRect(0, 0, w, h)
        // trame d'écran cathodique
        ctx.fillStyle = 'rgba(255, 255, 255, 0.035)'
        for(let y = 0; y < h; y += 6)
            ctx.fillRect(0, y, w, 2)
        ctx.textAlign = 'center'
        ctx.fillStyle = '#ff6fd2'
        ctx.font = `900 64px ${POLICE}`
        ctx.fillText(anglais ? 'MY GAMES' : 'MES JEUX', w / 2, 92)
        ctx.textAlign = 'left'
        let y = 176
        mesJeux.slice(0, 6).forEach((jeu, k) =>
        {
            ctx.fillStyle = '#8f86c9'
            ctx.font = `800 40px ${POLICE}`
            ctx.fillText(`${k + 1}`, 60, y)
            ctx.fillStyle = jeu.couleur
            ctx.fillRect(112, y - 32, 14, 38)
            ctx.font = `800 44px ${POLICE}`
            ctx.fillText(jeu.titre.toUpperCase(), 146, y)
            y += 80
        })
    }))
}

/** un écran de code : des lignes colorées, sans texte lisible à cette taille */
function ecranCode(mesh, graine)
{
    materiau(mesh, toile(512, 280, (ctx, w, h) =>
    {
        ctx.fillStyle = '#0d1424'
        ctx.fillRect(0, 0, w, h)
        ctx.fillStyle = '#1a2440'
        ctx.fillRect(0, 0, w, 26)
        const teintes = [ '#8fd8c0', '#8fb8ff', '#f2c14e', '#ff8fa3', '#c9cfe8' ]
        let n = graine * 7 + 3
        const hasard = () => (n = (n * 16807) % 2147483647) / 2147483647
        for(let k = 0; k < 11; k++)
        {
            let x = 22 + Math.floor(hasard() * 3) * 26
            const y = 46 + k * 20
            const morceaux = 1 + Math.floor(hasard() * 4)
            for(let m = 0; m < morceaux; m++)
            {
                const l = 30 + hasard() * 90
                ctx.fillStyle = teintes[Math.floor(hasard() * teintes.length)]
                ctx.fillRect(x, y, l, 8)
                x += l + 12
            }
        }
    }))
}

/** la télé du salon anime : l'affiche de l'œuvre la mieux classée, sur fond flouté */
function teleAnime(mesh)
{
    const oeuvre = oeuvres.find((o) => o.type === 'anime' && o.tier === 'S') ?? oeuvres[0]
    const src = oeuvre?.image ?? cover(oeuvre?.type, oeuvre?.recherche ?? oeuvre?.titre)?.img
    toileAvecImages(mesh, 768, 432, [ src ], (ctx, w, h, [ img ]) =>
    {
        const g = ctx.createLinearGradient(0, 0, w, h)
        g.addColorStop(0, '#2a1230')
        g.addColorStop(1, '#101a3a')
        ctx.fillStyle = g
        ctx.fillRect(0, 0, w, h)
        if(img)
        {
            ctx.globalAlpha = 0.35
            recadree(ctx, img, 0, 0, w, h)
            ctx.globalAlpha = 1
            const hh = h - 40
            const ww = hh * img.width / img.height
            ctx.drawImage(img, 36, 20, ww, hh)
        }
        ctx.fillStyle = CREME
        ctx.textAlign = 'left'
        ctx.font = `800 40px ${POLICE}`
        lignes(ctx, oeuvre?.titre ?? '', 340, 190, 400, 46)
        ctx.fillStyle = '#ff6b6b'
        ctx.font = `900 34px ${POLICE}`
        ctx.fillText(anglais ? 'TIER S' : 'RANG S', 340, 120)
    })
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

const ECRANS_LABO = { Graphe: 'xai-graph', Hemicycle: 'hemicycle-12', Nuage: 'point-cloud-3d', Rag: 'course-assistant-m1' }

export function remplirImage(piece, slot, mesh)
{
    if(piece === 'cv')
        return photo(mesh, `yani/affiches/livre-${langue}.webp`, materiauPanneauCv)
    if(piece.startsWith('projet-'))
        return photo(mesh, `yani/affiches/${piece.slice(7)}-${langue}.webp`)
    // bornes du labo IA (blender/archipel.py) : la capture du projet, la même que sur sa fiche
    if(piece === 'labo')
        return ECRANS_LABO[slot] ? photo(mesh, `yani/projets/${ECRANS_LABO[slot]}.webp`, materiau) : undefined
    if(piece === 'peche' && slot === 'Panneau')
        return ecriteauPeche(mesh)
    if(piece === 'sport' && slot === 'Chrono')
        return tableauChrono(mesh)
    if(piece === 'cine')
    {
        if(slot === 'Ecran')
            return ecranCine(mesh)
        // Film0..2 : le totem « à l'affiche » de la salle ; Affiche0..1 : les vitrines du dehors
        const film = filmsTries[slot.startsWith('Film') ? Number(slot.slice(4)) : slot === 'Affiche0' ? 0 : 1] ?? filmsTries[0]
        return couverture(mesh, film.affiche ?? cover('film', film.titre, String(film.annee))?.img, anglais && film.titreEn ? film.titreEn : film.titre, String(film.annee))
    }
    if(piece === 'disques')
    {
        // Vedette0..1 : le bac des coups de cœur ; Pochette0..17 : le mur
        const album = slot.startsWith('Vedette') ? albumsTries[Number(slot.slice(7))] : albums[Number(slot.replace('Pochette', ''))]
        if(album)
            return couverture(mesh, album.pochette ?? cover('album', album.artiste, album.titre)?.img, album.titre, album.artiste, '#2c3e6b')
        return couverture(mesh, null, '♪', '', '#2c3e6b')
    }
    if(piece === 'musee')
        return toileMusee(mesh, slot === 'Vedette' ? 0 : Number(slot.replace('Toile', '')))
    if(piece === 'gym' && slot === 'Records')
        return tableauRecords(mesh)
    if(piece === 'gym' && slot === 'Machines')
        return tableauMachines(mesh)
    if(piece === 'biblio' && slot === 'Lutrin')
        return lutrin(mesh)
    if(piece === 'biblio' && slot.startsWith('Podium'))
    {
        const livre = livresTries[Number(slot.slice(6))]
        if(livre)
            return couverture(mesh, livre.couverture ?? cover('livre', livre.titre, livre.auteur)?.img, livre.titre, livre.auteur, '#2a3f7a')
        return
    }
    if(piece === 'anime' && slot === 'Tele')
        return teleAnime(mesh)
    if(piece === 'arcade' && slot === 'Scores')
        return tableauJeux(mesh)
    if(piece === 'ecrits' && slot === 'Manuscrit')
        return manuscrit(mesh)
    if(piece === 'bureau' && slot === 'Ecran')
        return ecranStatut(mesh)
    if(piece === 'bureau' && slot.startsWith('Moniteur'))
        return ecranCode(mesh, Number(slot.slice(8)))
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

// pour les tableaux tenus par d'autres modules (CarFoot.js, Circuit.js)
export { toile, materiauDehors }
