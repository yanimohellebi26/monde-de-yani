/**
 * Musée : mes dessins. La liste est vide tant que je n'en ai pas mis.
 *
 * Pour ajouter un dessin :
 *  1. mets l'image dans static/media/dessins/ (jpg, png ou webp, 1600 px de large au plus) ;
 *  2. ajoute une ligne dans la liste ci-dessous, du plus récent au plus ancien, par exemple :
 *
 *     { titre: 'La fontaine', image: 'media/dessins/fontaine.webp', date: '2026-12', technique: 'Crayon', format: 'portrait' },
 *
 *  - `titre`, `technique` et `texte` acceptent aussi deux langues : { fr: 'Crayon', en: 'Pencil' } ;
 *  - `format` donne la forme du cadre dans le panneau : 'portrait', 'paysage' ou 'carre' ;
 *  - `texte` (facultatif) : quelques mots sur le dessin.
 *
 * Les cadres de la salle se remplissent dans l'ordre de la liste. Les cadres en trop restent vides
 * (« Cadre libre ») et le panneau dit simplement que la salle attend ses dessins.
 */
type Texte = string | { fr: string; en: string };

export interface Dessin {
  titre: Texte;
  image: string;
  date?: string;
  technique?: Texte;
  texte?: Texte;
  format?: 'portrait' | 'paysage' | 'carre';
}

export const dessins: Dessin[] = [];
