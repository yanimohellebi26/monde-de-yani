import { Game } from '../Game/Game.js'
import { t } from './langue.js'

/**
 * Réglages d'accessibilité du menu (onglet Réglages).
 *
 * - « Mouvements réduits » (bouton tenu par Conduite.js : secousse, champ au turbo, pause sur les chocs) :
 *   on y ajoute la classe `yani-mouvements-reduits` sur <html>, qui coupe les animations et les transitions
 *   de l'interface comme le fait la préférence du système, et Player.js coupe les traits de vitesse.
 * - « Gestes tolérants » : plus de temps pour ferrer à la pêche (Peche.js), et au circuit le chrono attend
 *   le premier coup d'accélérateur après les feux, avec plus de marge hors piste (Circuit.js).
 */

const CLE_TOLERANT = 'yaniGestesTolerants'

function lire(cle)
{
    try
    {
        return localStorage.getItem(cle) === '1'
    }
    catch(e)
    {
        return false
    }
}

export class Accessibilite
{
    constructor()
    {
        this.game = Game.getInstance()
        this.tolerant = lire(CLE_TOLERANT)

        this.setTolerant()
        this.setMouvements()
    }

    /** mouvements réduits : la valeur de Conduite (choix du joueur, sinon préférence du système) */
    get reduits()
    {
        return !!this.game.conduite?.reduits
    }

    setMouvements()
    {
        const appliquer = () => document.documentElement.classList.toggle('yani-mouvements-reduits', this.reduits)
        // Conduite est créée après nous : on applique dès qu'elle est là, puis à chaque clic sur son bouton
        this.game.ticker.wait(1, appliquer)
        const bouton = document.querySelector('.js-mouvements')
        bouton?.addEventListener('click', () => requestAnimationFrame(appliquer))
        appliquer()
    }

    setTolerant()
    {
        const element = document.querySelector('.js-tolerant')
        if(!element)
            return
        const texte = element.querySelector('span')
        const appliquer = () =>
        {
            texte.textContent = this.tolerant ? t({ fr: 'Oui', en: 'On' }) : t({ fr: 'Non', en: 'Off' })
            element.setAttribute('aria-pressed', String(this.tolerant))
        }
        appliquer()
        element.addEventListener('click', () =>
        {
            this.tolerant = !this.tolerant
            try
            {
                localStorage.setItem(CLE_TOLERANT, this.tolerant ? '1' : '0')
            }
            catch(e) {}
            appliquer()
        })
    }
}
