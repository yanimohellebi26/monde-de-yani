import { Game } from '../Game/Game.js'
import { Player } from '../Game/Player.js'
import genere from '../../blender/genere.json'
import { decimal, t } from './langue.js'

/**
 * Le circuit automobile (blender/decor.py, scripts/reseau.py) : un chrono au tour, en voiture.
 * Passer la ligne lance le chrono ; huit balises réparties sur la boucle doivent être franchies
 * dans l'ordre avant de repasser la ligne. Le point « Lancer une course » remet la voiture
 * sur la grille et donne un départ arrêté avec compte à rebours.
 */

const C = genere.circuit
const N = C.pts.length
const BALISES = 8
const PAS_BALISE = N / BALISES
const DEMI_LARGEUR = C.w / 2 + 3.5

function format(s)
{
    const m = Math.floor(s / 60)
    const r = decimal(s - m * 60)
    return m ? `${m} min ${r.padStart(5, '0')} s` : `${r} s`
}

export class Circuit
{
    constructor()
    {
        this.game = Game.getInstance()
        this.etat = 'libre'          // libre, depart, course
        this.indice = null           // point de la boucle le plus proche de la voiture
        this.avance = 0              // position sur le tour, en points depuis la ligne
        this.balise = 0
        this.debut = 0
        this.tour = 0
        this.horsPiste = 0
        this.resultatJusqua = 0
        this.meilleur = Number(localStorage.getItem('yaniMeilleurCircuit')) || null
        this.trace = C  // la boucle, pour la carte et les essais

        this.setDom()
        window.addEventListener('yani:contenu', (e) =>
        {
            if(e.detail?.piece === 'circuit')
                this.lancer()
        })
        this.game.ticker.events.on('tick', () => this.update(), 9)
    }

    setDom()
    {
        this.el = document.createElement('div')
        this.el.className = 'yani-chrono yani-chrono-circuit'
        this.el.setAttribute('aria-live', 'polite')
        this.decompte = document.createElement('div')
        this.decompte.className = 'yani-decompte'
        this.decompte.setAttribute('aria-live', 'assertive')
        document.body.append(this.el, this.decompte)

        const style = document.createElement('style')
        style.textContent = `
            .yani-decompte { position: fixed; inset: 0; display: grid; place-items: center; z-index: 45; pointer-events: none;
                font: 400 min(34vw, 220px)/1 'Bebas Neue', Impact, sans-serif; color: #fff; opacity: 0;
                text-shadow: 0 6px 0 #2a3f7a, 0 14px 40px rgba(8, 16, 40, 0.55); }
            .yani-decompte.go { color: #f2cf4a; }
            .yani-decompte.pop { animation: yani-pop 0.9s cubic-bezier(0.22, 0.8, 0.24, 1) both; }
            @keyframes yani-pop { 0% { opacity: 0; transform: scale(1.6); } 18% { opacity: 1; transform: scale(1); } 75% { opacity: 1; } 100% { opacity: 0; transform: scale(0.92); } }
            @media (prefers-reduced-motion: reduce) { .yani-decompte.pop { animation: none; opacity: 1; } }
        `
        document.head.append(style)
    }

    // ------------------------------------------------------------------ départ arrêté

    lancer()
    {
        if(this.etat === 'depart')
            return
        const game = this.game
        const grille = game.respawns.getByName('circuit')
        if(!grille)
            return
        game.inputs.interactiveButtons.clearItems()

        game.overlay.show(() =>
        {
            game.physicalVehicle.moveTo(grille.position, grille.rotation)
            const pieton = game.pieton
            if(pieton?.actif)
            {
                pieton.placer(grille.position.clone().setY(grille.position.y + 0.5))
                pieton.monter()
            }
            game.player.state = Player.STATE_LOCKED
            this.etat = 'depart'
            this.balise = 0
            this.tour = 0
            this.indice = null
            this.afficher(null)
            game.overlay.hide()

            const etapes = [ '3', '2', '1', t({ fr: 'Partez', en: 'Go' }) ]
            etapes.forEach((texte, i) =>
            {
                setTimeout(() =>
                {
                    this.montrerDecompte(texte, i === etapes.length - 1)
                    if(i === etapes.length - 1)
                    {
                        game.player.state = Player.STATE_DEFAULT
                        this.demarrer()
                    }
                }, 600 + i * 900)
            })
        })
    }

    montrerDecompte(texte, go)
    {
        const el = this.decompte
        el.textContent = texte
        el.classList.toggle('go', go)
        el.classList.remove('pop')
        void el.offsetWidth
        el.classList.add('pop')
    }

    demarrer()
    {
        this.etat = 'course'
        this.debut = this.game.ticker.elapsed
        this.balise = 0
        this.tour = 1
        this.horsPiste = 0
    }

    // ------------------------------------------------------------------ suivi de la voiture

    plusProche(x, z)
    {
        let meilleur = Infinity
        let indice = 0
        // recherche locale autour du dernier point connu, complète sinon
        const debut = this.indice === null ? 0 : this.indice - 30
        const fin = this.indice === null ? N : this.indice + 30
        for(let k = debut; k < fin; k++)
        {
            const i = ((k % N) + N) % N
            const p = C.pts[i]
            const d = (p[0] - x) ** 2 + (p[1] - z) ** 2
            if(d < meilleur)
            {
                meilleur = d
                indice = i
            }
        }
        return { indice, distance: Math.sqrt(meilleur) }
    }

    update()
    {
        if(this.etat === 'depart')
            return

        const game = this.game
        const maintenant = game.ticker.elapsed
        const enVoiture = !game.pieton?.actif
        const p = game.physicalVehicle.position
        const { indice, distance } = this.plusProche(p.x, p.z)
        const surPiste = enVoiture && distance < DEMI_LARGEUR
        this.indice = surPiste ? indice : null

        const avant = this.avance
        const avance = (indice - C.depart + N) % N
        this.avance = avance

        if(surPiste)
        {
            // la ligne : on passe de la fin du tour à son début, en marche avant
            const ligne = avant > N - 25 && avance < 25
            if(ligne)
                this.ligne(maintenant)
            else if(this.etat === 'course' && this.balise < BALISES - 1)
            {
                const prochaine = (this.balise + 1) * PAS_BALISE
                if(avance >= prochaine && avance < prochaine + 25)
                    this.balise++
            }
        }

        if(this.etat === 'course')
        {
            this.horsPiste = surPiste ? 0 : this.horsPiste + game.ticker.delta
            if(this.horsPiste > 4 || maintenant - this.debut > 300)
            {
                this.etat = 'libre'
                this.afficher(null)
                return
            }
            if(maintenant > this.resultatJusqua)
                this.afficher(maintenant - this.debut)
        }
        else if(maintenant > this.resultatJusqua)
            this.afficher(null)
    }

    ligne(maintenant)
    {
        if(this.etat === 'course' && this.balise === BALISES - 1)
        {
            this.arrivee(maintenant - this.debut)
            this.tour++
        }
        else if(this.etat === 'course' && maintenant - this.debut < 8)
            return // le départ arrêté se fait quelques mètres derrière la ligne
        else
            this.tour = 1
        this.etat = 'course'
        this.debut = maintenant
        this.balise = 0
        this.horsPiste = 0
    }

    // ------------------------------------------------------------------ affichage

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
        this.el.classList.remove('record')
        const bas = this.meilleur ? t({ fr: `Meilleur tour : ${format(this.meilleur)}`, en: `Best lap: ${format(this.meilleur)}` }) : t({ fr: `${this.balise}/${BALISES - 1} balises`, en: `${this.balise}/${BALISES - 1} checkpoints` })
        this.ecrire(t({ fr: `Circuit, tour ${this.tour}`, en: `Circuit, lap ${this.tour}` }), format(temps), bas)
        this.el.classList.add('visible')
    }

    arrivee(temps)
    {
        const record = !this.meilleur || temps < this.meilleur
        if(record)
        {
            this.meilleur = temps
            localStorage.setItem('yaniMeilleurCircuit', String(temps))
        }
        this.game.achievements.setProgress('tourDeCircuit', 1)
        this.ecrire(record ? t({ fr: 'Nouveau record', en: 'New record' }) : t({ fr: `Tour ${this.tour} bouclé`, en: `Lap ${this.tour} done` }), format(temps), record ? t({ fr: 'Le tour suivant est lancé', en: 'Next lap started' }) : t({ fr: `Meilleur tour : ${format(this.meilleur)}`, en: `Best lap: ${format(this.meilleur)}` }))
        this.el.classList.toggle('record', record)
        this.el.classList.add('visible')
        this.resultatJusqua = this.game.ticker.elapsed + 3
    }
}
