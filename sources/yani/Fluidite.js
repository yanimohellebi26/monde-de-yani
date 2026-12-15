import { Game } from '../Game/Game.js'

/**
 * Résolution dynamique : si les images restent trop longues (machine modeste, écran très dense),
 * on dessine moins de pixels, puis on retire le flou de profondeur ; quand tout redevient fluide,
 * on remonte doucement. L'écran rafraîchi à 60 Hz donne 16,7 ms par image : on vise moins de 20.
 */
const TROP_LENT = 1 / 48
const FLUIDE = 1 / 57
const PLANCHER = 0.6

export class Fluidite
{
    constructor()
    {
        this.game = Game.getInstance()
        this.deltas = []
        this.calme = 0
        this.plafond = 1
        this.game.ticker.events.on('tick', () => this.update(), 999)
    }

    appliquer(echelle)
    {
        const viewport = this.game.viewport
        viewport.echelle = Math.max(PLANCHER, Math.min(1, echelle))
        viewport.pixelRatio = Math.min(viewport.pixelRatioPure, viewport.pixelRatioMax) * viewport.echelle
        this.game.rendering?.resize?.()
    }

    update()
    {
        // durée réelle de l'image (le ticker plafonne la sienne à 1/30 s)
        const maintenant = performance.now()
        const delta = (maintenant - (this.avant ?? maintenant)) / 1000
        this.avant = maintenant
        // onglet caché, chargement ou à-coup isolé : on ne mesure pas
        if(document.hidden || delta <= 0 || delta > 0.25 || this.game.ticker.elapsed < 8)
            return
        this.deltas.push(delta)
        if(this.deltas.length < 90)
            return

        const tries = this.deltas.slice().sort((a, b) => a - b)
        const median = tries[Math.floor(tries.length / 2)]
        this.deltas = []
        const viewport = this.game.viewport
        const quality = this.game.quality

        if(median > TROP_LENT)
        {
            this.calme = 0
            if(viewport.echelle > PLANCHER + 0.01)
            {
                this.plafond = Math.min(this.plafond, viewport.echelle)
                this.appliquer(viewport.echelle * 0.85)
            }
            else if(quality.level === 0)
                quality.changeLevel(1)
        }
        else if(median < FLUIDE)
        {
            // trois mesures fluides d'affilée (~5 s) avant de remonter, sans dépasser le dernier palier trop lent
            if(++this.calme >= 3 && viewport.echelle < this.plafond - 0.01)
            {
                this.calme = 0
                this.appliquer(Math.min(this.plafond - 0.05, viewport.echelle + 0.1))
            }
        }
    }
}
