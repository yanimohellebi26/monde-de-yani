import { Game } from '../Game/Game.js'

/**
 * Résolution dynamique, réglée sur 60 images par seconde.
 *
 * - Des images manquées pendant deux mesures de suite (environ 3 s) : on dessine moins de pixels.
 *   Une baisse qui ne fait rien gagner est annulée : la cadence est alors bridée ailleurs (écran ou
 *   navigateur à 30 i/s en économie d'énergie, processeur trop chargé) et moins de pixels ne
 *   servirait qu'à flouter l'image. Au plancher seulement, la qualité passe en Basse, sauf si le
 *   visiteur l'a choisie dans les Options.
 * - Tout est fluide depuis un moment : on remonte par paliers. En qualité Haute, jusqu'à la pleine
 *   définition de l'écran (au-delà du budget de départ de Viewport.js, environ 2,6 millions de
 *   pixels) ; la qualité Haute revient si c'est nous qui l'avions baissée.
 * - Un palier qui n'a pas tenu devient un plafond provisoire, relevé après un temps calme d'autant
 *   plus long que les échecs se répètent : un à-coup isolé (compilation d'un shader) ne bride plus
 *   toute la session.
 */
const IMAGES = 90           // images par mesure (1,5 s à 60 i/s)
const CIBLE = 1 / 60
const LENT = 1.07           // durée moyenne d'image au-delà : moins de 56 i/s, environ une image sur quinze manquée
const FLUIDE = 1.035        // en deçà : 58 i/s ou plus
const PLANCHER = 0.6
const PAS = 0.1

export class Fluidite
{
    constructor()
    {
        this.game = Game.getInstance()
        this.deltas = []
        this.lentes = 0             // mesures lentes d'affilée
        this.calme = 0              // mesures fluides d'affilée
        this.plafond = this.maximum()
        this.attente = 10           // mesures calmes avant de relever le plafond (doublé à chaque échec)
        this.essai = null           // dernière baisse, en attente de verdict
        this.inutile = false        // baisser ne fait rien gagner : on n'insiste pas pendant un moment
        this.inutileJusqua = 0
        this.pause = 30             // durée de ce moment en secondes, doublée à chaque baisse inutile
        this.repos = 0              // images ignorées après un changement d'échelle
        this.qualiteBaissee = false // c'est Fluidite qui a mis la qualité en Basse
        this.retours = 0            // retours en qualité Haute déjà tentés

        this.game.ticker.events.on('tick', () => this.update(), 999)
        this.game.quality.events.on('change', () =>
        {
            // un choix dans les Options remet tout à plat
            if(this.game.quality.choisie)
            {
                this.qualiteBaissee = false
                this.inutile = false
                this.essai = null
                this.attente = 10
                this.plafond = this.maximum()
            }
            else
                this.plafond = Math.min(this.plafond, this.maximum())
            this.appliquer(this.game.viewport.echelle)
        })
        this.game.viewport.events.on('change', () => this.appliquer(this.game.viewport.echelle))
    }

    /** échelle la plus haute : la définition de l'écran en qualité Haute, le budget de départ en Basse */
    maximum()
    {
        const viewport = this.game.viewport
        if(this.game.quality.level !== 0)
            return 1
        const base = Math.min(viewport.pixelRatioPure, viewport.pixelRatioMax)
        return Math.max(1, Math.min(viewport.pixelRatioPure, 2) / base)
    }

    appliquer(echelle)
    {
        const viewport = this.game.viewport
        const avant = viewport.pixelRatio
        viewport.echelle = Math.max(PLANCHER, Math.min(this.maximum(), echelle))
        viewport.pixelRatio = Math.min(viewport.pixelRatioPure, viewport.pixelRatioMax) * viewport.echelle
        if(Math.abs(viewport.pixelRatio - avant) > 0.001)
        {
            this.game.rendering?.resize?.()
            // le redimensionnement des cibles de rendu coûte une image ou deux : la mesure suivante
            // part d'un état calme, sinon elle juge la baisse inutile à tort
            this.deltas = []
            this.repos = 30
        }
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
        if(this.repos > 0)
        {
            this.repos--
            return
        }
        this.deltas.push(delta)
        if(this.deltas.length < IMAGES)
            return

        // durée moyenne : une image manquée sur dix suffit à la déplacer, contrairement à la médiane
        let somme = 0
        for(const d of this.deltas)
            somme += d
        this.deltas = []
        this.mesure(somme / IMAGES)
    }

    mesure(moyenne)
    {
        const viewport = this.game.viewport
        const quality = this.game.quality

        // verdict de la dernière baisse : sans gain d'au moins 5 %, on revient en arrière
        if(this.essai)
        {
            const essai = this.essai
            this.essai = null
            if(moyenne > essai.moyenne * 0.95 && moyenne > CIBLE * LENT)
            {
                this.inutile = true
                this.inutileJusqua = this.game.ticker.elapsed + this.pause
                this.pause = Math.min(480, this.pause * 2)
                if(essai.qualite !== quality.level)
                {
                    this.qualiteBaissee = false
                    quality.changeLevel(essai.qualite)
                }
                this.appliquer(essai.echelle)
                return
            }
        }

        // lent deux mesures de suite (environ 3 s)
        if(moyenne > CIBLE * LENT)
        {
            this.calme = 0
            if(this.inutile && this.game.ticker.elapsed > this.inutileJusqua)
                this.inutile = false
            if(++this.lentes < 2 || this.inutile)
                return
            this.lentes = 0
            this.essai = { moyenne, echelle: viewport.echelle, qualite: quality.level }

            if(viewport.echelle > PLANCHER + 0.01)
            {
                // ce palier ne tient pas : il devient le plafond, relevé plus tard et plus lentement
                this.plafond = Math.max(PLANCHER, viewport.echelle - 0.05)
                this.attente = Math.min(160, this.attente * 2)
                this.appliquer(viewport.echelle > 1 ? Math.max(1, viewport.echelle - PAS) : viewport.echelle * 0.85)
            }
            else if(quality.level === 0 && !quality.choisie)
            {
                this.qualiteBaissee = true
                quality.changeLevel(1)
            }
            else
                this.essai = null
            return
        }

        this.lentes = 0
        if(moyenne > CIBLE * FLUIDE)
            return

        // fluide : la cadence n'est plus bridée, une prochaine baisse pourra de nouveau servir
        this.calme++
        if(this.calme >= 3)
            this.inutile = false

        // le plafond provisoire se relève après un temps calme
        if(this.calme % this.attente === 0 && this.plafond < this.maximum())
            this.plafond = Math.min(this.maximum(), this.plafond + PAS)

        // qualité Basse mise par nous : on retente la Haute après un long calme, deux fois au plus
        if(this.qualiteBaissee && quality.level === 1 && !quality.choisie && this.retours < 2 && this.calme >= 20 * (this.retours + 1) && viewport.echelle >= 0.95)
        {
            this.calme = 0
            this.retours++
            this.qualiteBaissee = false
            quality.changeLevel(0)
            return
        }

        // trois mesures fluides d'affilée (environ 5 s) avant de remonter d'un palier
        if(this.calme % 3 === 0 && viewport.echelle < this.plafond - 0.01)
            this.appliquer(Math.min(this.plafond, viewport.echelle + PAS))
    }
}
