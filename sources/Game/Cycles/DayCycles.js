import * as THREE from 'three/webgpu'
import { Cycles } from './Cycles.js'

// Palette de l'île de Yani : journée douce aux ombres bleues, longue nuit bleu profond.
// Ombres éclaircies au crépuscule, à l'aube et la nuit : à soleil bas elles sont longues et noyaient le décor.
// Yani (sprint 6) : « ensoleillé, visible ». Ciel bleu clair sans voile mauve, lumière plus franche le jour ;
// crépuscule doré (il virait au violet-rose monochrome et les biomes ne se distinguaient plus), nuit bleue inchangée.
const presets = {
    day:   { revealColor: new THREE.Color('#7fa8ff'), revealIntensity: 10, electricField: 0, temperature: 2, lightColor: new THREE.Color('#fff5e6'), lightIntensity: 1.32, shadowColor: new THREE.Color('#5266bd'), fogColorA: new THREE.Color('#bfe6ff'), fogColorB: new THREE.Color('#8cc4f2'), fogNearRatio: 0.42, fogFarRatio: 1.3 },
    dusk:  { revealColor: new THREE.Color('#ffb08a'), revealIntensity: 5.5, electricField: 0.2, temperature: 0, lightColor: new THREE.Color('#ffc590'), lightIntensity: 1.22, shadowColor: new THREE.Color('#4d55a8'), fogColorA: new THREE.Color('#7f9de6'), fogColorB: new THREE.Color('#ffb487'), fogNearRatio: 0.15, fogFarRatio: 1.25 },
    night: { revealColor: new THREE.Color('#8fa2ff'), revealIntensity: 10, electricField: 1, temperature: -7.5, lightColor: new THREE.Color('#4a66ff'), lightIntensity: 3.4, shadowColor: new THREE.Color('#2234a4'), fogColorA: new THREE.Color('#0b1e5c'), fogColorB: new THREE.Color('#1b1f63'), fogNearRatio: -0.85, fogFarRatio: 1 },
    dawn:  { revealColor: new THREE.Color('#ffb59d'), revealIntensity: 4.8, electricField: 0.2, temperature: 0, lightColor: new THREE.Color('#ffd0a8'), lightIntensity: 1.22, shadowColor: new THREE.Color('#5c5cb0'), fogColorA: new THREE.Color('#9fc2ff'), fogColorB: new THREE.Color('#ffc09a'), fogNearRatio: 0.3, fogFarRatio: 1.25 },
}

export class DayCycles extends Cycles
{
    constructor()
    {
        const forcedProgress = import.meta.env.VITE_DAY_CYCLE_PROGRESS ? parseFloat(import.meta.env.VITE_DAY_CYCLE_PROGRESS) : null
        // Yani (sprint 6) : « la nuit ne tombe qu'au bout de 4 à 5 min et elle ne reste qu'une minute ».
        // 7 minutes par journée, on arrive en plein jour (0,02) : jour jusqu'à 0,56 (3 min 50), crépuscule doré
        // (25 s), la nuit tombe vers 0,62-0,66 (4 min 15 à 4 min 30 après l'arrivée), nuit noire 0,66-0,80
        // (1 min), aube jusqu'à 0,92. Le départ se recale à l'arrivée sur l'île (voir ancrer()).
        super('🕜 Day Cycles', 7 * 60, forcedProgress, false, 0.02)
        this.departVoulu = forcedProgress === null ? 0.02 : null
        // on arrive sur l'île (fin de l'intro) : si l'écran d'accueil a duré, la journée repart du matin
        this.game.ticker.events.on('tick', () => { if(!this.ancre && this.game.inputs?.filters?.has('wandering')) this.ancrer() }, 7)
    }

    /** une fois, à l'arrivée sur l'île : le cycle reprend en plein jour (l'intro a pu durer des minutes) */
    ancrer()
    {
        if(this.ancre || this.departVoulu === null || !this.game.inputs?.filters?.has('wandering'))
            return
        this.ancre = true
        const ecart = this.absoluteProgress % 1 - this.departVoulu
        // moins de 15 s d'écart : rien ne bouge (le jour était déjà là)
        if(Math.abs(ecart) * this.duration > 15 && this.startOffset !== undefined)
            this.startOffset -= ecart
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
                // Yani (sprint 6) : 4 à 5 min de jour, une minute de nuit (voir le constructeur)
                { properties: presets.day, stop: 0.0 }, // day
                { properties: presets.day, stop: 0.56 }, // day
                { properties: presets.dusk, stop: 0.62 }, // Dusk
                { properties: presets.night, stop: 0.66 }, // Night
                { properties: presets.night, stop: 0.80 }, // Night
                { properties: presets.dawn, stop: 0.86 }, // Dawn
                { properties: presets.day, stop: 0.92 }, // day
            ]
        ]
    }

    getIntervalDescriptions()
    {
        return [
            { name: 'night', start: 0.61, end: 0.84 },
            { name: 'deepNight', start: 0.66, end: 0.80 },
            // Yani : les lampadaires s'allument dès le crépuscule et s'éteignent une fois l'aube passée
            { name: 'eclairage', start: 0.59, end: 0.88 },
            // phares de la voiture du joueur (sources/yani/Phares.js) : crépuscule sombre, nuit, début de l'aube
            { name: 'phares', start: 0.60, end: 0.87 },
        ]
    }
}