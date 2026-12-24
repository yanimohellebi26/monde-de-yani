// Couvertures, affiches et pochettes : le dépôt n'en contient aucune copie. Ce script retrouve, à partir de la page
// officielle de chaque œuvre (champ « link » de covers.json), l'adresse de son image chez Open Library, Wikipédia,
// Apple Music ou AniList. Le jeu la charge depuis là ; si elle ne répond pas, il dessine une couverture avec le titre.
//   node scripts/adresses-couvertures.mjs            ne cherche que ce qui manque
//   node scripts/adresses-couvertures.mjs --tout     recommence tout
import { readFileSync, writeFileSync } from 'node:fs'

const FICHIER = new URL('../sources/yani/contenu/covers.json', import.meta.url)
const covers = JSON.parse(readFileSync(FICHIER, 'utf8'))
const ENTETES = { 'User-Agent': 'monde-3d-couvertures/2.0' }
const pause = (ms) => new Promise((r) => setTimeout(r, ms))

async function json(url, options = {})
{
    for(let i = 0; i < 4; i++)
    {
        const r = await fetch(url, { ...options, headers: { ...ENTETES, ...options.headers }, signal: AbortSignal.timeout(15000) })
        if(r.ok) return r.json()
        if(r.status !== 429 && r.status < 500) return null
        await pause(Number(r.headers.get('retry-after')) * 1000 || 3000 * (i + 1))
    }
    return null
}

const chercher = {
    async 'openlibrary.org'(lien)
    {
        const id = (await json(`${lien.replace('http:', 'https:')}.json`))?.covers?.find((c) => c > 0)
        return id && `https://covers.openlibrary.org/b/id/${id}-L.jpg`
    },
    async 'en.wikipedia.org'(lien)
    {
        const page = await json(lien.replace('/wiki/', '/api/rest_v1/page/summary/'))
        return (page?.originalimage?.source ?? page?.thumbnail?.source)?.split('?')[0]
    },
    async 'music.apple.com'(lien)
    {
        const d = await json(`https://itunes.apple.com/lookup?id=${lien.match(/\/(\d+)(\?|$)/)[1]}&country=fr`)
        return d?.results?.[0]?.artworkUrl100?.replace('100x100bb', '600x600bb')
    },
    async 'anilist.co'(lien)
    {
        const d = await json('https://graphql.anilist.co', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query: 'query($i:Int){Media(id:$i){coverImage{extraLarge large}}}', variables: { i: Number(lien.match(/\/(\d+)/)[1]) } }),
        })
        return d?.data?.Media?.coverImage?.extraLarge ?? d?.data?.Media?.coverImage?.large
    },
}

// une file par site : une seule requête à la fois chez chacun
const files = Object.groupBy(Object.entries(covers), ([ , c ]) => new URL(c.link).hostname)
const sans = []
await Promise.all(Object.entries(files).map(async ([ site, entrees ]) =>
{
    for(const [ cle, c ] of entrees)
    {
        if(/^https:/.test(c.img ?? '') && !process.argv.includes('--tout')) continue
        const img = await chercher[site](c.link).catch(() => null)
        if(img) c.img = img
        else { delete c.img; sans.push(cle) }
        await pause(site === 'anilist.co' ? 2100 : 600)
    }
}))
writeFileSync(FICHIER, `${JSON.stringify(covers, null, 2)}\n`)
console.log(`${Object.values(covers).filter((c) => c.img).length} adresses sur ${Object.keys(covers).length}`, sans.length ? `; sans image : ${sans.join(', ')}` : '')
