import * as THREE from 'three/webgpu'
import { Game } from '../Game/Game.js'
import { Player } from '../Game/Player.js'
import { View } from '../Game/View.js'
import layout from '../../blender/layout.json'
import { t } from './langue.js'
import './visite.css'

/**
 * Visite express (audit du 19/12, §6 et priorité 10) : un recruteur voit le CV, le labo IA, l'étang aux projets
 * et deux salles sans toucher une commande. Le Buggy IA roule seul (Autopilote.js, mode discret, LiDAR visible)
 * d'un arrêt à l'autre. Quand le trajet est long, un fondu rapproche la voiture à SAUT mètres du lieu par la
 * route, puis elle finit en pilote auto : la visite tient en 90 s environ.
 *
 * À chaque arrêt : une phrase en bas de l'écran (faits du CV public et des fiches du jeu) et un bouton qui ouvre
 * la fiche du lieu. Pendant qu'une fiche est ouverte, l'arrêt attend. Toute commande de conduite ou d'action
 * (flèches, joystick, R, G, F, H, Espace…) rend la main, comme pour le pilote auto ; « Quitter la visite » aussi.
 *
 * Départ : bouton « Visite express » de l'intro (Reveal.js) ou du menu (index.html, .js-visite).
 */

const PAUSE = 11          // secondes par arrêt
const SAUT = 36          // mètres de route conduits avant chaque lieu lointain
// le fondu ne cache aucun chargement (le labo est attendu avant) : deux fois plus court que ceux du jeu
const FONDU = { aller: 1, retour: 2 }
const MARGE = 14         // un trajet de moins de SAUT + MARGE mètres se fait entièrement en pilote auto

const fiche = (piece, cle) => () => window.dispatchEvent(new CustomEvent('yani:contenu', { detail: { piece, cle } }))

/** textes relus avec humanizer (règles de REGLES_COMMUNES.md) ; faits : candidatures/profil.md et les fiches */
const ETAPES = [
    {
        lieu: 'landing',
        vers: { fr: 'Direction le livre du CV', en: 'Heading for the CV book' },
        titre: { fr: 'Mon CV', en: 'My CV' },
        texte: {
            fr: 'Je suis ingénieur IA en alternance chez Siemens, à Lyon, et en master IASD à Paris Dauphine. Je serai disponible en septembre 2027.',
            en: 'I\'m an AI engineer on a work-study contract at Siemens in Lyon, and a master\'s student (IASD) at Paris Dauphine. I\'ll be available in September 2027.',
        },
        bouton: { fr: 'Ouvrir le CV', en: 'Open the CV' },
        ouvrir: fiche('cv', 'cv'),
        cadre: (g) => g.world.batiments?.items.get('cv')?.centre,
    },
    {
        lieu: 'phare',
        vers: { fr: 'En route vers le labo IA, sur l\'îlot du phare', en: 'On the way to the AI lab, on the lighthouse islet' },
        titre: { fr: 'Le labo IA', en: 'The AI lab' },
        texte: {
            fr: 'Quatre projets de mon CV : Hémicycle 12, un assistant de cours RAG, l\'explicabilité sur graphe et les nuages de points 3D.',
            en: 'Four projects from my CV: Hémicycle 12, a RAG course assistant, explainability on graphs and 3D point clouds.',
        },
        bouton: { fr: 'Voir Hémicycle 12', en: 'See Hémicycle 12' },
        ouvrir: fiche('projet-hemicycle-12', 'projet'),
        cadre: (g) => g.archipel?.labo?.centre,
    },
    {
        lieu: 'peche',
        vers: { fr: 'En route vers l\'étang', en: 'On the way to the pond' },
        titre: { fr: 'L\'étang aux projets', en: 'The project pond' },
        texte: {
            fr: 'Mes autres projets sont dans l\'étang. On les pêche au bout du ponton, par exemple Lyon Night Guide.',
            en: 'My other projects are in the pond. You fish them out from the end of the pier, Lyon Night Guide among them.',
        },
        bouton: { fr: 'Voir Lyon Night Guide', en: 'See Lyon Night Guide' },
        ouvrir: fiche('projet-lyon', 'projet'),
        cadre: () => layout.peche ? { x: (layout.peche.x0 + layout.peche.x1) / 2, z: layout.peche.z } : null,
    },
    {
        lieu: 'arcade',
        vers: { fr: 'En route vers l\'arcade', en: 'On the way to the arcade' },
        titre: { fr: 'L\'arcade', en: 'The arcade' },
        texte: {
            fr: 'Mes jeux : SHIELD, un jeu de cartes en ligne, et Amazigh Odyssey, un prototype fait au Mistral Hackathon 2026.',
            en: 'My games: SHIELD, an online card game, and Amazigh Odyssey, a prototype built at the 2026 Mistral Hackathon.',
        },
        bouton: { fr: 'Voir mes jeux', en: 'See my games' },
        ouvrir: fiche('arcade', 'jeux'),
        cadre: (g) => g.world.batiments?.items.get('arcade')?.centre,
    },
    {
        lieu: 'cine',
        vers: { fr: 'En route vers le cinéma', en: 'On the way to the cinema' },
        titre: { fr: 'Le cinéma', en: 'The cinema' },
        texte: {
            fr: 'Sur l\'île, chaque bâtiment a sa passion. Ici, les films, avec ma note pour chacun.',
            en: 'Each building on the island has its own hobby. This one holds films, each with my rating.',
        },
        bouton: { fr: 'Voir les films', en: 'See the films' },
        ouvrir: fiche('cine', 'films'),
        cadre: (g) => g.world.batiments?.items.get('cine')?.centre,
    },
]

// les commandes qui rendent la main (Player.js, Pieton.js, Conduite.js, Garage.js)
const COMMANDES = [ 'forward', 'backward', 'left', 'right', 'boost', 'brake', 'drift', 'respawn', 'paddock', 'honk', 'suspensions', 'vehicule', 'patins' ]
// fiche, aide ou menu ouverts : l'arrêt attend
const EN_PAUSE = [ 'panneau', 'aide', 'menu', 'modal' ]

export class Visite
{
    constructor()
    {
        this.game = Game.getInstance()
        this.actif = false
        this.etat = null            // 'depart' | 'route' | 'arret' | 'fin'
        this.index = -1
        this.fondu = false
        this.pilote = false         // le pilote auto conduit pour la visite
        this.cadrage = { force: 0, cible: null, tourner: 0 }
        // ce qui s'est passé pendant la dernière visite (sauts, départs du pilote, secours) : pour les essais
        this.journal = []

        this.setDom()
        this.setEntrees()
        this.game.ticker.events.on('tick', () => this.update(), 6)
    }

    // ------------------------------------------------------------------ interface

    setDom()
    {
        const el = this.element = document.createElement('section')
        el.className = 'yani-visite'
        el.setAttribute('aria-label', t({ fr: 'Visite express', en: 'Quick tour' }))
        el.inert = true
        el.innerHTML = /* html */`
            <div class="carte">
                <p class="entete"><span class="etape"></span><span class="points" aria-hidden="true"></span></p>
                <div class="corps" aria-live="polite">
                    <h2 class="titre"></h2>
                    <p class="texte"></p>
                </div>
                <div class="actions">
                    <button type="button" class="bouton fiche" hidden></button>
                    <button type="button" class="bouton suivant" hidden></button>
                    <button type="button" class="bouton discret quitter">${t({ fr: 'Quitter la visite', en: 'Leave the tour' })}</button>
                </div>
                <div class="barre" aria-hidden="true"><i></i></div>
            </div>
        `
        this.el = {
            etape: el.querySelector('.etape'),
            points: el.querySelector('.points'),
            titre: el.querySelector('.titre'),
            texte: el.querySelector('.texte'),
            fiche: el.querySelector('.fiche'),
            suivant: el.querySelector('.suivant'),
            quitter: el.querySelector('.quitter'),
            barre: el.querySelector('.barre i'),
        }
        this.el.points.innerHTML = ETAPES.map(() => '<i></i>').join('')

        this.el.fiche.addEventListener('click', () => this.ouvrirFiche())
        this.el.suivant.addEventListener('click', () =>
        {
            if(this.etat === 'arret')
                this.suivante()
            else if(this.etat === 'fin')
                this.demarrer()
        })
        this.el.quitter.addEventListener('click', () =>
        {
            if(this.etat === 'fin')
                this.cacher()
            else
                this.interrompre(t({ fr: 'Visite arrêtée : à toi de jouer', en: 'Tour stopped: your turn' }))
        })
        // Entrée et Espace sur ces boutons ne pilotent pas la voiture (interact, saut) ; les flèches, si :
        // elles arrêtent la visite comme ailleurs
        el.addEventListener('keydown', (event) =>
        {
            if(event.key === 'Enter' || event.key === ' ')
                event.stopPropagation()
        })
        document.body.append(el)
    }

    montrer()
    {
        this.element.inert = false
        this.element.classList.add('visible')
    }

    cacher()
    {
        clearTimeout(this.minuteurFin)
        this.element.classList.remove('visible')
        this.element.inert = true
        if(this.element.contains(document.activeElement))
            this.game.canvasElement?.focus({ preventScroll: true })
    }

    afficher({ titre, texte, fiche = null, suivant = null, quitter })
    {
        const n = Math.max(0, this.index)
        this.el.etape.textContent = this.etat === 'fin'
            ? t({ fr: 'Visite express', en: 'Quick tour' })
            : t({ fr: `Visite express · ${n + 1} sur ${ETAPES.length}`, en: `Quick tour · ${n + 1} of ${ETAPES.length}` })
        this.el.points.querySelectorAll('i').forEach((point, i) =>
            point.className = this.etat === 'fin' || i < n ? 'fait' : i === n ? 'ici' : '')
        this.el.titre.textContent = titre
        this.el.texte.textContent = texte
        this.el.fiche.hidden = !fiche
        this.el.fiche.textContent = fiche ?? ''
        this.el.suivant.hidden = !suivant
        this.el.suivant.textContent = suivant ?? ''
        this.el.quitter.textContent = quitter
        this.element.classList.toggle('en-route', this.etat === 'route' || this.etat === 'depart')
        this.el.barre.style.transform = 'scaleX(0)'
        this.montrer()
    }

    // ------------------------------------------------------------------ commandes

    setEntrees()
    {
        const inputs = this.game.inputs
        for(const nom of COMMANDES)
            inputs.events.on(nom, (action) =>
            {
                if(action.active && this.actif)
                    this.interrompre(t({ fr: 'Visite arrêtée : tu as la main', en: 'Tour stopped: you have control' }))
                // l'écran de fin s'efface au premier geste
                else if(action.active && this.etat === 'fin')
                    this.cacher()
            })

        document.querySelector('.js-visite')?.addEventListener('click', () =>
        {
            this.game.menu?.close()
            this.demarrer()
        })
    }

    // ------------------------------------------------------------------ déroulé

    demarrer()
    {
        const g = this.game
        if(this.actif || !g.garage?.pret || !g.map?.arrivees)
            return
        clearTimeout(this.minuteurFin)
        g.modals?.close?.()
        this.actif = true
        this.etat = 'depart'
        this.index = -1
        this.pilote = false
        document.documentElement.classList.add('yani-en-visite')
        this.index = 0
        this.afficher({
            titre: t(ETAPES[0].vers),
            texte: t({ fr: 'Le Buggy IA conduit seul, son LiDAR balaie la route devant lui. Touche une commande pour reprendre la main.', en: 'The AI buggy drives itself, its LiDAR sweeping the road ahead. Press any control to take over.' }),
            quitter: t({ fr: 'Quitter la visite', en: 'Leave the tour' }),
        })
        this.index = -1

        // le labo de l'îlot ne se charge qu'à l'approche : on le télécharge dès maintenant
        if(g.archipel?.etat === 'leger')
            g.archipel.charger()

        this.preparer(() =>
        {
            // depuis l'intro : on laisse la caméra finir sa descente (Reveal, étape 2)
            const partir = () =>
            {
                if(!this.actif)
                    return
                if((g.reveal?.step ?? 2) < 2)
                    return g.ticker.wait(5, partir)
                this.suivante()
            }
            partir()
        })
    }

    /** au volant du Buggy IA, hors des salles ; depuis le départ, le buggy est garé à 8 m : on le prend tout de suite */
    preparer(suite)
    {
        const g = this.game
        const garage = g.garage
        const buggy = garage.fiches.find((f) => f.id === 'buggy')
        const aPied = !!g.pieton?.actif
        const salle = !!g.salle?.batiment
        if(garage.active === buggy && !aPied && !salle && g.player.state === Player.STATE_DEFAULT)
            return suite()
        const garee = buggy.objet.physical.body.translation()
        const ici = g.physicalVehicle.position
        if(!aPied && !salle && g.player.state === Player.STATE_DEFAULT && Math.hypot(garee.x - ici.x, garee.z - ici.z) < 14)
        {
            garage.prendre(buggy)
            return suite()
        }
        // ailleurs (à pied, dans une salle, loin du buggy) : un fondu, et la visite part du paddock
        this.fondu = true
        g.overlay.show(() =>
        {
            if(!this.actif)
            {
                this.fondu = false
                g.overlay.hide(null, FONDU.retour)
                return
            }
            if(g.salle?.batiment)
                g.salle.desactiver()
            if(g.pieton?.actif)
            {
                const v = g.physicalVehicle.position
                g.pieton.placer(new THREE.Vector3(v.x, v.y + 0.3, v.z))
                g.pieton.monter()
            }
            if(garage.active !== buggy)
                garage.prendre(buggy)
            const { position, lacet } = garage.pose(garage.places[buggy.index])
            g.physicalVehicle.moveTo(g.map.arrivees.degager(position, lacet), lacet)
            g.player.state = Player.STATE_DEFAULT
            this.recadrer()
            g.overlay.hide(null, FONDU.retour)
            this.fondu = false
            g.ticker.wait(2, suite)
        }, FONDU.aller)
    }

    suivante()
    {
        if(!this.actif)
            return
        this.index++
        if(this.index >= ETAPES.length)
            return this.finir()
        const etape = ETAPES[this.index]
        const g = this.game

        // le labo : il faut ses murs et sa porte pour poser l'arrivée ; on attend qu'il soit chargé (8 s au plus)
        const archipel = g.archipel
        if(etape.lieu === 'phare' && archipel)
        {
            if(archipel.etat === 'leger')
                archipel.charger()
            if(archipel.etat === 'cache')
                archipel.montrer(true)
            if(archipel.etat !== 'complet' && (this.attenteLabo ??= performance.now()) > performance.now() - 8000)
            {
                this.index--
                this.etat = 'depart'
                g.ticker.wait(10, () => this.suivante())
                return
            }
            this.attenteLabo = null
        }

        const pose = g.map.arrivees.pose(etape.lieu)
        if(!pose)
            return this.suivante()
        this.pose = pose
        this.etat = 'route'
        this.cadrage.cible = null
        this.afficher({
            titre: t(etape.vers),
            texte: '',
            quitter: t({ fr: 'Quitter la visite', en: 'Leave the tour' }),
        })

        const dest = pose.position
        const avant = g.autopilote.pointAvant(dest.x, dest.z, SAUT, MARGE)
        this.noter(`vers ${etape.lieu} (${dest.x.toFixed(1)};${dest.z.toFixed(1)}) ${avant ? `saut, trajet ${avant.total.toFixed(0)} m, reste ${avant.reste.toFixed(0)} m, recalculé ${avant.trajet?.toFixed(0) ?? '?'} m` : 'direct'}`)
        if(avant)
            this.sauter(avant, etape, () => this.conduire())
        else
            this.conduire()
    }

    /** fondu, puis la voiture posée sur la route, à SAUT mètres du lieu, dans le sens de la marche */
    sauter(avant, etape, suite)
    {
        const g = this.game
        const arrivees = g.map.arrivees
        const rotation = Math.atan2(- avant.dz, avant.dx)
        const eau = g.water?.surfaceElevation ?? -0.3
        this.fondu = true
        g.overlay.show(() =>
        {
            this.fondu = false
            if(!this.actif)
                return g.overlay.hide(null, FONDU.retour)
            if(etape.lieu === 'phare' && g.archipel?.etat === 'cache')
                g.archipel.montrer(true)
            for(const d of [ 0, - 3, 3, - 6, 6, - 9 ])
            {
                const x = avant.x + avant.dx * d
                const z = avant.z + avant.dz * d
                const y = arrivees.sol(x, z)
                if(y === null || y < eau || !arrivees.plat(x, y, z, rotation) || !arrivees.libre(x, y, z, rotation))
                    continue
                g.physicalVehicle.moveTo(new THREE.Vector3(x, y + 1.0, z), rotation)
                this.noter(`posé à ${d} m du point`)
                break
            }
            this.recadrer()
            g.overlay.hide(null, FONDU.retour)
            // deux images : la vitesse et le cap de la voiture sont relus après le pas de physique
            g.ticker.wait(2, () => this.actif && suite())
        }, FONDU.aller)
    }

    conduire()
    {
        const g = this.game
        const dest = this.pose.position
        const etape = ETAPES[this.index]
        // nom affiché par le pilote : celui de la carte
        if(g.autopilote.partir(dest.x, dest.z, t(etape.titre), { discret: true }))
        {
            // un chemin qui s'arrête loin du lieu (depuis la pêche, l'A* rendait un seul nœud) : fondu
            const fin = g.autopilote.chemin?.at(-1)
            if(!fin || Math.hypot(fin.x - dest.x, fin.y - dest.z) > 10)
            {
                g.autopilote.arreter(null, 'autre')
                this.noter(`chemin trop court (${g.autopilote.chemin?.length ?? 0} points)`)
                return this.secours()
            }
            this.pilote = true
            this.noter(`pilote parti, ${g.autopilote.chemin.length} points`)
        }
        else
        {
            this.noter('pas de chemin')
            this.secours()
        }
    }

    /** pas de chemin, ou pilote bloqué : un fondu jusqu'au lieu (comme la carte), puis l'arrêt */
    secours()
    {
        const g = this.game
        this.pilote = false
        this.noter('secours : fondu jusqu\'au lieu')
        this.fondu = true
        const ok = g.map.arrivees.teleporter(ETAPES[this.index].lieu, () =>
        {
            this.fondu = false
            this.recadrer()
            if(this.actif)
                g.ticker.wait(2, () => this.arriver())
        })
        if(!ok)
        {
            this.fondu = false
            this.suivante()
        }
    }

    arriver()
    {
        if(!this.actif)
            return
        const g = this.game
        const etape = ETAPES[this.index]
        this.etat = 'arret'
        this.reste = PAUSE
        this.ici = g.physicalVehicle.position.clone()
        this.cadrage.cible = etape.cadre?.(g) ?? null
        this.cadrage.tourner = 2.5
        this.afficher({
            titre: t(etape.titre),
            texte: t(etape.texte),
            fiche: t(etape.bouton),
            suivant: this.index < ETAPES.length - 1 ? t({ fr: 'Étape suivante', en: 'Next stop' }) : t({ fr: 'Finir', en: 'Finish' }),
            quitter: t({ fr: 'Quitter la visite', en: 'Leave the tour' }),
        })
    }

    ouvrirFiche()
    {
        if(this.etat !== 'arret')
            return
        ETAPES[this.index].ouvrir()
    }

    finir()
    {
        this.terminer()
        this.etat = 'fin'
        const tactile = document.documentElement.classList.contains('is-mode-touch')
        this.afficher({
            titre: t({ fr: 'Fin de la visite', en: 'End of the tour' }),
            texte: tactile
                ? t({ fr: 'Le buggy est à toi : pose le pouce à gauche pour rouler. La carte t\'emmène ailleurs sur l\'île.', en: 'The buggy is yours: put your thumb on the left to drive. The map takes you anywhere on the island.' })
                : t({ fr: 'Le buggy est à toi : roule avec les flèches, et M ouvre la carte pour aller ailleurs sur l\'île.', en: 'The buggy is yours: drive with the arrow keys, and press M for the map to go anywhere on the island.' }),
            suivant: t({ fr: 'Recommencer', en: 'Start again' }),
            quitter: t({ fr: 'Fermer', en: 'Close' }),
        })
        this.minuteurFin = setTimeout(() => this.cacher(), 12000)
    }

    /** remet tout comme hors visite : pilote arrêté, commandes tactiles revenues */
    terminer()
    {
        const g = this.game
        this.actif = false
        this.cadrage.cible = null
        this.attenteLabo = null
        if(this.pilote && g.autopilote.actif)
            g.autopilote.arreter(null, 'visite')
        this.pilote = false
        document.documentElement.classList.remove('yani-en-visite')
    }

    interrompre(message = null)
    {
        if(!this.actif)
            return
        this.terminer()
        this.etat = null
        this.cacher()
        if(message)
            this.game.pieton?.montrerIndice?.(message, 2.5)
    }

    noter(texte)
    {
        const p = this.game.physicalVehicle.position
        this.journal.push(`${this.game.ticker.elapsed.toFixed(1)} ${this.index} ${texte} (${p.x.toFixed(1)};${p.z.toFixed(1)})`)
        if(this.journal.length > 60)
            this.journal.shift()
    }

    // ------------------------------------------------------------------ chaque image

    update()
    {
        const g = this.game
        this.cadrer()
        if(!this.actif)
            return

        // le joueur a repris la main sans passer par une touche : joystick, descente de voiture, entrée dans
        // une salle, voiture déplacée par la carte ou la réapparition
        const tactile = g.inputs.tactile?.actif
        const ailleurs = this.etat === 'arret' && this.ici && g.physicalVehicle.position.distanceTo(this.ici) > 8
        if(tactile || ailleurs || (!this.fondu && (g.pieton?.actif || g.salle?.batiment)))
            return this.interrompre(t({ fr: 'Visite arrêtée : tu as la main', en: 'Tour stopped: you have control' }))

        // le guide des premiers pas ne compte pas les mètres roulés par le pilote
        const guide = g.aide?.guide
        if(guide && guide.etape === 0)
        {
            guide.distance = 0
            guide.derniere = null
        }

        if(this.etat === 'route' && this.pilote && !g.autopilote.actif)
        {
            this.pilote = false
            const raison = g.autopilote.raison
            this.noter(`pilote arrêté : ${raison}`)
            const p = g.physicalVehicle.position
            const loin = this.pose ? Math.hypot(p.x - this.pose.position.x, p.z - this.pose.position.z) : 0
            if(raison === 'arrive' && loin < 10)
                this.arriver()
            else if(raison === 'arrive')
                this.secours()
            else if(raison === 'bloque')
                this.secours()
            else
                this.interrompre(t({ fr: 'Visite arrêtée : tu as la main', en: 'Tour stopped: you have control' }))
            return
        }

        if(this.etat === 'arret')
        {
            if(EN_PAUSE.some((f) => g.inputs.filters.has(f)))
                return
            this.reste -= g.ticker.delta
            this.el.barre.style.transform = `scaleX(${Math.min(1, 1 - this.reste / PAUSE).toFixed(3)})`
            if(this.reste <= 0)
                this.suivante()
        }
    }

    /** à l'arrêt, la caméra glisse vers le lieu et se tourne pour le cadrer avec la voiture */
    cadrer()
    {
        const g = this.game
        const view = g.view
        const c = this.cadrage
        const dt = Math.min(0.05, g.ticker.delta || 0.016)
        const voulu = this.actif && this.etat === 'arret' && c.cible ? 1 : 0
        c.force += (voulu - c.force) * Math.min(1, dt * (voulu > c.force ? 1.4 : 3))
        if(c.force < 0.002)
        {
            c.force = 0
            return
        }
        if(c.cible)
            c.dernier = c.cible
        const cible = c.dernier
        if(!cible)
            return
        const p = g.player.position
        const dx = cible.x - p.x
        const dz = cible.z - p.z
        const d = Math.hypot(dx, dz)
        if(d < 0.5)
            return
        const k = Math.min(d, 16) * 0.42 * c.force / d
        view.focusPoint.trackedPosition.x += dx * k
        view.focusPoint.trackedPosition.z += dz * k

        // tourner la vue (pas en vue libre, ni juste après un geste de caméra du joueur)
        if(voulu && c.tourner > 0 && view.mode === View.MODE_DEFAULT && g.ticker.elapsed - (view.orbite?.dernierGeste ?? -Infinity) > 1.5)
        {
            c.tourner -= dt
            const visee = Math.atan2(dx, dz) + Math.PI
            const delta = Math.atan2(Math.sin(visee - view.spherical.theta), Math.cos(visee - view.spherical.theta))
            const pas = delta * (1 - Math.exp(- 1.8 * dt))
            if(Math.abs(pas) > 1e-5)
            {
                view.spherical.theta += pas
                view.optimalArea.needsUpdate = true
            }
        }
    }

    /** après un fondu, la caméra saute sur la voiture au lieu de glisser à travers l'île */
    recadrer()
    {
        const view = this.game.view
        const p = this.game.physicalVehicle.position
        for(const v of [ view.focusPoint.trackedPosition, view.focusPoint.position, view.focusPoint.smoothedPosition ])
        {
            if(!v)
                continue
            v.x = p.x
            v.z = p.z
        }
        view.optimalArea.needsUpdate = true
    }
}
