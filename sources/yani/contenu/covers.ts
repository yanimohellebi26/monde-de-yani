import data from './covers.json';

/** rempli par scripts/adresses-couvertures.mjs : page officielle de chaque œuvre, adresse de son image, extrait pour la musique */
const covers = data as Record<string, { img?: string; preview?: string; link?: string }>;

export function slug(...parts: string[]) {
  return parts
    .join(' ')
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
    .slice(0, 80);
}

export function cover(kind: string, ...parts: string[]) {
  return covers[`${kind}/${slug(...parts)}`];
}
