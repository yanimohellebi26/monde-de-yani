/**
 * Arcade : tes propres jeux (vrais projets) et les jeux auxquels tu joues.
 */
export interface Jeu {
  titre: string;
  pitch: string;
  tech: string;
  jouer?: string;
  code?: string;
  couleur: string;
}

export const mesJeux: Jeu[] = [
  {
    titre: 'SHIELD',
    pitch: 'Jeu de cartes et de bluff en ligne, de 2 à 8 joueurs.',
    tech: 'React Three Fiber, temps réel',
    jouer: 'https://shield-game-five.vercel.app',
    code: 'https://github.com/yanimohellebi26/shield',
    couleur: '#5ee2e8',
  },
  {
    titre: 'Amazigh Odyssey',
    pitch: 'RPG 3D dans la mythologie amazighe.',
    tech: 'Godot 4, FastAPI',
    jouer: 'https://amazigh-odyssey.vercel.app',
    couleur: '#ffb547',
  },
  {
    titre: 'DROL',
    pitch: 'Le jeu de plateforme de 1983 refait de zéro, avec un mode multijoueur en réseau.',
    tech: 'Java, moteur maison à 120 images/s',
    code: 'https://github.com/yanimohellebi26/DROL-GAME',
    couleur: '#ff6f91',
  },
  {
    titre: 'The Mind',
    pitch: 'Le jeu de cartes coopératif, jouable en réseau, avec un joueur robot piloté par un modèle de machine learning.',
    tech: 'C, Python, sockets TCP',
    code: 'https://github.com/yanimohellebi26/the_mind',
    couleur: '#9b8cff',
  },
  {
    titre: 'Légendes Amazighes',
    pitch: 'Les mythes amazighs racontés dans un monde 3D à explorer.',
    tech: 'Unity',
    code: 'https://github.com/yanimohellebi26/Legendes_Amazighes',
    couleur: '#7dffa8',
  },
  {
    titre: 'Poisson',
    pitch: 'Un poisson en 3D, texturé, fait en TP de synthèse d\'images.',
    tech: 'C++, OpenGL',
    code: 'https://github.com/yanimohellebi26/poisson-OPENGL',
    couleur: '#4fa3ff',
  },
];

/** ⚠️ EXEMPLES : les jeux auxquels tu joues */
export const EXEMPLE = true;
export const jeuxJoues: { titre: string; note: number; plateforme: string }[] = [
  { titre: 'The Legend of Zelda: Breath of the Wild', note: 5, plateforme: 'Switch' },
  { titre: 'Hades', note: 4.5, plateforme: 'PC' },
  { titre: 'Rocket League', note: 4, plateforme: 'PC' },
  { titre: 'Elden Ring', note: 4.5, plateforme: 'PC' },
  { titre: 'FIFA', note: 3, plateforme: 'PS5' },
];
