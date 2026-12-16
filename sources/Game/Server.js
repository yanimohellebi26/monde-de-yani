import { Events } from './Events.js'
import { Game } from './Game.js'

export class Server
{
    constructor()
    {
        this.game = Game.getInstance()

        // Yani : sans VITE_SERVER_URL (le cas de ce jeu), rien n'est chargé ni écrit dans le
        // navigateur ; msgpack-lite et l'identifiant de session ne viennent qu'à la connexion.
        // Un stockage refusé (Safari, cookies bloqués) ne bloque plus le démarrage.
        this.uuid = null

        this.connected = false
        this.initData = null
        this.events = new Events()
        document.documentElement.classList.add('is-server-offline')
    }

    start()
    {
        if(import.meta.env.VITE_SERVER_URL)
        {
            // First connect attempt
            this.connect()
            
            // Try connect
            setInterval(() =>
            {
                if(!this.connected)
                    this.connect()
            }, 2000)
        }
    }

    async connect()
    {
        if(!this.msgpack)
            this.msgpack = (await import('msgpack-lite')).default

        if(!this.uuid)
        {
            try { this.uuid = localStorage.getItem('uuid') } catch(e) {}
            if(!this.uuid)
            {
                this.uuid = crypto.randomUUID?.() ?? `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`
                try { localStorage.setItem('uuid', this.uuid) } catch(e) {}
            }
        }

        this.socket = new WebSocket(import.meta.env.VITE_SERVER_URL)
        this.socket.binaryType = 'arraybuffer'

        this.socket.addEventListener('open', () =>
        {
            this.connected = true
            document.documentElement.classList.remove('is-server-offline')
            document.documentElement.classList.add('is-server-online')
            this.events.trigger('connected')

            // On message
            this.socket.addEventListener('message', (message) =>
            {
                this.onReceive(message)
            })

            // Notification (only if been running for a while)
            if(this.game.ticker.elapsed > 10)
            {
                const html = /* html */`
                    <div class="top">
                        <div class="title">Server connected</div>
                    </div>
                `

                this.game.notifications.show(
                    html,
                    'server-connected',
                    8,
                    null,
                    'server-connected'
                )
            }

            // On close
            this.socket.addEventListener('close', () =>
            {
                document.documentElement.classList.add('is-server-offline')
                document.documentElement.classList.remove('is-server-online')
                this.connected = false

                // Notification
                const html = /* html */`
                    <div class="top">
                        <div class="title">Server disconnected</div>
                    </div>
                `

                this.game.notifications.show(
                    html,
                    'server-disconnected',
                    8,
                    null,
                    'server-disconnected'
                )
                
                this.events.trigger('disconnected')
            })
        })
    }

    onReceive(message)
    {
        const data = this.decode(message.data)
    
    
        if(this.initData === null)
            this.initData = data

        this.events.trigger('message', [ data ])
    }

    send(message)
    {
        if(!this.connected)
            return false

        this.socket.send(this.encode({ uuid: this.uuid, ...message }))
    }

    decode(data)
    {
        return this.msgpack.decode(new Uint8Array(data))
    }

    encode(data)
    {
        return this.msgpack.encode(data)
    }
}