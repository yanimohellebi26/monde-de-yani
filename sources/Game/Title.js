import { t } from '../yani/langue.js'

/**
 * Titre de l'onglet. folio-2025 y faisait rouler une voiture en émojis ; le titre bougeait sans
 * cesse, se lisait mal dans la barre d'onglets, dans l'historique et pour les lecteurs d'écran.
 * Il reste fixe : le nom du jeu, dans la langue choisie.
 */
export class Title
{
    constructor()
    {
        document.title = t({ fr: 'Le monde de Yani', en: 'Yani\'s World' })
    }
}
