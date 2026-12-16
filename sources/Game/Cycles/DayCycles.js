import * as THREE from 'three/webgpu'
import { Cycles } from './Cycles.js'

// Palette de l'île de Yani : journée douce aux ombres bleues, longue nuit bleu profond.
// Ombres éclaircies au crépuscule, à l'aube et la nuit : à soleil bas elles sont longues et noyaient le décor.
const presets = {
    day:   { revealColor: new THREE.Color('#7fa8ff'), revealIntensity: 10, electricField: 0, temperature: 2, lightColor: new THREE.Color('#fff0dc'), lightIntensity: 1.25, shadowColor: new THREE.Color('#4659b8'), fogColorA: new THREE.Color('#9fd8ff'), fogColorB: new THREE.Color('#b9b8ff'), fogNearRatio: 0.32, fogFarRatio: 1.25 },
    dusk:  { revealColor: new THREE.Color('#ff9fc6'), revealIntensity: 5.5, electricField: 0.2, temperature: 0, lightColor: new THREE.Color('#ffb08f'), lightIntensity: 1.2, shadowColor: new THREE.Color('#5848ae'), fogColorA: new THREE.Color('#4f66ff'), fogColorB: new THREE.Color('#ff94b8'), fogNearRatio: 0, fogFarRatio: 1.25 },
    night: { revealColor: new THREE.Color('#8fa2ff'), revealIntensity: 10, electricField: 1, temperature: -7.5, lightColor: new THREE.Color('#4a66ff'), lightIntensity: 3.4, shadowColor: new THREE.Color('#2234a4'), fogColorA: new THREE.Color('#0b1e5c'), fogColorB: new THREE.Color('#1b1f63'), fogNearRatio: -0.85, fogFarRatio: 1 },
    dawn:  { revealColor: new THREE.Color('#ffb59d'), revealIntensity: 4.8, electricField: 0.2, temperature: 0, lightColor: new THREE.Color('#ffc4a0'), lightIntensity: 1.2, shadowColor: new THREE.Color('#6c56b4'), fogColorA: new THREE.Color('#8fb0ff'), fogColorB: new THREE.Color('#ffb38a'), fogNearRatio: 0.3, fogFarRatio: 1.25 },
}

export class DayCycles extends Cycles
{
    constructor()
    {
        const forcedProgress = import.meta.env.VITE_DAY_CYCLE_PROGRESS ? parseFloat(import.meta.env.VITE_DAY_CYCLE_PROGRESS) : null
        // 6 minutes par journée ; on arrive le matin (Yani : « démarrage de jour »)
        super('🕜 Day Cycles', 6 * 60, forcedProgress, false, 0.02)
    }

    get presets()
    {
        return presets
    }

    getKeyframesDescriptions()
    {
        // Debug
        if(this.game.debug.active)
        {
            this.debugPanel.addBinding(this, 'duration', { min: 1, max: 60 * 10, step: 1 })

            for(const presetKey in presets)
            {
                const preset = presets[presetKey]
                const presetsDebugPanel = this.debugPanel.addFolder({
                    title: presetKey,
                    expanded: true,
                })

                this.game.debug.addThreeColorBinding(presetsDebugPanel, preset.revealColor, 'revealColor')
                presetsDebugPanel.addBinding(preset, 'revealIntensity', { min: 0, max: 20, step: 0.001 })
                this.game.debug.addThreeColorBinding(presetsDebugPanel, preset.lightColor, 'lightColor')
                presetsDebugPanel.addBinding(preset, 'lightIntensity', { min: 0, max: 20 })
                this.game.debug.addThreeColorBinding(presetsDebugPanel, preset.shadowColor, 'shadowColor')
                this.game.debug.addThreeColorBinding(presetsDebugPanel, preset.fogColorA, 'fogColorA')
                this.game.debug.addThreeColorBinding(presetsDebugPanel, preset.fogColorB, 'fogColorB')
                presetsDebugPanel.addBinding(preset, 'fogNearRatio', { label: 'near', min: -2, max: 2, step: 0.001 })
                presetsDebugPanel.addBinding(preset, 'fogFarRatio', { label: 'far', min: -2, max: 2, step: 0.001 })
            }
        }

        return [
            [
                // Yani : la nuit tient environ un quart de la journée (avant : près de la moitié)
                { properties: presets.day, stop: 0.0 }, // day
                { properties: presets.day, stop: 0.46 }, // day
                { properties: presets.dusk, stop: 0.56 }, // Dusk
                { properties: presets.night, stop: 0.63 }, // Night
                { properties: presets.night, stop: 0.79 }, // Night
                { properties: presets.dawn, stop: 0.88 }, // Dawn
                { properties: presets.day, stop: 0.95 }, // day
            ]
        ]
    }

    getIntervalDescriptions()
    {
        return [
            { name: 'night', start: 0.56, end: 0.84 },
            { name: 'deepNight', start: 0.63, end: 0.79 },
            // Yani : les lampadaires s'allument dès le crépuscule et s'éteignent une fois l'aube passée
            { name: 'eclairage', start: 0.51, end: 0.9 },
        ]
    }
}