import './panneau.css'
import { Game } from '../Game/Game.js'
import { livres, EXEMPLE as EX_LIVRES } from './contenu/livres.ts'
import { films, EXEMPLE as EX_FILMS } from './contenu/films.ts'
import { albums, playlist, EXEMPLE as EX_MUSIQUE } from './contenu/musique.ts'
import { dessins } from './contenu/dessins.ts'
import { machines, salle, EXEMPLE as EX_GYM } from './contenu/gym.ts'
import { course, velo, natation, EXEMPLE as EX_SPORT } from './contenu/sport.ts'
import { oeuvres, EXEMPLE as EX_ANIME } from './contenu/anime.ts'
import { mesJeux, jeuxJoues, EXEMPLE as EX_JEUX } from './contenu/jeux.ts'
import { profil } from './contenu/profil.ts'
import { cover } from './contenu/covers.ts'
import { loadStatus, ago, texte } from './contenu/statut.ts'
import { afficherFilm } from './Affiches.js'
import { projets } from './contenu/projets.ts'
import { langue, t, mot, decimal } from './langue.js'
import { garderFocus, rendreFocus, toucheSon } from './focus.js'

/**
 * Le panneau de contenu. Les points d'interaction des bâtiments envoient
 * `yani:contenu` avec { piece, cle } ; on ouvre la vue qui correspond.
 */

const POLICES = {
    ui: "'Bricolage Grotesque', system-ui, sans-serif",
    serif: "'Fraunces', Georgia, serif",
    affiche: "'Bebas Neue', Impact, sans-serif",
    main: "'Caveat', cursive",
    pixel: "'Press Start 2P', monospace",
    machine: "'Special Elite', 'Courier New', monospace",
}

const THEMES = {
    biblio: { accent: '#d9a441', police: POLICES.serif },
    cine: { accent: '#ff5a6e', police: POLICES.affiche },
    disques: { accent: '#3fd0c9', police: POLICES.main },
    musee: { accent: '#d9a441', police: POLICES.serif },
    gym: { accent: '#ff8a3d', police: POLICES.affiche },
    ecrits: { accent: '#e0b98f', police: POLICES.machine },
    anime: { accent: '#ff6f91', police: POLICES.ui },
    bureau: { accent: '#8fd8c0', police: POLICES.ui },
    arcade: { accent: '#c77dff', police: POLICES.pixel },
    sport: { accent: '#e8604a', police: POLICES.affiche },
    cv: { accent: '#f2c14e', police: "'Fraunces', Georgia, serif" },
    peche: { accent: '#6fc3ff', police: POLICES.ui },
}

// les fichiers qui commencent par « 00- » sont des notes pour moi (mode d'emploi) : visibles en
// développement, jamais publiés
const ECRITS = Object.entries(import.meta.glob('./contenu/ecrits/*.md', { query: '?raw', import: 'default', eager: true }))
    .filter(([chemin]) => !(import.meta.env.PROD && chemin.split('/').pop().startsWith('00-')))
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([chemin, brut]) =>
    {
        const { meta, corps } = enTete(brut)
        return { id: chemin, titre: meta.titre || chemin.split('/').pop().replace('.md', ''), date: meta.date, type: meta.type, corps }
    })

// ------------------------------------------------------------------ petits outils

function h(tag, props = {}, ...enfants)
{
    const el = document.createElement(tag)
    for(const [k, v] of Object.entries(props))
    {
        if(v === undefined || v === null || v === false)
            continue
        if(k.startsWith('on') && typeof v === 'function')
            el.addEventListener(k.slice(2).toLowerCase(), v)
        else if(k === 'class')
            el.className = v
        else if(k === 'style' && typeof v === 'object')
            Object.assign(el.style, v)
        else if(k === 'html')
            el.innerHTML = v
        else
            el.setAttribute(k, v === true ? '' : String(v))
    }
    for(const c of enfants.flat())
    {
        if(c === null || c === undefined || c === false || c === '')
            continue
        el.append(c instanceof Node ? c : String(c))
    }
    return el
}

function etoiles(n, max = 5)
{
    // role="img" : sans lui, le nom donné à un simple span n'est pas lu ; les étoiles ne passent pas que par la couleur
    const note = Number.isInteger(n) ? String(n) : decimal(n, 1)
    const s = h('span', { class: 'etoiles', role: 'img', 'aria-label': t({ fr: `${note} sur ${max}`, en: `${note} out of ${max}` }) })
    for(let i = 1; i <= max; i++)
    {
        const plein = n >= i
        const demi = !plein && n >= i - 0.5
        s.append(h('span', { class: plein || demi ? '' : 'off' }, demi ? '⯪' : '★'))
    }
    return s
}

function image(src, alt, cls = '')
{
    if(!src)
        return h('span', { class: `vide ${cls}`, 'aria-hidden': 'true' }, alt.slice(0, 40))
    const i = h('img', { src, alt, loading: 'lazy', decoding: 'async', class: cls })
    i.addEventListener('error', () => i.replaceWith(h('span', { class: `vide ${cls}`, 'aria-hidden': 'true' }, alt.slice(0, 40))))
    return i
}

function enTete(brut)
{
    const m = brut.match(/^---\n([\s\S]*?)\n---\n?([\s\S]*)$/)
    const meta = {}
    if(!m)
        return { meta, corps: brut }
    for(const ligne of m[1].split('\n'))
    {
        const i = ligne.indexOf(':')
        if(i > 0)
            meta[ligne.slice(0, i).trim()] = ligne.slice(i + 1).trim()
    }
    return { meta, corps: m[2] }
}

/** markdown minimal : paragraphes, titres, *italique*, **gras**, `code` */
function md(src)
{
    const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    const enLigne = (s) => esc(s)
        .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
        .replace(/\*(.+?)\*/g, '<em>$1</em>')
        .replace(/`(.+?)`/g, '<code>$1</code>')
    return src.trim().split(/\n\s*\n/).map((b) =>
    {
        const m = b.match(/^(#{1,3})\s+(.*)/)
        if(m)
            return `<h${m[1].length + 1}>${enLigne(m[2])}</h${m[1].length + 1}>`
        return `<p>${enLigne(b).replace(/\n/g, '<br>')}</p>`
    }).join('')
}

/** petite courbe de progression */
function courbe(points, couleur)
{
    if(points.length < 2)
        return h('div')
    const W = 400
    const H = 110
    const vs = points.map((p) => p[1])
    const min = Math.min(...vs) * 0.92
    const max = Math.max(...vs) * 1.04
    const x = (i) => 14 + (i / (points.length - 1)) * (W - 28)
    const y = (v) => H - 22 - ((v - min) / (max - min || 1)) * (H - 40)
    const d = points.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p[1]).toFixed(1)}`).join(' ')
    // le lecteur d'écran lit la suite de valeurs, pas le dessin
    const resume = points.map((p) => `${p[0]} : ${p[1]}`).join(', ')
    const label = t({ fr: `Progression : ${resume}`, en: `Progress: ${resume.replaceAll(' : ', ': ')}` }).replaceAll('"', '&quot;')
    return h('div', { html: `<svg class="courbe" viewBox="0 0 ${W} ${H}" role="img" aria-label="${label}">
        <path d="${d}" fill="none" stroke="${couleur}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>
        ${points.map((p, i) => `<circle cx="${x(i)}" cy="${y(p[1])}" r="4" fill="${couleur}"/><text x="${x(i)}" y="${y(p[1]) - 9}" fill="#e8eef9" font-size="12" text-anchor="middle" font-weight="700">${p[1]}</text><text x="${x(i)}" y="${H - 4}" fill="#a9b6d3" font-size="11" text-anchor="middle">${p[0]}</text>`).join('')}
    </svg>` })
}

// ------------------------------------------------------------------ catalogue (liste classée + fiche)

function catalogue(o)
{
    const racine = h('div')
    const fiche = h('div')
    const recherche = h('input', { class: 'recherche', type: 'search', name: 'recherche', placeholder: t({ fr: 'Chercher un titre…', en: 'Search a title…' }), 'aria-label': t({ fr: 'Chercher un titre', en: 'Search a title' }) })
    const filtres = h('div', { class: 'filtres', role: 'group', 'aria-label': t(o.libelleGroupe) })
    const liste = h('ol', { class: `liste ${o.carre ? 'carre' : ''}` })
    const TOUT = t({ fr: 'Tout', en: 'All' })
    let groupe = o.groupe ?? TOUT
    let tri = o.tri ?? 'note'
    const groupes = [ TOUT, ...Array.from(new Set(o.items.map((i) => i.groupe))).sort() ]
    for(const g of groupes)
        filtres.append(h('button', { 'aria-pressed': String(g === groupe), onclick: () => { groupe = g; rendre() } }, mot(g)))
    const boutonTri = h('button', { class: 'bouton discret', style: { marginBottom: '0.8rem' }, onclick: () => { tri = tri === 'note' ? 'titre' : 'note'; rendre() } })

    const montrer = (it) =>
    {
        fiche.replaceChildren(h('div', { class: `fiche ${o.carre ? 'carre' : ''}` },
            image(it.img, it.titre),
            h('div', { class: 'pile' },
                h('div', {}, h('h3', {}, it.titre), h('div', { class: 'discret' }, mot(it.sous))),
                h('div', { class: 'ligne' }, etoiles(it.note), it.coeur ? h('span', { title: t({ fr: 'Coup de cœur', en: 'A favourite' }) }, '♥') : ''),
                it.extra ? h('div', { class: 'discret' }, it.extra) : '',
                it.texte ? h('p', {}, it.texte) : '',
                it.liens?.length ? h('div', { class: 'liens' }, ...it.liens.map((l) => h('a', { class: 'bouton', href: l.href, target: '_blank', rel: 'noopener' }, l.label))) : '',
            ),
        ))
        liste.querySelectorAll('li').forEach((li) =>
        {
            li.classList.toggle('choisi', li.dataset.cle === it.cle)
            li.querySelector('button')?.setAttribute('aria-current', String(li.dataset.cle === it.cle))
        })
        o.choisir?.(it)
    }

    const rendre = () =>
    {
        filtres.querySelectorAll('button').forEach((b, k) => b.setAttribute('aria-pressed', String(groupes[k] === groupe)))
        boutonTri.textContent = tri === 'note' ? t({ fr: 'Trié par note', en: 'Sorted by rating' }) : t({ fr: 'Trié par titre', en: 'Sorted by title' })
        const q = recherche.value.trim().toLowerCase()
        const items = o.items
            .filter((i) => groupe === TOUT || i.groupe === groupe)
            .filter((i) => !q || (i.titre + ' ' + i.sous).toLowerCase().includes(q))
            .sort((a, b) => tri === 'note' ? b.note - a.note || a.titre.localeCompare(b.titre) : a.titre.localeCompare(b.titre))
        // un vrai bouton par ligne : Entrée et Espace l'activent, le lecteur d'écran annonce un bouton
        liste.replaceChildren(...items.map((it, i) => h('li', { 'data-cle': it.cle },
            h('button', { type: 'button', class: 'ligne-liste', onclick: () => montrer(it) },
                h('span', { class: 'rang' }, tri === 'note' ? i + 1 : ''),
                image(it.img, ''),
                h('span', {}, h('span', { class: 't' }, it.titre), h('span', { class: 's' }, mot(it.sous))),
                etoiles(it.note),
            ),
        )))
        if(!items.length)
            liste.append(h('li', { style: { display: 'block' } }, h('span', { class: 'discret' }, t({ fr: 'Rien ne correspond à cette recherche.', en: 'Nothing matches this search.' }))))
    }
    recherche.addEventListener('input', rendre)
    rendre()
    const premier = o.items.find((i) => i.cle === o.focus) ?? [ ...o.items ].filter((i) => groupe === TOUT || i.groupe === groupe).sort((a, b) => b.note - a.note)[0]
    if(premier)
        montrer(premier)
    racine.append(fiche, o.intro ? h('p', { class: 'discret', style: { marginTop: 0 } }, o.intro) : '', recherche, filtres, boutonTri, liste)
    return racine
}

/** pictogrammes des machines de la salle (contenu/gym.ts, champ type), dessinés au trait */
const PICTOS = {
    banc: 'M3 7v4M6 5v8M18 5v8M21 7v4M6 9h12M5 17h14M8 17v4M16 17v4',
    squat: 'M3 5v4M6 3v8M18 3v8M21 5v4M6 7h12M8 11v10M16 11v10M5 21h14',
    souleve: 'M3 14v5M6 12v9M18 12v9M21 14v5M6 16.5h12M2 21h20',
    traction: 'M3 4h18M9 4v5M15 4v5M9 9l3 2 3-2M12 11v5M12 16l-2 5M12 16l2 5',
    presse: 'M4 21h16M6 18l9-9M13 7l4 4M6 18h5',
    poulie: 'M12 3a3 3 0 1 0 0 .01M12 6v11M9 17h6M9 17v3M15 17v3',
    halteres: 'M4 9v6M7 7v10M17 7v10M20 9v6M7 12h10',
    tapis: 'M3 18h15l3-4M5 18v3M17 18v3M16 14V6h3',
    velo: 'M6 16m-3.5 0a3.5 3.5 0 1 0 7 0a3.5 3.5 0 1 0-7 0M18 16m-3.5 0a3.5 3.5 0 1 0 7 0a3.5 3.5 0 1 0-7 0M6 16l4-7h5l3 7M10 9l2 7',
}

function picto(type)
{
    const d = PICTOS[type]
    if(!d)
        return h('span', { class: 'vide machine', 'aria-hidden': 'true' })
    return h('span', { class: 'vide machine', 'aria-hidden': 'true', html: `<svg viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${d}"/></svg>` })
}

// ------------------------------------------------------------------ données → éléments de catalogue

const itemsLivres = livres.map((l, i) => ({
    cle: `l${i}`, titre: langue === 'en' && l.titreEn ? l.titreEn : l.titre, sous: `${l.auteur}${l.annee ? ', ' + l.annee : ''}`, note: l.note, groupe: l.genre,
    img: l.couverture ?? cover('livre', l.titre, l.auteur)?.img, coeur: l.coupDeCoeur, texte: l.avis, extra: l.lu ? t({ fr: `Lu ${l.lu}`, en: `Read ${l.lu}` }) : '',
    liens: l.lien ? [ { label: t({ fr: 'Voir le livre', en: 'See the book' }), href: l.lien } ] : undefined,
}))

const itemsFilms = films.map((f, i) => ({
    cle: `f${i}`, titre: langue === 'en' && f.titreEn ? f.titreEn : f.titre, sous: `${f.realisateur}, ${f.annee}`, note: f.note, groupe: f.genre,
    img: f.affiche ?? cover('film', f.titre, String(f.annee))?.img, coeur: f.coupDeCoeur, texte: f.avis, extra: f.vu ? t({ fr: `Vu ${f.vu}`, en: `Seen ${f.vu}` }) : '', film: f,
}))

const itemsAlbums = albums.map((a, i) =>
{
    const c = cover('album', a.artiste, a.titre)
    return {
        cle: `a${i}`, titre: a.titre, sous: `${a.artiste}${a.annee ? ', ' + a.annee : ''}`, note: a.note, groupe: a.genre,
        img: a.pochette ?? c?.img, coeur: a.coupDeCoeur, texte: a.avis, extrait: a.extrait ?? c?.preview,
        liens: (a.lien ?? c?.link) ? [ { label: t({ fr: 'Écouter', en: 'Listen' }), href: a.lien ?? c.link } ] : undefined,
    }
})

const itemsOeuvres = oeuvres.map((o, i) => ({
    cle: `o${i}`, titre: o.titre, sous: `${o.type === 'anime' ? 'Anime' : 'Manga'}${o.annee ? ', ' + o.annee : ''} · ${mot(o.statut)}`,
    note: o.note, groupe: o.type === 'anime' ? 'Anime' : 'Manga', tier: o.tier,
    img: o.image ?? cover(o.type, o.recherche ?? o.titre)?.img, texte: o.avis, extra: `Tier ${o.tier}`,
}))

// ------------------------------------------------------------------ le panneau

export class Panneau
{
    constructor()
    {
        this.game = Game.getInstance()
        this.ouvert = false
        this.audio = null
        this.enLecture = null

        this.el = h('aside', { id: 'yani-panneau', role: 'dialog', 'aria-modal': 'true', 'aria-hidden': 'true' })
        this.el.inert = true
        document.body.append(this.el)

        window.addEventListener('yani:contenu', (e) => this.ouvrir(e.detail.piece, e.detail.cle))

        // le menu ou une modale (la carte) s'ouvre par-dessus : le panneau se ferme et leur laisse
        // les commandes ; sinon, en se fermant, il remettait le jeu en route sous la carte
        this.game.menu.events.on('open', () => this.fermer({ laisserCommandes: true }))
        this.game.modals.events.on('open', () => this.fermer({ laisserCommandes: true }))
        window.addEventListener('keydown', (e) =>
        {
            if(this.ouvert && e.key === 'Escape')
            {
                e.preventDefault()
                this.fermer()
            }
        })
        // on ne conduit pas pendant la lecture : les appuis restent dans le panneau.
        // Les relâchements, eux, doivent arriver au jeu : sinon la touche E qui a ouvert le panneau
        // reste « enfoncée » pour le clavier du jeu, et E ne rouvre plus rien après la fermeture.
        for(const type of [ 'keydown' ])
        {
            this.el.addEventListener(type, (e) =>
            {
                e.stopPropagation()
                toucheSon(e)
                garderFocus(this.el, e)
                if(type === 'keydown' && e.key === 'Escape')
                {
                    e.preventDefault()
                    this.fermer()
                }
            })
        }
        this.el.addEventListener('pointerdown', (e) => e.stopPropagation())
        this.el.addEventListener('wheel', (e) => e.stopPropagation(), { passive: true })
    }

    afficher({ piece, titre, sous, exemple, corps, large })
    {
        const theme = THEMES[piece] ?? THEMES.bureau
        this.el.style.setProperty('--accent', theme.accent)
        this.el.style.setProperty('--police-titre', theme.police)
        this.el.classList.toggle('large', !!large)
        const fermer = h('button', { class: 'fermer', 'aria-label': t({ fr: 'Fermer', en: 'Close' }), onclick: () => this.fermer() }, '✕')
        this.el.replaceChildren(
            h('div', { class: 'tete' },
                h('h2', {}, titre),
                sous ? h('p', {}, sous) : '',
                exemple ? h('span', { class: 'exemple' }, t({ fr: 'Contenu d\'exemple', en: 'Sample content' })) : '',
                fermer,
            ),
            h('div', { class: 'corps' }, corps),
        )
        this.el.setAttribute('aria-label', titre)
        this.el.setAttribute('aria-hidden', 'false')
        this.el.inert = false
        this.el.querySelector('.corps').scrollTop = 0

        if(!this.ouvert)
        {
            this.ouvert = true
            this.dernierFocus = document.activeElement
            // comme la carte d'aide : on garde les commandes d'avant pour les rendre à la fermeture
            this.filtresAvant = [ ...this.game.inputs.filters ]
            this.game.inputs.filters.clear()
            this.game.inputs.filters.add('panneau')
        }
        requestAnimationFrame(() =>
        {
            this.el.classList.add('ouvert')
            fermer.focus({ preventScroll: true })
        })
    }

    /** laisserCommandes : le menu ou la carte vient de prendre les commandes, on n'y touche pas */
    fermer({ laisserCommandes = false } = {})
    {
        if(!this.ouvert)
            return
        this.ouvert = false
        this.el.classList.remove('ouvert')
        this.el.setAttribute('aria-hidden', 'true')
        const focusDedans = this.el.contains(document.activeElement)
        this.el.inert = true
        this.audio?.pause()
        if(!laisserCommandes)
        {
            this.game.inputs.filters.clear()
            const avant = this.filtresAvant?.filter((f) => f !== 'panneau') ?? []
            for(const filtre of (avant.length ? avant : [ 'wandering' ]))
                this.game.inputs.filters.add(filtre)
            if(focusDedans || document.activeElement === document.body)
                rendreFocus(this.dernierFocus)
        }
        window.dispatchEvent(new CustomEvent('yani:panneau-ferme'))
    }

    ouvrir(piece, cle)
    {
        if(piece.startsWith('projet-'))
        {
            this.projet(piece.slice(7))
            this.game.achievements.setProgress('contenu', piece)
            return
        }
        const vue = this.vues()[`${piece}/${cle}`]
        if(vue)
        {
            vue()
            this.game.achievements.setProgress('contenu', `${piece}/${cle}`)
        }
    }

    vues()
    {
        return {
            'biblio/classement': () => this.afficher({
                piece: 'biblio', titre: t({ fr: 'Bibliothèque', en: 'Library' }), sous: t({ fr: 'Tout ce que j\'ai lu, du mieux noté au moins bien.', en: 'Everything I have read, from best rated to worst.' }), exemple: EX_LIVRES, large: true,
                corps: catalogue({ items: itemsLivres, libelleGroupe: 'Genre', intro: t({ fr: `${livres.length} livres. Clique un titre pour voir ma note et ce que j'en ai pensé.`, en: `${livres.length} books. Click a title to see my rating and what I thought of it.` }) }),
            }),
            'biblio/etageres': () => this.etageres(),
            'cine/films': () => this.programmation(),
            'disques/bacs': () => this.bac(),
            'disques/platine': () => this.enLecture ? this.album(this.enLecture) : this.bac(),
            'musee/dessins': () => this.galerie(),
            'gym/machines': () => this.machines(),
            'gym/records': () => this.records(),
            'ecrits/textes': () => this.textes(),
            'anime/tierlist': () => this.tierList(),
            'anime/mangas': () => this.afficher({
                piece: 'anime', titre: 'Manga', sous: t({ fr: 'Classés par note.', en: 'Sorted by rating.' }), exemple: EX_ANIME, large: true,
                corps: catalogue({ items: itemsOeuvres, libelleGroupe: 'Type', groupe: 'Manga' }),
            }),
            'bureau/statut': () => this.statut(),
            'arcade/jeux': () => this.jeux(),
            'sport/course': () => this.sport('course'),
            'sport/velo': () => this.sport('velo'),
            'sport/natation': () => this.sport('natation'),
            'cv/cv': () => this.cv(),
        }
    }

    // -------------------------------------------------------------- mon CV, mes projets, la pêche

    cv()
    {
        const autre = langue === 'fr' ? 'en' : 'fr'
        const corps = h('div', { class: 'pile' },
            h('div', { class: 'liens' },
                h('a', { class: 'bouton', href: `yani/cv/cv-yani-mohellebi-${langue}.pdf`, target: '_blank', rel: 'noopener' }, t({ fr: 'Ouvrir le PDF', en: 'Open the PDF' })),
                h('a', { class: 'bouton discret', href: `yani/cv/cv-yani-mohellebi-${autre}.pdf`, target: '_blank', rel: 'noopener', hreflang: autre }, t({ fr: 'English version', en: 'Version française' })),
                h('a', { class: 'bouton discret', href: 'https://www.yanimohellebi.tech', target: '_blank', rel: 'noopener' }, t({ fr: 'Mon portfolio pro', en: 'My professional portfolio' })),
            ),
            h('a', { class: 'feuille-cv', href: `yani/cv/cv-${langue}.webp`, target: '_blank', rel: 'noopener', title: t({ fr: 'Voir en grand', en: 'View full size' }) },
                h('img', { src: `yani/cv/cv-${langue}.webp`, alt: t({ fr: 'Mon CV, une page', en: 'My CV, one page' }), width: 1191, height: 1684, decoding: 'async' })),
        )
        this.afficher({
            piece: 'cv', large: true, corps,
            titre: t({ fr: 'Mon CV', en: 'My CV' }),
            sous: t({ fr: 'Ingénieur IA : agents LLM, RAG, évaluation. Disponible en septembre 2027.', en: 'AI Engineer: LLM agents, RAG, evaluation. Available September 2027.' }),
        })
    }

    carteProjet(p)
    {
        const x = p[langue]
        const liens = []
        if(p.demo)
            liens.push(h('a', { class: 'bouton', href: p.demo, target: '_blank', rel: 'noopener' }, p.demoLabel ? t(p.demoLabel) : t({ fr: 'Essayer la démo', en: 'Try the demo' })))
        for(const d of p.depots)
            liens.push(h('a', { class: 'bouton discret', href: d.url, target: '_blank', rel: 'noopener' }, p.depots.length > 1 ? `GitHub : ${d.label}` : 'GitHub'))
        liens.push(h('a', { class: 'bouton discret', href: p.fiche, target: '_blank', rel: 'noopener' }, t({ fr: 'La fiche complète', en: 'Full write-up' })))
        return h('div', { class: 'pile projet' },
            h('img', { class: p.figure ? 'projet-image figure' : 'projet-image', src: p.image, alt: x.titre, decoding: 'async', style: { aspectRatio: String(p.ratio) } }),
            h('p', {}, x.resume),
            x.stack?.length ? h('div', { class: 'puces' }, ...x.stack.slice(0, 9).map((m) => h('span', {}, m))) : '',
            h('div', { class: 'liens' }, ...liens),
        )
    }

    projet(id)
    {
        const p = projets.find((q) => q.id === id)
        if(!p)
            return
        const corps = this.carteProjet(p)
        corps.append(h('p', { class: 'discret note' }, t({
            fr: 'Mes autres projets sont dans l\'étang, après l\'arche. Il faut les pêcher.',
            en: 'My other projects are in the pond past the arch. You\'ll have to fish them out.',
        })))
        this.afficher({ piece: 'cv', titre: p[langue].titre, sous: p[langue].sous, corps })
    }

    /** une prise : la fiche du projet, avec où on en est de la collection */
    prise(p, { nouveau, nombre, relancer, collection })
    {
        const corps = this.carteProjet(p)
        const total = projets.length
        corps.prepend(h('div', { class: 'ligne prise' },
            h('span', { class: 'badge' }, nouveau ? t({ fr: 'Nouvelle prise', en: 'New catch' }) : t({ fr: 'Déjà pêché', en: 'Caught before' })),
            p.vedette ? h('span', { class: 'badge or' }, t({ fr: 'Projet phare', en: 'Featured project' })) : '',
            h('span', { class: 'discret' }, t({ fr: `${nombre} projet${nombre > 1 ? 's' : ''} sur ${total}`, en: `${nombre} of ${total} projects` })),
        ))
        corps.append(h('div', { class: 'liens' },
            h('button', { class: 'bouton', onclick: () => { this.fermer(); relancer() } }, t({ fr: 'Relancer', en: 'Cast again' })),
            h('button', { class: 'bouton discret', onclick: () => collection() }, t({ fr: 'Ma collection', en: 'My collection' })),
        ))
        this.afficher({ piece: 'peche', titre: p[langue].titre, sous: p[langue].sous, corps })
    }

    collection(pris, ouvrir)
    {
        const grille = h('div', { class: 'grille collection' }, ...projets.map((p) => pris.has(p.id)
            ? h('button', { title: p[langue].titre, onclick: () => ouvrir(p) }, h('img', { src: p.image, alt: '', loading: 'lazy' }), h('span', {}, p[langue].titre))
            : h('div', { class: 'inconnu', 'aria-label': t({ fr: 'Pas encore pêché', en: 'Not caught yet' }) }, h('b', {}, '?'), h('span', {}, t({ fr: 'Pas encore pêché', en: 'Not caught yet' })))))
        this.afficher({
            piece: 'peche', large: true,
            titre: t({ fr: 'Ma collection', en: 'My collection' }),
            sous: t({ fr: `${pris.size} projet${pris.size > 1 ? 's' : ''} pêché${pris.size > 1 ? 's' : ''} sur ${projets.length}. Ils viennent tous de mon portfolio pro.`, en: `${pris.size} of ${projets.length} projects caught. They all come from my professional portfolio.` }),
            corps: grille,
        })
    }

    // -------------------------------------------------------------- bibliothèque

    etageres()
    {
        const corps = h('div')
        const parGenre = new Map()
        for(const it of itemsLivres)
        {
            if(!parGenre.has(it.groupe))
                parGenre.set(it.groupe, [])
            parGenre.get(it.groupe).push(it)
        }
        for(const [ genre, items ] of [ ...parGenre ].sort((a, b) => b[1].length - a[1].length))
        {
            corps.append(h('div', { class: 'sous-titre' }, `${mot(genre)} (${items.length})`))
            corps.append(h('div', { class: 'grille' }, ...items.sort((a, b) => b.note - a.note).map((it) =>
                h('button', { title: `${it.titre}, ${it.sous}`, onclick: () => this.afficher({
                    piece: 'biblio', titre: t({ fr: 'Bibliothèque', en: 'Library' }), exemple: EX_LIVRES, large: true,
                    corps: catalogue({ items: itemsLivres, libelleGroupe: 'Genre', focus: it.cle, groupe: genre }),
                }) }, image(it.img, it.titre), h('span', {}, it.titre)))))
        }
        this.afficher({ piece: 'biblio', titre: t({ fr: 'Les étagères', en: 'The shelves' }), sous: t({ fr: 'Rangées par genre.', en: 'Sorted by genre.' }), exemple: EX_LIVRES, large: true, corps })
    }

    // -------------------------------------------------------------- cinéma

    programmation()
    {
        const corps = h('div')
        const auHasard = h('button', { class: 'bouton discret', style: { marginBottom: '1rem' }, onclick: () =>
        {
            const it = itemsFilms[Math.floor(Math.random() * itemsFilms.length)]
            corps.replaceChildren(auHasard, catalogue({ items: itemsFilms, libelleGroupe: 'Genre', focus: it.cle, choisir: (x) => afficherFilm(x.film), intro: t({ fr: 'Choisir un film le met sur l\'écran.', en: 'Picking a film puts it on the screen.' }) }))
        } }, t({ fr: 'Un film au hasard', en: 'A random film' }))
        corps.append(auHasard, catalogue({ items: itemsFilms, libelleGroupe: 'Genre', choisir: (x) => afficherFilm(x.film), intro: t({ fr: 'Choisir un film le met sur l\'écran.', en: 'Picking a film puts it on the screen.' }) }))
        this.afficher({ piece: 'cine', titre: t({ fr: 'Programmation', en: 'Now showing' }), sous: t({ fr: `${films.length} films vus et notés.`, en: `${films.length} films seen and rated.` }), exemple: EX_FILMS, large: true, corps })
    }

    // -------------------------------------------------------------- disquaire

    bac()
    {
        const grille = h('div', { class: 'grille' }, ...[ ...itemsAlbums ].sort((a, b) => b.note - a.note).map((a) =>
            h('button', { title: `${a.titre}, ${a.sous}`, onclick: () => this.jouer(a) }, image(a.img, a.titre), h('span', {}, h('b', {}, a.titre), h('br'), a.sous))))
        const corps = h('div', { class: 'pile' },
            playlist.lien ? h('a', { class: 'bouton', href: playlist.lien, target: '_blank', rel: 'noopener' }, playlist.nom) : '',
            grille,
        )
        this.afficher({ piece: 'disques', titre: t({ fr: 'Le bac à disques', en: 'The record crate' }), sous: t({ fr: 'Choisis un album : il part sur la platine. Les mieux notés sont devant.', en: 'Pick an album and it goes on the turntable. The best rated are at the front.' }), exemple: EX_MUSIQUE, large: true, corps })
    }

    jouer(a)
    {
        this.enLecture = a
        this.audio?.pause()
        this.audio = null
        if(a.extrait)
        {
            this.audio = new Audio(a.extrait)
            this.audio.volume = 0.6
            // le bouton du son du jeu coupe aussi l'extrait
            this.audio.muted = !!this.game.audio?.mute?.active
            if(!this.suitMuet)
            {
                this.suitMuet = true
                this.game.audio?.events?.on('muteChange', (muet) =>
                {
                    if(this.audio)
                        this.audio.muted = muet
                })
            }
            this.audio.play().catch(() => {})
        }
        this.album(a)
    }

    album(a)
    {
        // un seul bouton pour l'extrait : écouter, arrêter ; l'état se lit aussi au lecteur d'écran
        const audio = this.enLecture === a ? this.audio : null
        const statut = h('div', { class: 'discret', role: 'status' })
        const bascule = a.extrait ? h('button', { type: 'button', class: 'bouton discret' }) : ''
        const maj = () =>
        {
            const joue = !!(this.audio && this.enLecture === a && !this.audio.paused)
            statut.textContent = !a.extrait
                ? t({ fr: 'Pas d\'extrait pour cet album.', en: 'No preview for this album.' })
                : joue ? t({ fr: 'Extrait de 30 secondes en cours.', en: 'Playing a 30-second preview.' }) : t({ fr: 'Extrait de 30 secondes à l\'arrêt.', en: '30-second preview, stopped.' })
            if(bascule)
            {
                bascule.textContent = joue ? t({ fr: 'Arrêter l\'extrait', en: 'Stop the preview' }) : t({ fr: 'Écouter l\'extrait', en: 'Play the preview' })
                bascule.setAttribute('aria-pressed', String(joue))
            }
        }
        if(bascule)
        {
            bascule.addEventListener('click', () =>
            {
                if(this.audio && this.enLecture === a && !this.audio.paused)
                    this.audio.pause()
                else if(this.audio && this.enLecture === a)
                    this.audio.play().catch(() => {})
                else
                    return this.jouer(a)
                maj()
            })
        }
        audio?.addEventListener('play', maj)
        audio?.addEventListener('pause', maj)
        audio?.addEventListener('ended', maj)
        maj()
        const corps = h('div', { class: 'pile' },
            h('div', { class: 'fiche carre' }, image(a.img, a.titre), h('div', { class: 'pile' }, h('h3', {}, a.titre), h('div', { class: 'discret' }, `${a.sous} · ${mot(a.groupe)}`), etoiles(a.note), a.texte ? h('p', {}, a.texte) : '')),
            statut,
            h('div', { class: 'liens' },
                bascule,
                ...(a.liens ?? []).map((l) => h('a', { class: 'bouton', href: l.href, target: '_blank', rel: 'noopener' }, l.label)),
                h('button', { class: 'bouton discret', onclick: () => this.bac() }, t({ fr: 'Retour au bac', en: 'Back to the crate' })),
            ),
        )
        this.afficher({ piece: 'disques', titre: a.titre, sous: a.sous, exemple: EX_MUSIQUE, corps })
    }

    // -------------------------------------------------------------- musée

    galerie()
    {
        const sous = t({ fr: 'Mes dessins, du plus récent au plus ancien.', en: 'My drawings, newest first.' })
        if(!dessins.length)
        {
            // salle encore vide : on montre les cadres tels qu'ils sont, sans rien inventer
            const cadres = this.game.world?.batiments?.items.get('musee')?.images?.length || 8
            const formes = [ 'portrait', 'paysage', 'portrait', 'carre' ]
            const corps = h('div', { class: 'absence' },
                h('div', { class: 'cadres-vides', 'aria-hidden': 'true' }, ...Array.from({ length: cadres }, (_, i) => h('span', { class: `cadre-vide ${formes[i % formes.length]}` }))),
                h('p', {}, t({ fr: 'Les cadres de cette salle attendent encore mes dessins.', en: 'The frames in this room are still waiting for my drawings.' })),
            )
            this.afficher({ piece: 'musee', titre: t({ fr: 'Le musée', en: 'The museum' }), sous, large: true, corps })
            return
        }
        const grille = h('div', { class: 'grille' }, ...dessins.map((d, i) =>
            h('button', { type: 'button', onclick: () => this.dessin(i) }, image(d.image, t(d.titre)), h('span', {}, t(d.titre)))))
        this.afficher({ piece: 'musee', titre: t({ fr: 'Le musée', en: 'The museum' }), sous, large: true, corps: grille })
    }

    dessin(i)
    {
        const d = dessins[i]
        const ratio = d.format === 'paysage' ? '4 / 3' : d.format === 'carre' ? '1' : '3 / 4'
        const corps = h('div', { class: 'pile' },
            h('img', { class: 'toile', src: d.image, alt: t(d.titre), style: { aspectRatio: ratio, objectFit: 'contain' } }),
            h('div', { class: 'discret' }, [ t(d.technique), d.date ].filter(Boolean).join(', ')),
            d.texte ? h('p', {}, t(d.texte)) : '',
            h('div', { class: 'liens' },
                dessins.length > 1 ? h('button', { class: 'bouton discret', onclick: () => this.dessin((i + dessins.length - 1) % dessins.length) }, t({ fr: 'Précédent', en: 'Previous' })) : '',
                dessins.length > 1 ? h('button', { class: 'bouton discret', onclick: () => this.dessin((i + 1) % dessins.length) }, t({ fr: 'Suivant', en: 'Next' })) : '',
                h('button', { class: 'bouton discret', onclick: () => this.galerie() }, t({ fr: 'Toute la salle', en: 'The whole room' })),
            ),
        )
        this.afficher({ piece: 'musee', titre: t(d.titre), large: true, corps })
    }

    // -------------------------------------------------------------- salle de sport

    machines()
    {
        const liste = h('ol', { class: 'liste carre' }, ...machines.map((m) => h('li', {},
            h('button', { type: 'button', class: 'ligne-liste', onclick: () => this.machine(m) },
                h('span', { class: 'rang', 'aria-label': m.favori ? t({ fr: 'Favori', en: 'Favourite' }) : null }, m.favori ? '★' : ''),
                picto(m.type),
                h('span', {}, h('span', { class: 't' }, mot(m.nom)), h('span', { class: 's' }, mot(m.note) ?? '')),
                h('b', {}, m.pr ? `${m.pr.kg} kg × ${m.pr.reps}` : ''),
            ),
        )))
        const corps = h('div', { class: 'pile' },
            h('div', { class: 'colonnes' },
                h('div', { class: 'case' }, h('small', {}, t({ fr: 'Programme', en: 'Programme' })), h('b', {}, salle.programme)),
                h('div', { class: 'case' }, h('small', {}, t({ fr: 'Séances par semaine', en: 'Sessions per week' })), h('b', {}, salle.seancesParSemaine)),
            ),
            liste,
        )
        this.afficher({ piece: 'gym', titre: t({ fr: 'Les machines', en: 'The machines' }), sous: t({ fr: `${salle.nom}, depuis ${salle.depuis}.`, en: `${mot(salle.nom)}, since ${salle.depuis}.` }), exemple: EX_GYM, corps })
    }

    machine(m)
    {
        const corps = h('div', { class: 'pile' },
            m.pr ? h('div', { class: 'ligne', style: { alignItems: 'baseline' } }, h('span', { class: 'gros-chiffre' }, `${m.pr.kg} kg`), h('span', { class: 'discret' }, `× ${m.pr.reps} ${t({ fr: 'rép.', en: 'reps' })}${m.pr.date ? `, ${m.pr.date}` : ''}`)) : '',
            m.historique?.length ? h('div', { class: 'discret' }, t({ fr: 'Progression', en: 'Progress' })) : '',
            m.historique?.length ? courbe(m.historique, THEMES.gym.accent) : '',
            m.note ? h('p', {}, mot(m.note)) : '',
            h('button', { class: 'bouton discret', onclick: () => this.machines() }, t({ fr: 'Toutes les machines', en: 'All the machines' })),
        )
        this.afficher({ piece: 'gym', titre: mot(m.nom), sous: mot(salle.nom), exemple: EX_GYM, corps })
    }

    records()
    {
        const tableau = (records) => h('table', {}, ...records.map((r) => h('tr', {}, h('td', {}, mot(r.epreuve)), h('td', {}, r.temps))))
        const corps = h('div', { class: 'pile' },
            h('table', {}, ...machines.filter((m) => m.pr).map((m) => h('tr', {}, h('td', {}, mot(m.nom)), h('td', {}, `${m.pr.kg} kg × ${m.pr.reps}`)))),
            h('div', { class: 'sous-titre' }, t({ fr: `Course, ${course.parSemaine} par semaine`, en: `Running, ${mot(course.parSemaine)} a week` })), tableau(course.records), h('p', { class: 'discret' }, mot(course.note)),
            h('div', { class: 'sous-titre' }, t({ fr: `Vélo, ${velo.parSemaine}`, en: `Cycling, ${mot(velo.parSemaine)} a week` })), tableau(velo.records), h('p', { class: 'discret' }, mot(velo.note)),
            h('div', { class: 'sous-titre' }, t({ fr: `Natation, ${natation.parSemaine}`, en: `Swimming, ${mot(natation.parSemaine)} a week` })), tableau(natation.records), h('p', { class: 'discret' }, mot(natation.note)),
            h('div', { class: 'sous-titre' }, t({ fr: 'Mes habitudes', en: 'My habits' })),
            h('ul', {}, ...salle.preferences.map((p) => h('li', {}, mot(p)))),
            salle.appli?.lien ? h('a', { class: 'bouton', href: salle.appli.lien, target: '_blank', rel: 'noopener' }, t({ fr: `Mon appli de suivi : ${salle.appli.nom}`, en: `My tracking app: ${salle.appli.nom}` })) : '',
        )
        this.afficher({ piece: 'gym', titre: t({ fr: 'Tableau des records', en: 'Records board' }), sous: mot(salle.nom), exemple: EX_GYM || EX_SPORT, corps })
    }

    // -------------------------------------------------------------- piste, vélo, piscine

    sport(quoi)
    {
        const donnees = { course, velo, natation }[quoi]
        const titres = { course: t({ fr: 'La course', en: 'Running' }), velo: t({ fr: 'Le vélo', en: 'Cycling' }), natation: t({ fr: 'La natation', en: 'Swimming' }) }
        const corps = h('div', { class: 'pile' },
            h('div', { class: 'case' }, h('small', {}, t({ fr: 'Rythme', en: 'How often' })), h('b', {}, t({ fr: `${donnees.parSemaine} par semaine`, en: `${mot(donnees.parSemaine)} a week` }))),
            h('table', {}, ...donnees.records.map((r) => h('tr', {}, h('td', {}, mot(r.epreuve)), h('td', {}, r.temps)))),
            donnees.note ? h('p', { class: 'discret' }, mot(donnees.note)) : '',
        )
        if(quoi === 'course')
        {
            const meilleur = Number(localStorage.getItem('yaniMeilleurTour'))
            corps.append(
                h('div', { class: 'sous-titre' }, t({ fr: 'Le tour de piste', en: 'The track lap' })),
                h('p', {}, t({ fr: `Passe la ligne d'arrivée, fais le tour dans le sens inverse des aiguilles d'une montre et repasse-la : le chrono part tout seul. En voiture, mon temps à battre est de ${course.tourDePiste} secondes.`, en: `Cross the finish line, go round anticlockwise and cross it again: the timer starts on its own. By car, my time to beat is ${course.tourDePiste} seconds.` })),
                meilleur ? h('div', { class: 'case' }, h('small', {}, t({ fr: 'Ton meilleur tour', en: 'Your best lap' })), h('b', {}, `${decimal(meilleur)} s`)) : '',
            )
        }
        if(profil.liens.strava)
            corps.append(h('a', { class: 'bouton', href: profil.liens.strava, target: '_blank', rel: 'noopener' }, t({ fr: 'Mon Strava', en: 'My Strava' })))
        this.afficher({ piece: 'sport', titre: titres[quoi], exemple: EX_SPORT, corps })
    }

    // -------------------------------------------------------------- écrits

    textes()
    {
        const date = (d) => d && !Number.isNaN(new Date(d).getTime()) ? new Date(d).toLocaleDateString(langue === 'en' ? 'en-GB' : 'fr-FR', { day: 'numeric', month: 'long', year: 'numeric' }) : ''
        const corps = ECRITS.length
            ? h('ol', { class: 'liste carre' }, ...ECRITS.map((e) => h('li', {},
                h('button', { type: 'button', class: 'ligne-liste', onclick: () => this.texte(e) },
                    h('span', { class: 'rang' }, ''),
                    h('span', { class: 'vide', 'aria-hidden': 'true' }, '✎'),
                    h('span', {}, h('span', { class: 't' }, e.titre), h('span', { class: 's' }, [ e.type, date(e.date) ].filter(Boolean).join(', '))),
                    h('span', { class: 'discret' }, t({ fr: 'Lire', en: 'Read' })),
                ))))
            : h('div', { class: 'absence' },
                h('span', { class: 'absence-signe', 'aria-hidden': 'true' }, '✎'),
                h('p', {}, t({ fr: 'Les pages de cette salle sont encore blanches.', en: 'The pages in this room are still blank.' })),
            )
        const n = ECRITS.length
        this.afficher({ piece: 'ecrits', titre: t({ fr: 'Mes textes', en: 'My writing' }), sous: n ? t({ fr: `${n} texte${n > 1 ? 's' : ''}.`, en: `${n} piece${n > 1 ? 's' : ''}, in French.` }) : '', corps })
    }

    texte(e)
    {
        const corps = h('div', { class: 'pile' },
            h('div', { class: 'discret' }, [ e.type, e.date && !Number.isNaN(new Date(e.date).getTime()) ? new Date(e.date).toLocaleDateString(langue === 'en' ? 'en-GB' : 'fr-FR', { day: 'numeric', month: 'long', year: 'numeric' }) : '' ].filter(Boolean).join(', ')),
            h('div', { class: 'lecture', lang: 'fr', html: md(e.corps) }),
            h('button', { class: 'bouton discret', onclick: () => this.textes() }, t({ fr: 'Tous les textes', en: 'All the writing' })),
        )
        this.afficher({ piece: 'ecrits', titre: e.titre, large: true, corps })
    }

    // -------------------------------------------------------------- anime

    tierList()
    {
        const couleurs = { S: '#ff6f91', A: '#ffb547', B: '#8fd8c0', C: '#8fb8ff' }
        const corps = h('div')
        for(const rang of [ 'S', 'A', 'B', 'C' ])
        {
            const cases = h('div', { class: 'cases' })
            for(const it of itemsOeuvres.filter((o) => o.tier === rang).sort((a, b) => b.note - a.note))
                cases.append(h('button', { title: it.titre, onclick: () => this.afficher({
                    piece: 'anime', titre: 'Anime & manga', sous: t({ fr: 'Classés par note.', en: 'Sorted by rating.' }), exemple: EX_ANIME, large: true,
                    corps: catalogue({ items: itemsOeuvres, libelleGroupe: 'Type', focus: it.cle }),
                }) }, it.img ? image(it.img, it.titre) : it.titre))
            corps.append(h('div', { class: 'tier' }, h('div', { class: 'lettre', style: { background: couleurs[rang] } }, rang), cases))
        }
        corps.append(h('p', { class: 'discret' }, t({ fr: 'Clique une case pour la fiche complète.', en: 'Click a tile for the full entry.' })))
        this.afficher({ piece: 'anime', titre: 'Tier list', sous: t({ fr: 'Anime et manga mélangés.', en: 'Anime and manga together.' }), exemple: EX_ANIME, large: true, corps })
    }

    // -------------------------------------------------------------- bureau

    statut()
    {
        const corps = h('div', { class: 'pile' }, h('p', { class: 'discret', role: 'status' }, t({ fr: 'Chargement…', en: 'Loading…' })))
        const liens = () => h('div', { class: 'liens' },
            profil.liens.github ? h('a', { class: 'bouton', href: profil.liens.github, target: '_blank', rel: 'noopener' }, t({ fr: 'Mon GitHub', en: 'My GitHub' })) : '',
            profil.liens.portfolioPro ? h('a', { class: 'bouton discret', href: profil.liens.portfolioPro, target: '_blank', rel: 'noopener' }, t({ fr: 'Mon portfolio pro', en: 'My professional portfolio' })) : '',
        )
        loadStatus().then((l) =>
        {
            const m = l.s.maintenant ?? {}
            const depuis = l.s.depuis ? ago(new Date(l.s.depuis)) : ''
            // seules les cases remplies dans statut.json s'affichent
            const cases = [ [ t({ fr: 'J\'apprends', en: 'Learning' }), m.apprend ], [ t({ fr: 'Je lis', en: 'Reading' }), m.lit ], [ t({ fr: 'J\'écoute', en: 'Listening to' }), m.ecoute ], [ t({ fr: 'Je regarde', en: 'Watching' }), m.regarde ] ]
                .map(([ k, v ]) => [ k, texte(v) ])
                .filter(([ , v ]) => v)
            corps.replaceChildren(
                l.view
                    ? h('div', { class: 'case' }, h('b', { style: { color: l.view.couleur } }, `${l.view.icone} ${l.view.titre}`), texte(l.s.detail) ? h('small', {}, texte(l.s.detail)) : '', depuis ? h('div', { class: 'discret', style: { marginTop: '0.3rem', fontSize: '0.85rem' } }, t({ fr: `Mis à jour ${depuis}`, en: `Updated ${depuis}` })) : '')
                    : h('p', { class: 'discret' }, t({ fr: 'Le statut n\'est pas joignable pour l\'instant.', en: 'The status can\'t be reached right now.' })),
                l.github ? h('div', { class: 'case' }, h('b', {}, l.github.repo), h('small', {}, t({ fr: `Dernier commit public ${ago(l.github.when)}`, en: `Last public commit ${ago(l.github.when)}` })), l.github.msg ? h('div', { class: 'discret', style: { marginTop: '0.3rem' } }, t({ fr: `« ${l.github.msg} »`, en: `"${l.github.msg}"` })) : '') : '',
                cases.length ? h('div', { class: 'colonnes' }, ...cases.map(([ k, v ]) => h('div', { class: 'case' }, h('small', {}, k), h('div', { style: { fontWeight: 700, marginTop: '0.2rem' } }, v)))) : '',
                liens(),
                h('p', { class: 'discret', style: { fontSize: '0.85rem' } }, t({ fr: 'Quand je pousse du code sur GitHub, l\'écran passe tout seul à « en train de coder » pendant 45 minutes.', en: 'When I push code to GitHub, the screen switches to "coding" on its own for 45 minutes.' })),
            )
        }).catch(() =>
        {
            corps.replaceChildren(h('p', { class: 'discret' }, t({ fr: 'Le statut n\'est pas joignable pour l\'instant.', en: 'The status can\'t be reached right now.' })), liens())
        })
        this.afficher({ piece: 'bureau', titre: t({ fr: 'Bureau', en: 'Office' }), sous: t({ fr: 'Ce que je fais en ce moment.', en: 'What I am doing right now.' }), corps })
    }

    // -------------------------------------------------------------- arcade

    jeux()
    {
        const corps = h('div', { class: 'pile' })
        for(const j of mesJeux)
        {
            corps.append(h('div', { class: 'case', style: { borderLeft: `4px solid ${j.couleur}` } },
                h('b', { style: { fontFamily: POLICES.pixel, fontSize: '0.95rem', lineHeight: 1.5 } }, j.titre),
                h('p', { style: { margin: '0.4rem 0' } }, t(j.pitch)),
                h('small', {}, t(j.tech)),
                h('div', { class: 'liens', style: { marginTop: '0.6rem' } },
                    j.jouer ? h('a', { class: 'bouton', href: j.jouer, target: '_blank', rel: 'noopener', style: { background: j.couleur } }, t({ fr: 'Jouer', en: 'Play' })) : '',
                    j.code ? h('a', { class: 'bouton discret', href: j.code, target: '_blank', rel: 'noopener' }, t({ fr: 'Le code', en: 'The code' })) : '',
                ),
            ))
        }
        corps.append(h('div', { class: 'sous-titre' }, t({ fr: 'Je joue à', en: 'I play' })))
        corps.append(h('table', {}, ...[ ...jeuxJoues ].sort((a, b) => b.note - a.note).map((j) => h('tr', {}, h('td', {}, j.titre, h('span', { class: 'discret' }, ` · ${j.plateforme}`)), h('td', {}, etoiles(j.note))))))
        this.afficher({ piece: 'arcade', titre: t({ fr: 'Les jeux', en: 'The games' }), sous: t({ fr: 'Ceux que j\'ai codés, puis ceux auxquels je joue.', en: 'The ones I coded, then the ones I play.' }), exemple: EX_JEUX, corps })
    }
}
