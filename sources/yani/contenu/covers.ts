import data from './covers.json';

/** filled by `npm run covers` : slug → local image path (and preview for music) */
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
