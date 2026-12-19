import { color, float, mix, positionWorld, rangeFogFactor, screenCoordinate, uniform, vec2, vec3, viewportUV } from 'three/tsl'
import { Game } from './Game.js'

export class Fog
{
    static TPS_DEBUT = 6
    static TPS_FIN = 1.1

    constructor()
    {
        this.game = Game.getInstance()
        
        this.colorA = uniform(color('#ff0000'))
        this.colorB = uniform(color('#0000ff'))
        this.radialCenter = uniform(vec2(0, 0))
        this.radialStart = uniform(0)
        this.radialEnd = uniform(1)

        const colorMix = vec2(viewportUV.xy).sub(this.radialCenter).length().smoothstep(this.radialStart, this.radialEnd)
        this.color = mix(this.colorA, this.colorB, colorMix)
        this.game.scene.backgroundNode = this.color

        this.near = uniform(this.game.view.optimalArea.nearDistance)
        this.far = uniform(this.game.view.optimalArea.farDistance)
        this.strength = rangeFogFactor(this.near, this.far)
        // this.strength = float(1)

        this.game.ticker.events.on('tick', () =>
        {
            this.update()
        }, 10)

        // Debug
        if(this.game.debug.active)
        {
            const debugPanel = this.game.debug.panel.addFolder({
                title: '☁️ Fog',
                expanded: false,
            })
            debugPanel.addBinding(this.radialCenter, 'value', { value: 'offset', min: 0, max: 1 })
        }
    }

    update()
    {
        // Apply day cycles values
        const amplitude = this.game.view.optimalArea.farDistance - this.game.view.optimalArea.nearDistance
        this.colorA.value.copy(this.game.dayCycles.properties.fogColorA.value)
        this.colorB.value.copy(this.game.dayCycles.properties.fogColorB.value)
        this.near.value = this.game.view.optimalArea.nearDistance + this.game.dayCycles.properties.fogNearRatio.value * amplitude
        this.far.value = this.game.view.optimalArea.nearDistance + this.game.dayCycles.properties.fogFarRatio.value * amplitude

        // Yani : à hauteur d'homme (troisième personne), on voit jusqu'à l'horizon ; le brouillard se referme
        // avant le bord de la zone où l'herbe, le sol, l'eau et les objets sont dessinés
        const tps = this.game.view.tps
        if(tps?.force > 0)
        {
            const debut = Fog.TPS_DEBUT
            const fin = this.game.view.optimalArea.radius * Fog.TPS_FIN
            const near = debut + this.game.dayCycles.properties.fogNearRatio.value * (fin - debut)
            const far = debut + this.game.dayCycles.properties.fogFarRatio.value * (fin - debut)
            this.near.value += (near - this.near.value) * tps.force
            this.far.value += (far - this.far.value) * tps.force
        }
    }
}