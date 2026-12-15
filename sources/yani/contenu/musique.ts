/**
 * Disquaire. Chaque album devient un vinyle qu'on peut sortir de son bac et poser sur la platine.
 * pochette / extrait : remplis-les à la main ou laisse `npm run covers` les chercher (iTunes, extraits de 30 s).
 * lien : Spotify, Deezer, YouTube… (facultatif)
 * ⚠️ LISTE D'EXEMPLE.
 */
export const EXEMPLE = true;

export interface Album {
  titre: string;
  artiste: string;
  annee?: number;
  genre: string;
  note: number;
  pochette?: string;
  extrait?: string;
  lien?: string;
  avis?: string;
  coupDeCoeur?: boolean;
}

export const playlist = { nom: 'Ce que j\'écoute en ce moment', lien: '' };

export const albums: Album[] = [
  { titre: 'Random Access Memories', artiste: 'Daft Punk', annee: 2013, genre: 'Électro', note: 5, coupDeCoeur: true },
  { titre: 'To Pimp a Butterfly', artiste: 'Kendrick Lamar', annee: 2015, genre: 'Rap US', note: 5, coupDeCoeur: true },
  { titre: 'Ipséité', artiste: 'Damso', annee: 2017, genre: 'Rap FR', note: 4.5 },
  { titre: 'Nevermind', artiste: 'Nirvana', annee: 1991, genre: 'Rock', note: 4 },
  { titre: 'Discovery', artiste: 'Daft Punk', annee: 2001, genre: 'Électro', note: 5 },
  { titre: 'Currents', artiste: 'Tame Impala', annee: 2015, genre: 'Psyché', note: 4.5 },
  { titre: 'Blonde', artiste: 'Frank Ocean', annee: 2016, genre: 'R&B', note: 4.5 },
  { titre: 'L\'École du micro d\'argent', artiste: 'IAM', annee: 1997, genre: 'Rap FR', note: 5 },
  { titre: 'Thriller', artiste: 'Michael Jackson', annee: 1982, genre: 'Pop', note: 4.5 },
  { titre: 'After Hours', artiste: 'The Weeknd', annee: 2020, genre: 'R&B', note: 4 },
  { titre: 'Interstellar (Original Motion Picture Soundtrack)', artiste: 'Hans Zimmer', annee: 2014, genre: 'Musique de film', note: 5 },
  { titre: 'Kind of Blue', artiste: 'Miles Davis', annee: 1959, genre: 'Jazz', note: 4 },
  { titre: 'Civilisation', artiste: 'Orelsan', annee: 2021, genre: 'Rap FR', note: 4 },
  { titre: 'Abbey Road', artiste: 'The Beatles', annee: 1969, genre: 'Rock', note: 4.5 },
  { titre: 'Homework', artiste: 'Daft Punk', annee: 1997, genre: 'Électro', note: 4 },
  { titre: 'Mezzanine', artiste: 'Massive Attack', annee: 1998, genre: 'Trip-hop', note: 4 },
  { titre: 'Deux frères', artiste: 'PNL', annee: 2019, genre: 'Rap FR', note: 4 },
  { titre: 'Tassili', artiste: 'Tinariwen', annee: 2011, genre: 'Musique du monde', note: 4.5 },
  { titre: 'A Night at the Opera', artiste: 'Queen', annee: 1975, genre: 'Rock', note: 4 },
  { titre: 'Channel Orange', artiste: 'Frank Ocean', annee: 2012, genre: 'R&B', note: 4 },
];
