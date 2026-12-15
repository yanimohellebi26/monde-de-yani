import { Events } from './Events.js'

export class Viewport
{
    constructor(domElement)
    {
        this.domElement = domElement

        this.events = new Events()
        
        this.measure()
        this.setResize()
    }

    measure()
    {
        const bounding = this.domElement.getBoundingClientRect()

        this.width = bounding.width
        this.height = bounding.height
        this.ratio = this.width / this.height

        this.pixelRatioPure = window.devicePixelRatio
        // Yani : au plus ~2,6 millions de pixels dessinés. Sur un écran 2560×1600 à 150 %, le jeu
        // passait de 13 ms à 5 ms par image sur un GPU intégré, pour une image à peine plus douce.
        // Fluidite.js baisse encore ce facteur si les images restent trop longues.
        const budget = Math.sqrt(2.6e6 / Math.max(1, this.width * this.height))
        this.pixelRatioMax = Math.max(0.75, Math.min(2, budget))
        this.echelle = this.echelle ?? 1
        this.pixelRatio = Math.min(this.pixelRatioPure, this.pixelRatioMax) * this.echelle
    }

    setResize()
    {
        const throttleDuration = 400
        let throttleTimeout = null
        addEventListener('resize', () =>
        {
            this.measure()
            this.events.trigger('change')

            if(throttleTimeout)
            {
                clearTimeout(throttleTimeout)
            }

            throttleTimeout = setTimeout(() =>
            {
                throttleTimeout = null
                this.events.trigger('throttleChange')
            }, throttleDuration)
        })
    }
}