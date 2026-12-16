import * as THREE from 'three/webgpu'
import { Game } from '../Game/Game.js'
import { t } from './langue.js'
import { InteractivePoints } from '../Game/InteractivePoints.js'

/**
 * Le bowling en plein air, dans l'herbe du circuit (blender/decor.py, zone « bowling »).
 * Dix quilles et une boule physiques : on lance la boule en la poussant, à pied ou en voiture.
 * Quand tout s'est arrêté, on compte ce qui est tombé. Seule la boule compte : si la voiture ou le
 * personnage arrive dans les quilles avant elle, le coup est nul et on relève.
 * Le point « Remettre les quilles » relève tout ; on relève aussi quand le joueur s'éloigne.
 */

const HAUT = new THREE.Vector3(0, 1, 0)
const TMP = new THREE.Vector3()
const Q = new THREE.Quaternion()

export class Bowling
{
    constructor()
    {
        this.game = Game.getInstance()
        this.pret = false
        this.etat = 'pret'      // pret, roule, fini
        this.depuis = 0
        this.jusqua = 0

        this.el = document.createElement('div')
        this.el.className = 'yani-chrono yani-chrono-bowling'
        this.el.setAttribute('role', 'status')
        document.body.append(this.el)

        window.addEventListener('yani:contenu', (e) =>
        {
            if(e.detail?.piece === 'bowling')
                this.relever()
        })
        this.game.ticker.events.on('tick', () => this.update(), 9)
    }

    /** les bâtiments et le décor arrivent après nous (World.step(2)) : on attend la zone */
    brancher()
    {
        const zone = this.game.world.batiments?.items.get('bowling')
        if(!zone)
            return false

        const nom = (o) => o.visual?.object3D?.name ?? ''
        this.quilles = zone.objects.items.filter((o) => nom(o).startsWith('quille') && o.physical)
        this.boule = zone.objects.items.find((o) => nom(o).startsWith('boule') && o.physical)
        this.centre = zone.model.position.clone()
        this.pret = this.quilles.length > 0
        if(this.pret && this.boule)
            this.setLancer()
        return true
    }

    /**
     * M-05 : on lance la boule d'un geste, à pied. Le point « Lancer la boule » suit la boule ;
     * elle part vers les quilles, déviée d'au plus 4° selon l'orientation du personnage.
     */
    setLancer()
    {
        const cible = new THREE.Vector3()
        for(const o of this.quilles)
            cible.add(o.physical.initialState.position)
        cible.divideScalar(this.quilles.length)
        this.cibleQuilles = cible

        const boutons = this.game.inputs.interactiveButtons
        const corps = this.boule.physical.body
        const b = corps.translation()
        const point = this.game.interactivePoints.create(
            new THREE.Vector3(b.x, b.y + 1.1, b.z),
            t({ fr: 'Lancer la boule', en: 'Roll the ball' }),
            InteractivePoints.ALIGN_RIGHT,
            InteractivePoints.STATE_CONCEALED,
            () =>
            {
                boutons.clearItems()
                this.lancer()
            },
            () => { boutons.addItems(['interact']) },
            () => { boutons.removeItems(['interact']) },
            () => { boutons.removeItems(['interact']) }
        )
        point.rayon = 1.8
        point.disponible = () =>
        {
            const v = corps.linvel()
            return !!this.game.pieton?.actif && this.etat === 'pret' && v.x * v.x + v.z * v.z < 0.3
        }
        this.pointLancer = point

        // le point suit la boule (poussée, relevée)
        this.game.ticker.events.on('tick', () =>
        {
            const p = corps.translation()
            if(Math.abs(p.x - point.position.x) + Math.abs(p.z - point.position.y) > 0.05)
            {
                point.position.set(p.x, p.z)
                point.group.position.set(p.x, p.y + 1.1, p.z)
                this.game.interactivePoints.needsTest = true
            }
        }, 9)
    }

    lancer()
    {
        const corps = this.boule.physical.body
        const b = corps.translation()
        const versQuilles = Math.atan2(this.cibleQuilles.x - b.x, this.cibleQuilles.z - b.z)
        const cap = this.game.pieton?.cap ?? versQuilles
        const ecart = Math.atan2(Math.sin(cap - versQuilles), Math.cos(cap - versQuilles))
        // un tiers de l'écart du personnage, 4° au plus : à 15 m, la boule reste dans le triangle de quilles
        // (12° la faisaient passer 3 m à côté)
        const angle = versQuilles + Math.max(-0.07, Math.min(0.07, ecart / 3))
        const vitesse = 9
        corps.wakeUp()
        corps.setLinvel({ x: Math.sin(angle) * vitesse, y: 0, z: Math.cos(angle) * vitesse }, true)
    }

    tombee(o)
    {
        const corps = o.physical.body
        const r = corps.rotation()
        Q.set(r.x, r.y, r.z, r.w)
        const debout = TMP.copy(HAUT).applyQuaternion(Q).y
        const t = corps.translation()
        const depart = o.physical.initialState.position
        return debout < 0.75 || Math.hypot(t.x - depart.x, t.z - depart.z) > 0.7
    }

    bouge(o)
    {
        const t = o.physical.body.translation()
        const depart = o.physical.initialState.position
        return Math.hypot(t.x - depart.x, t.z - depart.z) > 0.12 || this.tombee(o)
    }

    update()
    {
        if(!this.pret && !this.brancher())
            return
        const maintenant = this.game.ticker.elapsed
        this.degagerBoule()

        if(this.etat === 'pret')
        {
            const touchee = this.quilles.find((o) => this.bouge(o))
            if(touchee)
            {
                // qui est arrivé dans les quilles ? la boule doit être tout près de la quille qui bouge
                const q = touchee.physical.body.translation()
                const proche = (p, d) => p && Math.hypot(p.x - q.x, p.z - q.z) < d
                const boule = this.boule?.physical.body.translation()
                const parLaBoule = proche(boule, 1.6)
                const joueur = this.game.pieton?.actif ? this.game.pieton.position : this.game.physicalVehicle.position
                this.etat = 'roule'
                this.depuis = maintenant
                this.faute = !parLaBoule && proche(joueur, this.game.pieton?.actif ? 1.6 : 3)
            }
        }
        else if(this.etat === 'roule')
        {
            // on laisse tout retomber avant de compter (vitesse dans les trois axes)
            const calme = this.quilles.every((o) =>
            {
                const corps = o.physical.body
                if(corps.isSleeping())
                    return true
                const v = corps.linvel()
                return v.x * v.x + v.y * v.y + v.z * v.z < 0.02
            })
            if(this.faute && maintenant - this.depuis > 1.2)
                this.nul()
            else if((calme && maintenant - this.depuis > 2.5) || maintenant - this.depuis > 6)
                this.compter()
        }

        if(this.jusqua && maintenant > this.jusqua)
        {
            this.jusqua = 0
            this.el.classList.remove('visible')
        }

        // le joueur est parti : on relève pour le suivant
        if(this.etat === 'fini')
        {
            const p = this.game.player.position
            if(Math.hypot(p.x - this.centre.x, p.z - this.centre.z) > 45)
                this.relever()
        }
    }

    /** la boule (Ø 0,84) se glisse sous la voiture (garde au sol 0,88) et y reste : on la pousse dehors */
    degagerBoule()
    {
        const corps = this.boule?.physical.body
        const voiture = this.game.physicalVehicle
        if(!corps || !voiture)
            return
        const b = corps.translation()
        const dx = b.x - voiture.position.x
        const dz = b.z - voiture.position.z
        const d = Math.hypot(dx, dz)
        const dessous = d < 1.3 && b.y < voiture.position.y
        this.sousVoiture = dessous ? (this.sousVoiture ?? 0) + this.game.ticker.delta : 0
        if(this.sousVoiture > 0.4)
        {
            // sur le côté de la voiture
            const f = voiture.forward
            const cote = (dx * f.z - dz * f.x) >= 0 ? 1 : -1
            corps.setTranslation({ x: voiture.position.x + f.z * 1.9 * cote, y: Math.max(b.y, 0.5), z: voiture.position.z - f.x * 1.9 * cote }, true)
            corps.setLinvel({ x: 0, y: 0, z: 0 }, true)
            this.sousVoiture = 0
        }
    }

    /** la voiture ou le personnage dans les quilles : pas de score, on relève */
    nul()
    {
        this.etat = 'fini'
        this.faute = false
        const enVoiture = !this.game.pieton?.actif
        this.ecrire(t({ fr: 'Coup nul', en: 'No score' }), enVoiture ? t({ fr: 'Pas avec la voiture', en: 'Not with the car' }) : t({ fr: 'Pas avec les pieds', en: 'Not with your feet' }),
            t({ fr: 'Seule la boule compte', en: 'Only the ball counts' }))
        this.el.classList.remove('record')
        this.el.classList.add('visible')
        this.jusqua = this.game.ticker.elapsed + 3
        setTimeout(() => this.relever(), 2500)
    }

    ecrire(haut, milieu, bas)
    {
        if(!this.lignes)
        {
            this.el.innerHTML = '<small></small><b></b><small></small>'
            const [ a, c ] = this.el.querySelectorAll('small')
            this.lignes = { haut: a, milieu: this.el.querySelector('b'), bas: c }
        }
        this.lignes.haut.textContent = haut
        this.lignes.milieu.textContent = milieu
        this.lignes.bas.textContent = bas
    }

    compter()
    {
        const n = this.quilles.filter((o) => this.tombee(o)).length
        this.etat = 'fini'
        const titre = n === 10 ? 'Strike' : n === 0 ? t({ fr: 'Raté', en: 'Missed' }) : t({ fr: `${n} quille${n > 1 ? 's' : ''}`, en: `${n} pin${n > 1 ? 's' : ''}` })
        const tactile = document.documentElement.classList.contains('is-mode-touch')
        const bas = n === 10 ? t({ fr: 'Les dix d\'un coup', en: 'All ten in one go' })
            : tactile ? t({ fr: '« Interagir » au panneau pour relever', en: '"Interact" at the sign to reset' })
            : t({ fr: 'E au panneau pour relever', en: 'E at the sign to reset' })
        this.ecrire('Bowling', titre, bas)
        this.el.classList.toggle('record', n === 10)
        this.el.classList.add('visible')
        this.jusqua = this.game.ticker.elapsed + 4
        if(n === 10)
            this.game.achievements.setProgress('strike', 1)
        if(n === 10) this.game.sons?.jouer('strike')
    }

    relever()
    {
        if(!this.pret)
            return
        for(const o of [ ...this.quilles, this.boule ])
            if(o)
                this.game.objects.resetObject(o)
        this.etat = 'pret'
        this.faute = false
    }
}
