import { Game } from './Game.js'
import gsap from 'gsap'
import { Events } from './Events.js'
import { t } from '../yani/langue.js'
import { Sons } from '../yani/Sons.js'

function lire(cle)
{
    try { return localStorage.getItem(cle) } catch(e) { return null }
}

function ecrire(cle, valeur)
{
    try { localStorage.setItem(cle, valeur) } catch(e) {}
}

const groupeMuet = { items: [], play: () => {}, playRandomNext: () => {} }

class GroupesMuets extends Map
{
    get(nom)
    {
        return super.get(nom) ?? groupeMuet
    }
}

export class Audio
{
    constructor()
    {
        this.game = Game.getInstance()

        this.initiated = false
        // groupes de sons muets : groups.get('click').play() et les autres appels du moteur restent valides
        this.groups = new GroupesMuets()
        this.events = new Events()
        // Yani : le graphe Web Audio, les bruitages synthétisés et les extraits du disquaire
        this.sons = new Sons()

        this.setMute()
        this.setVisibility()
    }

    init()
    {
        if(this.initiated)
            return
        this.initiated = true

        // premier geste du visiteur : le navigateur autorise le son
        this.sons.demarrer()
        this.setPlaylist()
    }

    /**
     * Yani : les bruitages de folio-2025 viennent de banques de sons sous licence ; ils ne sont ni
     * publiés ni chargés, en ligne comme en développement. register() rend donc un son muet qui
     * garde la même forme (play, volume, rate…) pour que le code du moteur qui les appelle reste
     * tel quel. Aucun objet Howl n'est créé et rien n'est mis à jour à chaque image : Howler
     * empilait sans fin les réglages d'un son jamais chargé (Howl._queue, environ 1 Mo par seconde).
     * Les bruitages du jeu sont synthétisés dans sources/yani/Sons.js.
     */
    register(options = {})
    {
        let positions = options.positions ?? null
        if(positions !== null && !(positions instanceof Array))
            positions = [ positions ]

        return {
            muet: true,
            play: () => {},
            positions,
            distanceFade: options.distanceFade ?? null,
            rate: options.rate ?? 1,
            volume: options.volume ?? 0.5,
            autoplay: false,
            playing: false,
        }
    }

    setPlaylist()
    {
        this.playlist = {}
        this.playlist.songs = [
            {
                path: 'sounds/musics/Sudo.mp3',
                name: t({ fr: 'Sudo, de Kounine', en: 'Sudo, by Kounine' })
            },
            {
                path: 'sounds/musics/Boy.mp3',
                name: t({ fr: 'Boy, de Kounine', en: 'Boy, by Kounine' })
            },
            {
                path: 'sounds/musics/Baguira.mp3',
                name: t({ fr: 'Baguira, de Kounine', en: 'Baguira, by Kounine' })
            },
        ]
        this.playlist.index = (Math.floor(Date.now() / 1000 / 60 / 3) % this.playlist.songs.length) // Different music every X minutes
        // this.playlist.index = -1 // Different music every X minutes
        this.playlist.current = null
        this.playlist.switching = false

        // Yani : versions allégées et normalisées des morceaux (scripts/musiques.sh), lues en flux
        // par un élément <audio> au lieu d'être décodées en entier en mémoire (environ 60 Mo par morceau)
        for(const song of this.playlist.songs)
            song.src = `musique/${song.path.split('/').pop().toLowerCase()}`

        this.playlist.next = () =>
        {
            if(this.playlist.switching)
                return

            this.playlist.switching = true

            // Old one
            this.sons.arreterMusique()

            // une courte respiration entre deux morceaux (les silences de fin sont déjà coupés)
            gsap.delayedCall(1.5, () =>
            {
                this.playlist.index++

                if(this.playlist.index >= this.playlist.songs.length)
                    this.playlist.index = 0

                // New one
                this.playlist.current = this.playlist.songs[this.playlist.index]
                this.sons.lireMusique(this.playlist.current.src, this.playlist.next)

                // Notification
                const html = /* html */`
                    <div class="top">
                        <div class="title">${t({ fr: 'En écoute', en: 'Now playing' })}<br /><span class="song-name">${this.playlist.current.name}</span></div>
                        <div class="music-note-icon"></div>
                    </div>
                `

                this.game.notifications.show(
                    html,
                    'song',
                    5,
                    // () => {
                    // }
                )
                
                this.playlist.switching = false
            })
        }

        this.playlist.play = () =>
        {
            this.playlist.current = this.playlist.songs[this.playlist.index]
            this.sons.lireMusique(this.playlist.current.src, this.playlist.next)
        }

        if(import.meta.env.VITE_MUSIC === '1')
        {
            this.playlist.play()
        }
    }

    setMute()
    {
        this.mute = {}

        this.mute.active = false

        this.mute.toggle = () =>
        {
            if(this.mute.active)
                this.mute.deactivate()
            else
                this.mute.activate()
        }

        this.mute.activate = () =>
        {
            if(this.mute.active)
                return
            
            this.sons.couper(true)
            this.mute.active = true
            ecrire('soundToggle', '1')
            document.documentElement.classList.add('is-audio-muted')
            this.events.trigger('muteChange', [ true ])
        }

        this.mute.deactivate = () =>
        {
            if(!this.mute.active)
                return
            
            this.sons.couper(false)
            this.mute.active = false
            ecrire('soundToggle', '0')
            document.documentElement.classList.remove('is-audio-muted')
            this.events.trigger('muteChange', [ false ])
        }

        // From local storage
        if(lire('soundToggle') === '1')
            this.mute.activate()

        // Inputs keyboard
        this.game.inputs.addActions([
            // Yani : L comme l, pour que Verr. Maj et Maj ne la cassent pas ; active aussi dans les panneaux et l'aide
            { name: 'mute', categories: [ 'intro', 'modal', 'menu', 'racing', 'cinematic', 'wandering', 'panneau', 'aide' ], keys: [ 'Keyboard.l', 'Keyboard.L' ] },
        ])
        this.game.inputs.events.on('mute', (action) =>
        {
            if(action.active)
                this.mute.toggle()
        })

    }

    /** Yani : onglet caché (visibilitychange) ou fenêtre quittée (blur) : tout le son se tait et les lecteurs se mettent en pause */
    setVisibility()
    {
        let flou = false
        const maj = () => this.sons.cacher(flou || document.hidden)

        window.addEventListener('blur', () => { flou = true; maj() })
        window.addEventListener('focus', () => { flou = false; maj() })
        document.addEventListener('visibilitychange', maj)
    }
}
