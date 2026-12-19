import * as THREE from 'three/webgpu'
import { Game } from '../Game/Game.js'
import { projets } from './contenu/projets.ts'
import { t } from './langue.js'
import { InteractivePoints } from '../Game/InteractivePoints.js'
import layout from '../../blender/layout.json'

/**
 * La pêche, au bout du ponton de l'étang (blender/decor.py, zone « peche »).
 * Le point « Pêcher » lance la ligne. Le bouchon flotte, frétille de temps en temps, puis plonge :
 * il faut ferrer à ce moment-là (E, Entrée, ou le bouton à l'écran). Trop tôt, le poisson file ;
 * trop tard, il se décroche. Chaque prise est un projet de mon portfolio pro, et la collection
 * reste dans le navigateur. On range la canne avec Échap, le bouton, ou en s'éloignant.
 */

const CLE = 'yaniPeche'
// secondes pour ferrer quand ça mord : plus long au doigt (le bouton est plus lent à viser qu'une touche),
// et encore plus avec l'option « Gestes tolérants » du menu (Accessibilite.js)
const FENETRE = { clavier: 1.7, tactile: 2.4, tolerant: 4 }
const PORTEE = 5.4          // distance du lancer, devant le ponton
const DUREE_LANCER = 0.75
const DUREE_SAUT = 0.95
const HAUT = new THREE.Vector3(0, 1, 0)
const A = new THREE.Vector3()
const B = new THREE.Vector3()
const C = new THREE.Vector3()
const D = new THREE.Vector3()

function lire()
{
    try
    {
        const ids = JSON.parse(localStorage.getItem(CLE) || '[]')
        return new Set(ids.filter((id) => projets.some((p) => p.id === id)))
    }
    catch(e)
    {
        return new Set()
    }
}

function basique(couleur, options = {})
{
    const m = new THREE.MeshBasicNodeMaterial({ color: couleur, ...options })
    m.userData.prevent = true
    return m
}

export class Peche
{
    constructor()
    {
        this.game = Game.getInstance()
        this.etat = 'repos'         // repos, lancer, attente, touche, prise, pause (fiche fermée, canne en main)
        this.pris = lire()
        this.depuis = 0
        this.prochain = 0
        this.frissons = []

        this.setObjets()
        this.setInterface()
        this.setRampe()

        window.addEventListener('yani:contenu', (e) =>
        {
            if(e.detail?.piece === 'peche' && this.etat === 'repos')
                this.commencer()
        })
        // la fiche de la prise fermée (✕, Échap) : on ne relance pas tout seul (bug 5 de l'audit). La canne
        // reste en main ; « Lancer » (ou E) relance, « Ranger la canne » ou quelques pas la rangent.
        // « Relancer » dans la fiche, lui, relance tout de suite.
        window.addEventListener('yani:panneau-ferme', () =>
        {
            if(this.etat === 'prise')
                this.pause()
        })
        this.game.inputs.events.on('interact', (action) =>
        {
            if(action.active)
                this.ferrer()
        })
        this.game.ticker.events.on('tick', () => this.update(), 9)
        this.game.ticker.events.on('tick', () => this.setRive(), 15)
    }

    /**
     * Un second point « Pêcher » au pied du ponton, côté rive (sprint 5) : la voiture ne va pas au bout du
     * ponton, et la téléportation de la carte la pose ici (Arrivees.js). E lance la pêche comme au bout :
     * le personnage descend et se retrouve au bout du ponton.
     */
    setRive()
    {
        if(this.pointRive !== undefined || !this.game.interactivePoints)
            return
        const P = layout.peche
        this.pointRive = null
        if(!P)
            return
        const position = new THREE.Vector3(P.x0 + 1.6, 0.9, P.z)
        const boutons = this.game.inputs.interactiveButtons
        const item = this.game.interactivePoints.create(
            position,
            t({ fr: 'Pêcher', en: 'Go fishing' }),
            InteractivePoints.ALIGN_RIGHT,
            InteractivePoints.STATE_CONCEALED,
            () =>
            {
                boutons.clearItems()
                window.dispatchEvent(new CustomEvent('yani:contenu', { detail: { piece: 'peche', cle: 'peche' } }))
            },
            () => { boutons.addItems(['interact']) },
            () => { boutons.removeItems(['interact']) },
            () => { boutons.removeItems(['interact']) }
        )
        item.rayon = 3.6
        item.disponible = () => this.etat === 'repos' && !this.game.salle?.batiment
        this.pointRive = { item, x: position.x, z: position.z }
        this.game.ticker.events.on('tick', () =>
        {
            const voir = item.disponible()
            if(item.group.visible !== voir)
                item.group.visible = voir
        }, 15)
    }

    // ------------------------------------------------------------------ canne, ligne, bouchon, poisson

    /**
     * Le bout du ponton (blender/decor.py, « peche ») est une marche de 22 cm : en marchant, le
     * personnage restait coincé sur l'arête ; seule la course passait. Une rampe invisible de
     * 1,4 m, en pente de 8°, rejoint le dessus du ponton depuis la rive.
     */
    setRampe()
    {
        const RAPIER = this.game.RAPIER
        const monde = this.game.physics.world
        const P = layout.peche
        const dessus = 0.22         // hauteur du ponton (decor.py)
        const sol = 0.03            // la rive au pied du ponton
        const longueur = 1.4
        const pente = Math.atan2(dessus - sol, longueur)
        const demi = { x: longueur / 2 / Math.cos(pente), y: 0.05, z: P.w / 2 }
        // la rampe descend vers l'est (x croissant) : rotation négative autour de z
        const q = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), - pente)
        const milieu = { x: P.x0 + longueur / 2, y: (dessus + sol) / 2 }
        const corps = monde.createRigidBody(RAPIER.RigidBodyDesc.fixed())
        monde.createCollider(
            RAPIER.ColliderDesc.cuboid(demi.x, demi.y, demi.z)
                .setTranslation(milieu.x - Math.sin(pente) * demi.y, milieu.y - Math.cos(pente) * demi.y, P.z)
                .setRotation({ x: q.x, y: q.y, z: q.z, w: q.w })
                .setFriction(0.6)
                .setCollisionGroups(this.game.physics.categories.floor),
            corps
        )
    }

    setObjets()
    {
        this.groupe = new THREE.Group()
        this.groupe.visible = false

        const canne = new THREE.CylinderGeometry(0.012, 0.03, 2.4, 6)
        canne.translate(0, 1.2, 0)
        this.canne = new THREE.Mesh(canne, basique('#8a5a33'))
        const moulinet = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.05, 10), basique('#3d4558'))
        moulinet.rotation.z = Math.PI / 2
        moulinet.position.set(0.05, 0.35, 0)
        this.canne.add(moulinet)

        this.points = Array.from({ length: 24 }, () => new THREE.Vector3())
        const geometrie = new THREE.BufferGeometry().setFromPoints(this.points)
        this.ligne = new THREE.Line(geometrie, new THREE.LineBasicNodeMaterial({ color: '#eef4ff', transparent: true, opacity: 0.85 }))
        this.ligne.frustumCulled = false

        this.bouchon = new THREE.Group()
        const haut = new THREE.Mesh(new THREE.SphereGeometry(0.085, 12, 8, 0, Math.PI * 2, 0, Math.PI / 2), basique('#ff4b3e'))
        const bas = new THREE.Mesh(new THREE.SphereGeometry(0.085, 12, 8, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2), basique('#f6f4ee'))
        const antenne = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.16, 5), basique('#ffd34a'))
        antenne.position.y = 0.14
        this.bouchon.add(haut, bas, antenne)

        // les ronds dans l'eau : quand le bouchon tombe, quand ça mord
        this.ronds = [ 0, 1, 2 ].map(() =>
        {
            const rond = new THREE.Mesh(new THREE.RingGeometry(0.86, 1, 40), basique('#e9f6ff', { transparent: true, opacity: 0, depthWrite: false }))
            rond.rotation.x = - Math.PI / 2
            rond.userData.age = 9
            return rond
        })

        // le poisson qui sort de l'eau : corps, queue, nageoire, œil
        this.poisson = new THREE.Group()
        this.corpsPoisson = basique('#ff9a4a')
        const corps = new THREE.Mesh(new THREE.SphereGeometry(0.2, 14, 10), this.corpsPoisson)
        corps.scale.set(1.7, 0.75, 0.55)
        const queue = new THREE.Mesh(new THREE.ConeGeometry(0.16, 0.26, 4), this.corpsPoisson)
        queue.rotation.z = Math.PI / 2
        queue.scale.set(1, 1, 0.3)
        queue.position.x = -0.42
        const nageoire = new THREE.Mesh(new THREE.ConeGeometry(0.08, 0.16, 4), this.corpsPoisson)
        nageoire.position.set(-0.02, 0.17, 0)
        nageoire.scale.set(1, 1, 0.3)
        for(const cote of [ -1, 1 ])
        {
            const oeil = new THREE.Mesh(new THREE.SphereGeometry(0.03, 8, 6), basique('#141a2e'))
            oeil.position.set(0.24, 0.04, cote * 0.1)
            this.poisson.add(oeil)
        }
        this.poisson.add(corps, queue, nageoire)
        this.poisson.visible = false

        this.groupe.add(this.canne, this.ligne, this.bouchon, this.poisson, ...this.ronds)
        this.game.scene.add(this.groupe)
    }

    setInterface()
    {
        this.el = document.createElement('div')
        this.el.className = 'yani-peche'
        this.el.innerHTML = `
            <button type="button" class="ferrer"><span>${t({ fr: 'Ferrer', en: 'Strike' })}</span><small>E</small></button>
            <button type="button" class="ranger">${t({ fr: 'Ranger la canne', en: 'Put the rod away' })}</button>
        `
        this.el.inert = true    // caché : hors de portée de Tab et des lecteurs d'écran
        this.boutonFerrer = this.el.querySelector('.ferrer')
        this.boutonFerrer.addEventListener('click', () => this.ferrer())
        this.el.querySelector('.ranger').addEventListener('click', () => this.arreter())
        for(const type of [ 'pointerdown', 'pointerup', 'touchstart' ])
            this.el.addEventListener(type, (e) => e.stopPropagation())
        document.body.append(this.el)

        const style = document.createElement('style')
        style.textContent = `
            .yani-peche { position: fixed; left: 50%; bottom: 84px; transform: translate(-50%, 16px); z-index: 21;
                display: flex; gap: 10px; align-items: center; opacity: 0; pointer-events: none;
                transition: opacity 0.25s ease-in, transform 0.25s ease-in; }
            .yani-peche.visible { opacity: 1; transform: translate(-50%, 0); pointer-events: auto; }
            /* la fiche de la prise est ouverte : « Ferrer » ne reste pas derrière (bug 15 de l'audit) */
            .yani-peche.visible.sous-fiche { opacity: 0; pointer-events: none; }
            .yani-peche button { border: 0; cursor: pointer; font: 800 16px/1 "Nunito", system-ui, sans-serif; color: #0d1730; }
            .yani-peche .ferrer { display: flex; align-items: center; gap: 10px; padding: 14px 22px; border-radius: 999px;
                background: #6fc3ff; box-shadow: 0 8px 24px rgba(5, 8, 20, 0.45); transition: transform 0.2s ease-in, background 0.2s ease-in; }
            .yani-peche .ferrer small { padding: 3px 7px; border-radius: 6px; background: rgba(13, 23, 48, 0.18); font-size: 13px; }
            .yani-peche .ferrer.mord { background: #f2c14e; animation: yani-mord 0.28s ease-in-out infinite alternate; }
            @keyframes yani-mord { from { transform: scale(1); } to { transform: scale(1.12); } }
            .yani-peche .ranger { padding: 10px 14px; border-radius: 999px; background: rgba(16, 22, 44, 0.86); color: #eef1ff; font-weight: 700; font-size: 14px; }
            .yani-peche .ferrer:focus-visible, .yani-peche .ranger:focus-visible { outline: 2px solid #fff; outline-offset: 3px; }
            html.is-mode-touch .yani-peche .ferrer small { display: none; }
            @media (prefers-reduced-motion: reduce) { .yani-peche .ferrer.mord { animation: none; } }
        `
        document.head.append(style)
    }

    // ------------------------------------------------------------------ déroulé

    brancher()
    {
        const zone = this.game.world.batiments?.items.get('peche')
        const point = zone?.references.items.get('pointPeche')?.[0]
        if(!point)
            return false
        this.poste = point.position.clone()
        this.eau = this.game.water?.surfaceElevation ?? -0.3
        return true
    }

    indice(texte, duree = 2)
    {
        this.game.pieton?.montrerIndice(texte, duree)
    }

    commencer()
    {
        if(!this.poste && !this.brancher())
            return
        const pieton = this.game.pieton
        if(!pieton)
            return
        if(!pieton.actif)
            pieton.descendre(true)
        // au bout du ponton, face à l'ouest (vers le milieu de l'étang)
        const pose = this.poste.clone().setY(this.poste.y)
        pieton.placer(pose)
        pieton.vitesse?.set(0, 0, 0)
        pieton.cap = - Math.PI / 2
        this.pose = pieton.position.clone()

        this.groupe.visible = true
        this.el.classList.add('visible')
        this.el.inert = false
        this.indice(t({ fr: 'Attends que le bouchon plonge, puis ferre', en: 'Wait for the float to go under, then strike' }), 3)
        this.lancer()
    }

    lancer()
    {
        // depuis la pause (fiche fermée puis « Relancer », E ou « Lancer ») : l'indice de la pause s'en va
        if(this.etat === 'pause')
            this.game.pieton?.cacherIndice()
        this.etat = 'lancer'
        this.depuis = this.game.ticker.elapsed
        this.panneauOuvert = false
        this.el.classList.remove('sous-fiche')
        this.libelle(t({ fr: 'Ferrer', en: 'Strike' }))
        this.poisson.visible = false
        this.boutonFerrer.classList.remove('mord')
        // un peu à gauche ou à droite à chaque lancer
        const cote = (Math.random() - 0.5) * 2.4
        this.cible = this.pose.clone().add(new THREE.Vector3(- PORTEE - Math.random() * 1.2, 0, cote))
        this.cible.y = this.eau
    }

    attendre()
    {
        this.etat = 'attente'
        this.depuis = this.game.ticker.elapsed
        // la touche arrive entre 2,5 et 7 s ; avant, une ou deux fausses alertes
        this.prochain = this.depuis + 2.5 + Math.random() * 4.5
        this.frissons = []
        const n = Math.floor(Math.random() * 3)
        for(let i = 0; i < n; i++)
            this.frissons.push(this.depuis + 0.8 + Math.random() * (this.prochain - this.depuis - 1.2))
        this.ricochet(0.35)
        this.game.sons?.jouer('ploufPeche')
    }

    /** la fiche fermée sans « Relancer » : canne en main, ligne rentrée, le bouton devient « Lancer » */
    pause()
    {
        this.etat = 'pause'
        this.poisson.visible = false
        this.el.classList.remove('sous-fiche')
        this.libelle(t({ fr: 'Lancer', en: 'Cast' }))
        this.indice(this.game.pieton?.tactile?.()
            ? t({ fr: '« Lancer » pour une autre prise, « Ranger la canne » pour repartir', en: '"Cast" for another catch, "Put the rod away" to leave' })
            : t({ fr: 'E pour relancer, Échap pour ranger la canne', en: 'E to cast again, Esc to put the rod away' }), 3.5)
    }

    libelle(texte)
    {
        const span = this.boutonFerrer.querySelector('span')
        if(span.textContent !== texte)
            span.textContent = texte
    }

    /** fenêtre pour ferrer : au doigt plus large, et plus encore avec les gestes tolérants */
    fenetre()
    {
        if(this.game.accessibilite?.tolerant)
            return FENETRE.tolerant
        return this.game.pieton?.tactile?.() ? FENETRE.tactile : FENETRE.clavier
    }

    ferrer()
    {
        if(this.etat === 'pause')
            this.lancer()
        else if(this.etat === 'attente')
        {
            this.indice(t({ fr: 'Trop tôt, il a filé. Je relance.', en: 'Too early, it got away. Casting again.' }), 1.8)
            this.lancer()
        }
        else if(this.etat === 'touche')
        {
            this.prendre()
        }
    }

    prendre()
    {
        this.etat = 'prise'
        this.depuis = this.game.ticker.elapsed
        this.boutonFerrer.classList.remove('mord')

        // d'abord ce qu'on n'a pas encore ; quand tout est pris, n'importe lequel
        const restants = projets.filter((p) => !this.pris.has(p.id))
        const tirage = restants.length ? restants : projets
        this.projet = tirage[Math.floor(Math.random() * tirage.length)]
        this.nouveau = !this.pris.has(this.projet.id)
        this.pris.add(this.projet.id)
        try
        {
            localStorage.setItem(CLE, JSON.stringify([ ...this.pris ]))
        }
        catch(e) {}
        this.game.achievements.setProgress('peche', this.projet.id)

        this.corpsPoisson.color.set(this.projet.vedette ? '#f2c14e' : [ '#ff9a4a', '#6fc3ff', '#ff6f91', '#8fd8c0' ][this.pris.size % 4])
        this.poisson.visible = true
        this.ricochet(0.6)
        this.game.sons?.jouer('prisePeche')
    }

    montrerPrise()
    {
        const panneau = this.game.panneau
        const ouvrirPrise = (p, nouveau = false) => panneau.prise(p, {
            nouveau,
            nombre: this.pris.size,
            relancer: () => this.lancer(),
            collection: () => panneau.collection(this.pris, (q) => ouvrirPrise(q)),
        })
        this.el.classList.add('sous-fiche')
        ouvrirPrise(this.projet, this.nouveau)
    }

    arreter()
    {
        if(this.etat === 'repos')
            return
        this.etat = 'repos'
        this.groupe.visible = false
        this.poisson.visible = false
        this.el.classList.remove('visible', 'sous-fiche')
        this.el.inert = true
        this.boutonFerrer.classList.remove('mord')
        this.game.pieton?.cacherIndice()
    }

    ricochet(force)
    {
        const rond = this.ronds.reduce((a, b) => (a.userData.age > b.userData.age ? a : b))
        rond.userData.age = 0
        rond.userData.force = force
        rond.position.set(this.bouchon.position.x, this.eau + 0.01, this.bouchon.position.z)
    }

    // ------------------------------------------------------------------ chaque image

    update()
    {
        if(this.etat === 'repos')
            return

        const pieton = this.game.pieton
        const maintenant = this.game.ticker.elapsed
        const dt = this.game.ticker.delta

        // on s'éloigne, on remonte en voiture, on entre ailleurs : on range la canne
        if(!pieton?.actif || pieton.position.distanceTo(this.pose) > 1.4)
        {
            this.arreter()
            return
        }

        // la canne dans la main droite, pointée devant, vers le haut
        const cap = pieton.cap
        const devant = A.set(Math.sin(cap), 0, Math.cos(cap))
        const droite = B.set(devant.z, 0, - devant.x)
        this.canne.position.copy(pieton.position).addScaledVector(devant, 0.3).addScaledVector(droite, -0.28)
        this.canne.position.y += 0.95
        const tension = this.etat === 'touche' ? 0.25 + Math.sin(maintenant * 30) * 0.05 : 0
        this.canne.quaternion.setFromUnitVectors(HAUT, C.copy(devant).multiplyScalar(0.75 + tension).add(HAUT).normalize())
        const bout = this.canne.localToWorld(C.set(0, 2.4, 0))

        // le bouchon
        const ecoule = maintenant - this.depuis
        const b = this.bouchon.position
        if(this.etat === 'lancer')
        {
            const k = Math.min(1, ecoule / DUREE_LANCER)
            b.lerpVectors(bout, this.cible, k)
            b.y = THREE.MathUtils.lerp(bout.y, this.eau, k) + Math.sin(k * Math.PI) * 2.2
            if(k >= 1)
                this.attendre()
        }
        else if(this.etat === 'attente')
        {
            b.copy(this.cible)
            b.y = this.eau + Math.sin(maintenant * 2.1) * 0.015
            for(const f of this.frissons)
                if(maintenant > f && maintenant < f + 0.22)
                    b.y -= 0.045
            if(this.frissons.length && maintenant > this.frissons[0] + 0.22)
            {
                this.frissons.shift()
                this.ricochet(0.2)
            }
            if(maintenant > this.prochain)
            {
                this.etat = 'touche'
                this.depuis = maintenant
                this.boutonFerrer.classList.add('mord')
                this.fenetreTouche = this.fenetre()
                this.indice(t({ fr: 'Ça mord ! Ferre !', en: 'A bite! Strike now!' }), this.fenetreTouche)
                this.ricochet(0.5)
                this.game.sons?.jouer('touchePeche')
            }
        }
        else if(this.etat === 'touche')
        {
            b.copy(this.cible)
            b.x += Math.sin(maintenant * 23) * 0.04
            b.y = this.eau - 0.11
            if(ecoule > 0.4 && this.ronds.every((r) => r.userData.age > 0.35))
                this.ricochet(0.35)
            if(ecoule > this.fenetreTouche)
            {
                this.indice(t({ fr: 'Raté, il s\'est décroché', en: 'Missed, it slipped off' }), 1.6)
                this.lancer()
            }
        }
        else if(this.etat === 'prise')
        {
            // le poisson sort de l'eau et vole jusqu'au ponton, le bouchon avec lui
            const k = Math.min(1, ecoule / DUREE_SAUT)
            const arrivee = D.copy(pieton.position).addScaledVector(devant, 0.7)
            arrivee.y += 1.1
            this.poisson.position.lerpVectors(this.cible, arrivee, k)
            this.poisson.position.y = THREE.MathUtils.lerp(this.eau, arrivee.y, k) + Math.sin(k * Math.PI) * 2.4
            this.poisson.rotation.set(Math.sin(maintenant * 18) * 0.5, cap + Math.PI / 2, Math.sin(maintenant * 14) * 0.3 + (1 - k) * 0.9)
            b.copy(this.poisson.position).y += 0.12
            if(k >= 1 && !this.panneauOuvert)
            {
                this.panneauOuvert = true
                this.montrerPrise()
            }
            if(k < 1)
                this.panneauOuvert = false
        }
        else if(this.etat === 'pause')
        {
            // ligne rentrée : le bouchon pend sous le bout de la canne
            b.copy(bout)
            b.y -= 0.55 + Math.sin(maintenant * 2.4) * 0.02
        }
        this.bouchon.rotation.z = this.etat === 'touche' ? Math.sin(maintenant * 19) * 0.35 : Math.sin(maintenant * 1.7) * 0.08

        // la ligne : du bout de la canne au bouchon, avec un peu de mou
        const mou = this.etat === 'touche' || this.etat === 'prise' || this.etat === 'pause' ? 0.05 : 0.5
        const positions = this.ligne.geometry.attributes.position
        for(let i = 0; i < this.points.length; i++)
        {
            const s = i / (this.points.length - 1)
            const p = this.points[i].lerpVectors(bout, b, s)
            positions.setXYZ(i, p.x, p.y - Math.sin(s * Math.PI) * mou, p.z)
        }
        positions.needsUpdate = true

        // ronds dans l'eau
        for(const rond of this.ronds)
        {
            rond.userData.age += dt
            const age = rond.userData.age
            const vie = 1.3
            rond.visible = age < vie
            if(!rond.visible)
                continue
            const r = 0.12 + age * 0.9 * (0.6 + rond.userData.force)
            rond.scale.setScalar(r)
            rond.material.opacity = (1 - age / vie) * 0.75 * Math.min(1, rond.userData.force * 2.5)
        }
    }
}
