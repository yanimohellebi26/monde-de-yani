import { profil } from './profil';
import { anglais, t } from '../langue.js';

/**
 * Le statut du bureau : ce que je fais en ce moment.
 * Une seule source pour le panneau et pour les écrans 3D du bureau (Affiches.js).
 *
 * static/statut.json : { statut, detail, depuis, maintenant: { apprend, lit, ecoute, regarde } }.
 * `detail` et les champs de `maintenant` acceptent un texte, ou { "fr": "…", "en": "…" }.
 * Un champ vide n'est pas affiché.
 */

type Texte = string | { fr?: string; en?: string };

export interface Statut {
  statut: string;
  detail?: Texte;
  depuis?: string;
  maintenant?: { apprend?: Texte; lit?: Texte; ecoute?: Texte; regarde?: Texte };
}

/** icone : pour le panneau ; glyphe : pour les écrans 3D (dessinés sur canvas, sans émoji) */
export const STATUTS: Record<string, { titre: string; couleur: string; icone: string; glyphe: string }> = {
  code: { titre: anglais ? 'Coding' : 'En train de coder', couleur: '#7dffa8', icone: '💻', glyphe: '</>' },
  revision: { titre: anglais ? 'Revising' : 'En révision', couleur: '#ffb547', icone: '📖', glyphe: '✎' },
  revise: { titre: anglais ? 'Revising' : 'En révision', couleur: '#ffb547', icone: '📖', glyphe: '✎' },
  dehors: { titre: anglais ? 'Outside' : 'Dehors', couleur: '#5ee2e8', icone: '🌳', glyphe: '☀' },
  sport: { titre: anglais ? 'At the gym' : 'À la salle', couleur: '#ff7a2f', icone: '🏋️', glyphe: '▲' },
  dort: { titre: anglais ? 'Asleep' : 'Je dors', couleur: '#9b8cff', icone: '😴', glyphe: '☾' },
  cours: { titre: anglais ? 'In class' : 'En cours', couleur: '#ffd166', icone: '🎓', glyphe: '✦' },
};

export interface Live {
  s: Statut;
  /** null si le statut est inconnu (fichier absent ou illisible) */
  view: { titre: string; couleur: string; icone: string; glyphe: string } | null;
  github?: { repo: string; when: Date; msg: string };
}

/** un texte de statut.json dans la langue du jeu */
export function texte(v: Texte | undefined): string {
  if (!v) return '';
  return typeof v === 'string' ? v : t(v);
}

export function ago(d: Date) {
  const temps = d instanceof Date ? d.getTime() : NaN;
  if (Number.isNaN(temps)) return '';
  const m = Math.max(0, Math.round((Date.now() - temps) / 60000));
  const h = Math.round(m / 60);
  const j = Math.round(h / 24);
  if (anglais) {
    if (m < 1) return 'just now';
    if (m < 60) return `${m} min ago`;
    if (h < 24) return `${h} h ago`;
    return `${j} day${j > 1 ? 's' : ''} ago`;
  }
  if (m < 1) return 'à l\'instant';
  if (m < 60) return `il y a ${m} min`;
  if (h < 24) return `il y a ${h} h`;
  return `il y a ${j} jour${j > 1 ? 's' : ''}`;
}

/** profil.statutUrl ('/statut.json') rapporté à la base du site */
function adresse() {
  const url = profil.statutUrl || '/statut.json';
  return url.startsWith('/') ? import.meta.env.BASE_URL + url.slice(1) : url;
}

const FRAICHEUR = 5 * 60000;
let cache: Promise<Live> | null = null;
let charge = 0;

async function charger(): Promise<Live> {
  let s: Statut | null = null;
  try {
    const r = await fetch(`${adresse()}?t=${Date.now()}`, { cache: 'no-store' });
    if (r.ok) s = await r.json();
  } catch {
    /* hors ligne : statut inconnu */
  }
  let github: Live['github'];
  if (profil.github) {
    try {
      const r = await fetch(`https://api.github.com/users/${profil.github}/events/public?per_page=20`);
      if (r.ok) {
        const ev = (await r.json()) as any[];
        const push = ev.find((e) => e.type === 'PushEvent');
        const quand = push ? new Date(push.created_at) : null;
        if (push && quand && !Number.isNaN(quand.getTime())) {
          const commits = push.payload?.commits;
          github = {
            repo: String(push.repo?.name ?? '').split('/').pop() ?? '',
            when: quand,
            msg: Array.isArray(commits) && commits.length ? String(commits[commits.length - 1]?.message ?? '').split('\n')[0] : '',
          };
        }
      }
    } catch {
      /* hors ligne, ou limite de l'API atteinte */
    }
  }
  let view: Live['view'] = s ? STATUTS[s.statut] ?? null : null;
  if (github && Date.now() - github.when.getTime() < 45 * 60000) {
    view = STATUTS.code;
    s = { ...(s ?? { statut: 'code' }), statut: 'code', detail: t({ fr: `sur ${github.repo}`, en: `on ${github.repo}` }) };
  }
  return { s: s ?? { statut: '' }, view, github };
}

/**
 * statut.json, passé à « en train de coder » si j'ai poussé du code sur GitHub il y a moins de 45 minutes.
 * Gardé 5 minutes ; ne rejette jamais (statut inconnu en cas d'échec).
 */
export function loadStatus(): Promise<Live> {
  if (!cache || Date.now() - charge > FRAICHEUR) {
    charge = Date.now();
    cache = charger().catch(() => ({ s: { statut: '' }, view: null }));
  }
  return cache;
}
