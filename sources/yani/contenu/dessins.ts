/**
 * Musée. Mets tes dessins dans public/media/dessins/ (jpg, png ou webp) et ajoute une ligne par dessin.
 * Les cadres vides de la salle attendent tes images : tant qu'un dessin n'a pas d'image,
 * le cadre affiche « dessin à venir ».
 */
export interface Dessin {
  titre: string;
  image?: string;
  date?: string;
  technique?: string;
  texte?: string;
  /** 'portrait' | 'paysage' | 'carre' : forme du cadre */
  format?: 'portrait' | 'paysage' | 'carre';
}

export const dessins: Dessin[] = [
  { titre: 'Dessin à venir', technique: 'Crayon', format: 'portrait' },
  { titre: 'Dessin à venir', technique: 'Encre', format: 'paysage' },
  { titre: 'Dessin à venir', technique: 'Fusain', format: 'portrait' },
  { titre: 'Dessin à venir', technique: 'Numérique', format: 'carre' },
  { titre: 'Dessin à venir', technique: 'Crayon', format: 'paysage' },
  { titre: 'Dessin à venir', technique: 'Feutre', format: 'portrait' },
  { titre: 'Dessin à venir', technique: 'Aquarelle', format: 'portrait' },
  { titre: 'Dessin à venir', technique: 'Crayon', format: 'carre' },
];
