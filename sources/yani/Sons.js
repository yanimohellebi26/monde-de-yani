import { Game } from '../Game/Game.js'

/**
 * Le son du jeu, en Web Audio. Aucun fichier de bruitage : les bruitages sont synthétisés ici
 * (oscillateurs et bruit filtré), et les seuls fichiers lus sont les musiques de Kounine (CC0)
 * et les extraits du disquaire.
 *
 *   musique ── baisse (extrait) ── passe-bas (salles) ─┐
 *   extraits du disquaire ─────────────────────────────┼── général (volume, coupure, onglet caché) ── sortie
 *   bruitages ─────────────────────────────────────────┘
 *
 * La musique et les extraits sont lus en flux par un élément <audio> branché sur le graphe : rien
 * n'est décodé en entier en mémoire.
 *
 * Utilisation : game.sons.jouer('ploufPeche'), game.sons.extrait(url), game.sons.entrerSalle(id)…
 * Avant le premier geste du visiteur (clic d'intro), le navigateur interdit le son : tout appel
 * est alors sans effet.
 */

const NIVEAU_MUSIQUE = 0.2      // musiques normalisées à -16 LUFS : environ -30 LUFS dans le jeu
const NIVEAU_EXTRAIT = 0.18     // extraits iTunes vers -12 LUFS : un peu au-dessus de la musique
const NIVEAU_BRUITAGES = 0.45
const BAISSE_EXTRAIT = 0.1      // la musique pendant un extrait
const COUPURE_SALLE = 2400      // passe-bas léger à l'intérieur des bâtiments (Hz)
const COUPURE_DEHORS = 20000

function lireStockage(cle, defaut)
{
    try
    {
        const v = localStorage.getItem(cle)
        return v === null ? defaut : v
    }
    catch(e)
    {
        return defaut
    }
}

function ecrireStockage(cle, valeur)
{
    try
    {
        localStorage.setItem(cle, valeur)
    }
    catch(e)
    {
        // stockage refusé : le réglage vaut pour la session
    }
}

export class Sons
{
    constructor()
    {
        this.game = Game.getInstance()

        this.ctx = null
        this.coupe = false              // coupure demandée (touche L, bouton, Options)
        this.cache = false              // onglet caché ou fenêtre sans le focus
        let volume = parseFloat(lireStockage('yaniVolume', '1'))
        // ancien curseur des réglages, en pour cent
        if(volume > 1)
            volume /= 100
        this.volume = Number.isFinite(volume) ? Math.min(1, Math.max(0, volume)) : 1

        this.musique = { el: null, enCours: false }
        this.lecteurExtrait = { el: null, enCours: false }
        this.klaxon = null
        this.frein = null
        this.patins = null
        this.roulementManuel = null

        // un extrait lancé hors d'un bâtiment s'arrête avec son panneau
        window.addEventListener('yani:panneau-ferme', () =>
        {
            if(!this.game.salle?.batiment)
                this.arreterExtrait()
        })
    }

    /** au premier geste du visiteur (clic ou touche de l'intro) */
    demarrer()
    {
        if(this.ctx)
            return
        const AC = window.AudioContext || window.webkitAudioContext
        if(!AC)
            return
        try
        {
            this.ctx = new AC({ latencyHint: 'interactive' })
        }
        catch(e)
        {
            console.warn('Sons > Web Audio indisponible', e)
            return
        }
        const c = this.ctx

        this.general = c.createGain()
        this.general.gain.value = 0
        this.general.connect(c.destination)

        this.passeBas = c.createBiquadFilter()
        this.passeBas.type = 'lowpass'
        this.passeBas.frequency.value = COUPURE_DEHORS
        this.passeBas.Q.value = 0.5
        this.passeBas.connect(this.general)

        this.busMusique = c.createGain()
        this.busMusique.gain.value = NIVEAU_MUSIQUE
        this.busMusique.connect(this.passeBas)

        this.busExtrait = c.createGain()
        this.busExtrait.gain.value = NIVEAU_EXTRAIT
        this.busExtrait.connect(this.general)

        this.busBruitages = c.createGain()
        this.busBruitages.gain.value = NIVEAU_BRUITAGES
        this.busBruitages.connect(this.general)

        // une seconde de bruit blanc, réutilisée par tous les bruitages
        this.bruit = c.createBuffer(1, c.sampleRate, c.sampleRate)
        const donnees = this.bruit.getChannelData(0)
        for(let i = 0; i < donnees.length; i++)
            donnees[i] = Math.random() * 2 - 1

        // un élément <audio> créé avant le démarrage est branché maintenant
        if(this.musique.el)
            this.brancher(this.musique, this.busMusique)

        // Safari, ou un démarrage sans geste : le contexte reste suspendu jusqu'à la prochaine action
        const reprendre = () =>
        {
            if(c.state === 'suspended' && !this.cache)
                c.resume().catch(() => {})
        }
        for(const type of [ 'pointerdown', 'keydown', 'touchend' ])
            window.addEventListener(type, reprendre, { passive: true })

        this.appliquer()

        this.game.ticker.events.on('tick', () => this.update(), 14)

        // un petit déclic sous chaque bouton de l'interface (menus, réglages, commandes tactiles)
        document.addEventListener('click', (event) =>
        {
            if(event.target instanceof Element && event.target.closest('button, [role="button"], .button, summary'))
                this.jouer('clic')
        }, true)
    }

    // ------------------------------------------------------------------ réglages

    /** volume général et coupure, en douceur */
    appliquer()
    {
        if(!this.ctx)
            return
        const cible = (this.coupe || this.cache) ? 0 : this.volume * this.volume
        this.general.gain.setTargetAtTime(cible, this.ctx.currentTime, 0.04)

        // onglet caché : le contexte s'arrête (plus de calcul audio), les lecteurs se mettent en pause
        if(this.cache)
        {
            this.ctx.suspend().catch(() => {})
            this.musique.el?.pause()
            this.lecteurExtrait.el?.pause()
        }
        else
        {
            this.ctx.resume().catch(() => {})
            if(this.musique.enCours && this.musique.el?.paused)
                this.musique.el.play().catch(() => {})
            if(this.lecteurExtrait.enCours && this.lecteurExtrait.el?.paused)
                this.lecteurExtrait.el.play().catch(() => {})
        }
        if(this.lecteurExtrait.direct && this.lecteurExtrait.el)
            this.lecteurExtrait.el.volume = (this.coupe || this.cache) ? 0 : NIVEAU_EXTRAIT * this.volume
    }

    couper(coupe)
    {
        this.coupe = coupe
        this.appliquer()
    }

    cacher(cache)
    {
        if(this.cache === cache)
            return
        this.cache = cache
        this.appliquer()
    }

    reglerVolume(volume)
    {
        this.volume = Math.min(1, Math.max(0, volume))
        ecrireStockage('yaniVolume', String(this.volume))
        this.appliquer()
    }

    // ------------------------------------------------------------------ lecteurs en flux

    brancher(lecteur, bus)
    {
        if(!this.ctx || lecteur.source || lecteur.direct)
            return
        try
        {
            lecteur.source = this.ctx.createMediaElementSource(lecteur.el)
            lecteur.source.connect(bus)
        }
        catch(e)
        {
            // sans graphe, l'élément joue seul : on règle au moins son volume
            lecteur.direct = true
        }
    }

    /** lit une musique en flux ; finie appelée à la fin du morceau */
    lireMusique(src, finie)
    {
        const m = this.musique
        if(!m.el)
        {
            m.el = new window.Audio()
            m.el.preload = 'auto'
            m.el.addEventListener('ended', () =>
            {
                m.enCours = false
                m.finie?.()
            })
            m.el.addEventListener('error', () =>
            {
                m.enCours = false
                console.warn(`Sons > musique illisible : ${m.el.src}`)
            })
            this.brancher(m, this.busMusique)
        }
        m.finie = finie
        m.enCours = true
        m.demande = src
        // Chaque morceau est téléchargé une fois, puis lu depuis la mémoire (Blob, 2,5 Mo). Lu par l'URL,
        // l'élément <audio> fait des requêtes par plages que le cache HTTP ne garde pas toujours : au
        // deuxième passage, le morceau était retéléchargé en entier (audit du 19/12, § 4.3).
        this.morceau(src).then((url) =>
        {
            if(m.demande !== src || !m.enCours)
                return
            m.el.src = url
            if(!this.cache)
                m.el.play().catch(() => {})
        })
    }

    /** URL locale (blob:) du morceau, téléchargé une seule fois ; l'URL d'origine si le téléchargement échoue */
    morceau(src)
    {
        this.morceaux ??= new Map()
        if(!this.morceaux.has(src))
        {
            const promesse = fetch(src)
                .then((reponse) => reponse.ok ? reponse.blob() : Promise.reject(new Error(String(reponse.status))))
                .then((blob) => URL.createObjectURL(blob))
                .catch(() =>
                {
                    this.morceaux.delete(src)
                    return src
                })
            this.morceaux.set(src, promesse)
        }
        return this.morceaux.get(src)
    }

    arreterMusique()
    {
        const m = this.musique
        m.enCours = false
        m.el?.pause()
    }

    /** extrait du disquaire : il passe par le moteur, baisse la musique et suit la coupure du son */
    extrait(url)
    {
        this.arreterExtrait()
        if(!url)
            return
        const x = this.lecteurExtrait
        const el = new window.Audio()
        // les extraits d'Apple autorisent CORS : l'élément peut entrer dans le graphe
        el.crossOrigin = 'anonymous'
        el.preload = 'auto'
        el.src = url
        x.el = el
        x.source = null
        x.direct = false
        x.enCours = true
        el.addEventListener('ended', () =>
        {
            if(x.el === el)
                this.arreterExtrait()
        })
        el.addEventListener('error', () =>
        {
            if(x.el !== el)
                return
            console.warn(`Sons > extrait illisible : ${url}`)
            this.arreterExtrait()
        })
        if(this.ctx)
            this.brancher(x, this.busExtrait)
        else
            x.direct = true
        if(x.direct)
            el.volume = this.coupe ? 0 : NIVEAU_EXTRAIT * this.volume
        this.baisserMusique(true)
        if(!this.cache)
            el.play().catch(() => {})
    }

    arreterExtrait()
    {
        const x = this.lecteurExtrait
        if(!x.el)
            return
        x.el.pause()
        x.el.removeAttribute('src')
        x.el.load()
        x.source?.disconnect()
        x.el = null
        x.source = null
        x.enCours = false
        this.baisserMusique(false)
    }

    baisserMusique(baisse)
    {
        if(!this.ctx)
            return
        this.busMusique.gain.setTargetAtTime(baisse ? NIVEAU_MUSIQUE * BAISSE_EXTRAIT : NIVEAU_MUSIQUE, this.ctx.currentTime, baisse ? 0.12 : 0.5)
    }

    // ------------------------------------------------------------------ salles

    entrerSalle()
    {
        this.jouer('porte')
        if(this.ctx)
            this.passeBas.frequency.setTargetAtTime(COUPURE_SALLE, this.ctx.currentTime, 0.15)
    }

    sortirSalle()
    {
        this.jouer('porte')
        this.arreterExtrait()
        if(this.ctx)
            this.passeBas.frequency.setTargetAtTime(COUPURE_DEHORS, this.ctx.currentTime, 0.2)
    }

    // ------------------------------------------------------------------ bruitages

    /** un bruitage bref, par son nom ; sans effet avant le premier geste ou son coupé */
    jouer(nom, ...options)
    {
        if(!this.ctx || this.cache || this.coupe || this.volume === 0)
            return
        const recette = Sons.recettes[nom]
        if(!recette)
        {
            console.warn(`Sons > bruitage inconnu : ${nom}`)
            return
        }
        recette.call(this, this.ctx.currentTime + 0.005, ...options)
    }

    /** une note : oscillateur avec enveloppe (attaque courte, descente exponentielle) */
    note(t, { type = 'sine', freq, fin = null, duree, niveau, attaque = 0.006 })
    {
        const c = this.ctx
        const o = c.createOscillator()
        const g = c.createGain()
        o.type = type
        o.frequency.setValueAtTime(freq, t)
        if(fin)
            o.frequency.exponentialRampToValueAtTime(fin, t + duree)
        g.gain.setValueAtTime(0.0001, t)
        g.gain.exponentialRampToValueAtTime(niveau, t + attaque)
        g.gain.exponentialRampToValueAtTime(0.0001, t + duree)
        o.connect(g).connect(this.busBruitages)
        o.start(t)
        o.stop(t + duree + 0.02)
    }

    /** un souffle de bruit filtré */
    souffle(t, { filtre = 'bandpass', freq, fin = null, q = 1, duree, niveau, attaque = 0.004 })
    {
        const c = this.ctx
        const s = c.createBufferSource()
        s.buffer = this.bruit
        const f = c.createBiquadFilter()
        f.type = filtre
        f.frequency.setValueAtTime(freq, t)
        if(fin)
            f.frequency.exponentialRampToValueAtTime(fin, t + duree)
        f.Q.value = q
        const g = c.createGain()
        g.gain.setValueAtTime(0.0001, t)
        g.gain.exponentialRampToValueAtTime(niveau, t + attaque)
        g.gain.exponentialRampToValueAtTime(0.0001, t + duree)
        s.connect(f).connect(g).connect(this.busBruitages)
        s.start(t, Math.random() * 0.5)
        s.stop(t + duree + 0.02)
    }

    static recettes = {
        // circuit : « 3, 2, 1 » puis « Partez »
        decompteCircuit(t)
        {
            this.note(t, { type: 'triangle', freq: 660, duree: 0.18, niveau: 0.32 })
        },
        departCircuit(t)
        {
            this.note(t, { type: 'triangle', freq: 990, duree: 0.5, niveau: 0.3 })
            this.note(t, { type: 'sine', freq: 1485, duree: 0.35, niveau: 0.08 })
        },

        // pêche : le bouchon touche l'eau, ça mord, la prise
        ploufPeche(t)
        {
            this.note(t, { freq: 520, fin: 150, duree: 0.16, niveau: 0.28 })
            this.souffle(t, { freq: 1400, fin: 400, q: 1.2, duree: 0.22, niveau: 0.12 })
        },
        touchePeche(t)
        {
            this.note(t, { freq: 280, fin: 620, duree: 0.07, niveau: 0.2 })
            this.note(t + 0.13, { freq: 320, fin: 700, duree: 0.07, niveau: 0.18 })
        },
        prisePeche(t)
        {
            this.souffle(t, { filtre: 'lowpass', freq: 3000, fin: 500, q: 0.7, duree: 0.4, niveau: 0.22 })
            ;[ 523, 659, 784, 1047 ].forEach((f, i) =>
                this.note(t + 0.12 + i * 0.08, { type: 'triangle', freq: f, duree: 0.28, niveau: 0.13 }))
        },

        // bowling : les dix quilles d'un coup
        strike(t)
        {
            ;[ 392, 523, 659, 784 ].forEach((f, i) =>
                this.note(t + i * 0.07, { type: 'triangle', freq: f, duree: 0.22, niveau: 0.13 }))
            this.note(t + 0.3, { type: 'triangle', freq: 1047, duree: 0.7, niveau: 0.14 })
            this.note(t + 0.3, { type: 'sine', freq: 523, duree: 0.7, niveau: 0.08 })
        },

        // pas du piéton : un frottement sourd, un peu différent à chaque pas
        pas(t)
        {
            const f = 260 + Math.random() * 140
            this.souffle(t, { filtre: 'lowpass', freq: f * 2.2, fin: f, q: 0.8, duree: 0.09, niveau: 0.05, attaque: 0.003 })
            this.note(t, { freq: f * 0.35, fin: f * 0.22, duree: 0.06, niveau: 0.035 })
        },

        // choc de la voiture contre un obstacle : un coup sourd (la force, de 0 à 1, est passée par jouer)
        choc(t, force = 0.5)
        {
            this.note(t, { freq: 95, fin: 42, duree: 0.22 + force * 0.1, niveau: 0.1 + force * 0.18, attaque: 0.003 })
            this.souffle(t, { filtre: 'lowpass', freq: 900, fin: 250, q: 0.7, duree: 0.16, niveau: 0.05 + force * 0.08 })
        },

        // un objet dégommable heurté (Degommables.js) : bois sourd pour les lourds, plastique clair pour les légers
        toc(t, force = 0.5, genre = 'leger')
        {
            const f = Math.max(0.05, Math.min(1, force))
            const base = genre === 'lourd' ? 170 : 420
            const h = base * (0.9 + Math.random() * 0.25)
            this.note(t, { type: 'triangle', freq: h, fin: h * 0.55, duree: 0.08 + f * 0.05, niveau: 0.04 + f * 0.12, attaque: 0.002 })
            this.souffle(t, { filtre: 'bandpass', freq: h * 4, q: 1.4, duree: 0.05, niveau: 0.02 + f * 0.06, attaque: 0.002 })
        },

        // drift : la charge du mini-turbo passe au bleu (1) puis à l'orange (2)
        chargeTurbo(t, palier = 1)
        {
            const f = palier === 2 ? 1320 : 990
            this.note(t, { type: 'square', freq: f, fin: f * 1.25, duree: 0.07, niveau: 0.05, attaque: 0.002 })
            this.note(t + 0.06, { type: 'triangle', freq: f * 1.5, duree: 0.09, niveau: 0.05, attaque: 0.002 })
        },

        // mini-turbo au relâchement du drift : un sifflement qui monte et un souffle
        turbo(t, palier = 1)
        {
            const d = palier === 2 ? 0.7 : 0.5
            this.note(t, { type: 'sine', freq: 700, fin: palier === 2 ? 2900 : 2100, duree: d, niveau: 0.11, attaque: 0.02 })
            this.note(t, { type: 'sawtooth', freq: 180, fin: 420, duree: d * 0.8, niveau: 0.035, attaque: 0.01 })
            this.souffle(t, { filtre: 'highpass', freq: 1800, fin: 5200, q: 0.7, duree: d, niveau: 0.09, attaque: 0.03 })
        },

        // klaxon à onde de choc : un coup sourd qui s'éloigne (force : objets touchés)
        onde(t, force = 0.5)
        {
            this.note(t, { freq: 140, fin: 38, duree: 0.45, niveau: 0.14 + force * 0.1, attaque: 0.004 })
            this.souffle(t, { filtre: 'lowpass', freq: 1600, fin: 200, q: 0.8, duree: 0.5, niveau: 0.08 + force * 0.06, attaque: 0.01 })
        },

        // bouton de l'interface : un petit déclic
        clic(t)
        {
            this.note(t, { type: 'triangle', freq: 1800, fin: 1200, duree: 0.035, niveau: 0.035, attaque: 0.002 })
        },

        // route musicale (biomes) : une lame de xylophone, demiTons au-dessus du do central ; force de 0 à 1
        dalleMusicale(t, demiTons = 0, force = 1)
        {
            const f = 261.63 * Math.pow(2, demiTons / 12)
            this.note(t, { type: 'triangle', freq: f, duree: 0.7, niveau: 0.17 * force, attaque: 0.004 })
            this.note(t, { type: 'sine', freq: f * 2, duree: 0.4, niveau: 0.07 * force, attaque: 0.003 })
            this.note(t, { type: 'sine', freq: f * 3.98, duree: 0.12, niveau: 0.035 * force, attaque: 0.002 })
        },

        // drive-in (biomes) : le projecteur change de bobine
        bobine(t)
        {
            this.souffle(t, { filtre: 'bandpass', freq: 1800, q: 2, duree: 0.05, niveau: 0.06 })
            this.souffle(t + 0.07, { filtre: 'bandpass', freq: 1500, q: 2, duree: 0.05, niveau: 0.05 })
            this.note(t + 0.12, { type: 'triangle', freq: 880, fin: 1320, duree: 0.25, niveau: 0.07 })
        },

        // porte d'un bâtiment : le loquet puis le battant
        porte(t)
        {
            this.souffle(t, { filtre: 'highpass', freq: 2500, duree: 0.035, niveau: 0.1 })
            this.note(t + 0.03, { freq: 120, fin: 55, duree: 0.2, niveau: 0.32 })
            this.souffle(t + 0.03, { filtre: 'lowpass', freq: 500, duree: 0.16, niveau: 0.1 })
        },
    }

    /** timbre du moteur de chaque voiture (Garage.js) : forme d'onde, fréquence au ralenti, montée avec la vitesse */
    static moteurs = {
        '4x4': { type: 'sawtooth', base: 52, montee: 1.5, filtre: 520, niveau: 0.05 },
        f1: { type: 'sawtooth', base: 96, montee: 2.6, filtre: 1500, niveau: 0.045 },
        coupe: { type: 'square', base: 70, montee: 1.9, filtre: 800, niveau: 0.04 },
        // le buggy est électrique : un sifflement plus fin, sans grondement
        buggy: { type: 'triangle', base: 180, montee: 2.2, filtre: 2400, niveau: 0.04 },
    }

    // ------------------------------------------------------------------ sons tenus (klaxon, freinage)

    update()
    {
        if(!this.ctx || this.ctx.state !== 'running')
            return
        const game = this.game
        const enVoiture = !game.pieton?.actif && !game.salle?.batiment

        // klaxon (H, ou L3 à la manette) tant que la touche est tenue
        const klaxonne = enVoiture && !!game.inputs.actions.get('honk')?.active
        if(klaxonne && !this.klaxon)
            this.klaxon = this.tenir([ { type: 'sawtooth', freq: 392 }, { type: 'sawtooth', freq: 494 } ], 'lowpass', 1800, 0.07)
        else if(!klaxonne && this.klaxon)
        {
            this.relacher(this.klaxon, 0.04)
            this.klaxon = null
        }

        // moteur de la voiture conduite : deux oscillateurs filtrés qui suivent la vitesse et les gaz,
        // un timbre par voiture (Sons.moteurs)
        const vehicule0 = game.physicalVehicle
        const profil = Sons.moteurs[game.garage?.active?.id] ?? Sons.moteurs['4x4']
        if(this.moteur && this.moteur.profil !== profil)
        {
            this.relacher(this.moteur, 0.05)
            this.moteur = null
        }
        this.suivre('moteur', enVoiture && vehicule0 ? 1 : 0, () =>
        {
            const son = this.tenir([ { type: profil.type, freq: profil.base }, { type: 'sine', freq: profil.base / 2 } ], 'lowpass', profil.filtre, 0)
            son.profil = profil
            return son
        }, (son, f, t) =>
        {
            const v = Math.min(1, (vehicule0?.xzSpeed ?? 0) / 10)
            const gaz = Math.abs(game.player?.accelerating ?? 0)
            const turbo = game.player?.boosting ? 1 : 0
            const freq = profil.base * (1 + v * profil.montee + gaz * 0.18 + turbo * 0.25)
            son.sources[0].frequency.setTargetAtTime(freq, t, 0.09)
            son.sources[1].frequency.setTargetAtTime(freq / 2, t, 0.09)
            son.filtre.frequency.setTargetAtTime(profil.filtre * (0.55 + v * 0.8 + gaz * 0.35), t, 0.1)
            son.gain.gain.setTargetAtTime(f * profil.niveau * (0.45 + v * 0.35 + gaz * 0.25), t, 0.12)
        })

        // crissement du drift (Conduite.js)
        this.suivre('crisse', enVoiture ? (game.conduite?.crissement ?? 0) : 0, () => this.tenir(null, 'bandpass', 1700, 0), (son, f, t) =>
        {
            son.filtre.Q.value = 6
            son.gain.gain.setTargetAtTime(f * 0.11, t, f > 0 ? 0.04 : 0.1)
            son.filtre.frequency.setTargetAtTime(1500 + f * 900, t, 0.06)
        })

        // freinage : du gravier qui crisse, d'autant plus fort qu'on roule vite
        const vehicule = game.physicalVehicle
        let frein = 0
        if(enVoiture && game.player?.braking && vehicule?.wheels?.inContactCount > 0)
            frein = Math.min(1, Math.max(0, (vehicule.xzSpeed - 1.5) / 10))
        this.suivre('frein', frein, () => this.tenir(null, 'bandpass', 1100, 0), (son, f, t) =>
        {
            son.gain.gain.setTargetAtTime(f * 0.12, t, f > 0 ? 0.03 : 0.08)
            son.filtre.frequency.setTargetAtTime(800 + f * 700, t, 0.05)
        })

        // pas du piéton : un bruit par foulée, au sol, sans patins ni nage
        const p = game.pieton
        if(p?.actif && p.auSol && !p.patins && !p.nage && p.vitesse)
        {
            const v = Math.hypot(p.vitesse.x, p.vitesse.z)
            if(v > 0.6)
            {
                this.foulee = (this.foulee ?? 0) + v * game.ticker.delta
                // foulée de 0,7 m en marchant, jusqu'à 1,2 m en courant
                if(this.foulee > Math.min(1.2, 0.55 + v * 0.1))
                {
                    this.foulee = 0
                    this.jouer('pas')
                }
            }
        }

        // chocs de la voiture : une forte perte de vitesse d'une image à l'autre
        const vitesse = enVoiture && vehicule ? vehicule.xzSpeed : 0
        if(enVoiture && this.vitessePrecedente !== undefined)
        {
            const perte = this.vitessePrecedente - vitesse
            const maintenant = performance.now()
            // un saut de position (retour au départ, téléportation) n'est pas un choc
            const saut = this.positionPrecedente ? Math.hypot(vehicule.position.x - this.positionPrecedente.x, vehicule.position.z - this.positionPrecedente.z) : 0
            if(perte > 3 && saut < 2 && !(maintenant < this.chocJusqua))
            {
                this.chocJusqua = maintenant + 250
                this.jouer('choc', Math.min(1, perte / 14))
            }
        }
        this.vitessePrecedente = enVoiture ? vitesse : undefined
        this.positionPrecedente = enVoiture ? { x: vehicule.position.x, z: vehicule.position.z } : null

        // patins : un roulement sourd qui suit la vitesse
        this.suivre('patins', this.forceRoulement(), () => this.tenir(null, 'lowpass', 300, 0), (son, f, t) =>
        {
            son.gain.gain.setTargetAtTime(f * 0.09, t, 0.06)
            son.filtre.frequency.setTargetAtTime(250 + f * 650, t, 0.1)
        })
    }

    /**
     * Roulement des patins, de 0 (arrêt) à 1 (pleine vitesse). Sans appel, il suit tout seul l'état
     * du piéton (patins, au sol, vitesse) ; un appel par image le pilote à la main.
     */
    roulement(force)
    {
        this.roulementManuel = { force, jusqua: performance.now() + 200 }
    }

    forceRoulement()
    {
        const manuel = this.roulementManuel
        if(manuel && performance.now() < manuel.jusqua)
            return Math.min(1, Math.max(0, manuel.force))
        const p = this.game.pieton
        if(!p?.actif || !p.patins || p.nage || !p.auSol || !p.vitesse)
            return 0
        return Math.min(1, Math.hypot(p.vitesse.x, p.vitesse.z) / 14)
    }

    /** un son continu (klaxon, freinage, patins) qui monte, suit une force et s'éteint seul après 0,6 s de calme */
    suivre(nom, force, creer, regler)
    {
        let son = this[nom]
        if(force > 0 && !son)
            son = this[nom] = creer()
        if(!son)
            return
        regler(son, force, this.ctx.currentTime)
        if(force === 0)
        {
            son.calme = (son.calme ?? 0) + this.game.ticker.delta
            if(son.calme > 0.6)
            {
                this.relacher(son, 0.02)
                this[nom] = null
            }
        }
        else
            son.calme = 0
    }

    /** un son continu : des oscillateurs, ou du bruit si oscillateurs est nul */
    tenir(oscillateurs, filtreType, freq, niveau)
    {
        const c = this.ctx
        const t = c.currentTime
        const filtre = c.createBiquadFilter()
        filtre.type = filtreType
        filtre.frequency.value = freq
        filtre.Q.value = oscillateurs ? 0.7 : 0.9
        const gain = c.createGain()
        gain.gain.setValueAtTime(0, t)
        gain.gain.setTargetAtTime(niveau, t, 0.015)
        filtre.connect(gain).connect(this.busBruitages)
        const sources = []
        if(oscillateurs)
        {
            for(const o of oscillateurs)
            {
                const s = c.createOscillator()
                s.type = o.type
                s.frequency.value = o.freq
                s.connect(filtre)
                s.start(t)
                sources.push(s)
            }
        }
        else
        {
            const s = c.createBufferSource()
            s.buffer = this.bruit
            s.loop = true
            s.connect(filtre)
            s.start(t)
            sources.push(s)
        }
        return { sources, filtre, gain }
    }

    relacher(son, duree)
    {
        const t = this.ctx.currentTime
        son.gain.gain.cancelScheduledValues(t)
        son.gain.gain.setTargetAtTime(0, t, duree)
        for(const s of son.sources)
            s.stop(t + duree * 6)
    }
}
