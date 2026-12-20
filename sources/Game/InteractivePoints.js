import * as THREE from 'three/webgpu'
import { Game } from './Game.js'
import { color, distance, dot, float, Fn, fract, materialOpacity, max, min, mix, modelPosition, mul, normalWorld, positionWorld, sin, smoothstep, step, texture, time, uniform, uv, vec2, vec3, vec4 } from 'three/tsl'
import gsap from 'gsap'
import { Inputs } from './Inputs/Inputs.js'

export class InteractivePoints
{
    static ALIGN_LEFT = 1
    static ALIGN_RIGHT = 2

    static STATE_HIDDEN = 3
    static STATE_OPEN = 4
    static STATE_CONCEALED = 5

    // Yani : points plus petits (ils se chevauchaient à l'entrée des salles) et posés plus haut
    static ECHELLE = 0.55
    static ECHELLE_ETIQUETTE = 0.95
    static REHAUSSE = 0.8
    // losange des points en retrait (0.32 en temps normal, 0.5 ouvert)
    static SEUIL_DISCRET = 0.17
    // autour du point proposé, les autres passent en retrait dans ce rayon (m)
    static RAYON_DISCRET = 7

    constructor()
    {
        this.game = Game.getInstance()

        if(this.game.debug.active)
        {
            this.debugPanel = this.game.debug.panel.addFolder({
                title: '🔹 Interactive Areas',
                expanded: false,
            })
        }

        this.items = []
        this.activeItem = null
        this.revealed = false
        this.temporaryHidden = true
        this.needsTest = false

        this.setSounds()
        this.setGeometries()
        this.setMaterials()
        this.setKeyIcon()
        this.setInputs()

        this.game.ticker.events.on('tick', () =>
        {
            this.update()
        }, 9)
    }

    setSounds()
    {
        this.sounds = {}

        this.sounds.reveal = this.game.audio.register({
            group: 'reveal',
            path: 'sounds/paper/PaperMovement_fNAyV_01-3.mp3',
            autoplay: false,
            volume: 0.25
        })

        this.sounds.conceal = this.game.audio.register({
            group: 'reveal',
            path: 'sounds/paper/PaperMovement_fNAyV_01-2.mp3',
            autoplay: false,
            volume: 0.25
        })
    }

    setGeometries()
    {
        // const size = 2.25
        this.geometries = {}

        // Bottom
        this.geometries.plane = new THREE.PlaneGeometry(2, 2)

        // Label
        this.geometries.label = new THREE.PlaneGeometry(1, 1, 1, 1)
        this.geometries.label.translate(0.5, 0, 0)
    }

    setMaterials()
    {
        this.materials = {}

        // Uniforms
        this.playerPosition = uniform(vec2())
        this.backColor = uniform(color('#16264d'))
        this.frontColor = uniform(color('#ffffff'))
        // Yani : halo autour des points, pour les repérer de loin (dehors comme dans les pièces)
        this.haloColor = uniform(color('#bfe6ff'))

        // Debug
        if(this.game.debug.active)
        {
            this.game.debug.addThreeColorBinding(this.debugPanel, this.backColor.value, 'backColor')
            this.game.debug.addThreeColorBinding(this.debugPanel, this.frontColor.value, 'lineColor')
        }
    }

    setKeyIcon()
    {
        // Yani : au clavier, on interagit avec E (ou Entrée) ; la lettre E se lit mieux que la flèche d'Entrée
        const toucheE = new THREE.TextureLoader().load('yani/ui/toucheE.png')
        toucheE.flipY = false
        toucheE.generateMipmaps = false
        toucheE.minFilter = THREE.LinearFilter
        this.toucheE = toucheE

        // Material
        const material = new THREE.MeshLambertNodeMaterial({ transparent: true, depthTest: false })

        const iconOutput = Fn(([iconAlpha]) =>
        {
            // Discard
            iconAlpha.lessThan(0.5).discard()

            return vec4(vec3(this.frontColor), 1)
        })

        material.outputNode = iconOutput(texture(this.toucheE, vec2(uv().x, uv().y.oneMinus())).r)

        // Mesh
        const mesh = new THREE.Mesh(
            this.geometries.plane,
            material
        )
        mesh.renderOrder = 8
        mesh.scale.setScalar(0)
        mesh.position.z = 0.01
        mesh.visible = false

        this.game.inputs.gamepad.events.on('typeChange', () =>
        {
            if(this.game.inputs.mode === Inputs.MODE_GAMEPAD)
            {
                let iconTexture = this.game.resources.interactivePointsKeyIconCrossTexture
                
                if(this.game.inputs.gamepad.type === 'xbox')
                     iconTexture = this.game.resources.interactivePointsKeyIconATexture

                material.outputNode = iconOutput(texture(iconTexture, vec2(uv().x, uv().y.oneMinus())).r)
                material.needsUpdate = true
            }
        })

        this.game.inputs.events.on('modeChange', () =>
        {
            if(this.game.inputs.mode === Inputs.MODE_GAMEPAD)
            {
                let iconTexture = this.game.resources.interactivePointsKeyIconCrossTexture
                
                if(this.game.inputs.gamepad.type === 'xbox')
                     iconTexture = this.game.resources.interactivePointsKeyIconATexture

                material.outputNode = iconOutput(texture(iconTexture, vec2(uv().x, uv().y.oneMinus())).r)
                material.needsUpdate = true
            }
            else if(this.game.inputs.mode === Inputs.MODE_MOUSEKEYBOARD)
            {
                material.outputNode = iconOutput(texture(this.toucheE, vec2(uv().x, uv().y.oneMinus())).r)
                material.needsUpdate = true
            }
            else if(this.game.inputs.mode === Inputs.MODE_TOUCH)
            {
                mesh.visible = false
            }
        })

        // Save
        this.keyIcon = mesh
    }

    setInputs()
    {
        this.game.inputs.events.on('interact', (action) =>
        {
            if(action.active && this.activeItem && this.activeItem.state === InteractivePoints.STATE_OPEN)
            {
                this.activeItem.interact()
            }
        })

        this.game.inputs.interactiveButtons.events.on('interact', () =>
        {
            if(this.activeItem && this.activeItem.state === InteractivePoints.STATE_OPEN)
            {
                this.activeItem.interact()
            }
        })
    }

    create(
        position,
        text = '',
        align = InteractivePoints.ALIGN_LEFT,
        state = InteractivePoints.STATE_CONCEALED,
        interactCallback = null,
        revealCallback = null,
        concealCallback = null,
        hideCallback = null
    )
    {
        const newPosition = position.clone()
        // newPosition.y = 2.25
        // Yani : le point flotte au-dessus de la tête du personnage au lieu de le cacher
        newPosition.y += InteractivePoints.REHAUSSE

        /**
         * Group
         */
        const group = new THREE.Group()
        group.rotation.reorder('YXZ')
        group.rotation.x = - Math.PI * 0.15
        group.rotation.y = Math.PI * 0.25
        group.position.copy(newPosition)
        group.scale.setScalar(InteractivePoints.ECHELLE)
        this.game.scene.add(group)

        // Materials
        const materials = []

        /**
         * Label
         */
        // Canvas
        const height = 64
        // Yani : le texte est toujours dessiné comme pour une étiquette à droite du losange ; à gauche, le
        // matériau décale la lecture (decalage) : le côté peut changer à chaque image (voir cote())
        const textPaddingLeft = 60
        const textPaddingRight = 12
        const textOffsetVertical = 2
        const font = `700 ${height}px "Amatic SC"`

        const canvas = document.createElement('canvas')
        canvas.style.position = 'fixed'
        canvas.style.zIndex = 999
        canvas.style.top = 0
        canvas.style.left = 0
        // document.body.append(canvas)

        const context = canvas.getContext('2d')
        context.font = font

        const textSize = context.measureText(text)
        const width = Math.ceil(textSize.width) + textPaddingLeft + textPaddingRight + 2
        canvas.width = width
        canvas.height = height

        context.fillStyle = '#000000'
        context.fillRect(0, 0, width, height)

        context.font = font
        context.fillStyle = '#ffffff'
        context.textAlign = 'start'
        context.textBaseline = 'middle'
        context.fillText(text, textPaddingLeft + 1, height * 0.5 + textOffsetVertical)

        const labelTexture = new THREE.Texture(canvas)
        labelTexture.minFilter = THREE.NearestFilter
        labelTexture.magFilter = THREE.NearestFilter
        labelTexture.generateMipmaps = false

        labelTexture.needsUpdate = true

        // Material
        const labelMaterial = new THREE.MeshLambertNodeMaterial({ transparent: true, depthTest: true })
        materials.push(labelMaterial)

        const labelOffset = uniform(1)
        const decalage = uniform(0)
        labelMaterial.outputNode = Fn(() =>
        {
            // const _uv = uv().add(vec2(labelOffset, 0))
            const _uv = vec2(
                uv().x.sub(labelOffset),
                uv().y
            )

            const text = texture(labelTexture, vec2(_uv.x.add(decalage), _uv.y)).r
            
            // Discard
            _uv.x.greaterThan(1).discard()
            _uv.x.lessThan(0).discard()

            // Fogged back color
            const foggedBackColor = this.game.fog.strength.mix(this.backColor, this.game.fog.color)

            // Final color
            const finalColor = mix(foggedBackColor, this.frontColor, text)
            return vec4(vec3(finalColor), 1)
        })()

        // Mesh
        const label = new THREE.Mesh(
            this.geometries.label,
            labelMaterial
        )
        label.renderOrder = 6
        // l'étiquette rétrécit moins que le losange : elle reste lisible
        label.scale.x = InteractivePoints.ECHELLE_ETIQUETTE * width / height
        label.scale.y = InteractivePoints.ECHELLE_ETIQUETTE
        label.position.z = -0.01

        label.visible = false
        group.add(label)

        /**
         * Diamond
         */
        // Material
        const diamondMaterial = new THREE.MeshLambertNodeMaterial({ transparent: true, depthTest: true })
        materials.push(diamondMaterial)

        const threshold = uniform(0)
        const lineThickness = uniform(0.150)
        const lineOffset = uniform(0.175)

        diamondMaterial.outputNode = Fn(() =>
        {
            const _uv = uv()
            const distance = max(_uv.x.sub(0.5).abs(), _uv.y.sub(0.5).abs()).mul(2)

            // Line
            const lineDistance = threshold.sub(distance).sub(lineOffset).abs()
            const line = step(lineDistance, lineThickness.mul(0.5))

            // Discard
            distance.greaterThan(threshold).discard()

            // Fogged back color
            const foggedBackColor = this.game.fog.strength.mix(this.backColor, this.game.fog.color)

            // Final color
            const finalColor = mix(foggedBackColor, this.frontColor, line)
            return vec4(vec3(finalColor), 1)
        })()

        // Mesh
        const diamond = new THREE.Mesh(
            this.geometries.plane,
            diamondMaterial
        )
        diamond.renderOrder = 7
        diamond.rotation.z = Math.PI * 0.25
        diamond.visible = false
        group.add(diamond)

        /**
         * Halo (Yani) : une lueur qui pulse derrière le losange, forte quand le point attend
         * qu'on s'approche, plus douce quand l'étiquette est ouverte
         */
        // un seul graphe TSL pour tous les halos (donc un seul shader à compiler) : la force passe
        // par material.opacity et le décalage de pulsation vient de la position du point
        if(!this.haloNode)
        {
            this.haloNode = Fn(() =>
            {
                const d = uv().sub(0.5).length().mul(2)
                const phase = fract(sin(dot(modelPosition.xz, vec2(12.9898, 78.233))).mul(43758.5453)).mul(Math.PI * 2)
                const pulse = sin(time.mul(3.2).add(phase)).mul(0.5).add(0.5)
                const anneau = smoothstep(0.35, 0.62, d).mul(smoothstep(1, 0.7, d)).mul(pulse.mul(0.6).add(0.4))
                const coeur = smoothstep(1, 0, d).pow(2).mul(0.55)
                const alpha = anneau.add(coeur).mul(materialOpacity).clamp(0, 1)
                alpha.lessThan(0.01).discard()
                return vec4(this.haloColor, alpha)
            })()
        }
        const haloMaterial = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, depthTest: true })
        haloMaterial.outputNode = this.haloNode
        haloMaterial.opacity = 0
        const haloForce = haloMaterial
        const halo = new THREE.Mesh(this.geometries.plane, haloMaterial)
        halo.renderOrder = 6
        halo.scale.setScalar(1.05)
        halo.position.z = -0.03
        halo.visible = false
        group.add(halo)

        /**
         * Item
         */
        const item = {}
        item.group = group
        item.position = new THREE.Vector2(position.x, position.z)
        // Yani : le texte de l'étiquette (tests, accessibilité)
        item.texte = text
        item.interactCallback = interactCallback
        item.revealCallback = revealCallback
        item.concealCallback = concealCallback
        item.hideCallback = hideCallback
        item.isIn = false
        item.state = this.temporaryHidden ? InteractivePoints.STATE_HIDDEN : state
        item.recoveryState = state
        item.materials = materials
        item.label = label
        // côté de l'étiquette : celui voulu à la création, sauf si elle sortirait de l'écran (téléphone)
        item.alignVoulu = align
        item.cote = null
        item.largeur = label.scale.x
        item.hauteur = label.scale.y
        // cote : côté du losange ; echelle : réduction si plus large que l'écran ; glisse : décalage (unités locales)
        item.placer = (cote, echelle = 1, glisse = 0) =>
        {
            item.cote = cote
            label.scale.x = item.largeur * echelle
            label.scale.y = item.hauteur * echelle
            label.position.x = (cote === InteractivePoints.ALIGN_LEFT ? 0 : - label.scale.x) + glisse
            decalage.value = cote === InteractivePoints.ALIGN_LEFT ? 0 : 48 / width
        }
        item.placer(align)
        this.items.push(item)

        /**
         * Cursor
         */
        item.intersect = this.game.rayCursor.addIntersect({
            active: false,
            shape: new THREE.Sphere(newPosition, 0.75),
            onClick: () =>
            {
                if(item.state !== InteractivePoints.STATE_HIDDEN)
                {
                    item.interact()
                }
            },
            onEnter: () =>
            {
                if(item.state !== InteractivePoints.STATE_HIDDEN)
                {
                    if(item !== this.activeItem && this.activeItem !== null)
                    {
                        this.activeItem.conceal()
                    }

                    this.activeItem = item
                    item.reveal()
                }

            },
            onLeave: () =>
            {
                if(
                    this.activeItem === item &&
                    item.state !== InteractivePoints.STATE_HIDDEN
                )
                {
                    item.conceal()
                    this.activeItem = null
                }
            }
        })

        /**
         * Methods
         */
        // Hide
        item.hide = () =>
        {
            if(item.state === InteractivePoints.STATE_HIDDEN)
                return

            item.state = InteractivePoints.STATE_HIDDEN

            item.intersect.active = false

            gsap.to(threshold, { value: 0, ease: 'back.in(4.5)', duration: 0.6, overwrite: true })
            gsap.to(haloForce, { opacity: 0, duration: 0.4, overwrite: true, onComplete: () => { halo.visible = false } })
            gsap.to(lineThickness, { value: 0.150, ease: 'back.in(4.5)', duration: 0.6, overwrite: true })
            gsap.to(lineOffset, { value: 0.175, ease: 'back.in(4.5)', duration: 0.6, overwrite: true, onComplete: () =>
            {
                diamond.visible = false
                // key.visible = false
                label.visible = false
            } })

            gsap.to(this.keyIcon.scale, { x: 0, y: 0, z: 0, ease: 'power2.in', duration: 0.6, overwrite: true, onComplete: () =>
            {
                this.keyIcon.visible = false
            } })

            gsap.to(labelOffset, { value: 1, ease: 'power2.in', duration: 0.6, overwrite: true })

            // Active item
            if(this.activeItem && this.activeItem === item)
                this.activeItem = null

            // Callback
            if(typeof item.hideCallback === 'function')
                item.hideCallback()
        }

        // Open
        item.reveal = () =>
        {
            if(item.state === InteractivePoints.STATE_OPEN)
                return
                
            item.state = InteractivePoints.STATE_OPEN

            item.intersect.active = true

            diamond.visible = true
            label.visible = true
            halo.visible = true
            gsap.to(haloForce, { opacity: 0.55, duration: 0.6, overwrite: true })

            group.add(this.keyIcon)

            gsap.to(threshold, { value: 0.5, ease: 'elastic.out(1.3,0.4)', duration: 1.5, overwrite: true })
            gsap.to(lineThickness, { value: 0.075, ease: 'elastic.out(1.3,0.4)', duration: 1.5, overwrite: true })
            gsap.to(lineOffset, { value: 0.150, ease: 'elastic.out(1.3,0.4)', duration: 1.5, overwrite: true })
            
            if(this.game.inputs.mode !== Inputs.MODE_TOUCH)
            {
                this.keyIcon.visible = true
                this.keyIcon.scale.setScalar(0)
                gsap.to(this.keyIcon.scale, { x: 0.25, y: 0.25, z: 0.25, ease: 'elastic.out(1.3,0.8)', duration: 1.5, delay: 0.6, overwrite: true })
            }
            
            gsap.to(labelOffset, { value: 0, ease: 'power2.out', duration: 0.6, delay: 0.2, overwrite: true })

            // Materials
            for(const material of item.materials)
            {
                material.depthTest = false
                material.needsUpdate = true
            }

            // Reveal
            this.sounds.reveal.play()

            // Callback
            if(typeof item.revealCallback === 'function')
                item.revealCallback()
        }

        // Close
        item.conceal = () =>
        {
            if(item.state === InteractivePoints.STATE_CONCEALED)
                return
                
            const previousState = item.state
            item.state = InteractivePoints.STATE_CONCEALED

            item.intersect.active = true
            
            diamond.visible = true
            halo.visible = true
            gsap.to(haloForce, { opacity: item.discret ? 0 : 1, duration: 0.8, delay: 0.2, overwrite: true })

            const ease = previousState === InteractivePoints.STATE_HIDDEN ? 'power2.out' : 'back.in(4.5)'

            gsap.to(threshold, { value: item.discret ? InteractivePoints.SEUIL_DISCRET : 0.32, ease: ease, duration: 0.6, delay: 0.2, overwrite: true })
            gsap.to(lineThickness, { value: 0.150, ease: ease, duration: 0.6, delay: 0.2, overwrite: true })
            gsap.to(lineOffset, { value: 0.175, ease: ease, duration: 0.6, delay: 0.2, overwrite: true, onComplete: () =>
            {
                label.visible = false

                // Materials
                for(const material of item.materials)
                {
                    material.depthTest = true
                    material.needsUpdate = true
                }
            } })

            if(this.activeItem === item)
            {
                gsap.to(this.keyIcon.scale, { x: 0, y: 0, z: 0, ease: 'power2.in', duration: 0.6, overwrite: true, onComplete: () =>
                {
                    this.keyIcon.visible = false
                } })
            }

            gsap.to(labelOffset, { value: item.cote === InteractivePoints.ALIGN_LEFT ? - 1 : 1, ease: 'power2.in', duration: 0.6, overwrite: true })
            
            // Reveal
            this.sounds.conceal.play()

            // Callback
            if(typeof item.concealCallback === 'function')
                item.concealCallback()
        }

        // Interact
        item.interact = () =>
        {
            gsap.to(threshold, { value: 0.6, ease: 'power2.out', duration: 0.1, overwrite: true, onComplete: () =>
            {
                gsap.to(threshold, { value: 0.5, ease: 'elastic.out(1.3,0.6)', duration: 1.5, overwrite: true })
            } })

            // Callback
            if(typeof item.interactCallback === 'function')
                item.interactCallback()
        }

        // Yani : point en retrait (un autre point est proposé tout près, ou on est en salle) : petit
        // losange sans halo, pour que seule l'action la plus proche se voie (audit, chapitre 13, § 1.4)
        item.discret = false
        item.halo = halo
        item.setDiscret = (discret) =>
        {
            if(item.discret === discret)
                return
            item.discret = discret
            if(item.state !== InteractivePoints.STATE_CONCEALED)
                return
            gsap.to(haloForce, { opacity: discret ? 0 : 1, duration: 0.4, overwrite: true })
            gsap.to(threshold, { value: discret ? InteractivePoints.SEUIL_DISCRET : 0.32, ease: 'power2.out', duration: 0.4, overwrite: true })
        }

        // Show
        item.show = () =>
        {
            if(item.isIn)
                item.reveal()
            else
                item.conceal()

            this.needsTest = true
        }

        /**
         * Default state
         */
        if(state === InteractivePoints.STATE_CONCEALED)
        {
            // Points not revealed yet => Force hidden and wait
            if(!this.revealed)
            {
                item.state = InteractivePoints.STATE_HIDDEN
                item.showAfterReveal = true
            }

            // Points already revealed => Activate
            else
            {
                item.state = state
                item.intersect.active = false
                diamond.visible = true
                // key.visible = true
                threshold.value = 0.32
                halo.visible = true
                haloForce.opacity = 1
            }
        }

        /**
         * Debug
         */
        if(this.game.debug.active)
        {
            // this.game.debug.addThreeColorBinding(this.debugPanel, this.baseColor.value, 'this.baseColor')
            this.debugPanel.addBinding(threshold, 'value', { label: 'threshold', min: 0, max: 1, step: 0.001 })
            this.debugPanel.addBinding(lineThickness, 'value', { label: 'lineThickness', min: 0, max: 1, step: 0.001 })
            this.debugPanel.addBinding(lineOffset, 'value', { label: 'lineOffset', min: 0, max: 1, step: 0.001 })
            this.debugPanel.addBinding(labelOffset, 'value', { label: 'labelOffset', min: 0, max: 1, step: 0.001 })
        }

        return item
    }

    update()
    {
        // Yani : les points se tournent vers la caméra. Chez Bruno, elle reste à 45° et l'angle était figé ;
        // ici on la tourne à la souris, et de dos l'étiquette « Entrer » n'était plus dessinée.
        const theta = this.game.view.spherical.theta
        if(theta !== this.thetaPoints)
        {
            this.thetaPoints = theta
            for(const item of this.items)
                item.group.rotation.y = theta
        }

        // Yani : une étiquette ouverte qui sortirait de l'écran (téléphone en hauteur) passe de l'autre côté
        for(const item of this.items)
        {
            if(item.label.visible)
                this.cote(item)
        }

        // Player testing (not cursor intersect)
        const distanceTraveled = Math.hypot(
            this.playerPosition.value.x - this.game.player.position2.x,
            this.playerPosition.value.y - this.game.player.position2.y
        )

        // Only update is moved enough
        if(distanceTraveled > 0.2 || this.needsTest)
        {
            this.needsTest = false
            this.playerPosition.value.copy(this.game.player.position2)

            let distance = Infinity
            let activeItem = null
            // Yani (sprint 6) : une voiture lancée (plus de 6 m/s) n'ouvre pas de point en passant. Le long du
            // bureau, au bord du rayon, le point s'ouvrait puis se refermait 0,25 s plus tard : l'étiquette restait
            // coupée en « ENT » (capture 15 de l'audit). Un point déjà ouvert le reste ; à pied, rien ne change.
            const lancee = !this.game.pieton?.actif && (this.game.physicalVehicle?.xzSpeed ?? 0) > 6
            for(const item of this.items)
            {
                // Yani : « proche » force le point (voiture arrêtée contre la façade, Batiments.js)
                const force = typeof item.proche === 'function' && item.proche()
                const itemDistance = force ? 0 : Math.hypot(item.position.x - this.game.player.position2.x, item.position.y - this.game.player.position2.y)
                // Yani : « retrait » laisse passer devant un point voisin (Sortir face à un présentoir)
                const rang = itemDistance + (item.retrait ?? 0)
                // Yani : un point peut n'être proposé que dans certains cas (« Sortir » seulement dans la pièce)
                const disponible = typeof item.disponible !== 'function' || item.disponible()
                // Yani : 0,6 m de marge pour refermer un point ouvert. Sans elle, une voiture qui dérape au bord du
                // rayon l'ouvre et le referme sans cesse, et l'étiquette reste figée à mi-glissement (« ENT », bug 10)
                const isIn = disponible && (item.isIn || force || !lancee) && itemDistance < (item.rayon ?? 2.5) + (item.isIn ? 0.6 : 0)
                
                if(isIn)
                {
                    // Yani : on garde le plus proche (la distance n'était jamais mise à jour : le dernier gagnait)
                    if(rang < distance && item.state !== InteractivePoints.STATE_HIDDEN)
                    {
                        activeItem = item
                        distance = rang
                    }
                }
                else
                {
                    if(item.isIn)
                    {
                        item.isIn = false

                        if(item.state !== InteractivePoints.STATE_HIDDEN)
                        {
                            item.conceal()
                        }
                    }
                }
            }

            // Yani : un seul point bien visible à la fois. En salle (caméra proche, points serrés), les
            // autres restent de petits losanges ; dehors, seulement ceux qui entourent le point proposé.
            const enSalle = !!this.game.salle?.batiment
            // en salle, la caméra est proche : losange et étiquette réduits d'un tiers, et le halo de près de
            // moitié en plus, pour ne plus couvrir les écrans et les affiches (plan directeur, page 2)
            if(enSalle !== this.echelleSalle)
            {
                this.echelleSalle = enSalle
                for(const item of this.items)
                {
                    item.group.scale.setScalar(InteractivePoints.ECHELLE * (enSalle ? 0.65 : 1))
                    item.halo.scale.setScalar(enSalle ? 0.85 : 1.05)
                }
            }
            const px = this.game.player.position2.x
            const pz = this.game.player.position2.y
            for(const item of this.items)
            {
                let discret = false
                if(item !== activeItem)
                {
                    if(enSalle)
                        discret = true
                    else if(activeItem)
                        discret = Math.hypot(item.position.x - px, item.position.y - pz) < InteractivePoints.RAYON_DISCRET
                }
                item.setDiscret(discret)
            }

            if(activeItem)
            {
                // Activate item change => Deactivate old
                if(activeItem !== this.activeItem && this.activeItem !== null)
                {
                    this.activeItem.isIn = false
                    this.activeItem.conceal()
                }

                // Activate new active item
                if(!activeItem.isIn || this.activeItem === null)
                {
                    this.activeItem = activeItem

                    activeItem.isIn = true
                    activeItem.reveal()
                }
            }
            else
            {
                this.activeItem = null
            }
        }
    }

    /**
     * Garde l'étiquette entière à l'écran (téléphone) : le côté voulu à la création si elle y tient, sinon
     * l'autre côté du losange ; si aucun ne suffit (caméra serrée contre un mur), elle rapetisse (60 % au
     * moins) puis glisse vers l'intérieur.
     */
    cote(item)
    {
        const camera = this.game.view.camera
        const groupe = item.group
        groupe.updateWorldMatrix(true, false)
        const v = this.vecteurCote ?? (this.vecteurCote = new THREE.Vector3())
        const bout = (x) => v.set(x, 0, 0).applyMatrix4(groupe.matrixWorld).project(camera)
        const centre = bout(0)
        // losange derrière la caméra ou loin hors champ : rien à faire
        if(centre.z > 1 || Math.abs(centre.x) > 1.5)
            return item.placer(item.alignVoulu)
        const c = centre.x
        const w = item.largeur
        const droite = bout(w).x
        const gauche = bout(- w).x
        const limite = 0.97
        // la projection n'est pas linéaire près de la caméra : un bout qui « revient » est hors champ
        const tientADroite = droite > c && droite < limite
        const tientAGauche = gauche < c && gauche > - limite
        let cote = item.alignVoulu
        if(cote === InteractivePoints.ALIGN_LEFT && !tientADroite && tientAGauche)
            cote = InteractivePoints.ALIGN_RIGHT
        else if(cote === InteractivePoints.ALIGN_RIGHT && !tientAGauche && tientADroite)
            cote = InteractivePoints.ALIGN_LEFT
        else if(!tientADroite && !tientAGauche)
            cote = c > 0 ? InteractivePoints.ALIGN_RIGHT : InteractivePoints.ALIGN_LEFT

        // largeur à l'écran par unité locale, prise du côté choisi
        const k = cote === InteractivePoints.ALIGN_LEFT ? (droite - c) / w : (c - gauche) / w
        if(!(k > 0) || !isFinite(k) || k * w > 40)
            return item.placer(cote)
        // d'abord rapetisser pour tenir de son côté sans couvrir le losange (jusqu'à 60 %), puis glisser le reste
        const place = cote === InteractivePoints.ALIGN_LEFT ? limite - c : c + limite
        const echelle = Math.min(1, Math.max(0.6, place / (k * w)), 2 * limite * 0.98 / (k * w))
        const ecran = k * w * echelle
        const debut = cote === InteractivePoints.ALIGN_LEFT ? c : c - ecran
        let glisse = 0
        if(debut + ecran > limite)
            glisse = limite - (debut + ecran)
        else if(debut < - limite)
            glisse = - limite - debut
        item.placer(cote, echelle, glisse / k)
    }

    temporaryHide()
    {
        this.temporaryHidden = true
        
        for(const item of this.items)
        {
            item.recoveryState = item.state
            item.hide()
        }
    }

    recover()
    {
        this.temporaryHidden = false

        for(const item of this.items)
        {
            if(item.recoveryState !== InteractivePoints.STATE_HIDDEN)
                item.show()
        }
    }
}