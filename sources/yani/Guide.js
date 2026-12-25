import { Game } from '../Game/Game.js'
import { projets } from './contenu/projets.ts'
import { t } from './langue.js'
import './guide.css'

/**
 * Premiers pas : au premier lancement, trois étapes validées par le geste lui-même
 * (rouler, entrer dans un bâtiment, pêcher un projet), puis un rappel discret de ce qui reste
 * à voir (« 3 bâtiments sur 10 visités », qui ouvre le passeport de Lyon). La fiche complète reste derrière le bouton « ? ».
 *
 * Ne décrit que des commandes qui existent : clavier (Player.js, Pieton.js) et, sur écran tactile,
 * les boutons « Descendre » et « Interagir ».
 */

const CLE = 'yaniGuide'            // étape en cours : 0, 1, 2 ; 3 quand le parcours est fini
const CLE_VISITES = 'yaniVisites'  // bâtiments déjà visités
const DISTANCE = 25                // mètres à rouler pour valider la première étape

function lire(cle, defaut)
{
    try
    {
        const brut = localStorage.getItem(cle)
        return brut === null ? defaut : JSON.parse(brut)
    }
    catch(e)
    {
        return defaut
    }
}

function ecrire(cle, valeur)
{
    try
    {
        localStorage.setItem(cle, JSON.stringify(valeur))
    }
    catch(e) {}
}

const tactile = () => document.documentElement.classList.contains('is-mode-touch')

const ETAPES = [
    {
        titre: { fr: 'Roule', en: 'Drive' },
        texte: () => tactile()
            ? { fr: 'Pose le pouce à gauche de l\'écran et fais-le glisser pour avancer.', en: 'Put your thumb on the left of the screen and slide it to move.' }
            : { fr: 'Avance avec Z, Q, S, D ou les flèches. V change de caméra.', en: 'Move with W, A, S, D or the arrow keys. V switches the camera.' },
    },
    {
        titre: { fr: 'Entre dans un bâtiment', en: 'Go into a building' },
        texte: () => tactile()
            ? { fr: '« Descendre », puis marche jusqu\'à une porte (glisse à droite pour tourner la vue) et touche « Interagir ».', en: '"Get out", walk to a door (slide on the right to turn the view) and tap "Interact".' }
            : { fr: 'F pour descendre, puis marche jusqu\'à une porte (la souris tourne la vue) et appuie sur E.', en: 'F to get out, then walk to a door (the mouse turns the view) and press E.' },
    },
    {
        titre: { fr: 'Pêche un projet', en: 'Catch a project' },
        texte: () => tactile()
            ? { fr: 'Mes projets sont dans l\'étang, après le passage voûté. Au bout du ponton, touche « Interagir », puis « Ferrer » quand le bouchon plonge.', en: 'My projects are in the pond past the archway. At the end of the pier, tap "Interact", then "Strike" when the float goes under.' }
            : { fr: 'Mes projets sont dans l\'étang, après le passage voûté. Au bout du ponton, appuie sur E, puis encore sur E quand le bouchon plonge.', en: 'My projects are in the pond past the archway. At the end of the pier, press E, then E again when the float goes under.' },
    },
]

export class Guide
{
    constructor()
    {
        this.game = Game.getInstance()
        this.etape = lire(CLE, 0)
        this.visites = new Set(lire(CLE_VISITES, []))
        this.distance = 0
        this.derniere = null
        this.pause = 0
        this.actif = false

        this.setElement()

        // on attend la fin de l'intro (Reveal détruit l'intro à l'étape 2)
        const attendre = () =>
        {
            if(this.game.world?.intro === null && this.game.inputs.filters.has('wandering'))
            {
                this.game.ticker.events.off('tick', attendre)
                this.demarrer()
            }
        }
        this.game.ticker.events.on('tick', attendre)
    }

    setElement()
    {
        this.element = document.createElement('section')
        this.element.className = 'yani-guide'
        this.element.setAttribute('aria-label', t({ fr: 'Premiers pas', en: 'First steps' }))
        this.element.innerHTML = /* html */`
            <div class="carte-guide">
                <p class="entete"><span class="compte"></span><span class="points" aria-hidden="true"><i></i><i></i><i></i></span></p>
                <div class="corps" aria-live="polite">
                    <h2 class="titre"></h2>
                    <p class="texte"></p>
                </div>
                <button type="button" class="passer">${t({ fr: 'Passer', en: 'Skip' })}</button>
            </div>
            <button type="button" class="rappel" hidden></button>
        `
        this.carte = this.element.querySelector('.carte-guide')
        this.rappel = this.element.querySelector('.rappel')
        this.element.querySelector('.passer').addEventListener('click', () => this.finir(false))
        // la pilule des bâtiments ouvre le passeport de Lyon (Passeport.js) ; celle des projets, la carte (l'étang)
        this.rappel.addEventListener('click', () =>
        {
            if(this.rappelPasseport && this.game.passeport)
                this.game.passeport.ouvrir()
            else
                this.game.modals.open('map')
        })
        // téléphone en paysage : la carte est repliée sur son titre, un toucher déplie le texte (guide.css)
        this.carte.addEventListener('click', (event) =>
        {
            if(!event.target.closest('.passer'))
                this.carte.classList.toggle('ouverte')
        })
        // les touches tapées sur ces boutons ne pilotent pas la voiture
        this.element.addEventListener('keydown', (event) =>
        {
            if(event.key === 'Enter' || event.key === ' ')
                event.stopPropagation()
        })
        document.body.append(this.element)
    }

    demarrer()
    {
        this.actif = true
        this.element.classList.add('visible')
        this.afficher()
        this.game.ticker.events.on('tick', () => this.update(), 15)
        // encarts des jeux (piste, circuit, Car-Foot, bowling : .yani-chrono, en haut à gauche) : empilés
        // les uns sous les autres, et le guide passe dessous au lieu d'être recouvert
        let prochain = 0
        this.game.ticker.events.on('tick', () =>
        {
            if(this.game.ticker.elapsed < prochain)
                return
            prochain = this.game.ticker.elapsed + 0.2
            this.empilerEncarts()
        }, 15)
        // passage au tactile (premier toucher) ou au clavier : le texte de l'étape suit
        this.game.inputs.events.on('modeChange', () =>
        {
            if(!this.pause && this.etape < ETAPES.length)
                this.carte.querySelector('.texte').textContent = t(ETAPES[this.etape].texte())
        })
    }

    empilerEncarts()
    {
        const encarts = document.querySelectorAll('.yani-chrono.visible')
        let haut = 0
        for(const encart of encarts)
        {
            const top = `${18 + haut}px`
            if(encart.style.top !== top)
                encart.style.top = top
            haut += encart.offsetHeight + 10
        }
        const decalage = `${haut}px`
        if(this.element.style.getPropertyValue('--decalage-encarts') !== decalage)
            this.element.style.setProperty('--decalage-encarts', decalage)
    }

    /** bâtiments qui ont une pièce (hors fontaine, arche, piste, circuit, bowling, étang) */
    batiments()
    {
        const items = this.game.world?.batiments?.items
        if(!items)
            return []
        const ids = [ ...items.values() ].filter((b) => b.interieur).map((b) => b.id)
        // le labo IA de l'îlot du phare compte aussi (10 bâtiments), même avant d'être chargé
        if(!ids.includes('labo'))
            ids.push('labo')
        return ids
    }

    afficher()
    {
        if(this.etape < ETAPES.length)
        {
            const etape = ETAPES[this.etape]
            this.carte.classList.remove('reussi')
            this.carte.hidden = false
            this.rappel.hidden = true
            this.carte.querySelector('.compte').textContent = t({ fr: `Premiers pas, ${this.etape + 1} sur ${ETAPES.length}`, en: `First steps, ${this.etape + 1} of ${ETAPES.length}` })
            this.carte.querySelector('.titre').textContent = t(etape.titre)
            this.carte.querySelector('.texte').textContent = t(etape.texte())
            this.carte.querySelectorAll('.points i').forEach((point, i) => point.className = i < this.etape ? 'fait' : i === this.etape ? 'ici' : '')
            return
        }
        this.carte.hidden = true
        this.majRappel()
    }

    majRappel()
    {
        const tous = this.batiments()
        const vus = tous.filter((id) => this.visites.has(id)).length
        const pris = this.game.peche?.pris?.size ?? 0
        // passeport plein, phare pas encore gravi : la pilule le rappelle
        const phare = !!this.game.achievements?.groups.get('phare')?.progress
        let texte = ''
        this.rappelPasseport = false
        if(tous.length && vus < tous.length)
        {
            texte = t({
                fr: `${vus} bâtiment${vus > 1 ? 's' : ''} sur ${tous.length} visité${vus > 1 ? 's' : ''}`,
                en: `${vus} of ${tous.length} buildings visited`,
            })
            this.rappelPasseport = true
        }
        else if(tous.length && this.game.passeport && !phare)
        {
            texte = t({ fr: 'Passeport complet : le phare est ouvert', en: 'Passport full: the lighthouse is open' })
            this.rappelPasseport = true
        }
        else if(projets.length && pris < projets.length)
            texte = t({ fr: `${pris} projet${pris > 1 ? 's' : ''} sur ${projets.length} pêché${pris > 1 ? 's' : ''}`, en: `${pris} of ${projets.length} projects caught` })
        if(texte !== this.texteRappel)
        {
            this.texteRappel = texte
            this.rappel.textContent = texte
            const action = this.rappelPasseport ? t({ fr: 'Ouvrir le passeport', en: 'Open the passport' }) : t({ fr: 'Ouvrir la carte', en: 'Open the map' })
            this.rappel.setAttribute('aria-label', texte ? `${texte}. ${action}` : '')
            this.rappel.title = action
        }
        this.rappel.hidden = !texte
    }

    reussir()
    {
        this.carte.classList.add('reussi')
        this.etape++
        ecrire(CLE, this.etape)
        this.distance = 0
        // un temps pour voir la coche, puis l'étape suivante
        this.pause = this.game.ticker.elapsed + 1.6
        if(this.etape >= ETAPES.length)
        {
            this.carte.querySelector('.titre').textContent = t({ fr: 'Tu as fait le tour des gestes', en: 'You know all the moves' })
            this.carte.querySelector('.texte').textContent = t({ fr: 'La suite est libre. Le bouton « ? » rappelle toutes les commandes.', en: 'The rest is up to you. The "?" button lists every control.' })
            this.pause = this.game.ticker.elapsed + 5
        }
    }

    finir(fete = true)
    {
        this.etape = ETAPES.length
        ecrire(CLE, this.etape)
        if(!fete)
            this.pause = 0
        this.afficher()
    }

    update()
    {
        if(!this.actif)
            return

        // bâtiments visités : comptés à chaque entrée, même pendant le parcours
        const ici = this.game.salle?.batiment?.id
        if(ici && !this.visites.has(ici) && this.game.salle.batiment.interieur)
        {
            this.visites.add(ici)
            ecrire(CLE_VISITES, [ ...this.visites ])
            // un tampon de plus au passeport de Lyon (et, au dixième, la porte du phare)
            this.game.passeport?.visite(ici)
        }

        if(this.pause)
        {
            // caché sous un panneau (la prise d'un poisson), le menu ou la carte : le temps
            // d'affichage attend qu'on revienne au jeu, sinon le dernier message passait sans être vu
            if([ 'menu', 'modal', 'aide', 'panneau', 'intro', 'cinematic', 'passeport' ].some((f) => this.game.inputs.filters.has(f)))
                this.pause += this.game.ticker.delta
            if(this.game.ticker.elapsed < this.pause)
                return
            this.pause = 0
            this.afficher()
        }

        if(this.etape === 0)
        {
            // distance parcourue, en voiture ou à pied ; un saut (carte, réapparition) ne compte pas
            const p = this.game.player?.position2
            if(p)
            {
                if(this.derniere)
                {
                    const pas = Math.hypot(p.x - this.derniere.x, p.y - this.derniere.y)
                    if(pas < 2)
                        this.distance += pas
                }
                this.derniere = { x: p.x, y: p.y }
            }
            if(this.distance > DISTANCE)
                this.reussir()
        }
        else if(this.etape === 1)
        {
            if(ici)
                this.reussir()
        }
        else if(this.etape === 2)
        {
            if(this.game.peche?.etat === 'prise')
                this.reussir()
        }
        else
            this.majRappel()
    }
}
