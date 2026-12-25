import * as THREE from 'three/webgpu'
import { pass, mrt, output, emissive, renderOutput, vec4 } from 'three/tsl'
import { bloom } from 'three/addons/tsl/display/BloomNode.js'
import { Game } from './Game.js'
import { cheapDOF } from './Passes/cheapDOF.js'
import { afficherPanne, passerEnWebGL, webglForce } from '../yani/Panne.js'

export class Rendering
{
    constructor()
    {
        this.game = Game.getInstance()

        if(this.game.debug.active)
        {
            this.debugPanel = this.game.debug.panel.addFolder({
                title: '📸 Rendering',
                expanded: false,
            })
        }
    }

    start()
    {
        this.setStats()

        this.game.ticker.events.on('tick', () =>
        {
            this.render()
        }, 998)

        this.game.viewport.events.on('change', () =>
        {
            this.resize()
        })
    }

    async setRenderer()
    {
        this.renderer = new THREE.WebGPURenderer({
            canvas: this.game.canvasElement,
            powerPreference: 'high-performance',
            // Yani : vrai quand WebGPU a déjà lâché dans cet onglet (Panne.js)
            forceWebGL: webglForce(),
            antialias: this.game.viewport.pixelRatio < 2,
            // Yani : mesure du temps GPU, seulement avec #profil dans l'adresse
            trackTimestamp: location.hash.includes('profil')
        })
        this.renderer.setSize(this.game.viewport.width, this.game.viewport.height)
        this.renderer.setPixelRatio(this.game.viewport.pixelRatio)
        this.renderer.sortObjects = false

        this.renderer.domElement.classList.add('experience')
        this.renderer.shadowMap.enabled = true
        // this.renderer.shadowMap.type = THREE.PCFSoftShadowMap
        this.renderer.setOpaqueSort((a, b) =>
        {
            return a.renderOrder - b.renderOrder
        })
        this.renderer.setTransparentSort((a, b) =>
        {
            return a.renderOrder - b.renderOrder
        })

        // Yani : l'inspecteur de three.js (environ 220 Ko) n'est chargé qu'avec #inspector
        if(location.hash.match(/inspector/i))
        {
            const { Inspector } = await import('three/addons/inspector/Inspector.js')
            this.renderer.inspector = new Inspector()
        }

        // Make the renderer control the ticker
        this.renderer.setAnimationLoop((elapsedTime) => { this.game.ticker.update(elapsedTime) })

        // Yani : la carte graphique peut couper l'affichage en cours de partie. WebGPU : on recharge une fois
        // avec WebGL ; WebGL, ou WebGL déjà essayé : on le dit
        const parDefaut = this.renderer.onDeviceLost
        this.renderer.onDeviceLost = (info) =>
        {
            parDefaut.call(this.renderer, info)
            if(this.perdu)
                return
            this.perdu = true
            if(info.api !== 'WebGPU' || !passerEnWebGL())
                afficherPanne('perdue')
        }

        try
        {
            await this.renderer.init()
        }
        catch(cause)
        {
            throw Object.assign(new Error(cause?.message ?? String(cause), { cause }), { graphique: true })
        }
    }

    /**
     * Yani : nombre de niveaux du bloom selon la qualité (5 en Haute, 2 en Basse), aussi quand la
     * qualité change en cours de partie (avant, la Basse gardait les 5 niveaux). Les matériaux des
     * 5 niveaux sont construits au premier rendu : on ne réduit qu'après, et on vide les niveaux
     * coupés pour que la composition ne garde pas une image figée.
     */
    bloomMips(level)
    {
        const bloom = this.bloomPass
        const n = level === 0 ? 5 : 2
        if(bloom._separableBlurMaterials.length < 5)
        {
            this.game.ticker.wait(2, () => this.bloomMips(this.game.quality.level))
            return
        }
        if(bloom._nMips === n)
            return
        bloom._nMips = n
        const renderer = this.renderer
        const avant = renderer.getRenderTarget()
        const couleur = renderer.getClearColor(new THREE.Color())
        const alpha = renderer.getClearAlpha()
        renderer.setClearColor(0x000000, 0)
        for(let i = n; i < bloom._renderTargetsVertical.length; i++)
        {
            renderer.setRenderTarget(bloom._renderTargetsVertical[i])
            renderer.clear()
        }
        renderer.setRenderTarget(avant)
        renderer.setClearColor(couleur, alpha)
    }

    setPostprocessing()
    {
        this.postProcessing = new THREE.RenderPipeline(this.renderer)

        const scenePass = pass(this.game.scene, this.game.view.camera)
        const scenePassColor = scenePass.getTextureNode('output')

        // Yani : le bloom ne reçoit ni NaN ni valeur négative (un seul pixel NaN, la nuit, s'étalait dans ses
        // niveaux réduits en un grand rectangle noir ; même cause que les étoiles noires du bug 14)
        this.bloomPass = bloom(vec4(scenePassColor.rgb.max(0).min(64), 1))
        this.bloomPass.threshold.value = 1
        this.bloomPass.strength.value = 0.25
        this.bloomPass.smoothWidth.value = 1

        this.cheapDOFPass = cheapDOF(renderOutput(scenePass))

        // Quality
        const qualityChange = (level) =>
        {
            if(level === 0)
            {
                this.postProcessing.outputNode = this.cheapDOFPass.add(this.bloomPass)
            }
            else if(level === 1)
            {
                this.postProcessing.outputNode = scenePassColor.add(this.bloomPass)
            }

            this.postProcessing.needsUpdate = true
            this.bloomMips(level)
        }
        qualityChange(this.game.quality.level)
        this.game.quality.events.on('change', qualityChange)

        // Debug
        if(this.game.debug.active)
        {
            const bloomPanel = this.debugPanel.addFolder({
                title: 'bloom',
                expanded: false,
            })

            bloomPanel.addBinding(this.bloomPass.threshold, 'value', { label: 'threshold', min: 0, max: 2, step: 0.01 })
            bloomPanel.addBinding(this.bloomPass.strength, 'value', { label: 'strength', min: 0, max: 3, step: 0.01 })
            bloomPanel.addBinding(this.bloomPass.radius, 'value', { label: 'radius', min: 0, max: 1, step: 0.01 })
            bloomPanel.addBinding(this.bloomPass.smoothWidth, 'value', { label: 'smoothWidth', min: 0, max: 1, step: 0.01 })

            const blurPanel = this.debugPanel.addFolder({
                title: 'blur',
                expanded: true,
            })

            blurPanel.addBinding(this.cheapDOFPass.start, 'value', { label: 'start', min: 0, max: 0.5, step: 0.001 })
            blurPanel.addBinding(this.cheapDOFPass.end, 'value', { label: 'end', min: 0, max: 0.5, step: 0.001 })
            // blurPanel.addBinding(this.cheapDOFPass.size, 'value', { label: 'size', min: 1, max: 5, step: 1 })
            // blurPanel.addBinding(this.cheapDOFPass.separation, 'value', { label: 'separation', min: 0, max: 5, step: 0.001 })
            blurPanel.addBinding(this.cheapDOFPass.repeats, 'value', { label: 'repeats', min: 1, max: 100, step: 1 })
            blurPanel.addBinding(this.cheapDOFPass.amount, 'value', { label: 'amount', min: 0, max: 0.02, step: 0.0001 })
        }
    }

    setStats()
    {
        if(!location.hash.match(/stats/i))
            return
            
        this.stats = {}
        this.stats.feed = {}
        this.stats.update = () =>
        {
            this.stats.feed.drawCalls = this.renderer.info.render.drawCalls.toLocaleString()
            this.stats.feed.triangles = this.renderer.info.render.triangles.toLocaleString()
            this.stats.feed.geometries = this.renderer.info.memory.geometries.toLocaleString()
            this.stats.feed.textures = this.renderer.info.memory.textures.toLocaleString()
        }

        this.stats.update()

        // Debug
        if(this.game.debug.active)
        {
             const debugPanel = this.debugPanel.addFolder({
                title: 'Stats',
                expanded: true,
            })

            for(const feedName in this.stats.feed)
            {
                debugPanel.addBinding(this.stats.feed, feedName, { readonly: true })
            }
        }
    }

    resize()
    {
        this.renderer.setSize(this.game.viewport.width, this.game.viewport.height)
        this.renderer.setPixelRatio(this.game.viewport.pixelRatio)
    }

    async render()
    {
        // this.renderer.render(this.game.scene, this.game.view.camera)
        this.postProcessing.render()

        if(this.stats)
            this.stats.update()

        if(this.game.monitoring?.stats)
        {
            this.game.rendering.renderer.resolveTimestampsAsync(THREE.TimestampQuery.RENDER)
            this.game.monitoring.stats.update()
        }
    }
}