import { Game } from '../Game/Game.js'
import { t } from './langue.js'
import './tactile.css'

/**
 * Commandes tactiles, sur le modèle des jeux mobiles (PUBG Mobile).
 *
 * - Moitié gauche de l'écran : un joystick apparaît sous le pouce. Analogique sur 360°, avec une
 *   zone morte, il revient au centre quand on lâche. À pied, le pousser loin vers le haut
 *   verrouille la course (on lâche, le personnage continue de courir) ; reposer le pouce à gauche
 *   la déverrouille.
 *   À pied, il dirige le personnage par rapport à la caméra. En voiture, gauche et droite tournent,
 *   le haut accélère, le bas freine puis recule.
 * - Moitié droite : glisser un doigt fait tourner la caméra (à pied, derrière le personnage : à
 *   gauche, à droite, en haut, en bas), pincer à deux doigts zoome.
 * - Boutons à droite : sauter, courir (turbo en voiture, pousser en patins), freiner, patins, vue, et les
 *   boutons de contexte du moteur (Interagir, Descendre ou Monter, Débloquer).
 *
 * Les boutons passent par les actions du clavier (suspensions, boost, brake, patins) : le saut à
 * hauteur variable, le frein et le turbo marchent comme avec une touche maintenue.
 */

const ZONE_MORTE = 0.15

function distance(a, b)
{
    return Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY)
}

function trouver(liste, id)
{
    for(const touche of liste)
        if(touche.identifier === id)
            return touche
    return null
}

export class Tactile
{
    constructor(inputs)
    {
        this.inputs = inputs
        this.game = Game.getInstance()

        // lu par Player (voiture) et Pieton (marche)
        this.x = 0
        this.y = 0
        this.verrou = false

        this.joystick = { id: null, ox: 0, oy: 0, rayon: 60, debut: 0, bouge: 0, versVerrou: false }
        this.camera = { id: null, x: 0, y: 0 }
        this.pince = null
        this.enJeu = false
        this.branche = false
        this.aPied = null

        this.setDom()
        this.setBoutons()
        this.setEcoute()
        this.redimensionner()
        addEventListener('resize', () => this.redimensionner())

        this.game.ticker.events.on('tick', () => this.update(), 0)

        // téléphone ou tablette sans souris : le mode tactile d'emblée (la fiche d'aide montre les bons gestes)
        if(matchMedia('(pointer: coarse)').matches && !matchMedia('(any-pointer: fine)').matches)
            inputs.updateMode(inputs.constructor.MODE_TOUCH)
    }

    /** le joystick est tenu, ou la course est verrouillée */
    get actif()
    {
        return this.joystick.id !== null || this.verrou
    }

    /** direction voulue : x à droite, y vers le haut de l'écran, longueur 0 à 1 */
    sortie()
    {
        if(this.verrou && this.joystick.id === null)
            return { x: 0, y: 1 }
        return { x: this.x, y: this.y }
    }

    /** pour la voiture : le cercle devient un carré, une diagonale donne plein volant et plein gaz */
    sortieCarree()
    {
        const { x, y } = this.sortie()
        const m = Math.max(Math.abs(x), Math.abs(y))
        if(m < 1e-4)
            return { x: 0, y: 0 }
        const k = Math.hypot(x, y) / m
        return { x: Math.max(-1, Math.min(1, x * k)), y: Math.max(-1, Math.min(1, y * k)) }
    }

    // ------------------------------------------------------------------ interface

    setDom()
    {
        this.element = document.createElement('div')
        this.element.className = 'yani-tactile'
        this.element.innerHTML = `
            <div class="repos"></div>
            <div class="joystick" aria-hidden="true">
                <div class="verrou"><svg viewBox="0 0 24 24" width="22" height="22"><path d="M6 13l6-6 6 6M6 19l6-6 6 6" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg></div>
                <div class="base"><div class="pouce"></div></div>
            </div>
            <div class="actions">
                <div class="contexte"></div>
            </div>`
        const parent = document.querySelector('.game') ?? document.body
        parent.appendChild(this.element)
        this.elJoystick = this.element.querySelector('.joystick')
        this.elPouce = this.element.querySelector('.pouce')
        this.elRepos = this.element.querySelector('.repos')
        this.elActions = this.element.querySelector('.actions')

        // les boutons de contexte du moteur (Interagir, Descendre, Débloquer) rejoignent la grappe de droite
        const contexte = this.element.querySelector('.contexte')
        for(const nom of [ 'unstuck', 'voiture', 'interact' ])
        {
            const item = this.inputs.interactiveButtons.items.get(nom)
            if(item)
            {
                item.element.classList.add('pilule')
                contexte.appendChild(item.element)
            }
        }
    }

    setBoutons()
    {
        const definir = (nom, cle, libelle, maintien = true) =>
        {
            const element = document.createElement('button')
            element.type = 'button'
            element.className = `rond ${nom}`
            const bouton = { nom, cle, element, maintien, appuye: false, visible: false, texte: '' }
            this.texte(bouton, libelle)

            const appuyer = () =>
            {
                if(bouton.appuye)
                    return
                bouton.appuye = true
                element.classList.add('appui')
                this.inputs.start(cle)
                if(!maintien)
                    this.inputs.end(cle)
            }
            const relacher = () =>
            {
                if(!bouton.appuye)
                    return
                bouton.appuye = false
                element.classList.remove('appui')
                if(maintien)
                    this.inputs.end(cle)
            }
            bouton.relacher = relacher

            element.addEventListener('touchstart', (event) =>
            {
                event.preventDefault()
                event.stopPropagation()
                appuyer()
            }, { passive: false })
            element.addEventListener('touchend', (event) =>
            {
                event.preventDefault()
                event.stopPropagation()
                relacher()
            }, { passive: false })
            element.addEventListener('touchcancel', relacher)
            // souris (écran tactile avec souris, essais au bureau)
            element.addEventListener('mousedown', (event) =>
            {
                event.preventDefault()
                appuyer()
            })
            element.addEventListener('mouseup', relacher)
            element.addEventListener('mouseleave', relacher)
            element.addEventListener('contextmenu', (event) => event.preventDefault())

            this.elActions.appendChild(element)
            return bouton
        }

        this.boutons = {
            saut: definir('saut', 'Tactile.saut', { fr: 'Sauter', en: 'Jump' }),
            course: definir('course', 'Tactile.course', { fr: 'Courir', en: 'Run' }),
            frein: definir('frein', 'Tactile.frein', { fr: 'Freiner', en: 'Brake' }),
            patins: definir('patins', 'Tactile.patins', { fr: 'Patins', en: 'Skates' }, false),
            // à pied : caméra derrière le personnage ou vue du dessus ; en voiture : vue du dessus ou de poursuite (V)
            vue: definir('vue', 'Tactile.vue', { fr: 'Vue', en: 'View' }, false),
            // en voiture (sources/yani/Conduite.js)
            derive: definir('derive', 'Tactile.derive', { fr: 'Drift', en: 'Drift' }),
            klaxon: definir('klaxon', 'Tactile.klaxon', { fr: 'Klaxon', en: 'Horn' }),
        }
    }

    texte(bouton, libelle)
    {
        const texte = t(libelle)
        if(bouton.texte === texte)
            return
        bouton.texte = texte
        bouton.element.textContent = texte
        bouton.element.setAttribute('aria-label', texte)
    }

    /** au volant : une petite caméra et le nom court de la caméra en cours */
    texteCamera(bouton)
    {
        const view = this.game.view
        const court = view.nomCamera(true)
        if(bouton.texte === '📷' + court)
            return
        bouton.texte = '📷' + court
        bouton.element.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false"><path fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round" d="M3 8.5A1.5 1.5 0 0 1 4.5 7h2.2l1.5-2h7.6l1.5 2h2.2A1.5 1.5 0 0 1 21 8.5v9a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5z"/><circle cx="12" cy="12.8" r="3.6" fill="none" stroke="currentColor" stroke-width="2.2"/></svg>'
        const nom = document.createElement('span')
        nom.textContent = court
        bouton.element.appendChild(nom)
        bouton.element.setAttribute('aria-label', t({ fr: `Caméra : ${view.nomCamera(false)}. Changer de caméra`, en: `Camera: ${view.nomCamera(false)}. Switch camera` }))
    }

    montrer(bouton, visible)
    {
        if(bouton.visible === visible)
            return
        bouton.visible = visible
        bouton.element.classList.toggle('visible', visible)
        if(!visible)
            bouton.relacher()
    }

    redimensionner()
    {
        const cote = Math.min(innerWidth, innerHeight)
        this.joystick.rayon = Math.round(Math.max(46, Math.min(68, cote * 0.15)))
        this.element.style.setProperty('--r', `${this.joystick.rayon}px`)
        if(this.joystick.id === null)
            this.placerJoystick(null)
    }

    /** le joystick sous le pouce, ou à sa place de repos (en bas à gauche) */
    placerJoystick(x, y)
    {
        if(x === null)
        {
            const r = this.elRepos.getBoundingClientRect()
            x = r.left
            y = r.top
            if(!r.width && !r.left && !r.top)
            {
                x = 28 + this.joystick.rayon
                y = innerHeight - 36 - this.joystick.rayon
            }
        }
        this.elJoystick.style.transform = `translate(${x}px, ${y}px)`
    }

    // ------------------------------------------------------------------ doigts sur le canevas

    setEcoute()
    {
        const canvas = this.game.canvasElement
        if(!canvas)
            return
        canvas.addEventListener('touchstart', (event) => this.debut(event), { passive: true })
        canvas.addEventListener('touchmove', (event) => this.mouvement(event), { passive: true })
        canvas.addEventListener('touchend', (event) => this.fin(event), { passive: true })
        canvas.addEventListener('touchcancel', (event) => this.fin(event), { passive: true })
    }

    debut(event)
    {
        if(!this.estEnJeu())
            return
        const j = this.joystick
        for(const touche of event.changedTouches)
        {
            const gauche = touche.clientX < innerWidth * 0.5

            // deux doigts posés presque ensemble à gauche : c'est un pincement, pas le joystick
            if(gauche && j.id !== null && this.camera.id === null && performance.now() - j.debut < 220 && j.bouge < 14)
            {
                const premier = trouver(event.touches, j.id)
                this.lacherJoystick(false)
                if(premier)
                {
                    this.camera = { id: premier.identifier, x: premier.clientX, y: premier.clientY }
                    this.pince = { a: premier.identifier, b: touche.identifier, distance: distance(premier, touche) }
                }
                continue
            }

            if(gauche && j.id === null)
            {
                // reposer le pouce déverrouille la course
                this.verrou = false
                this.element.classList.remove('verrouille')
                const r = j.rayon
                j.id = touche.identifier
                j.ox = Math.max(r + 6, Math.min(innerWidth * 0.5, touche.clientX))
                j.oy = Math.max(r + 6, Math.min(innerHeight - r - 6, touche.clientY))
                j.debut = performance.now()
                j.bouge = 0
                j.versVerrou = false
                this.elJoystick.classList.add('actif')
                this.placerJoystick(j.ox, j.oy)
                this.lire(touche)
            }
            else if(this.camera.id === null)
            {
                this.camera = { id: touche.identifier, x: touche.clientX, y: touche.clientY }
            }
            else if(!this.pince)
            {
                const autre = trouver(event.touches, this.camera.id)
                if(autre)
                    this.pince = { a: this.camera.id, b: touche.identifier, distance: distance(autre, touche) }
            }
        }
    }

    mouvement(event)
    {
        if(!this.estEnJeu())
            return
        const view = this.game.view
        for(const touche of event.changedTouches)
        {
            const id = touche.identifier
            if(id === this.joystick.id)
            {
                this.lire(touche)
            }
            else if(this.pince && (id === this.pince.a || id === this.pince.b))
            {
                const a = trouver(event.touches, this.pince.a)
                const b = trouver(event.touches, this.pince.b)
                if(a && b && view)
                {
                    const d = distance(a, b)
                    // écarter les doigts rapproche la caméra
                    view.zoomer((d - this.pince.distance) * 0.005)
                    this.pince.distance = d
                }
                if(id === this.camera.id)
                {
                    this.camera.x = touche.clientX
                    this.camera.y = touche.clientY
                }
            }
            else if(id === this.camera.id)
            {
                const dx = touche.clientX - this.camera.x
                const dy = touche.clientY - this.camera.y
                this.camera.x = touche.clientX
                this.camera.y = touche.clientY
                const cote = Math.min(innerWidth, innerHeight)
                if(view && dx)
                    view.tourner(- dx / cote * 3.6)
                // glisser vers le bas : vue plus du dessus
                if(view && dy)
                    view.incliner(- dy / cote * 1.1)
            }
        }
    }

    fin(event)
    {
        for(const touche of event.changedTouches)
        {
            const id = touche.identifier
            if(id === this.joystick.id)
                this.lacherJoystick(true)
            if(this.pince && (id === this.pince.a || id === this.pince.b))
            {
                // le doigt qui reste continue de tourner la caméra
                const reste = trouver(event.touches, id === this.pince.a ? this.pince.b : this.pince.a)
                this.pince = null
                this.camera = reste ? { id: reste.identifier, x: reste.clientX, y: reste.clientY } : { id: null, x: 0, y: 0 }
            }
            else if(id === this.camera.id)
                this.camera.id = null
        }
    }

    /** position du pouce → direction et force */
    lire(touche)
    {
        const j = this.joystick
        const dx = touche.clientX - j.ox
        const dy = touche.clientY - j.oy
        const d = Math.hypot(dx, dy)
        j.bouge = Math.max(j.bouge, d)
        const n = d / j.rayon
        const force = n < ZONE_MORTE ? 0 : Math.min(1, (n - ZONE_MORTE) / (1 - ZONE_MORTE))
        this.x = d > 0 ? dx / d * force : 0
        this.y = d > 0 ? - dy / d * force : 0

        // verrou de course : bien au-dessus de l'anneau, à pied seulement
        const aPied = !!this.game.pieton?.actif
        j.versVerrou = aPied && dy < - j.rayon * 1.55 && Math.abs(dx) < j.rayon
        this.elJoystick.classList.toggle('approche', aPied && dy < - j.rayon * 0.9)
        this.elJoystick.classList.toggle('pret', j.versVerrou)

        // le pouce reste dans l'anneau
        const k = d > j.rayon ? j.rayon / d : 1
        this.elPouce.style.transform = `translate(${dx * k}px, ${dy * k}px)`
    }

    lacherJoystick(verrouiller)
    {
        const j = this.joystick
        if(verrouiller && j.versVerrou)
        {
            this.verrou = true
            this.element.classList.add('verrouille')
        }
        j.id = null
        j.versVerrou = false
        this.x = 0
        this.y = 0
        this.elJoystick.classList.remove('actif', 'approche', 'pret')
        this.elPouce.style.transform = ''
        this.placerJoystick(null)
    }

    deverrouiller()
    {
        if(!this.verrou)
            return
        this.verrou = false
        this.element.classList.remove('verrouille')
    }

    /** on quitte le jeu (panneau, menu, carte, clavier) : plus rien n'est tenu */
    annuler()
    {
        if(this.joystick.id !== null)
            this.lacherJoystick(false)
        this.deverrouiller()
        this.camera.id = null
        this.pince = null
        for(const bouton of Object.values(this.boutons))
            bouton.relacher()
    }

    estEnJeu()
    {
        const filtres = this.inputs.filters
        return filtres.has('wandering') || filtres.has('racing')
    }

    // ------------------------------------------------------------------ chaque image

    /** les actions du clavier existent une fois Player et Pieton créés : on y ajoute nos boutons */
    brancher()
    {
        const liens = [ [ 'suspensions', 'Tactile.saut' ], [ 'boost', 'Tactile.course' ], [ 'brake', 'Tactile.frein' ], [ 'patins', 'Tactile.patins' ], [ 'vuePieton', 'Tactile.vue' ], [ 'drift', 'Tactile.derive' ], [ 'honk', 'Tactile.klaxon' ] ]
        let tout = true
        for(const [ nom, cle ] of liens)
        {
            const action = this.inputs.actions.get(nom)
            if(!action)
                tout = false
            else if(!action.keys.includes(cle))
                action.keys.push(cle)
        }
        this.branche = tout
    }

    update()
    {
        if(!this.branche)
            this.brancher()

        const tactile = this.inputs.mode === this.inputs.constructor.MODE_TOUCH
        const enJeu = tactile && this.estEnJeu()
        if(this.enJeu && !enJeu)
            this.annuler()
        this.enJeu = enJeu

        const game = this.game
        const pieton = game.pieton
        if(!pieton || !game.player)
            return
        const aPied = !!pieton.actif

        // en changeant de mode, ou pendant un passage de porte, la course verrouillée s'arrête
        if(this.verrou && (aPied !== this.aPied || !aPied || game.salle?.occupe || game.player.state !== 1))
            this.deverrouiller()
        this.aPied = aPied

        if(!enJeu)
            return

        const b = this.boutons
        this.montrer(b.saut, true)
        this.montrer(b.course, !pieton.nage)
        this.montrer(b.frein, !aPied || pieton.patins)
        this.montrer(b.patins, aPied && !pieton.nage)
        // Vue : à pied (derrière le personnage ou du dessus) et au volant, au-dessus du Klaxon ; au volant, il
        // nomme la caméra en cours (Proche, Loin, Capot, Dessus) et passe à la suivante (sprint 7)
        const auVolant = !aPied && !!game.view?.peutPoursuivre?.()
        this.montrer(b.vue, aPied || auVolant)
        b.vue.element.classList.toggle('en-voiture', !aPied)
        if(auVolant)
            this.texteCamera(b.vue)
        else if(aPied)
            this.texte(b.vue, { fr: 'Vue', en: 'View' })
        this.montrer(b.derive, !aPied)
        this.montrer(b.klaxon, !aPied)
        b.derive.element.classList.toggle('allume', !!game.conduite?.derive.actif)
        this.texte(b.course, !aPied ? { fr: 'Turbo', en: 'Boost' } : pieton.patins ? { fr: 'Pousser', en: 'Push' } : { fr: 'Courir', en: 'Run' })
        b.patins.element.classList.toggle('allume', !!pieton.patins)
        b.course.element.classList.toggle('allume', this.verrou)

        // « Interagir » : un panneau ouvert d'un appui (CV, présentoir, porte) retire le bouton, et le point
        // reste ouvert ; à la fermeture, rien ne le remettait tant qu'on ne ressortait pas de son rayon.
        // Tant qu'un point est ouvert à côté et qu'on joue, le bouton est là (comme la touche E).
        const points = game.interactivePoints
        const point = points?.activeItem
        if(point && point.state === points.constructor.STATE_OPEN && this.inputs.filters.has('wandering') && !game.salle?.occupe)
        {
            const boutons = this.inputs.interactiveButtons
            if(!boutons.list.has('interact'))
                boutons.addItems([ 'interact' ])
        }

        if(this.actif && game.view)
            game.view.focusPoint.isTracking = true
    }
}
