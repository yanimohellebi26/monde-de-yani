import { Howl, Howler } from 'howler'
import { Game } from './Game.js'
import gsap from 'gsap'
import { Events } from './Events.js'
import { t } from '../yani/langue.js'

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

        this.setMute()
    }

    init()
    {
        this.initiated = true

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
                name: 'Sudo.mp3'
            },
            {
                path: 'sounds/musics/Boy.mp3',
                name: 'Boy.mp3'
            },
            {
                path: 'sounds/musics/Baguira.mp3',
                name: 'Baguira.mp3'
            },
        ]
        this.playlist.index = (Math.floor(Date.now() / 1000 / 60 / 3) % this.playlist.songs.length) // Different music every X minutes
        // this.playlist.index = -1 // Different music every X minutes
        this.playlist.current = null
        this.playlist.switching = false

        for(const song of this.playlist.songs)
        {
            song.loaded = false
            song.sound = new Howl({
                src: [ song.path ],
                pool: 0,
                autoplay: false,
                loop: false,
                preload: false,
                volume: 0.2,
                onend: () =>
                {
                    this.playlist.next()
                }
            })
        }

        this.playlist.next = () =>
        {
            if(this.playlist.switching)
                return

            this.playlist.switching = true

            // Disc change sound
            this.game.audio.groups.get('discChange').play()

            // Old one
            if(this.playlist.current)
            {
                this.playlist.current.sound.stop()
            }
            
            gsap.delayedCall(3, () =>
            {
                this.playlist.index++

                if(this.playlist.index >= this.playlist.songs.length)
                    this.playlist.index = 0

                // New one
                this.playlist.current = this.playlist.songs[this.playlist.index]

                if(!this.playlist.current.loaded)
                {
                    this.playlist.current.sound.load()
                }

                this.playlist.current.sound.play()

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

            if(!this.playlist.current.loaded)
            {
                this.playlist.current.sound.load()
            }

            this.playlist.current.sound.play()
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
            
            Howler.mute(true)
            this.mute.active = true
            localStorage.setItem('soundToggle', '1')
            document.documentElement.classList.add('is-audio-muted')
            this.events.trigger('muteChange', [ true ])
        }

        this.mute.deactivate = () =>
        {
            if(!this.mute.active)
                return
            
            Howler.mute(false)
            this.mute.active = false
            localStorage.setItem('soundToggle', '0')
            document.documentElement.classList.remove('is-audio-muted')
            this.events.trigger('muteChange', [ false ])
        }

        // From local storage
        const soundToggleLocal = localStorage.getItem('soundToggle')
        if(soundToggleLocal !== null && soundToggleLocal === '1')
            this.mute.activate()

        // Inputs keyboard
        this.game.inputs.addActions([
            { name: 'mute', categories: [ 'intro', 'modal', 'menu', 'racing', 'cinematic', 'wandering' ], keys: [ 'Keyboard.l' ] },
        ])
        this.game.inputs.events.on('mute', (action) =>
        {
            if(action.active)
                this.mute.toggle()
        })

        // Tab focus / blur
        window.addEventListener('blur', () =>
        {
            Howler.mute(true)

            if(this.playlist?.current)
                this.playlist.current.sound.pause()
        })

        window.addEventListener('focus', () =>
        {
            if(!this.mute.active)
            {
                Howler.mute(false)

                if(this.playlist?.current)
                    this.playlist.current.sound.play()
            }
        })

    }
}
