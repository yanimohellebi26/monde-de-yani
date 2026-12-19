/**
 * Toi, ton perso et ta voiture. Les couleurs sont en hexadécimal.
 * Un lien laissé vide ('') n'apparaît pas sur le site.
 */
export const profil = {
  prenom: 'Yani',
  titreSite: 'Le monde de Yani',
  /** une phrase sur l'écran d'accueil ; écris-la avec tes mots */
  accroche: "Une île, neuf bâtiments : mes livres, mes films, ma musique, mes dessins, mes PR à la salle et le reste. Prends la voiture et fais le tour.",
  liens: {
    portfolioPro: 'https://www.yanimohellebi.tech',
    github: 'https://github.com/yanimohellebi26',
    /** contact, tels qu'imprimés sur le CV public (static/yani/cv/) ; affichés dans la fiche CV */
    email: 'yanimohellebi@gmail.com',
    linkedin: 'https://www.linkedin.com/in/yani-m',
    instagram: '',
    letterboxd: '',
    goodreads: '',
    myanimelist: '',
    spotify: '',
    strava: '',
  },
  /** ton personnage quand tu sors de la voiture */
  perso: {
    peau: '#b9825a',
    cheveux: '#17110d',
    haut: '#2f6bff',
    bas: '#1f2a44',
    chaussures: '#f2f2f2',
    rollers: '#ffb547',
  },
  voiture: {
    carrosserie: '#2f6bff',
    toit: '#f2f5ff',
    jantes: '#ffb547',
  },
  /** adresse du fichier de statut (bureau) : '/statut.json' est dans public/ */
  statutUrl: '/statut.json',
  /** pseudo GitHub pour montrer ton dernier commit au bureau ('' pour couper) */
  github: 'yanimohellebi26',
};
