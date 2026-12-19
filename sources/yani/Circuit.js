import * as THREE from 'three/webgpu'
import { color, Fn, mix, uniform, vec4 } from 'three/tsl'
import { Game } from '../Game/Game.js'
import { Player } from '../Game/Player.js'
import { MeshDefaultMaterial } from '../Game/Materials/MeshDefaultMaterial.js'
import genere from '../../blender/genere.json'
import { materiauDehors, toile } from './Affiches.js'
import { Sons } from './Sons.js'
import { anglais, decimal, t } from './langue.js'

/**
 * Le circuit automobile (blender/decor.py, scripts/reseau.py) : un chrono au tour, en voiture.
 * Passer la ligne lance le chrono ; huit balises réparties sur la boucle doivent être franchies
 * dans l'ordre avant de repasser la ligne. Le point « Lancer une course » remet la voiture
 * sur la grille et donne un départ arrêté aux cinq feux.
 *
 * Circuit v2 (blender/terrains.py, scripts/reseau.py : circuit.stands et circuit.drs dans genere.json) :
 * - départ aux cinq feux : ils s'allument un par un sur le portique et à l'écran, restent allumés un temps
 *   tiré au hasard, puis s'éteignent tous : c'est le départ. Le temps de réaction est mesuré ;
 * - voie des stands : elle compte comme la piste. S'arrêter dans le cadre jaune lance un service de 2 s ;
 *   l'arrêt est chronométré de l'immobilisation à la sortie du cadre ;
 * - zone DRS : entre ses deux lignes, pied au plancher, la voiture reçoit une poussée ;
 * - tableau des temps (imageTemps) : meilleur tour, dernier tour, réaction, meilleur arrêt.
 */

const C = genere.circuit
const N = C.pts.length
const BALISES = 8
const PAS_BALISE = N / BALISES
const DEMI_LARGEUR = C.w / 2 + 3.5
// points de la boucle (environ 1 m chacun) qu'on peut gagner hors de la piste : au-delà, c'est un raccourci
const GAIN_HORS_PISTE = 14
// temps hors piste cumulé sur un tour
const HORS_PISTE_MAX = 6

// ---- circuit v2
const STANDS = C.stands ?? null
const DRS = C.drs ?? []
const FEUX = 5
const PAS_FEU = 750            // ms entre deux feux
const ATTENTE_FEUX = [ 600, 1800 ] // ms, tous feux allumés, avant l'extinction
const SERVICE = STANDS?.arret ?? 2
const POUSSEE_DRS = 4.5        // m/s² en plus dans la zone
const POLICE = '"Bebas Neue", Impact, sans-serif'
const TEXTE = '"Nunito", "Segoe UI", system-ui, sans-serif'

Sons.recettes.pistoletStand = function(t0)
{
    // trois coups de pistolet pneumatique
    for(let k = 0; k < 3; k++)
        this.souffle(t0 + k * 0.16, { filtre: 'bandpass', freq: 2600, fin: 1500, q: 2.5, duree: 0.12, niveau: 0.16 })
}
Sons.recettes.finStand = function(t0)
{
    this.note(t0, { type: 'triangle', freq: 784, duree: 0.16, niveau: 0.2 })
    this.note(t0 + 0.12, { type: 'triangle', freq: 1175, duree: 0.3, niveau: 0.2 })
}
Sons.recettes.drsCircuit = function(t0)
{
    this.souffle(t0, { filtre: 'bandpass', freq: 700, fin: 2400, q: 1.4, duree: 0.45, niveau: 0.12, attaque: 0.05 })
    this.note(t0, { type: 'sine', freq: 880, fin: 1320, duree: 0.2, niveau: 0.08 })
}

function format(s)
{
    const m = Math.floor(s / 60)
    const r = decimal(s - m * 60)
    return m ? `${m} min ${r.padStart(5, '0')} s` : `${r} s`
}

export class Circuit
{
    constructor()
    {
        this.game = Game.getInstance()
        this.etat = 'libre'          // libre, depart, course
        this.indice = null           // point de la boucle le plus proche de la voiture
        this.avance = 0              // position sur le tour, en points depuis la ligne
        this.balise = 0
        this.debut = 0
        this.tour = 0
        this.horsPiste = 0
        this.horsPisteTotal = 0
        this.dernierAvance = null
        this.sorti = false
        this.resultatJusqua = 0
        // horloge de jeu : le temps passé dans un autre onglet ne compte pas
        this.horloge = 0
        this.minuteurs = []
        this.meilleur = Number(localStorage.getItem('yaniMeilleurCircuit')) || null
        this.trace = C  // la boucle, pour la carte et les essais

        // circuit v2
        this.dernierTour = null
        this.reaction = null
        this.meilleureReaction = Number(localStorage.getItem('yaniMeilleureReaction')) || null
        this.meilleurArret = Number(localStorage.getItem('yaniMeilleurArret')) || null
        this.dernierArret = null
        this.attendReaction = 0      // performance.now() de l'extinction des feux, tant que le pilote n'a pas accéléré
        this.info = null             // texte passager de la ligne du bas (réaction)
        this.infoJusqua = 0
        this.stand = { etat: 'hors', debut: 0, jusqua: 0 }   // hors, service, pret
        this.drs = false
        this.branche = false
        this.setFeux()

        this.setDom()
        window.addEventListener('yani:contenu', (e) =>
        {
            if(e.detail?.piece === 'circuit')
                this.lancer()
        })
        this.game.ticker.events.on('tick', () => this.update(), 9)
    }

    setDom()
    {
        this.el = document.createElement('div')
        this.el.className = 'yani-chrono yani-chrono-circuit'
        this.el.setAttribute('role', 'timer')
        this.el.innerHTML = '<small class="haut" aria-live="polite"></small><b></b><small class="bas"></small>'
        this.lignes = { haut: this.el.querySelector('.haut'), temps: this.el.querySelector('b'), bas: this.el.querySelector('.bas') }
        // M-05 : les tours s'enchaînaient sans moyen d'arrêter
        this.quitter = document.createElement('button')
        this.quitter.type = 'button'
        this.quitter.className = 'yani-quitter-course'
        this.quitter.textContent = t({ fr: 'Quitter la course', en: 'Leave the race' })
        this.quitter.addEventListener('click', () => this.arreter())
        this.quitter.addEventListener('touchend', (event) =>
        {
            event.preventDefault()
            this.arreter()
        })
        this.el.append(this.quitter)
        this.decompte = document.createElement('div')
        this.decompte.className = 'yani-decompte'
        this.decompte.setAttribute('aria-live', 'assertive')
        // les cinq feux du départ, à l'écran
        this.rampe = document.createElement('div')
        this.rampe.className = 'yani-feux'
        this.rampe.setAttribute('role', 'img')
        this.rampe.innerHTML = '<i></i>'.repeat(FEUX)
        // bandeau du haut : arrêt au stand, DRS
        this.bandeau = document.createElement('div')
        this.bandeau.className = 'yani-bandeau-circuit'
        this.bandeau.setAttribute('role', 'status')
        this.bandeau.setAttribute('aria-live', 'polite')
        this.bandeau.innerHTML = '<span></span><b></b><i><u></u></i>'
        this.bandeauLignes = { titre: this.bandeau.querySelector('span'), valeur: this.bandeau.querySelector('b'), jauge: this.bandeau.querySelector('u') }
        document.body.append(this.el, this.decompte, this.rampe, this.bandeau)

        const style = document.createElement('style')
        style.textContent = `
            .yani-decompte { position: fixed; inset: 0; display: grid; place-items: center; z-index: 45; pointer-events: none;
                font: 400 min(34vw, 220px)/1 'Bebas Neue', Impact, sans-serif; color: #fff; opacity: 0;
                text-shadow: 0 6px 0 #2a3f7a, 0 14px 40px rgba(8, 16, 40, 0.55); }
            .yani-decompte.go { color: #f2cf4a; }
            .yani-chrono-circuit .yani-quitter-course { display: none; margin: 8px auto 0; min-height: 44px; padding: 0 16px; border: 0; border-radius: 999px;
                background: rgba(238, 241, 255, 0.14); color: #e8eef9; font: 700 14px 'Bricolage Grotesque', system-ui, sans-serif;
                pointer-events: auto; cursor: pointer; transition: background 0.15s ease-in; }
            .yani-chrono-circuit .yani-quitter-course:hover { background: rgba(238, 241, 255, 0.26); }
            .yani-chrono-circuit.en-course .yani-quitter-course { display: block; }
            .yani-chrono-circuit.en-course { pointer-events: auto; }
            .yani-decompte.pop { animation: yani-pop 0.9s cubic-bezier(0.22, 0.8, 0.24, 1) both; }
            @keyframes yani-pop { 0% { opacity: 0; transform: scale(1.6); } 18% { opacity: 1; transform: scale(1); } 75% { opacity: 1; } 100% { opacity: 0; transform: scale(0.92); } }
            @media (prefers-reduced-motion: reduce) { .yani-decompte.pop { animation: none; opacity: 1; } }
            .yani-feux { position: fixed; left: 50%; top: 22%; transform: translate(-50%, -12px); z-index: 45; display: flex; gap: min(2.6vw, 16px);
                padding: min(2.4vw, 14px) min(3.2vw, 20px); border-radius: 18px; background: rgba(10, 14, 28, 0.9); border: 2px solid rgba(238, 241, 255, 0.14);
                box-shadow: 0 14px 40px rgba(8, 16, 40, 0.45); opacity: 0; pointer-events: none; transition: opacity 0.2s ease-in, transform 0.2s ease-in; }
            .yani-feux.visible { opacity: 1; transform: translate(-50%, 0); }
            .yani-feux i { width: min(11vw, 58px); height: min(11vw, 58px); border-radius: 50%; background: #2a1014; box-shadow: inset 0 0 0 3px rgba(0, 0, 0, 0.5); }
            .yani-feux i.on { background: radial-gradient(circle at 38% 34%, #ff9a8c, #ff2d1e 55%, #b70f08); box-shadow: 0 0 26px rgba(255, 56, 36, 0.85), inset 0 0 0 3px rgba(0, 0, 0, 0.25); }
            .yani-bandeau-circuit { position: fixed; left: 50%; top: 18px; transform: translate(-50%, calc(-100% - 60px)); visibility: hidden; z-index: 41; min-width: 190px; padding: 9px 20px 11px;
                border-radius: 16px; background: rgba(13, 19, 38, 0.92); color: #e8eef9; text-align: center; pointer-events: none;
                font: 700 13px 'Bricolage Grotesque', system-ui, sans-serif; letter-spacing: 0.04em; box-shadow: 0 10px 30px rgba(8, 16, 40, 0.4);
                transition: transform 0.28s ease-in, visibility 0s linear 0.28s; }
            .yani-bandeau-circuit.visible { transform: translate(-50%, 0); visibility: visible; transition: transform 0.28s cubic-bezier(0.22, 0.8, 0.24, 1), visibility 0s; }
            .yani-bandeau-circuit span { display: block; color: #a9b6d3; text-transform: uppercase; }
            .yani-bandeau-circuit b { display: block; font: 400 34px/1.05 'Bebas Neue', Impact, sans-serif; letter-spacing: 0.02em; color: #fff; }
            .yani-bandeau-circuit i { display: block; height: 5px; margin-top: 6px; border-radius: 3px; background: rgba(238, 241, 255, 0.16); overflow: hidden; }
            .yani-bandeau-circuit u { display: block; height: 100%; width: 0; background: #f2cf4a; border-radius: 3px; }
            .yani-bandeau-circuit.sans-jauge i { display: none; }
            .yani-bandeau-circuit.pret b { color: #8df29a; }
            .yani-bandeau-circuit.pret u { background: #8df29a; }
            .yani-bandeau-circuit.drs b { color: #7cecff; }
            .yani-bandeau-circuit.record b { color: #f2cf4a; }
            @media (max-width: 720px) { .yani-bandeau-circuit { top: auto; bottom: 34%; transform: translate(-50%, 40px); opacity: 0; transition: transform 0.28s ease-in, opacity 0.28s ease-in, visibility 0s linear 0.28s; }
                .yani-bandeau-circuit.visible { opacity: 1; } }
            @media (prefers-reduced-motion: reduce) { .yani-feux, .yani-bandeau-circuit { transition: none; } }
        `
        document.head.append(style)
    }

    // ------------------------------------------------------------------ départ arrêté

    lancer()
    {
        if(this.etat === 'depart')
            return
        this.quitte = false
        const game = this.game
        const grille = game.respawns.getByName('circuit')
        if(!grille)
            return
        game.inputs.interactiveButtons.clearItems()

        game.overlay.show(() =>
        {
            game.physicalVehicle.moveTo(grille.position, grille.rotation)
            const pieton = game.pieton
            if(pieton?.actif)
            {
                pieton.placer(grille.position.clone().setY(grille.position.y + 0.5))
                pieton.monter()
            }
            game.player.state = Player.STATE_LOCKED
            this.etat = 'depart'
            this.grille = grille.position.clone()
            this.voitureDepart = game.garage?.active ?? null
            this.balise = 0
            this.tour = 0
            this.indice = null
            // pendant le décompte, le chrono et « Quitter la course » sont déjà là
            this.ecrire(t({ fr: 'Circuit', en: 'Circuit' }), format(0), t({ fr: 'Départ arrêté', en: 'Standing start' }))
            this.el.classList.remove('record')
            this.el.classList.add('visible', 'en-course')
            game.overlay.hide()

            // cinq feux, un toutes les 750 ms ; ils restent allumés un temps tiré au hasard, puis s'éteignent
            this.annulerDecompte()
            this.allumerFeux(0)
            this.rampe.classList.add('visible')
            for(let k = 1; k <= FEUX; k++)
            {
                this.minuteurs.push(setTimeout(() =>
                {
                    this.allumerFeux(k)
                    this.game.sons?.jouer('decompteCircuit')
                }, 500 + k * PAS_FEU))
            }
            const attente = ATTENTE_FEUX[0] + Math.random() * (ATTENTE_FEUX[1] - ATTENTE_FEUX[0])
            this.minuteurs.push(setTimeout(() =>
            {
                this.allumerFeux(0)
                this.rampe.classList.remove('visible')
                this.montrerDecompte(t({ fr: 'Partez', en: 'Go' }), true)
                game.player.state = Player.STATE_DEFAULT
                this.attendReaction = performance.now()
                this.reaction = null
                this.demarrer()
            }, 500 + FEUX * PAS_FEU + attente))
        })
    }

    annulerDecompte()
    {
        for(const minuteur of this.minuteurs)
            clearTimeout(minuteur)
        this.minuteurs = []
        this.allumerFeux(0)
        this.rampe?.classList.remove('visible')
        this.attendReaction = 0
    }

    // ------------------------------------------------------------------ feux du portique

    /** un matériau par feu (les cinq cylindres feuDepart0..4 de la zone « circuit ») : rouge sombre éteint, rouge vif allumé */
    setFeux()
    {
        const game = this.game
        this.feux = []
        for(let k = 0; k < FEUX; k++)
        {
            const allume = uniform(0)
            const material = new THREE.MeshBasicNodeMaterial()
            material.outputNode = Fn(() =>
            {
                const sortie = vec4(mix(color('#3a1216'), color('#ff6a52').mul(1.25), allume), 1) // sprint 4 : rouge franc mais sans saturation (avant ×2,6)
                sortie.assign(MeshDefaultMaterial.revealDiscardNodeBuilder(game, sortie))
                return sortie
            })()
            material.fog = false
            material.userData.prevent = true
            this.feux.push({ allume, material })
        }
    }

    /** les n premiers feux allumés (0 : tous éteints), sur le portique et à l'écran */
    allumerFeux(n)
    {
        this.feux?.forEach((feu, k) => { feu.allume.value = k < n ? 1 : 0 })
        if(!this.rampe)
            return
        ;[ ...this.rampe.children ].forEach((el, k) => el.classList.toggle('on', k < n))
        this.rampe.setAttribute('aria-label', t({ fr: `${n} feux sur ${FEUX}`, en: `${n} of ${FEUX} lights` }))
    }

    /** le décor arrive après nous (World.step) : feux du portique et tableau des temps */
    brancher()
    {
        const zone = this.game.world.batiments?.items.get('circuit')
        if(!zone)
            return false
        this.branche = true
        for(const objet of zone.objects.items)
        {
            const nom = objet.visual?.object3D?.name ?? ''
            const feu = /^feuDepart(\d)$/.exec(nom)
            if(feu)
                objet.visual.object3D.traverse((child) =>
                {
                    if(child.isMesh)
                        child.material = this.feux[Number(feu[1])].material
                })
        }
        const mesh = zone.images?.find((m) => m.name === 'imageTemps')
        if(mesh)
        {
            this.tableau = toile(840, 500, (ctx, w, h) => this.dessinerTableau(ctx, w, h))
            materiauDehors(mesh, this.tableau)
        }
        return true
    }

    dessinerTableau(ctx, w, h)
    {
        ctx.fillStyle = '#0d1326'
        ctx.fillRect(0, 0, w, h)
        const lignes = [
            [ anglais ? 'BEST LAP' : 'MEILLEUR TOUR', this.meilleur ? format(this.meilleur) : '—', '#f2cf4a' ],
            [ anglais ? 'LAST LAP' : 'DERNIER TOUR', this.dernierTour ? format(this.dernierTour) : '—', '#ffffff' ],
            [ anglais ? 'REACTION' : 'RÉACTION', this.meilleureReaction ? `${decimal(this.meilleureReaction)} s` : '—', '#ff7a66' ],
            [ anglais ? 'PIT STOP' : 'ARRÊT AU STAND', this.meilleurArret ? `${decimal(this.meilleurArret)} s` : '—', '#7cecff' ],
        ]
        const pas = (h - 36) / lignes.length
        ctx.textBaseline = 'middle'
        lignes.forEach(([ titre, valeur, teinte ], i) =>
        {
            const y = 18 + pas * (i + 0.5)
            if(i)
            {
                ctx.fillStyle = 'rgba(232, 238, 249, 0.14)'
                ctx.fillRect(34, 18 + pas * i - 1, w - 68, 2)
            }
            ctx.textAlign = 'left'
            ctx.font = `800 34px ${TEXTE}`
            ctx.fillStyle = '#a9b6d3'
            ctx.fillText(titre, 40, y)
            ctx.textAlign = 'right'
            ctx.font = `400 ${valeur.length > 9 ? 62 : 84}px ${POLICE}`
            ctx.fillStyle = teinte
            ctx.fillText(valeur, w - 40, y + 4)
        })
    }

    /** « Quitter la course » : on garde la voiture où elle est, le chrono s'efface */
    arreter()
    {
        if(this.etat === 'depart')
        {
            this.annulerDecompte()
            this.game.player.state = Player.STATE_DEFAULT
        }
        this.etat = 'libre'
        this.resultatJusqua = 0
        // on ne relance pas un tour en repassant la ligne : il faut d'abord quitter la piste
        // (ou « Lancer une course »), sinon la course reprenait toute seule (bug 18 de l'audit)
        this.quitte = true
        this.afficher(null)
    }

    /** tour annulé (raccourci, trop longtemps hors piste) : on le dit, puis on attend la ligne */
    annuler(raison)
    {
        this.etat = 'libre'
        this.ecrire(raison, '—', t({ fr: 'Repasse la ligne pour relancer', en: 'Cross the line to restart' }))
        this.el.classList.remove('record', 'en-course')
        this.el.classList.add('visible')
        this.resultatJusqua = this.horloge + 3
    }

    ecrire(haut, temps, bas)
    {
        const l = this.lignes
        if(l.haut.textContent !== haut)
            l.haut.textContent = haut
        if(l.temps.textContent !== temps)
            l.temps.textContent = temps
        if(l.bas.textContent !== bas)
            l.bas.textContent = bas
    }

    montrerDecompte(texte, go)
    {
        const el = this.decompte
        this.game.sons?.jouer(go ? 'departCircuit' : 'decompteCircuit')
        el.textContent = texte
        el.classList.toggle('go', go)
        el.classList.remove('pop')
        void el.offsetWidth
        el.classList.add('pop')
    }

    demarrer()
    {
        this.etat = 'course'
        this.debut = this.horloge
        this.balise = 0
        this.tour = 1
        this.horsPiste = 0
        this.horsPisteTotal = 0
        this.dernierAvance = null
        this.sorti = false
    }

    // ------------------------------------------------------------------ suivi de la voiture

    plusProche(x, z)
    {
        let meilleur = Infinity
        let indice = 0
        // recherche locale autour du dernier point connu, complète sinon
        const debut = this.indice === null ? 0 : this.indice - 30
        const fin = this.indice === null ? N : this.indice + 30
        for(let k = debut; k < fin; k++)
        {
            const i = ((k % N) + N) % N
            const p = C.pts[i]
            const d = (p[0] - x) ** 2 + (p[1] - z) ** 2
            if(d < meilleur)
            {
                meilleur = d
                indice = i
            }
        }
        return { indice, distance: Math.sqrt(meilleur) }
    }

    /** dans la voie des stands (raccords compris) : elle compte comme la piste */
    dansStands(x, z)
    {
        if(!STANDS)
            return false
        const marge = (STANDS.w / 2 + 1.2) ** 2
        for(let k = 0; k < STANDS.pts.length; k += 2)
        {
            const q = STANDS.pts[k]
            if((q[0] - x) ** 2 + (q[1] - z) ** 2 < marge)
                return true
        }
        return false
    }

    update()
    {
        this.horloge += this.game.ticker.delta
        if(!this.branche)
        {
            this.essais = (this.essais ?? 0) + 1
            if(this.essais % 30 === 1)
                this.brancher()
        }
        if(this.etat === 'depart')
        {
            // pendant les feux : une téléportation (carte, R), un changement de voiture ou la descente
            // annulent le départ, au lieu de lancer la course loin de la piste (bug 17 de l'audit)
            const g = this.game
            const p = g.physicalVehicle.position
            const loin = this.grille && Math.hypot(p.x - this.grille.x, p.z - this.grille.z) > 6
            const autreVoiture = (g.garage?.active ?? null) !== this.voitureDepart
            if(loin || autreVoiture || g.pieton?.actif)
                this.arreter()
            return
        }

        const game = this.game
        const maintenant = this.horloge
        const enVoiture = !game.pieton?.actif
        const p = game.physicalVehicle.position
        const { indice, distance } = this.plusProche(p.x, p.z)
        const auxStands = enVoiture && distance < 16 && this.dansStands(p.x, p.z)
        const surPiste = enVoiture && (distance < DEMI_LARGEUR || auxStands)
        this.indice = surPiste ? indice : null
        if(this.quitte && (!enVoiture || distance > DEMI_LARGEUR + 12))
            this.quitte = false

        // gestes tolérants : après les feux, le chrono du tour ne part qu'au premier coup d'accélérateur
        if(this.attendReaction && game.accessibilite?.tolerant && this.etat === 'course')
            this.debut = this.horloge
        // temps de réaction : de l'extinction des feux au premier coup d'accélérateur
        if(this.attendReaction && Math.abs(game.player.accelerating) > 0.05)
        {
            this.noterReaction((performance.now() - this.attendReaction) / 1000)
            this.attendReaction = 0
        }
        this.updateStand(enVoiture, p, maintenant)
        this.updateDrs(enVoiture && distance < C.w / 2 + 1, indice)

        const avant = this.avance
        const avance = (indice - C.depart + N) % N
        this.avance = avance

        if(surPiste && this.etat === 'course')
        {
            // retour sur la piste : on ne doit pas avoir avancé sur le tour en coupant par l'herbe
            if(this.sorti && this.dernierAvance !== null)
            {
                const gain = (avance - this.dernierAvance + N) % N
                if(gain > GAIN_HORS_PISTE && gain < N / 2)
                {
                    this.annuler(t({ fr: 'Raccourci : tour annulé', en: 'Shortcut: lap void' }))
                    return
                }
            }
            this.sorti = false
            this.dernierAvance = avance
        }
        else if(this.etat === 'course')
            this.sorti = true

        if(surPiste)
        {
            // la ligne : on passe de la fin du tour à son début, en marche avant
            const ligne = avant > N - 25 && avance < 25
            if(ligne && !this.quitte)
                this.ligne(maintenant)
            else if(this.etat === 'course' && this.balise < BALISES - 1)
            {
                const prochaine = (this.balise + 1) * PAS_BALISE
                if(avance >= prochaine && avance < prochaine + 25)
                    this.balise++
            }
        }

        if(this.etat === 'course')
        {
            // hors piste : 4 s d'affilée, ou 6 s cumulées sur le tour (avant, une image sur la piste remettait à zéro)
            this.horsPiste = surPiste ? 0 : this.horsPiste + game.ticker.delta
            if(!surPiste)
                this.horsPisteTotal += game.ticker.delta
            const marge = game.accessibilite?.tolerant ? 2 : 1
            if(this.horsPiste > 4 * marge || this.horsPisteTotal > HORS_PISTE_MAX * marge)
            {
                this.annuler(t({ fr: 'Trop hors piste : tour annulé', en: 'Too far off track: lap void' }))
                return
            }
            if(maintenant - this.debut > 300)
            {
                this.etat = 'libre'
                this.afficher(null)
                return
            }
            if(maintenant > this.resultatJusqua)
                this.afficher(maintenant - this.debut)
        }
        else if(maintenant > this.resultatJusqua)
            this.afficher(null)
    }

    // ------------------------------------------------------------------ réaction, stands, DRS

    noterReaction(temps)
    {
        this.reaction = temps
        const record = !this.meilleureReaction || temps < this.meilleureReaction
        if(record)
        {
            this.meilleureReaction = temps
            localStorage.setItem('yaniMeilleureReaction', String(Math.round(temps * 1000) / 1000))
            this.tableau?.userData.redessiner()
        }
        this.info = t({ fr: `Réaction : ${decimal(temps)} s`, en: `Reaction: ${decimal(temps)} s` })
        this.infoJusqua = this.horloge + 4
    }

    montrerBandeau(titre, valeur, { jauge = null, classe = '' } = {})
    {
        const l = this.bandeauLignes
        if(l.titre.textContent !== titre)
            l.titre.textContent = titre
        if(l.valeur.textContent !== valeur)
            l.valeur.textContent = valeur
        l.jauge.style.width = `${Math.round((jauge ?? 0) * 100)}%`
        const classes = `yani-bandeau-circuit visible ${jauge === null ? 'sans-jauge' : ''} ${classe}`.trim().replace(/\s+/g, ' ')
        if(this.bandeau.className !== classes)
            this.bandeau.className = classes
    }

    cacherBandeau()
    {
        if(this.bandeau.classList.contains('visible'))
            this.bandeau.classList.remove('visible')
    }

    /**
     * Arrêt au stand : la voiture s'immobilise dans le cadre jaune, le service dure 2 s, puis le chrono de
     * l'arrêt court jusqu'à ce qu'elle soit sortie du cadre. Repartir avant la fin du service annule l'arrêt.
     */
    updateStand(enVoiture, p, maintenant)
    {
        const stand = this.stand
        if(!STANDS)
            return
        const b = STANDS.box
        const dx = p.x - b.x, dz = p.z - b.z
        const lon = dx * b.tx + dz * b.tz
        const lat = - dx * b.tz + dz * b.tx
        const vitesse = this.game.physicalVehicle.xzSpeed
        const dansCadre = enVoiture && Math.abs(lon) < 1.3 && Math.abs(lat) < 0.9
        const proche = enVoiture && Math.abs(lon) < 6 && Math.abs(lat) < 2.2

        if(stand.etat === 'hors')
        {
            if(dansCadre && vitesse < 0.5)
            {
                stand.etat = 'service'
                stand.debut = maintenant
                this.game.sons?.jouer('pistoletStand')
            }
            else if(proche && vitesse < 0.5 && maintenant > stand.jusqua)
                this.montrerBandeau(t({ fr: 'Stands', en: 'Pits' }), t({ fr: 'Arrête-toi dans le cadre jaune', en: 'Stop inside the yellow box' }), { classe: 'conseil' })
            else if(maintenant > stand.jusqua && !this.drs)
                this.cacherBandeau()
            return
        }

        const ecoule = maintenant - stand.debut
        const sorti = !enVoiture || Math.abs(lon) > 2.7 || Math.abs(lat) > 1.9
        if(stand.etat === 'service')
        {
            if(sorti || Math.abs(lon) > 1.7 || Math.abs(lat) > 1.2)
            {
                stand.etat = 'hors'
                stand.jusqua = maintenant + 2.5
                this.montrerBandeau(t({ fr: 'Arrêt au stand', en: 'Pit stop' }), t({ fr: 'Parti trop tôt', en: 'Left too early' }), { classe: 'conseil' })
                return
            }
            if(ecoule >= SERVICE)
            {
                stand.etat = 'pret'
                this.game.sons?.jouer('finStand')
            }
            else if(ecoule > 0.9 && ecoule - this.game.ticker.delta <= 0.9)
                this.game.sons?.jouer('pistoletStand')
            this.montrerBandeau(t({ fr: 'Arrêt au stand', en: 'Pit stop' }), `${decimal(ecoule)} s`, { jauge: Math.min(1, ecoule / SERVICE) })
        }
        else if(sorti)
        {
            stand.etat = 'hors'
            stand.jusqua = maintenant + 4
            if(!enVoiture)
            {
                this.cacherBandeau()
                return
            }
            this.dernierArret = ecoule
            const record = !this.meilleurArret || ecoule < this.meilleurArret
            if(record)
            {
                this.meilleurArret = ecoule
                localStorage.setItem('yaniMeilleurArret', String(Math.round(ecoule * 1000) / 1000))
            }
            if(ecoule < 3)
                this.game.achievements?.setProgress('arretStand', 1)
            this.tableau?.userData.redessiner()
            this.montrerBandeau(
                record ? t({ fr: 'Meilleur arrêt', en: 'Best pit stop' }) : t({ fr: 'Arrêt au stand', en: 'Pit stop' }),
                `${decimal(ecoule)} s`,
                { classe: record ? 'record' : '' }
            )
        }
        else
            this.montrerBandeau(t({ fr: 'Service terminé', en: 'Service done' }), t({ fr: 'Repars !', en: 'Go!' }) + ` ${decimal(ecoule)} s`, { jauge: 1, classe: 'pret' })
    }

    /** zone DRS : dans le sens de la course, accélérateur enfoncé, une poussée vers l'avant */
    updateDrs(surPiste, indice)
    {
        const game = this.game
        const voiture = game.physicalVehicle
        let dedans = false
        if(surPiste)
            for(const zone of DRS)
            {
                const longueur = (zone.fin - zone.debut + N) % N
                if((indice - zone.debut + N) % N < longueur)
                    dedans = true
            }
        const tangente = C.tang[indice]
        const avant = voiture.forward
        const dansLeSens = avant.x * tangente[0] + avant.z * tangente[1] > 0.5
        const actif = dedans && dansLeSens && game.player.accelerating > 0.2 && voiture.xzSpeed > 4 && this.stand.etat === 'hors'
        if(actif)
        {
            const corps = voiture.chassis?.physical?.body
            if(corps && voiture.wheels?.inContactCount > 1)
            {
                const pousse = corps.mass() * POUSSEE_DRS * game.ticker.delta
                corps.applyImpulse({ x: avant.x * pousse, y: 0, z: avant.z * pousse }, true)
            }
            this.montrerBandeau(t({ fr: 'Aileron ouvert', en: 'Wing open' }), 'DRS', { classe: 'drs' })
        }
        if(actif && !this.drs)
            game.sons?.jouer('drsCircuit')
        else if(!actif && this.drs && this.horloge > this.stand.jusqua)
            this.cacherBandeau()
        this.drs = actif
    }

    ligne(maintenant)
    {
        if(this.etat === 'course' && this.balise === BALISES - 1)
        {
            this.arrivee(maintenant - this.debut)
            this.tour++
        }
        else if(this.etat === 'course' && maintenant - this.debut < 8)
            return // le départ arrêté se fait quelques mètres derrière la ligne
        else
            this.tour = 1
        this.etat = 'course'
        this.debut = maintenant
        this.balise = 0
        this.horsPiste = 0
        this.horsPisteTotal = 0
        this.dernierAvance = null
        this.sorti = false
    }

    // ------------------------------------------------------------------ affichage

    afficher(temps)
    {
        if(temps === null)
        {
            this.el.classList.remove('visible', 'en-course')
            return
        }
        this.el.classList.remove('record')
        const bas = this.info && this.horloge < this.infoJusqua
            ? this.info
            : this.meilleur ? t({ fr: `Meilleur tour : ${format(this.meilleur)}`, en: `Best lap: ${format(this.meilleur)}` }) : t({ fr: `${this.balise}/${BALISES - 1} balises`, en: `${this.balise}/${BALISES - 1} checkpoints` })
        this.ecrire(t({ fr: `Circuit, tour ${this.tour}`, en: `Circuit, lap ${this.tour}` }), format(temps), bas)
        this.el.classList.add('visible', 'en-course')
    }

    arrivee(temps)
    {
        const record = !this.meilleur || temps < this.meilleur
        if(record)
        {
            this.meilleur = temps
            localStorage.setItem('yaniMeilleurCircuit', String(temps))
        }
        this.dernierTour = temps
        this.tableau?.userData.redessiner()
        this.game.achievements.setProgress('tourDeCircuit', 1)
        this.ecrire(
            record ? t({ fr: 'Nouveau record', en: 'New record' }) : t({ fr: `Tour ${this.tour} bouclé`, en: `Lap ${this.tour} done` }),
            format(temps),
            record ? t({ fr: 'Le tour suivant est lancé', en: 'Next lap started' }) : t({ fr: `Meilleur tour : ${format(this.meilleur)}`, en: `Best lap: ${format(this.meilleur)}` })
        )
        this.el.classList.toggle('record', record)
        this.el.classList.add('visible', 'en-course')
        this.resultatJusqua = this.horloge + 3
    }
}
