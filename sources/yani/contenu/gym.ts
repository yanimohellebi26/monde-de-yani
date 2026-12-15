/**
 * Salle de sport. Chaque machine devient un objet 3D dans la salle.
 * type : 'banc' | 'squat' | 'souleve' | 'traction' | 'presse' | 'poulie' | 'halteres' | 'tapis' | 'velo'
 * pr.kg : charge de ton record (la barre est chargée avec les vrais disques correspondants)
 * historique : [date, kg] pour tracer ta progression (facultatif)
 *
 * ⚠️ VALEURS D'EXEMPLE : remplace-les puis passe EXEMPLE à false.
 */
export const EXEMPLE = true;

export interface Machine {
  id: string;
  type: 'banc' | 'squat' | 'souleve' | 'traction' | 'presse' | 'poulie' | 'halteres' | 'tapis' | 'velo';
  nom: string;
  pr?: { kg: number; reps: number; date?: string };
  historique?: [string, number][];
  favori?: boolean;
  note?: string;
}

export const salle = {
  nom: 'Ma salle',
  programme: 'Push / Pull / Legs',
  seancesParSemaine: 4,
  depuis: '2022',
  /** l'appli de suivi que tu as codée */
  appli: { nom: 'SÉRIE', lien: 'https://gym-static-kohl.vercel.app' },
  preferences: [
    'Séance préférée : jambes, même si personne ne le croit',
    'Repos entre les séries : 2 à 3 minutes sur les gros mouvements',
    'Musique : voir le disquaire',
  ],
};

export const machines: Machine[] = [
  {
    id: 'banc',
    type: 'banc',
    nom: 'Développé couché',
    pr: { kg: 100, reps: 1, date: '2026-10' },
    historique: [['2025-01', 70], ['2025-06', 80], ['2025-11', 90], ['2026-04', 95], ['2026-10', 100]],
    favori: true,
    note: 'Pieds bien ancrés, omoplates serrées.',
  },
  {
    id: 'squat',
    type: 'squat',
    nom: 'Squat',
    pr: { kg: 130, reps: 1, date: '2026-09' },
    historique: [['2025-01', 90], ['2025-07', 110], ['2026-02', 120], ['2026-09', 130]],
  },
  {
    id: 'souleve',
    type: 'souleve',
    nom: 'Soulevé de terre',
    pr: { kg: 160, reps: 1, date: '2026-08' },
    historique: [['2025-02', 120], ['2025-09', 140], ['2026-03', 150], ['2026-08', 160]],
  },
  { id: 'traction', type: 'traction', nom: 'Tractions lestées', pr: { kg: 20, reps: 5 }, note: 'Le kg affiché est le lest.' },
  { id: 'presse', type: 'presse', nom: 'Presse à cuisses', pr: { kg: 250, reps: 8 } },
  { id: 'poulie', type: 'poulie', nom: 'Tirage vertical', pr: { kg: 80, reps: 10 } },
  { id: 'halteres', type: 'halteres', nom: 'Développé militaire haltères', pr: { kg: 30, reps: 8 }, note: 'Kg par haltère.' },
  { id: 'tapis', type: 'tapis', nom: 'Tapis de course', note: 'Échauffement, 10 minutes.' },
];
