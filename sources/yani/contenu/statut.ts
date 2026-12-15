import { profil } from './profil';
import { anglais } from '../langue.js';

export interface Statut {
  statut: string;
  detail?: string;
  depuis?: string;
  maintenant?: { apprend?: string; lit?: string; ecoute?: string; regarde?: string };
}

export const STATUTS: Record<string, { titre: string; couleur: string; icone: string }> = {
  code: { titre: anglais ? 'Coding' : 'En train de coder', couleur: '#7dffa8', icone: '💻' },
  revision: { titre: anglais ? 'Revising' : 'En révision', couleur: '#ffb547', icone: '📖' },
  revise: { titre: anglais ? 'Revising' : 'En révision', couleur: '#ffb547', icone: '📖' },
  dehors: { titre: anglais ? 'Outside' : 'Dehors', couleur: '#5ee2e8', icone: '🌳' },
  sport: { titre: anglais ? 'At the gym' : 'À la salle', couleur: '#ff7a2f', icone: '🏋️' },
  dort: { titre: anglais ? 'Asleep' : 'Je dors', couleur: '#9b8cff', icone: '😴' },
  cours: { titre: anglais ? 'In class' : 'En cours', couleur: '#ffd166', icone: '🎓' },
};

export interface Live {
  s: Statut;
  view: { titre: string; couleur: string; icone: string };
  github?: { repo: string; when: Date; msg: string };
}

export function ago(d: Date) {
  const m = Math.round((Date.now() - d.getTime()) / 60000);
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

let cache: Promise<Live> | null = null;

/** manual status from statut.json, upgraded to "coding" when a public push is recent */
export function loadStatus(): Promise<Live> {
  if (cache) return cache;
  cache = (async () => {
    let s: Statut = { statut: 'code', detail: '' };
    try {
      const r = await fetch(profil.statutUrl, { cache: 'no-store' });
      if (r.ok) s = await r.json();
    } catch {
      /* keep the default */
    }
    let github: Live['github'];
    if (profil.github) {
      try {
        const r = await fetch(`https://api.github.com/users/${profil.github}/events/public?per_page=20`);
        if (r.ok) {
          const ev = (await r.json()) as any[];
          const push = ev.find((e) => e.type === 'PushEvent');
          if (push) {
            github = {
              repo: String(push.repo?.name ?? '').split('/').pop() ?? '',
              when: new Date(push.created_at),
              msg: push.payload?.commits?.[push.payload.commits.length - 1]?.message?.split('\n')[0] ?? '',
            };
          }
        }
      } catch {
        /* offline or rate limited */
      }
    }
    let view = STATUTS[s.statut] ?? { titre: s.statut, couleur: '#e8eef9', icone: '•' };
    if (github && Date.now() - github.when.getTime() < 45 * 60000) {
      view = STATUTS.code;
      s = { ...s, statut: 'code', detail: `sur ${github.repo}` };
    }
    return { s, view, github };
  })();
  return cache;
}
