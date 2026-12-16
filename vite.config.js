import 'dotenv/config'
import restart from 'vite-plugin-restart'
import wasm from 'vite-plugin-wasm'
import basicSsl from '@vitejs/plugin-basic-ssl'
import { nodePolyfills } from 'vite-plugin-node-polyfills'
import { createHash } from 'node:crypto'
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, resolve } from 'node:path'

// Yani : empreinte des modèles et textures de l'île. Elle change dès qu'un fichier change,
// et le navigateur recharge alors ce qui était gardé en cache (sept jours sur Vercel).
function empreinte(dossiers)
{
    const hash = createHash('sha1')
    const parcourir = (dossier) =>
    {
        for(const nom of readdirSync(dossier).sort())
        {
            const chemin = join(dossier, nom)
            if(statSync(chemin).isDirectory())
                parcourir(chemin)
            else
                hash.update(nom).update(readFileSync(chemin))
        }
    }
    for(const dossier of dossiers)
        parcourir(dossier)
    return hash.digest('hex').slice(0, 10)
}

export default {
    root: 'sources/', // Sources files (typically where index.html is)
    envDir: '../',  // Directory where the env file is located
    publicDir: '../static/', // Path from "root" to static assets (files that are served as they are)
    base: './', // Public path (what's after the domain)
    resolve:
    {
        alias:
        [
            // Yani : seedrandom réclamait le module crypto de Node (environ 690 Ko de polyfill) ;
            // seul son générateur Alea sert, recopié à l'identique ici
            { find: /^seedrandom$/, replacement: resolve(import.meta.dirname, 'sources/Game/utilities/alea.js') },
        ]
    },
    define:
    {
        __EMPREINTE__: JSON.stringify(empreinte([ 'static/yani', 'static/terrain' ]))
    },
    server:
    {
        // https: true,
        host: true, // Open to local network and display URL
        open: false // pas d onglet automatique
    },
    build:
    {
        outDir: '../dist', // Output in the dist/ folder
        emptyOutDir: true, // Empty the folder first
        sourcemap: false, // Add sourcemap
        // Yani : licences des paquets réellement inclus dans le bundle, listées à côté de /licences.txt
        license: { fileName: 'licences-paquets.md' }
    },
    plugins:
    [
        wasm(),
        restart({ restart: [ '../static/**', ] }), // Restart server on static file change
        // Yani : seuls les modules utiles à msgpack-lite (serveur multijoueur, chargé à la demande)
        nodePolyfills({ include: [ 'buffer', 'events', 'stream', 'util' ] }),
        // basicSsl()
    ]
}