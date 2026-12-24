import * as THREE from 'three/webgpu'
import { Game } from './Game.js'
import MeshGridMaterial, { MeshGridMaterialLine } from './Materials/MeshGridMaterial.js'
import { color, Fn, mix, round, smoothstep, texture, uniform, uv, vec2, vec3 } from 'three/tsl'
import layout from '../../blender/layout.json'

export class Terrain
{
    constructor()
    {
        this.game = Game.getInstance()

        // Yani : la taille vient du plan (blender/layout.json), la grille physique a des mailles de 1,5 m
        this.size = layout.worldSize
        this.subdivision = this.size / 1.5

        if(this.game.debug.active)
        {
            this.debugPanel = this.game.debug.panel.addFolder({
                title: '🏔️ Terrain Data',
                expanded: false,
            })
        }

        this.setGradient()
        this.setNodes()

        this.game.ticker.events.on('tick', () =>
        {
            this.update()
        }, 10)
    }

    setGradient()
    {
        const height = 16

        const canvas = document.createElement('canvas')
        canvas.width = 1
        canvas.height = height

        this.gradientTexture = new THREE.Texture(canvas)
        this.gradientTexture.colorSpace = THREE.SRGBColorSpace

        const context = canvas.getContext('2d')

        this.colors = [
            { stop: 0.1, value: '#dcc29a' },
            { stop: 0.3, value: '#5ccfc6' },
            { stop: 0.9, value: '#123a72' },
        ]

        const update = () =>
        {
            const gradient = context.createLinearGradient(0, 0, 0, height)
            for(const color of this.colors)
                gradient.addColorStop(color.stop, color.value)

            context.fillStyle = gradient
            context.fillRect(0, 0, 1, height)
            this.gradientTexture.needsUpdate = true
        }

        update()

        // // Debug
        // canvas.style.position = 'fixed'
        // canvas.style.zIndex = 999
        // canvas.style.top = 0
        // canvas.style.left = 0
        // canvas.style.width = '128px'
        // canvas.style.height = `256px`
        // document.body.append(canvas)
        
        if(this.game.debug.active)
        {
            for(const color of this.colors)
            {
                this.debugPanel.addBinding(color, 'stop', { min: 0, max: 1, step: 0.001 }).on('change', update)
                this.debugPanel.addBinding(color, 'value', { view: 'color' }).on('change', update)
            }
        }
    }

    setNodes()
    {
        this.grassColorUniform = uniform(color('#6fae4c'))
        this.tracksDelta = uniform(vec2(0))

        const worldPositionToUvNode = Fn(([position]) =>
        {
            return position.div(this.subdivision).div(1.5).add(0.5)
        })

        this.terrainNode = Fn(([position]) =>
        {
            const textureUv = worldPositionToUvNode(position)
            const data = texture(this.game.resources.terrainTexture, textureUv)

            // Wheel tracks
            const groundDataColor = texture(
                this.game.tracks.renderTarget.texture,
                position.sub(- this.game.tracks.halfSize).sub(this.tracksDelta).div(this.game.tracks.size)
            )
            data.g.mulAssign(groundDataColor.r.oneMinus())

            return data
        })
        
        // Yani : relief et biomes (scripts/terrain.py). relief.png : R = hauteur (255 = hauteurMax), G et B = pente
        // vers l'est et vers le sud (128 = à plat). biomes.webp : moitié gauche = couleur de l'herbe, moitié
        // droite = couleur de la terre nue.
        const relief = layout.relief
        const reliefTexture = this.game.resources.reliefTexture
        const biomesTexture = this.game.resources.biomesTexture
        this.reliefNode = Fn(([position]) => texture(reliefTexture, worldPositionToUvNode(position)))
        /** hauteur du sol au-dessus du niveau des routes, en mètres */
        this.elevationNode = Fn(([position]) => this.reliefNode(position).r.mul(relief.hauteurMax))
        /** normale du sol (monde) */
        this.normalNode = Fn(([position]) =>
        {
            const pente = this.reliefNode(position).gb.sub(128 / 255).mul(255 / 127 * relief.penteMax)
            return vec3(pente.x.negate(), 1, pente.y.negate()).normalize()
        })
        const biomeUv = (position, moitie) =>
        {
            const base = worldPositionToUvNode(position)
            return vec2(base.x.clamp(0.004, 0.996).mul(0.5).add(moitie), base.y)
        }
        /** couleur de l'herbe et de la terre nue à cet endroit */
        this.herbeNode = Fn(([position]) => texture(biomesTexture, biomeUv(position, 0)).rgb)
        this.solNode = Fn(([position]) => texture(biomesTexture, biomeUv(position, 0.5)).rgb)

        // position (xz, monde) : facultative. Avec elle, la terre et l'herbe prennent la couleur du biome.
        this.colorNode = Fn(([terrainData, position]) =>
        {
            // Dirt and water
            const baseColor = texture(this.gradientTexture, vec2(0, terrainData.b.oneMinus())).rgb.toVar()

            if(position)
            {
                // la terre du biome sur la terre ferme, le sable du rivage dès que le sol descend vers l'eau
                baseColor.assign(mix(this.solNode(position), baseColor, terrainData.b.smoothstep(0, 0.08)))
                baseColor.assign(mix(baseColor, this.herbeNode(position), terrainData.g))
            }
            else
                baseColor.assign(mix(baseColor, this.grassColorUniform, terrainData.g))

            return baseColor
        })

        if(this.game.debug.active)
        {
            this.game.debug.addThreeColorBinding(this.debugPanel, this.grassColorUniform.value, 'grassColor')
        }
    }
    
    update()
    {
        // Tracks delta
        this.tracksDelta.value.set(
            this.game.tracks.focusPoint.x,
            this.game.tracks.focusPoint.y
        )
    }
}