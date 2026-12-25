import { Game } from '../Game/Game.js'
import { Sons } from './Sons.js'
import { t, langue } from './langue.js'
import { garderFocus, rendreFocus, toucheSon } from './focus.js'
import { TAMPONS, TAMPON_PHARE, dessinTampon, filtresEncre, inclinaison } from './tampons.js'
import { Phare } from './Phare.js'
import './passeport.css'

/**
 * Le passeport de Lyon : un carnet avec un tampon par bâtiment visité (dix, labo IA compris), chacun au nom
 * d'un quartier de Lyon (tampons.js). À la première visite d'un bâtiment, un tampon s'imprime en haut de
 * l'écran. À dix tampons, la porte du phare s'ouvre (Phare.js).
 *
 * Les visites sont celles du guide (Guide.js, `yaniVisites` dans localStorage) ; le passeport garde en plus le
 * jour de chaque premier passage (`yaniPasseport`), imprimé dans le tampon. Une visite faite avant le passeport
 * a son tampon, sans date.
 *
 * On l'ouvre par la pilule « bâtiments visités » du guide et par le menu.
 */

const CLE = 'yaniPasseport'
const CLE_VISITES = 'yaniVisites'

function lire(cle, defaut)
{
    try
    {
        const brut = localStorage.getItem(cle)
        return brut === null ? defaut : JSON.parse(brut) ?? defaut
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

// un tampon qu'on abat : un coup sourd sur la table, le claquement du caoutchouc sur le papier
Sons.recettes.tampon ??= function(t)
{
    this.note(t, { freq: 150, fin: 60, duree: 0.16, niveau: 0.26, attaque: 0.002 })
    this.souffle(t, { filtre: 'lowpass', freq: 1400, fin: 300, q: 0.7, duree: 0.12, niveau: 0.12, attaque: 0.002 })
    this.souffle(t + 0.01, { filtre: 'bandpass', freq: 3200, q: 1.2, duree: 0.04, niveau: 0.05, attaque: 0.001 })
}

const arrondissement = (n) => langue === 'en'
    ? `Lyon ${n}${n === 1 ? 'st' : n === 2 ? 'nd' : n === 3 ? 'rd' : 'th'}`
    : `Lyon ${n}${n === 1 ? 'er' : 'e'}`

export class Passeport
{
    constructor()
    {
        this.game = Game.getInstance()
        this.dates = lire(CLE, {})
        this.ouvert = false

        filtresEncre()
        this.setDialogue()
        this.setAnnonce()
        this.setMenu()
        this.phare = new Phare(this)
    }

    // ------------------------------------------------------------------ état

    /** bâtiments visités : ceux du guide (il compte à chaque entrée dans une salle) */
    get visites()
    {
        return this.game.aide?.guide?.visites ?? new Set(lire(CLE_VISITES, []))
    }

    get nombre()
    {
        const v = this.visites
        return TAMPONS.filter((b) => v.has(b.id)).length
    }

    get complet()
    {
        return this.nombre >= TAMPONS.length
    }

    /** première visite d'un bâtiment (appelé par Guide.js) : date, tampon à l'écran, porte du phare à dix */
    visite(id)
    {
        const tampon = TAMPONS.find((b) => b.id === id)
        if(!tampon)
            return
        if(!this.dates[id])
        {
            this.dates[id] = Date.now()
            ecrire(CLE, this.dates)
        }
        // le fondu d'entrée dans la salle se termine : le tampon arrive juste après
        setTimeout(() => this.annoncer(tampon), 650)
        if(this.complet)
            this.phare.deverrouiller()
        if(this.ouvert)
            this.remplir()
    }

    /** le phare a été gravi (Phare.js) : un onzième tampon, hors compte, sur la page de garde */
    sommet()
    {
        if(!this.dates.phare)
        {
            this.dates.phare = Date.now()
            ecrire(CLE, this.dates)
        }
        if(this.ouvert)
            this.remplir()
    }

    date(id)
    {
        const quand = this.dates[id]
        if(!quand)
            return ''
        return new Intl.DateTimeFormat(langue === 'en' ? 'en-GB' : 'fr-FR', { day: 'numeric', month: 'short', year: 'numeric' })
            .format(new Date(quand)).replace(/\./g, '').toUpperCase()
    }

    // ------------------------------------------------------------------ le carnet

    setDialogue()
    {
        this.element = document.createElement('div')
        this.element.className = 'yani-passeport'
        this.element.setAttribute('role', 'dialog')
        this.element.setAttribute('aria-modal', 'true')
        this.element.setAttribute('aria-labelledby', 'yani-passeport-titre')
        this.element.inert = true
        document.body.append(this.element)

        this.element.addEventListener('click', (event) =>
        {
            if(event.target === this.element || event.target.closest('.js-fermer'))
                this.fermer()
        })
        this.element.addEventListener('keydown', (event) =>
        {
            event.stopPropagation()
            toucheSon(event)
            garderFocus(this.element.querySelector('.carnet') ?? this.element, event)
            if(event.key === 'Escape')
            {
                event.preventDefault()
                this.fermer()
            }
        })
    }

    remplir()
    {
        const v = this.visites
        const n = this.nombre
        const total = TAMPONS.length
        const phareVu = !!this.dates.phare || !!this.game.achievements?.groups.get('phare')?.progress

        let etat
        if(!this.complet)
            etat = t({ fr: 'À dix tampons, la porte du phare s\'ouvre.', en: 'Collect all ten and the lighthouse door opens.' })
        else if(!phareVu)
            etat = t({ fr: 'La porte du phare est ouverte. Monte voir l\'archipel d\'en haut.', en: 'The lighthouse door is open. Climb up and see the islands from the top.' })
        else
            etat = t({ fr: 'Passeport complet, phare gravi.', en: 'Passport full, lighthouse climbed.' })

        const cases = TAMPONS.map((b) =>
        {
            const nom = t(b.nom)
            if(!v.has(b.id))
                return `<li class="case vide">
                    <span class="emplacement" aria-hidden="true"><span>${b.quartier}</span></span>
                    <span class="legende"><span class="sr">${t({ fr: 'Pas encore visité :', en: 'Not visited yet:' })} </span>${nom}</span>
                </li>`
            const date = this.date(b.id)
            return `<li class="case pleine">
                <span class="tampon" style="--penche:${inclinaison(b.id)}deg">${dessinTampon(b, b.quartier, arrondissement(b.arr), date)}</span>
                <span class="legende">${nom}<span class="sr">, ${b.quartier}${date ? `, ${date}` : ''}</span></span>
            </li>`
        }).join('')

        const tamponPhare = phareVu
            ? `<span class="tampon sommet" style="--penche:-6deg">${dessinTampon(TAMPON_PHARE, t(TAMPON_PHARE.quartier), t({ fr: 'Archipel', en: 'Islands' }), this.date('phare'))}</span>`
            : `<span class="phare-ferme ${this.complet ? 'ouvert' : ''}" aria-hidden="true">${dessinTampon(TAMPON_PHARE, t(TAMPON_PHARE.quartier), t({ fr: 'Archipel', en: 'Islands' }))}</span>`

        this.element.innerHTML = `
            <div class="carnet">
                <button type="button" class="fermer js-fermer" aria-label="${t({ fr: 'Fermer le passeport', en: 'Close the passport' })}">✕</button>
                <section class="page garde">
                    <p class="emetteur">${t({ fr: 'Le monde de Yani', en: 'Yani\'s World' })}</p>
                    <h2 id="yani-passeport-titre">${t({ fr: 'Passeport de Lyon', en: 'Lyon passport' })}</h2>
                    <p class="consigne">${t({ fr: 'Un tampon par bâtiment visité.', en: 'One stamp for each building you visit.' })}</p>
                    <p class="compte"><strong>${n}</strong> <span>/ ${total}</span><span class="sr"> ${t({ fr: 'tampons', en: 'stamps' })}</span></p>
                    <div class="jauge" aria-hidden="true">${TAMPONS.map((b, i) => `<i class="${i < n ? 'plein' : ''}"></i>`).join('')}</div>
                    <div class="phare">${tamponPhare}<p class="etat">${etat}</p></div>
                </section>
                <section class="page tampons" aria-label="${t({ fr: 'Tampons', en: 'Stamps' })}">
                    <ul>${cases}</ul>
                </section>
            </div>`
    }

    ouvrir()
    {
        if(this.ouvert)
            return
        // un autre panneau par-dessus (fiche, menu, carte) : on le referme d'abord
        if(this.game.menu?.state === 1 || this.game.menu?.state === 2)
            this.game.menu.close()
        this.game.aide?.fermer?.()
        this.ouvert = true
        this.retour = document.activeElement
        // le papier des carnets (le même que la pêche), demandé seulement à la première ouverture
        if(!this.element.style.getPropertyValue('--img-papier'))
            this.element.style.setProperty('--img-papier', `url("${new URL('yani/panneaux/papier.webp', document.baseURI).href}")`)
        this.remplir()
        this.filtresAvant = [ ...this.game.inputs.filters ]
        this.game.inputs.filters.clear()
        this.game.inputs.filters.add('passeport')
        this.game.inputs.interactiveButtons?.clearItems?.()
        this.element.inert = false
        this.element.classList.add('visible')
        this.game.sons?.jouer('clic')
        requestAnimationFrame(() => this.element.querySelector('.fermer')?.focus({ preventScroll: true }))
    }

    fermer()
    {
        if(!this.ouvert)
            return
        this.ouvert = false
        this.element.classList.remove('visible')
        this.element.inert = true
        this.game.inputs.filters.clear()
        const avant = this.filtresAvant?.filter((f) => f !== 'passeport') ?? []
        for(const filtre of (avant.length ? avant : [ 'wandering' ]))
            this.game.inputs.filters.add(filtre)
        this.game.interactivePoints.needsTest = true
        rendreFocus(this.retour)
        this.retour = null
    }

    // ------------------------------------------------------------------ le tampon à l'écran

    setAnnonce()
    {
        this.annonce = document.createElement('button')
        this.annonce.type = 'button'
        this.annonce.className = 'yani-tampon-annonce'
        this.annonce.inert = true
        this.annonce.setAttribute('aria-label', t({ fr: 'Ouvrir le passeport', en: 'Open the passport' }))
        this.annonce.addEventListener('click', () =>
        {
            this.cacherAnnonce()
            this.ouvrir()
        })
        // lu par les lecteurs d'écran, sans voler le focus
        this.annonceVoix = document.createElement('p')
        this.annonceVoix.className = 'yani-sr'
        this.annonceVoix.setAttribute('aria-live', 'polite')
        document.body.append(this.annonce, this.annonceVoix)
    }

    annoncer(tampon)
    {
        const n = this.nombre
        const total = TAMPONS.length
        const fin = n >= total
        const titre = fin
            ? t({ fr: 'Passeport complet', en: 'Passport full' })
            : t({ fr: 'Nouveau tampon', en: 'New stamp' })
        const suite = fin
            ? t({ fr: 'La porte du phare est ouverte.', en: 'The lighthouse door is open.' })
            : t({ fr: `${n} sur ${total}`, en: `${n} of ${total}` })
        this.annonce.innerHTML = `
            <span class="tampon" style="--penche:${inclinaison(tampon.id)}deg">${dessinTampon(tampon, tampon.quartier, arrondissement(tampon.arr), this.date(tampon.id))}</span>
            <span class="texte"><strong>${titre}</strong><span>${t(tampon.nom)}, ${tampon.quartier}</span><span class="suite">${suite}</span></span>`
        this.annonce.setAttribute('aria-label', `${titre} : ${t(tampon.nom)}, ${tampon.quartier}. ${suite} ${t({ fr: 'Ouvrir le passeport', en: 'Open the passport' })}`)
        this.annonceVoix.textContent = `${titre} : ${t(tampon.nom)}, ${tampon.quartier}. ${suite}`

        this.annonce.classList.remove('visible', 'pose')
        void this.annonce.offsetWidth
        this.annonce.inert = false
        this.annonce.classList.add('visible')
        // le tampon s'abat un peu après l'arrivée de la carte
        clearTimeout(this.minuteurPose)
        this.minuteurPose = setTimeout(() =>
        {
            this.annonce.classList.add('pose')
            this.game.sons?.jouer('tampon')
        }, 280)
        clearTimeout(this.minuteurAnnonce)
        this.minuteurAnnonce = setTimeout(() => this.cacherAnnonce(), fin ? 6500 : 4200)
    }

    cacherAnnonce()
    {
        clearTimeout(this.minuteurAnnonce)
        this.annonce.classList.remove('visible')
        this.annonce.inert = true
    }

    // ------------------------------------------------------------------ l'entrée du menu

    /**
     * Le menu a ses onglets (Menu.js, construits au démarrage) : le passeport n'en est pas un, c'est un bouton
     * de plus dans la même colonne, après « Succès », qui ferme le menu et ouvre le carnet.
     */
    setMenu()
    {
        const navigation = document.querySelector('.js-menu .js-navigation')
        if(!navigation)
            return
        const bouton = document.createElement('button')
        bouton.type = 'button'
        bouton.className = 'item yani-passeport-menu'
        bouton.setAttribute('aria-label', t({ fr: 'Passeport de Lyon', en: 'Lyon passport' }))
        bouton.title = t({ fr: 'Passeport de Lyon', en: 'Lyon passport' })
        bouton.innerHTML = `<div class="button-inner"><div class="icon-container">
            <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                <rect x="5" y="3" width="14" height="18" rx="2"/><circle cx="12" cy="11" r="3.6"/><path d="M8.4 11h7.2M12 7.4c1.2 1 1.2 6.2 0 7.2M12 7.4c-1.2 1-1.2 6.2 0 7.2M9 17.5h6"/>
            </svg></div></div>`
        bouton.addEventListener('click', (event) =>
        {
            event.preventDefault()
            this.ouvrir()
        })
        const succes = navigation.querySelector('[data-name="achievements"]')
        if(succes)
            succes.after(bouton)
        else
            navigation.append(bouton)
    }
}
