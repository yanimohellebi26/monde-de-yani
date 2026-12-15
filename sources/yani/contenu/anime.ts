/**
 * Anime et manga. tier : 'S' | 'A' | 'B' | 'C' pour la tier list du mur.
 * statut : 'fini' | 'en cours' | 'en pause' | 'abandonné'
 * ⚠️ LISTE D'EXEMPLE.
 */
export const EXEMPLE = true;

export interface Oeuvre {
  titre: string;
  type: 'anime' | 'manga';
  tier: 'S' | 'A' | 'B' | 'C';
  note: number;
  statut: 'fini' | 'en cours' | 'en pause' | 'abandonné';
  annee?: number;
  avis?: string;
  image?: string;
  /** titre à chercher sur MyAnimeList si différent */
  recherche?: string;
}

export const oeuvres: Oeuvre[] = [
  { titre: 'Fullmetal Alchemist: Brotherhood', type: 'anime', tier: 'S', note: 5, statut: 'fini', annee: 2009 },
  { titre: 'Attack on Titan', type: 'anime', tier: 'S', note: 5, statut: 'fini', annee: 2013, recherche: 'Shingeki no Kyojin' },
  { titre: 'One Piece', type: 'manga', tier: 'S', note: 5, statut: 'en cours', annee: 1997 },
  { titre: 'Vagabond', type: 'manga', tier: 'S', note: 5, statut: 'en pause', annee: 1998 },
  { titre: 'Death Note', type: 'anime', tier: 'A', note: 4.5, statut: 'fini', annee: 2006 },
  { titre: 'Hunter x Hunter', type: 'anime', tier: 'A', note: 4.5, statut: 'fini', annee: 2011 },
  { titre: 'Steins;Gate', type: 'anime', tier: 'A', note: 4.5, statut: 'fini', annee: 2011 },
  { titre: 'Berserk', type: 'manga', tier: 'A', note: 4.5, statut: 'en cours', annee: 1989 },
  { titre: 'Jujutsu Kaisen', type: 'anime', tier: 'B', note: 4, statut: 'en cours', annee: 2020 },
  { titre: 'Demon Slayer', type: 'anime', tier: 'B', note: 3.5, statut: 'fini', annee: 2019, recherche: 'Kimetsu no Yaiba' },
  { titre: 'Chainsaw Man', type: 'manga', tier: 'A', note: 4, statut: 'en cours', annee: 2018 },
  { titre: 'Naruto', type: 'anime', tier: 'B', note: 4, statut: 'fini', annee: 2002 },
  { titre: 'Cowboy Bebop', type: 'anime', tier: 'A', note: 4.5, statut: 'fini', annee: 1998 },
  { titre: 'Solo Leveling', type: 'manga', tier: 'C', note: 3, statut: 'abandonné', annee: 2018 },
  { titre: 'Vinland Saga', type: 'anime', tier: 'S', note: 5, statut: 'fini', annee: 2019 },
  { titre: 'Blue Lock', type: 'manga', tier: 'C', note: 3, statut: 'en pause', annee: 2018 },
];
