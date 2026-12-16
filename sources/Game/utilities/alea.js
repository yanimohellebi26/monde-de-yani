/**
 * Générateur pseudo-aléatoire Alea, de Johannes Baagøe (2010, licence MIT), repris de la version
 * de seedrandom (lib/alea.js, David Bau) pour donner exactement les mêmes suites de nombres.
 *
 * Yani : seedrandom fait require('crypto') pour sa graine automatique ; le polyfill Node de Vite
 * ajoutait alors environ 690 Ko de crypto-browserify au bundle pour rien. vite.config.js redirige
 * donc « seedrandom » ici : import { alea } from 'seedrandom' ne change pas dans le code.
 */

function Mash()
{
    let n = 0xefc8249d

    return (data) =>
    {
        data = String(data)
        for(let i = 0; i < data.length; i++)
        {
            n += data.charCodeAt(i)
            let h = 0.02519603282416938 * n
            n = h >>> 0
            h -= n
            h *= n
            n = h >>> 0
            h -= n
            n += h * 0x100000000 // 2^32
        }
        return (n >>> 0) * 2.3283064365386963e-10 // 2^-32
    }
}

/** alea(graine) ou new alea(graine) : une fonction qui rend un nombre dans [0, 1) */
export function alea(seed)
{
    let mash = Mash()
    let c = 1
    let s0 = mash(' ')
    let s1 = mash(' ')
    let s2 = mash(' ')
    s0 -= mash(seed)
    if(s0 < 0)
        s0 += 1
    s1 -= mash(seed)
    if(s1 < 0)
        s1 += 1
    s2 -= mash(seed)
    if(s2 < 0)
        s2 += 1
    mash = null

    const next = () =>
    {
        const t = 2091639 * s0 + c * 2.3283064365386963e-10 // 2^-32
        s0 = s1
        s1 = s2
        return s2 = t - (c = t | 0)
    }

    const prng = () => next()
    prng.int32 = () => (next() * 0x100000000) | 0
    prng.double = () => prng() + (prng() * 0x200000 | 0) * 1.1102230246251565e-16 // 2^-53
    prng.quick = prng
    return prng
}

export default { alea }
