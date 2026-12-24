/**
 * Taches de couleur du sol, avec FastNoise Lite (https://github.com/Auburn/FastNoiseLite, MIT, copie dans
 * scripts/vendor). Appelé par scripts/terrain.py : node scripts/bruit.mjs <px> <mètres> <sortie>
 * Sortie : trois cartes de px × px nombres (float32), entre −1 et 1 environ :
 *   1. grandes nappes (30 m), déformées ; 2. taches (9 m) ; 3. taches de sécheresse, creusées de veines.
 */
import fs from 'node:fs'
import FastNoiseLite from './vendor/FastNoiseLite.mjs'

const [ px, metres, sortie ] = [ Number(process.argv[2]), Number(process.argv[3]), process.argv[4] ]

const creer = (graine, periode, octaves, type = 'OpenSimplex2') =>
{
    const n = new FastNoiseLite(graine)
    n.SetNoiseType(FastNoiseLite.NoiseType[type])
    n.SetFrequency(1 / periode)
    n.SetFractalType(FastNoiseLite.FractalType.FBm)
    n.SetFractalOctaves(octaves)
    return n
}
const deformer = new FastNoiseLite(77)
deformer.SetDomainWarpType(FastNoiseLite.DomainWarpType.OpenSimplex2)
deformer.SetDomainWarpAmp(9)
deformer.SetFrequency(1 / 26)
const cartes = [ creer(11, 30, 2), creer(23, 8, 2), creer(41, 15, 2) ]

const donnees = new Float32Array(3 * px * px)
cartes.forEach((carte, c) =>
{
    for(let j = 0; j < px; j++)
        for(let i = 0; i < px; i++)
        {
            const p = { x: ((i + 0.5) / px - 0.5) * metres, y: ((j + 0.5) / px - 0.5) * metres }
            deformer.DomainWarp(p)
            donnees[c * px * px + j * px + i] = carte.GetNoise(p.x, p.y)
        }
})
fs.writeFileSync(sortie, Buffer.from(donnees.buffer))
