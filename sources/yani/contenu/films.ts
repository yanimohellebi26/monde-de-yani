/**
 * Cinéma. note : 0 à 5. affiche : image dans public/ (sinon `npm run covers` la cherche).
 * ⚠️ LISTE D'EXEMPLE.
 */
export const EXEMPLE = true;

export interface Film {
  titre: string;
  /** titre affiché en anglais, pour un film étranger connu en France sous un titre traduit */
  titreEn?: string;
  annee: number;
  realisateur: string;
  genre: string;
  note: number;
  vu?: string;
  avis?: string;
  coupDeCoeur?: boolean;
  affiche?: string;
  /** titre anglais pour retrouver l'affiche si le titre français ne donne rien */
  recherche?: string;
}

export const films: Film[] = [
  { titre: 'Interstellar', annee: 2014, realisateur: 'Christopher Nolan', genre: 'Science-fiction', note: 5, coupDeCoeur: true },
  { titre: 'Douze Hommes en colère', titreEn: '12 Angry Men', annee: 1957, realisateur: 'Sidney Lumet', genre: 'Drame', note: 5, coupDeCoeur: true, recherche: '12 Angry Men' },
  { titre: 'Le Parrain', titreEn: 'The Godfather', annee: 1972, realisateur: 'Francis Ford Coppola', genre: 'Drame', note: 5, recherche: 'The Godfather' },
  { titre: 'Parasite', annee: 2019, realisateur: 'Bong Joon-ho', genre: 'Thriller', note: 4.5 },
  { titre: 'Inception', annee: 2010, realisateur: 'Christopher Nolan', genre: 'Science-fiction', note: 4.5 },
  { titre: 'La Haine', annee: 1995, realisateur: 'Mathieu Kassovitz', genre: 'Drame', note: 4.5 },
  { titre: 'Le Voyage de Chihiro', titreEn: 'Spirited Away', annee: 2001, realisateur: 'Hayao Miyazaki', genre: 'Animation', note: 5, recherche: 'Spirited Away' },
  { titre: 'Fight Club', annee: 1999, realisateur: 'David Fincher', genre: 'Thriller', note: 4 },
  { titre: 'Whiplash', annee: 2014, realisateur: 'Damien Chazelle', genre: 'Drame', note: 4.5 },
  { titre: 'Blade Runner 2049', annee: 2017, realisateur: 'Denis Villeneuve', genre: 'Science-fiction', note: 4 },
  { titre: 'Intouchables', annee: 2011, realisateur: 'Olivier Nakache, Éric Toledano', genre: 'Comédie', note: 4 },
  { titre: 'The Dark Knight', annee: 2008, realisateur: 'Christopher Nolan', genre: 'Action', note: 4.5 },
  { titre: 'Le Seigneur des anneaux : Le Retour du roi', titreEn: 'The Lord of the Rings: The Return of the King', annee: 2003, realisateur: 'Peter Jackson', genre: 'Fantasy', note: 5, recherche: 'The Return of the King' },
  { titre: 'Pulp Fiction', annee: 1994, realisateur: 'Quentin Tarantino', genre: 'Thriller', note: 4 },
  { titre: 'Spider-Man : New Generation', titreEn: 'Spider-Man: Into the Spider-Verse', annee: 2018, realisateur: 'Bob Persichetti', genre: 'Animation', note: 4.5, recherche: 'Spider-Man: Into the Spider-Verse' },
  { titre: 'Dune : Deuxième partie', titreEn: 'Dune: Part Two', annee: 2024, realisateur: 'Denis Villeneuve', genre: 'Science-fiction', note: 4.5, recherche: 'Dune: Part Two' },
  { titre: 'Oppenheimer', annee: 2023, realisateur: 'Christopher Nolan', genre: 'Drame', note: 4 },
  { titre: 'Le Fabuleux Destin d\'Amélie Poulain', annee: 2001, realisateur: 'Jean-Pierre Jeunet', genre: 'Comédie', note: 3.5 },
];
