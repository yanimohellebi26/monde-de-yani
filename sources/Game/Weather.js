import gsap from 'gsap'
import { Game } from './Game.js'
import { lerp, remapClamp } from './utilities/maths.js'

export class Weather
{
    constructor()
    {
        this.game = Game.getInstance()

        // Debug
        if(this.game.debug.active)
        {
            this.debugPanel = this.game.debug.panel.addFolder({
                title: '🌦️ Weather',
                expanded: false,
            })
        }

        this.properties = []
        this.setOverride()

        // Yani (sprint 6) : « faut que ça soit ensoleillé, visible ». Le moteur tirait la météo d'un bruit
        // calé sur l'horloge et sur la saison réelle : en décembre (humidité 0,8), il pleuvait ou neigeait
        // souvent. Désormais beau temps par défaut : ciel dégagé, pas d'orage ; une averse brève et rare
        // (voir averse()) garde la pluie, la neige d'une nuit d'hiver et l'éclair possibles (succès du moteur).
        this.setAverses()

        // Temperature
        this.addProperty(
            'temperature',
            -15,
            40,
            () =>
            {
                const yearValue = this.game.yearCycles.properties.temperature.value
                const dayValue = this.game.dayCycles.properties.temperature.value

                const frequency = 0.4
                const amplitude = 2.5
                const variation = this.noise(this.game.dayCycles.absoluteProgress * frequency) * amplitude

                // hors averse, l'eau ne gèle pas et rien ne blanchit : au-dessus de zéro
                const valeur = yearValue + dayValue + variation
                return this.averse() > 0.05 ? valeur : Math.max(1, valeur)
            }
        )

        // Humidity
        this.addProperty(
            'humidity',
            0,
            1,
            () =>
            {
                return 0.45 + this.averse() * 0.5
            }
        )

        // Electric field
        this.addProperty(
            'electricField',
            -1,
            1,
            () =>
            {
                const dayValue = this.game.dayCycles.properties.electricField.value
                return dayValue * this.averse()
            }
        )

        // Clouds
        this.addProperty(
            'clouds',
            -1,
            1,
            () =>
            {
                return - 0.6 + this.averse() * 1.4
            }
        )

        // Wind
        this.addProperty(
            'wind',
            0,
            1,
            () =>
            {
                const frequency = 1
                const variation = this.noise(this.game.dayCycles.absoluteProgress * frequency) * 0.3 + 0.35
                return Math.min(1, variation + this.averse() * 0.3)
            }
        )

        // Rain
        this.addProperty(
            'rain',
            0,
            1,
            () =>
            {
                return remapClamp(this.humidity.value, 0.65, 1, 0, 1) * remapClamp(this.clouds.value, 0, 1, 0, 1)
            }
        )

        // Snow
        this.addProperty(
            'snow',
            -1,
            1,
            () =>
            {
                const rainRatio = remapClamp(this.rain.value, 0.05, 0.3, 0, 1)
                const freezeRatio = remapClamp(this.temperature.value, 0, -5, 0, 1)
                const meltRatio = remapClamp(this.temperature.value, 0, 10, 0, -1)

                return rainRatio * freezeRatio + meltRatio
            }
        )
        
        this.game.ticker.events.on('tick', () =>
        {
            this.update()
        }, 8)
    }

    /**
     * Averses : aucune pendant les 12 premières minutes de jeu, puis au plus une par tranche de 15 min (une
     * chance sur deux), de 50 s, qui monte et retombe en 12 s. 0 : beau temps, 1 : au plus fort de l'averse.
     */
    setAverses()
    {
        this.averses = { debut: 12 * 60, tranche: 15 * 60, duree: 50, rampe: 12, graine: Math.random() * 1000 }
    }

    averse()
    {
        const a = this.averses
        const temps = this.game.ticker.elapsed - a.debut
        if(temps < 0)
            return 0
        const n = Math.floor(temps / a.tranche)
        const hasard = (k) => { const x = Math.sin((n + 1) * 12.9898 + a.graine * 78.233 + k * 37.719) * 43758.5453; return x - Math.floor(x) }
        if(hasard(0) > 0.5)
            return 0
        const depart = hasard(1) * (a.tranche - a.duree - 10)
        const t = temps - n * a.tranche - depart
        if(t < 0 || t > a.duree)
            return 0
        return Math.min(1, t / a.rampe, (a.duree - t) / a.rampe)
    }

    noise(x)
    {
        return Math.sin(x) * Math.sin(x * 1.678) * Math.sin(x * 2.345)
    }

    addProperty(name, min, max, get)
    {
        const property = {}
        property.name = name
        property.manual = false
        property.min = min
        property.max = max

        property.value = get()
        property.overrideValue = null

        // Debug
        property.binding = this.game.debug.addManualBinding(
            this.debugPanel,
            property,
            'value',
            { label: name, min: property.min, max: property.max, step: 0.001 },
            () =>
            {
                let value = get()
                
                if(this.override.strength > 0 && property.overrideValue !== null)
                {
                    value = lerp(value, property.overrideValue, this.override.strength)

                    // if(name === 'humidity')
                    // {
                    //     console.log(value)
                    // }
                }
                
                return value
            }
        )

        if(this.game.debug.active)
        {
            this.debugPanel.addBinding(property, 'value', { readonly: true })
            this.debugPanel.addBinding(
                property,
                'value',
                {
                    label: `${property.min} -> ${property.max}`,
                    readonly: true,
                    view: 'graph',
                    min: property.min,
                    max: property.max,
                }
            )
            this.debugPanel.addBlade({ view: 'separator' })
        }

        this[name] = property
        this.properties.push(property)
    }

    setOverride()
    {
        this.override = {}
        this.override.strength = 0
        
        this.override.start = (values = {}, duration = 5) =>
        {
            for(const property of this.properties)
            {
                if(typeof values[property.name] !== 'undefined')
                    property.overrideValue = values[property.name]
                else
                    property.overrideValue = null
            }

            if(duration === 0)
                this.override.strength = 1
            else
                gsap.to(this.override, { strength: 1, duration, overwrite: true })
        }

        this.override.end = (duration = 5) =>
        {
            if(duration === 0)
                this.override.strength = 0
            else
                gsap.to(this.override, { strength: 0, duration, overwrite: true })
        }
    }

    update()
    {
        for(const property of this.properties)
            property.binding.update()
    }
}