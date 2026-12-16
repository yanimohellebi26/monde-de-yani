import { Game } from '../Game/Game.js'
import layout from '../../blender/layout.json'
import { course } from './contenu/sport.ts'
import { majChrono } from './Affiches.js'
import { decimal, t } from './langue.js'

/**
 * Chrono du tour de piste. La ligne d'arrivée est sur la droite nord (x = +4) ;
 * on tourne dans le sens inverse des aiguilles d'une montre vu du dessus :
 * ouest, puis sud, puis est, puis on repasse la ligne.
 * À pied, en patins ou en voiture, avec un record par façon de courir : en voiture, le tour se
 * bouclait en 4 s et effaçait le record à pied. Changer de mode en route annule le tour.
 */

const MODES = {
    pied: { cle: 'yaniMeilleurTour', nom: { fr: 'Tour de piste', en: 'Track lap' } },
    patins: { cle: 'yaniMeilleurTourPatins', nom: { fr: 'Tour de piste en patins', en: 'Track lap on skates' } },
    voiture: { cle: 'yaniMeilleurTourVoiture', nom: { fr: 'Tour de piste en voiture', en: 'Track lap by car' } },
}

const T = layout.track
const LIGNE_X = T.x + 4
const NORD = T.z - T.r            // centre de la droite nord
const DEMI = T.straight / 2
const BALISES = [
    (x, z) => x < T.x - DEMI - T.r + 3,     // sommet ouest
    (x, z) => z > T.z + T.r - 3,            // droite sud
    (x, z) => x > T.x + DEMI + T.r - 3,     // sommet est
]

function distancePiste(x, z)
{
    const cx = Math.max(-DEMI, Math.min(DEMI, x - T.x))
    return Math.hypot(x - T.x - cx, z - T.z)
}

function format(s)
{
    return `${decimal(s)} s`
}

export class Piste
{
    constructor()
    {
        this.game = Game.getInstance()
        this.etat = 'attente'
        this.debut = 0
        this.balise = 0
        this.horsPiste = 0
        this.precedent = null
        this.records = {}
        for(const [ mode, info ] of Object.entries(MODES))
            this.records[mode] = Number(localStorage.getItem(info.cle)) || null
        this.mode = 'pied'
        this.dernier = null
        this.masquerA = 0
        this.resultatJusqua = 0
        // horloge de jeu : le temps passé dans un autre onglet ne compte pas
        this.horloge = 0

        this.el = document.createElement('div')
        this.el.className = 'yani-chrono'
        // role timer : pas d'annonce à chaque centième ; le résultat passe par la ligne du haut
        this.el.setAttribute('role', 'timer')
        this.el.innerHTML = '<small class="haut" aria-live="polite"></small><b></b><small class="bas"></small>'
        this.lignes = { haut: this.el.querySelector('.haut'), temps: this.el.querySelector('b'), bas: this.el.querySelector('.bas') }
        document.body.append(this.el)
        const style = document.createElement('style')
        style.textContent = `
            .yani-chrono { position: fixed; top: 18px; left: 18px; z-index: 40; min-width: 180px; padding: 10px 20px 12px; transform: translateX(calc(-100% - 30px));
                border-radius: 16px; background: rgba(14, 26, 51, 0.88); backdrop-filter: blur(8px); color: #e8eef9; text-align: center;
                font: 600 14px 'Bricolage Grotesque', system-ui, sans-serif; transition: transform 0.4s cubic-bezier(0.55, 0, 1, 0.45); pointer-events: none; }
            .yani-chrono.visible { transform: none; transition-timing-function: cubic-bezier(0.22, 0.8, 0.24, 1); }
            .yani-chrono b { display: block; font: 400 38px/1 'Bebas Neue', Impact, sans-serif; letter-spacing: 0.02em; color: #fff; }
            .yani-chrono small { color: #a9b6d3; }
            .yani-chrono.record b { color: #f2cf4a; }
        `
        document.head.append(style)

        majChrono(this.records.pied, null, course.tourDePiste)

        this.game.ticker.events.on('tick', () => this.update(), 9)
    }

    get meilleur()
    {
        return this.records[this.mode]
    }

    modeActuel()
    {
        const pieton = this.game.pieton
        if(!pieton?.actif)
            return 'voiture'
        return pieton.patins ? 'patins' : 'pied'
    }

    ecrire(haut, temps, bas)
    {
        const l = this.lignes
        if(l.haut.textContent !== haut)
            l.haut.textContent = haut
        if(l.temps.textContent !== temps)
            l.temps.textContent = temps
        if(l.bas.textContent !== bas)
            l.bas.textContent = bas
    }

    update()
    {
        const p = this.game.player.position
        const x = p.x
        const z = p.z
        this.horloge += this.game.ticker.delta
        const maintenant = this.horloge
        const mode = this.modeActuel()

        // passage de la ligne d'est en ouest, sur la droite nord
        const surLigne = Math.abs(z - NORD) < T.w / 2 + 0.8
        const franchie = this.precedent && surLigne && this.precedent.x > LIGNE_X && x <= LIGNE_X && this.precedent.x - x < 4
        // un seul objet, réécrit à chaque image
        if(this.precedent)
        {
            this.precedent.x = x
            this.precedent.z = z
        }
        else
            this.precedent = { x, z }

        if(franchie)
        {
            if(this.etat === 'course' && this.balise === BALISES.length)
                this.arrivee(maintenant - this.debut)
            this.etat = 'course'
            this.mode = mode
            this.debut = maintenant
            this.balise = 0
            this.horsPiste = 0
        }

        if(this.etat === 'course')
        {
            if(this.balise < BALISES.length && BALISES[this.balise](x, z))
                this.balise++

            // trop loin de la piste (la piscine est au milieu : y nager arrête), trop long,
            // ou changement de mode en route : on arrête
            const loin = Math.abs(distancePiste(x, z) - T.r) > T.w / 2 + 2 || !!this.game.pieton?.nage
            this.horsPiste = loin ? this.horsPiste + this.game.ticker.delta : 0
            if(this.horsPiste > 2 || maintenant - this.debut > 180 || mode !== this.mode)
            {
                this.etat = 'attente'
                this.afficher(null)
                return
            }
            // le résultat du tour précédent reste affiché trois secondes
            if(maintenant > this.resultatJusqua)
                this.afficher(maintenant - this.debut)
        }
        else if(this.masquerA && maintenant > this.masquerA)
        {
            this.masquerA = 0
            this.el.classList.remove('visible')
        }
        else if(maintenant > this.resultatJusqua && this.el.classList.contains('visible'))
            this.afficher(null)
    }

    /**
     * le HUD : trois lignes créées une fois, puis seul le texte qui change est remplacé
     * (avant, tout le HTML était réécrit à chaque image)
     */
    ecrire(haut, temps, bas)
    {
        if(!this.lignes)
        {
            this.el.innerHTML = '<small></small><b></b><small></small>'
            this.lignes = [ ...this.el.children ]
        }
        const textes = [ haut, temps, bas ]
        this.lignes.forEach((ligne, i) =>
        {
            if(ligne.textContent !== textes[i])
                ligne.textContent = textes[i]
        })
    }

    afficher(temps)
    {
        if(temps === null)
        {
            this.el.classList.remove('visible')
            return
        }
        // les deux premières secondes annoncent le départ (le chrono partait sans prévenir)
        const depart = temps < 2
        const balises = t({ fr: `${this.balise}/${BALISES.length} balises`, en: `${this.balise}/${BALISES.length} checkpoints` })
        const bas = depart ? t({ fr: 'Chrono lancé, fais le tour', en: 'Timer started, go round' })
            : this.meilleur ? t({ fr: `Meilleur : ${format(this.meilleur)}`, en: `Best: ${format(this.meilleur)}` }) : balises
        this.el.classList.remove('record')
        this.ecrire(t(MODES[this.mode].nom), format(temps), bas)
        this.el.classList.add('visible')
    }

    arrivee(temps)
    {
        const record = !this.meilleur || temps < this.meilleur
        if(record)
        {
            this.records[this.mode] = temps
            localStorage.setItem(MODES[this.mode].cle, String(temps))
        }
        this.dernier = temps
        this.game.achievements.setProgress('tourDePiste', 1)
        // le tableau du stade et « mon temps » ne parlent que du tour à pied
        const aPied = this.mode === 'pied'
        if(aPied)
            majChrono(this.records.pied, temps, course.tourDePiste)

        const battu = temps < course.tourDePiste
        const bas = !aPied
            ? t({ fr: `Meilleur : ${format(this.meilleur)}`, en: `Best: ${format(this.meilleur)}` })
            : battu ? t({ fr: 'Tu bats mon temps', en: 'You beat my time' }) : t({ fr: `Mon temps : ${course.tourDePiste} s`, en: `My time: ${course.tourDePiste} s` })
        this.ecrire(record ? t({ fr: 'Nouveau record', en: 'New record' }) : t({ fr: 'Tour bouclé', en: 'Lap done' }), format(temps), bas)
        this.el.classList.toggle('record', record)
        this.el.classList.add('visible')
        this.resultatJusqua = this.horloge + 3
    }
}
