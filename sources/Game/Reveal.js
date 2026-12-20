import * as THREE from 'three/webgpu'
import { color, uniform, vec2 } from 'three/tsl'
import { Game } from './Game.js'
import gsap from 'gsap'
import { reprise, reprendre } from '../yani/reprise.js'
import { t } from '../yani/langue.js'
import '../yani/intro.css'

export class Reveal
{
    constructor()
    {
        this.game = Game.getInstance()
        
        this.step = -1
        const respawn = this.game.respawns.getDefault()
        this.position = respawn.position.clone()
        this.position2Uniform = uniform(vec2(this.position.x, this.position.z))
        this.distance = uniform(0)
        this.thickness = uniform(0.05)
        this.color = uniform(color('#e88eff'))
        this.intensity = uniform(5.5)
        this.intensityMultiplier = 1
        this.sound = this.game.audio.register({
            path: 'sounds/reveal/reveal-1.mp3',
            autoplay: false,
            loop: false,
            volume: 0.5,
            preload: true
        })

        if(this.game.debug.active)
        {
            this.debugPanel = this.game.debug.panel.addFolder({
                title: '📜 Reveal',
                expanded: false,
            })

            this.debugPanel.addBinding(this.distance, 'value', { label: 'distance', min: 0, max: 20, step: 0.01 })
            this.debugPanel.addBinding(this.thickness, 'value', { label: 'thickness', min: 0, max: 1, step: 0.001 })
            // this.game.debug.addThreeColorBinding(this.debugPanel, this.color.value, 'color')
            this.debugPanel.addBinding(this.intensity, 'value', { label: 'intensity', min: 1, max: 20, step: 0.001 })
        }

        this.update = this.update.bind(this)
        this.game.ticker.events.on('tick', this.update, 10)
    }

    updateStep(step)
    {
        // Yani : après un changement de langue, on saute l'intro (yani/reprise.js)
        const passer = !!location.hash.match(/skip/i) || !!reprise
        const speedMultiplier = passer ? 4 : 1

        // Step 0
        if(step === 0)
        {
            // Intro loader => Hide circle
            this.game.world.intro.circle.hide(() =>
            {
                // Grid
                this.game.world.grid.show()

                // Reveal
                this.distance.value = 0

                gsap.to(
                    this.distance,
                    {
                        value: 3.5,
                        ease: 'back.out(1.7)',
                        duration: 2 / speedMultiplier,
                        overwrite: true,
                    }
                )

                // View
                this.game.view.zoom.smoothedRatio = 0.6
                this.game.view.zoom.baseRatio = 0.6

                gsap.to(
                    this.game.view.zoom,
                    {
                        baseRatio: 0.3,
                        // smoothedRatio: 0.4,
                        ease: 'power1.inOut',
                        duration: 1.25 / speedMultiplier,
                        overwrite: true,
                    }
                )

                // Intro loader => Show label and sound button
                this.game.world.intro.setText()
                this.game.world.intro.setSoundButton()
                this.game.ticker.wait(1, () =>
                {
                    this.game.world.intro.showLabel()
                })

                // Cherry trees
                if(this.game.world.cherryTrees)
                    this.game.world.cherryTrees.leaves.seeThroughMultiplier = 0.5

                // Click
                if(passer)
                {
                    reprendre()
                    this.updateStep(1)
                }
                else
                {
                    // Next function
                    let parti = false
                    const next = () =>
                    {
                        if(parti)
                            return
                        parti = true
                        this.updateStep(1)
                        this.game.inputs.events.off('introStart', inputCallback)
                        this.game.rayCursor.removeIntersect(intersect)
                        this.game.canvasElement.removeEventListener('click', clicBref)
                        actions.classList.remove('visible')
                        actions.inert = true
                        setTimeout(() => actions.remove(), 400)
                        this.game.canvasElement.focus({ preventScroll: true })
                    }

                    // Yani : un vrai bouton « Jouer » en plus du texte 3D. Il se voit même si le rendu
                    // de secours (WebGL) n'affiche pas le texte, et on l'atteint au clavier.
                    const bouton = document.createElement('button')
                    bouton.type = 'button'
                    bouton.className = 'yani-jouer'
                    bouton.textContent = t({ fr: 'Jouer', en: 'Play' })
                    bouton.addEventListener('click', next)
                    bouton.addEventListener('keydown', (event) => event.stopPropagation())

                    // Yani : « Visite express » à côté : le Buggy IA fait le tour seul (sources/yani/Visite.js)
                    const visite = document.createElement('button')
                    visite.type = 'button'
                    visite.className = 'yani-visite-intro'
                    visite.innerHTML = `<span>${t({ fr: 'Visite express', en: 'Quick tour' })}</span><small>${t({ fr: '1 min 30, sans les mains', en: '90 seconds, hands-free' })}</small>`
                    visite.addEventListener('click', () =>
                    {
                        next()
                        this.game.visite?.demarrer()
                    })
                    visite.addEventListener('keydown', (event) => event.stopPropagation())

                    const actions = document.createElement('div')
                    actions.className = 'yani-intro-actions'
                    actions.append(bouton, visite)
                    document.body.append(actions)
                    setTimeout(() =>
                    {
                        if(!parti)
                        {
                            actions.classList.add('visible')
                            bouton.classList.add('visible')
                        }
                    }, 1500)

                    // Yani : un clic très bref (appui et relâchement dans la même image) échappe au
                    // pointeur du jeu, lu une fois par image ; l'événement « click » du navigateur, lui, arrive
                    const clicBref = (event) =>
                    {
                        const ndc = new THREE.Vector2(
                            (event.clientX / this.game.viewport.width) * 2 - 1,
                            - ((event.clientY / this.game.viewport.height) * 2 - 1),
                        )
                        const raycaster = new THREE.Raycaster()
                        raycaster.setFromCamera(ndc, this.game.view.camera)
                        if(raycaster.ray.intersectsSphere(intersect.shape))
                            next()
                    }
                    this.game.canvasElement.addEventListener('click', clicBref)

                    // Input callback
                    const inputCallback = () =>
                    {
                        next()
                    }

                    // Intsect
                    const position = this.position.clone()
                    position.y = 0
                    
                    const intersect = this.game.rayCursor.addIntersect({
                        active: true,
                        shape: new THREE.Sphere(position, 3.5),
                        onClick: next,
                        onEnter: () =>
                        {
                            gsap.to(this, { intensityMultiplier: 1.22, duration: 0.2, overwrite: true })
                        },
                        onLeave: () =>
                        {
                            gsap.to(this, { intensityMultiplier: 1, duration: 0.2, overwrite: true })
                        }
                    })
                    
                    // Inputs (for gamepad and keyboard)
                    this.game.inputs.addActions([
                        { name: 'introStart', categories: [ 'intro' ], keys: [ 'Gamepad.cross', 'Keyboard.Enter', 'Keyboard.ArrowUp', 'Keyboard.ArrowDown', 'Keyboard.KeyW', 'Keyboard.KeyD' ] },
                    ])

            // { name: 'forward',               categories: [ 'wandering', 'racing', 'cinematic' ], keys: [ 'Keyboard.ArrowUp', 'Keyboard.KeyW', 'Gamepad.up', 'Gamepad.r2' ] },
            // { name: 'right',                 categories: [ 'wandering', 'racing', 'cinematic' ], keys: [ 'Keyboard.ArrowRight', 'Keyboard.KeyD', 'Gamepad.right' ] },
                    this.game.inputs.events.on('introStart', inputCallback)
                }
            })
        }
        else if(step === 1)
        {
            // Audio
            this.game.audio.init()
            this.sound.play()

            // Reveal
            gsap.to(
                this.distance,
                {
                    value: 30,
                    ease: 'back.in(1.3)',
                    duration: 2 / speedMultiplier,
                    overwrite: true,
                    onComplete: () =>
                    {
                        this.distance.value = 99999
                    }
                }
            )

            // Intro loader => Hide label
            this.game.world.intro.hideLabel()

            // Inputs
            this.game.inputs.filters.clear()
            this.game.inputs.filters.add('wandering')

            // View
            this.game.view.focusPoint.isTracking = true
            this.game.view.focusPoint.magnet.active = false

            // View
            gsap.to(
                this.game.view.zoom,
                {
                    baseRatio: 0,
                    // smoothedRatio: 0,
                    ease: 'back.in(1.5)',
                    duration: 1.75 / speedMultiplier,
                    overwrite: true,
                    onComplete: () =>
                    {
                        this.updateStep(2)
                    }
                }
            )

            // Cherry trees
            if(this.game.world.cherryTrees)
            {
                gsap.to(
                    this.game.world.cherryTrees.leaves,
                    {
                        seeThroughMultiplier: 1,
                        ease: 'power1.inOut',
                        duration: 2 / speedMultiplier,
                        overwrite: true
                    }
                )
            }
        }
        else if(step === 2)
        {
            this.game.interactivePoints.recover()
            
            this.game.world.step(2)
            this.game.world.grid.destroy()
            this.game.world.intro.destroy()
            this.game.world.intro = null

            this.game.overlay.moveOnTop()

            this.game.server.start()

            this.game.menu.preopen()

            this.game.ticker.events.off('tick', this.update)
        }

        this.step = step
    }

    update()
    {
        this.color.value.copy(this.game.dayCycles.properties.revealColor.value)
        this.intensity.value = this.game.dayCycles.properties.revealIntensity.value * this.intensityMultiplier
    }
}