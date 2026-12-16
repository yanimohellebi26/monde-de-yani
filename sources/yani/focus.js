import { Game } from '../Game/Game.js'

/**
 * Focus au clavier dans l'interface du jeu.
 *
 * Le clavier du jeu écoute `window` : une touche pressée sur un bouton remonte jusqu'au jeu.
 * Sur les boutons du HUD (menu, carte, aide), Entrée et Espace doivent activer le bouton
 * et s'arrêter là (au jeu, Entrée sert à interagir et Espace à sauter).
 */

/** Entrée et Espace activent le bouton sans atteindre le jeu ; Tab et les autres touches passent */
export function boutonHud(bouton)
{
    bouton.addEventListener('keydown', (event) =>
    {
        if(event.key === 'Enter' || event.key === ' ')
            event.stopPropagation()
    })
}

/**
 * Après un clic à la souris ou au doigt (event.detail > 0), le bouton lâche le focus :
 * sinon Espace, pressé plus tard pour sauter, le relancerait.
 * Au clavier (event.detail === 0), il le garde, et on le lui rendra à la fermeture.
 */
export function lacherSiPointeur(event, bouton = event.currentTarget)
{
    if(event.detail > 0)
        bouton?.blur?.()
}

/** l'élément peut-il recevoir le focus maintenant ? (présent, visible, hors d'une zone inerte) */
function focusable(element)
{
    return element
        && element !== document.body
        && element.isConnected
        && typeof element.focus === 'function'
        && !element.closest('[inert], [aria-hidden="true"]')
        && element.getClientRects().length > 0
}

/** rend le focus à l'élément qui l'avait avant l'ouverture d'un dialogue, sinon au jeu (le canvas) */
export function rendreFocus(element)
{
    if(focusable(element))
        element.focus({ preventScroll: true })
    else
        Game.getInstance().canvasElement?.focus({ preventScroll: true })
}

/** éléments qu'on atteint avec Tab dans un conteneur */
export function elementsTabulables(conteneur)
{
    return [ ...conteneur.querySelectorAll('a[href], button, input, select, textarea, [tabindex]:not([tabindex="-1"])') ]
        .filter((el) => !el.disabled && !el.closest('[inert]') && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden')
}

/** Tab et Maj+Tab tournent dans le conteneur (dialogue modal) */
export function garderFocus(conteneur, event)
{
    if(event.key !== 'Tab')
        return
    const elements = elementsTabulables(conteneur)
    if(!elements.length)
        return
    const premier = elements[0]
    const dernier = elements[elements.length - 1]
    const actif = document.activeElement
    if(event.shiftKey && (actif === premier || !conteneur.contains(actif)))
    {
        event.preventDefault()
        dernier.focus()
    }
    else if(!event.shiftKey && (actif === dernier || !conteneur.contains(actif)))
    {
        event.preventDefault()
        premier.focus()
    }
}

/**
 * L coupe ou remet le son, comme dans le jeu. L'aide et les panneaux gardent leurs touches pour eux
 * (stopPropagation), et le son ne réagit pas dans leurs modes : on relaie la touche nous-mêmes.
 */
export function toucheSon(event)
{
    if(event.key?.toLowerCase() !== 'l' || event.repeat || event.ctrlKey || event.metaKey || event.altKey)
        return
    if(event.target.closest?.('input, textarea, select, [contenteditable]'))
        return
    Game.getInstance().audio?.mute?.toggle()
}
