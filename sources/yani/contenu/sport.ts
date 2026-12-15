/**
 * Course, vélo, natation : affichés sur les panneaux de la zone sportive.
 * ⚠️ VALEURS D'EXEMPLE.
 */
export const EXEMPLE = true;

export interface Record_ { epreuve: string; temps: string; date?: string }

export const course = {
  parSemaine: '2 sorties',
  records: [
    { epreuve: '5 km', temps: '24:30' },
    { epreuve: '10 km', temps: '52:10' },
  ] as Record_[],
  /** temps d'un tour de piste en voiture à battre (secondes) */
  tourDePiste: 24,
  note: 'Plutôt le soir, au bord de l\'eau.',
};

export const velo = {
  parSemaine: '1 sortie',
  records: [{ epreuve: 'Plus longue sortie', temps: '62 km' }] as Record_[],
  note: 'Vélo de route, le week-end.',
};

export const natation = {
  parSemaine: '1 séance',
  records: [
    { epreuve: '50 m nage libre', temps: '0:42' },
    { epreuve: '1 000 m', temps: '24:00' },
  ] as Record_[],
  note: 'Crawl surtout.',
};
