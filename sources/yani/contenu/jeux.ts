/**
 * Arcade : tes propres jeux (vrais projets) et les jeux auxquels tu joues.
 * `pitch` et `tech` : un texte, ou { fr, en } pour les deux langues du jeu.
 */
type Texte = string | { fr: string; en: string };

export interface Jeu {
  titre: string;
  pitch: Texte;
  tech: Texte;
  jouer?: string;
  code?: string;
  couleur: string;
}

export const mesJeux: Jeu[] = [
  {
    titre: 'SHIELD',
    pitch: { fr: 'Jeu de cartes et de bluff en ligne, de 2 à 8 joueurs.', en: 'Online card and bluffing game for 2 to 8 players.' },
    tech: { fr: 'React Three Fiber, temps réel', en: 'React Three Fiber, real time' },
    jouer: 'https://shield-game-five.vercel.app',
    code: 'https://github.com/yanimohellebi26/shield',
    couleur: '#5ee2e8',
  },
  {
    titre: 'Amazigh Odyssey',
    pitch: { fr: 'RPG 3D dans la mythologie amazighe.', en: '3D RPG set in Amazigh mythology.' },
    tech: 'Godot 4, FastAPI',
    jouer: 'https://amazigh-odyssey.vercel.app',
    couleur: '#ffb547',
  },
  {
    titre: 'DROL',
    pitch: { fr: 'Le jeu de plateforme de 1983 refait de zéro, avec un mode multijoueur en réseau.', en: 'The 1983 platform game rebuilt from scratch, with a networked multiplayer mode.' },
    tech: { fr: 'Java, moteur maison à 120 images/s', en: 'Java, homemade engine at 120 fps' },
    code: 'https://github.com/yanimohellebi26/DROL-GAME',
    couleur: '#ff6f91',
  },
  {
    titre: 'The Mind',
    pitch: { fr: 'Le jeu de cartes coopératif, jouable en réseau, avec un joueur robot piloté par un modèle de machine learning.', en: 'The cooperative card game, playable over the network, with a bot player driven by a machine learning model.' },
    tech: { fr: 'C, Python, sockets TCP', en: 'C, Python, TCP sockets' },
    code: 'https://github.com/yanimohellebi26/the_mind',
    couleur: '#9b8cff',
  },
  {
    titre: 'Légendes Amazighes',
    pitch: { fr: 'Les mythes amazighs racontés dans un monde 3D à explorer.', en: 'Amazigh myths told through a 3D world to explore.' },
    tech: 'Unity',
    code: 'https://github.com/yanimohellebi26/Legendes_Amazighes',
    couleur: '#7dffa8',
  },
  {
    titre: 'Poisson',
    pitch: { fr: 'Un poisson en 3D, texturé, fait en TP de synthèse d\'images.', en: 'A textured 3D fish, made for a computer graphics lab.' },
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
