/**
 * Bibliothèque. note : 0 à 5 (demi-points acceptés). Le classement se fait par note.
 * couverture : chemin d'une image dans public/ (sinon `npm run covers` la cherche sur Open Library)
 * ⚠️ LISTE D'EXEMPLE : remplace-la par tes lectures puis passe EXEMPLE à false.
 */
export const EXEMPLE = true;

export interface Livre {
  titre: string;
  auteur: string;
  annee?: number;
  genre: string;
  note: number;
  lu?: string;
  avis?: string;
  coupDeCoeur?: boolean;
  couverture?: string;
  lien?: string;
}

export const livres: Livre[] = [
  { titre: "L'Étranger", auteur: 'Albert Camus', annee: 1942, genre: 'Roman', note: 5, coupDeCoeur: true },
  { titre: 'Dune', auteur: 'Frank Herbert', annee: 1965, genre: 'Science-fiction', note: 5, coupDeCoeur: true },
  { titre: '1984', auteur: 'George Orwell', annee: 1949, genre: 'Science-fiction', note: 4.5 },
  { titre: 'Le Petit Prince', auteur: 'Antoine de Saint-Exupéry', annee: 1943, genre: 'Conte', note: 4 },
  { titre: "L'Alchimiste", auteur: 'Paulo Coelho', annee: 1988, genre: 'Roman', note: 3.5 },
  { titre: 'Sapiens', auteur: 'Yuval Noah Harari', annee: 2011, genre: 'Essai', note: 4 },
  { titre: 'Le Comte de Monte-Cristo', auteur: 'Alexandre Dumas', annee: 1844, genre: 'Classique', note: 5 },
  { titre: 'Fondation', auteur: 'Isaac Asimov', annee: 1951, genre: 'Science-fiction', note: 4.5 },
  { titre: 'Les Misérables', auteur: 'Victor Hugo', annee: 1862, genre: 'Classique', note: 4.5 },
  { titre: 'Atomic Habits', auteur: 'James Clear', annee: 2018, genre: 'Développement perso', note: 3.5 },
  { titre: 'Le Seigneur des anneaux', auteur: 'J. R. R. Tolkien', annee: 1954, genre: 'Fantasy', note: 5 },
  { titre: 'Harry Potter à l\'école des sorciers', auteur: 'J. K. Rowling', annee: 1997, genre: 'Fantasy', note: 4 },
  { titre: 'Crime et Châtiment', auteur: 'Fiodor Dostoïevski', annee: 1866, genre: 'Classique', note: 4.5 },
  { titre: 'La Peste', auteur: 'Albert Camus', annee: 1947, genre: 'Roman', note: 4 },
  { titre: 'Le Problème à trois corps', auteur: 'Liu Cixin', annee: 2008, genre: 'Science-fiction', note: 4 },
  { titre: 'Thinking, Fast and Slow', auteur: 'Daniel Kahneman', annee: 2011, genre: 'Essai', note: 4 },
  { titre: 'Le Nom de la rose', auteur: 'Umberto Eco', annee: 1980, genre: 'Roman', note: 3.5 },
  { titre: 'Neuromancien', auteur: 'William Gibson', annee: 1984, genre: 'Science-fiction', note: 3.5 },
  { titre: 'Le Vieil Homme et la Mer', auteur: 'Ernest Hemingway', annee: 1952, genre: 'Classique', note: 3 },
  { titre: 'Les Fils de la Médina', auteur: 'Naguib Mahfouz', annee: 1959, genre: 'Roman', note: 4 },
  { titre: 'Kafka sur le rivage', auteur: 'Haruki Murakami', annee: 2002, genre: 'Roman', note: 4.5 },
  { titre: 'Le Hobbit', auteur: 'J. R. R. Tolkien', annee: 1937, genre: 'Fantasy', note: 4 },
  { titre: 'Deep Learning', auteur: 'Ian Goodfellow', annee: 2016, genre: 'Technique', note: 3.5 },
  { titre: 'Clean Code', auteur: 'Robert C. Martin', annee: 2008, genre: 'Technique', note: 3 },
];
