import { color, float, mix, positionWorld, rangeFogFactor, screenCoordinate, uniform, vec2, vec3, viewportUV } from 'three/tsl'
import { Game } from './Game.js'

export class Fog
{
    static TPS_DEBUT = 6
    static TPS_FIN = 1.1
    static LOIN_DEBUT = 60
    static LOIN_FIN = 255
    // qualité basse (téléphones) : moins loin. Le coût vient des zones réveillées par le champ de la caméra
    // (View.js, champ jusqu'au bout de la brume) : mesuré au belvédère, téléphone émulé, processeur ÷4,
    // 40 i/s sans lointain, 37 avec une fin à 60 m, 27 à 150 m
    static LOIN_DEBUT_LEGER = 35
    static LOIN_FIN_LEGER = 75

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
        // Sprint 6 : caméra haute (colline, galerie du phare, jumelles : View.loin), il recule jusqu'à couvrir
        // l'archipel ; le lointain (sources/yani/Lointain.js) dessine alors le sol au-delà de la zone utile
        const tps = this.game.view.tps
        const loin = this.game.view.loin ?? 0
        const force = Math.max(tps?.force ?? 0, loin)
        if(force > 0)
        {
            const leger = this.game.quality.level !== 0
            const debut = Fog.TPS_DEBUT + ((leger ? Fog.LOIN_DEBUT_LEGER : Fog.LOIN_DEBUT) - Fog.TPS_DEBUT) * loin
            const finProche = this.game.view.optimalArea.radius * Fog.TPS_FIN
            const fin = finProche + ((leger ? Fog.LOIN_FIN_LEGER : Fog.LOIN_FIN) - finProche) * loin
            const near = debut + this.game.dayCycles.properties.fogNearRatio.value * (fin - debut)
            const far = debut + this.game.dayCycles.properties.fogFarRatio.value * (fin - debut)
            this.near.value += (near - this.near.value) * force
            this.far.value += (far - this.far.value) * force
        }
    }
}