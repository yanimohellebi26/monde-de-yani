import * as THREE from 'three/webgpu'
import { Game } from '../Game/Game.js'
import { t } from './langue.js'

/**
 * Le bowling en plein air, dans l'herbe du circuit (blender/decor.py, zone « bowling »).
 * Dix quilles et une boule physiques : on lance la boule en la poussant, à pied ou en voiture
 * (ou on fonce directement dans les quilles). Quand tout s'est arrêté, on compte ce qui est tombé.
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
        this.el.setAttribute('aria-live', 'polite')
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
        return true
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
        if(this.etat === 'pret')
        {
            if(this.quilles.some((o) => this.bouge(o)))
            {
                this.etat = 'roule'
                this.depuis = maintenant
            }
        }
        else if(this.etat === 'roule')
        {
            // on laisse tout retomber avant de compter
            const calme = this.quilles.every((o) => o.physical.body.isSleeping() || o.physical.body.linvel().y ** 2 + o.physical.body.linvel().x ** 2 < 0.02)
            if((calme && maintenant - this.depuis > 2.5) || maintenant - this.depuis > 6)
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

    compter()
    {
        const n = this.quilles.filter((o) => this.tombee(o)).length
        this.etat = 'fini'
        const titre = n === 10 ? 'Strike' : n === 0 ? t({ fr: 'Raté', en: 'Missed' }) : t({ fr: `${n} quille${n > 1 ? 's' : ''}`, en: `${n} pin${n > 1 ? 's' : ''}` })
        const bas = n === 10 ? t({ fr: 'Les dix d\'un coup', en: 'All ten in one go' }) : t({ fr: 'E au panneau pour relever', en: 'E at the sign to reset' })
        this.el.innerHTML = `<small>Bowling</small><b>${titre}</b><small>${bas}</small>`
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
        this.game.inputs.interactiveButtons.clearItems()
    }
}
