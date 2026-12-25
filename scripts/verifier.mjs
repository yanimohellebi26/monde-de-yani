// Ouvre le jeu construit (dist/) dans Chrome, en rendu logiciel, et vérifie qu'il démarre.
//   npm run build && npm run verifier
//   npm run verifier -- https://monde-de-yani.vercel.app     (un site déjà en ligne)
// Options : --captures <dossier> garde une image de chaque cas ; CHROME=/chemin/vers/chrome si Chrome n'est
// pas trouvé tout seul.
import { mkdirSync } from 'node:fs'
import { chromium } from 'playwright-core'
import { preview } from 'vite'

const args = process.argv.slice(2)
const captures = args.includes('--captures') ? args[args.indexOf('--captures') + 1] : null
const enLigne = args.find((a) => a.startsWith('http'))
if(captures)
    mkdirSync(captures, { recursive: true })

const serveur = enLigne ? null : await preview({ preview: { port: 4390, strictPort: false, host: '127.0.0.1' }, logLevel: 'error' })
const adresse = enLigne ?? serveur.resolvedUrls.local[0]

const DEMARRAGE = 180000
const LOGICIEL = [ '--enable-unsafe-swiftshader', '--use-angle=swiftshader' ]
const SANS_3D = [ '--disable-3d-apis', '--disable-gpu' ]

let rates = 0
function verdict(nom, ok, detail = '')
{
    console.log(`${ok ? 'ok    ' : 'ÉCHEC '} ${nom}${detail ? ` : ${detail}` : ''}`)
    if(!ok)
        rates++
}

async function essai(nom, options, jouer)
{
    const navigateur = await chromium.launch({
        ...(process.env.CHROME ? { executablePath: process.env.CHROME } : { channel: 'chrome' }),
        args: options.args ?? LOGICIEL,
    })
    try
    {
        // petite fenêtre : en rendu logiciel, chaque pixel compte dans la durée
        const page = await navigateur.newPage({ viewport: { width: 640, height: 400 }, locale: options.locale ?? 'fr-FR' })
        const erreurs = []
        page.on('pageerror', (erreur) => erreurs.push(String(erreur)))
        await options.avant?.(page)
        await page.goto(adresse, { waitUntil: 'load', timeout: 60000 })
        await jouer(page, erreurs)
        if(captures)
            await page.screenshot({ path: `${captures}/${nom}.png` })
    }
    catch(erreur)
    {
        verdict(nom, false, String(erreur.message ?? erreur).split('\n')[0])
    }
    finally
    {
        await navigateur.close()
    }
}

const panne = async (page) =>
{
    const ecran = page.locator('.yani-panne')
    await ecran.waitFor({ timeout: 60000 })
    return ecran.getAttribute('data-genre')
}

// trois navigateurs séparés, qui ne dépendent pas l'un de l'autre : lancés ensemble
const debut = Date.now()
await Promise.all([
essai('demarrage', {}, async (page, erreurs) =>
{
    await page.locator('.yani-jouer').waitFor({ timeout: DEMARRAGE })
    verdict('le bouton « Jouer » apparaît', true)
    verdict('aucune erreur de page', erreurs.length === 0, erreurs.join(' | '))

    // un bouton sans nom et pas caché est annoncé « bouton », sans plus, par un lecteur d'écran
    const muets = await page.evaluate(() => [ ...document.querySelectorAll('button') ]
        .filter((b) => !b.hidden && !b.textContent.trim() && !b.getAttribute('aria-label') && !b.title)
        .map((b) => b.className))
    verdict('tous les boutons ont un nom', muets.length === 0, muets.join(', '))
}),

essai('sans-3d', { args: SANS_3D }, async (page) =>
{
    const genre = await panne(page)
    verdict('sans 3D, la page dit que le navigateur ne l\'affiche pas', genre === 'graphique', genre)
}),

essai('fichier-manquant', { avant: (page) => page.route('**/decor-draco.glb*', (route) => route.abort()) }, async (page) =>
{
    const genre = await panne(page)
    verdict('un modèle qui n\'arrive pas est annoncé comme un problème de réseau', genre === 'fichier', genre)
}),
])

serveur?.httpServer.close()
console.log(`${rates ? `${rates} contrôle(s) en échec` : 'tout passe'} (${((Date.now() - debut) / 1000).toFixed(0)} s)`)
process.exit(rates ? 1 : 0)
