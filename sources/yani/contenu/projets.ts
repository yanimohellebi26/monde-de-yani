/**
 * Projets de mon portfolio pro (yanimohellebi.tech), repris de son fichier src/data/projects.js :
 * titres, résumés et liens tels qu'ils y sont publiés, en français et en anglais.
 * vedette : les cinq projets mis en avant sur l'accueil du portfolio (affiches de l'île, prises rares à la pêche).
 * Régénéré par un script à partir du portfolio : ne pas réécrire les textes ici.
 */
export type Projet = {
    id: string, vedette: boolean, image: string, ratio: number, figure: boolean,
    demo: string | null, demoLabel: { fr: string, en: string } | null,
    depots: { label: string, url: string }[], fiche: string,
    fr: { titre: string, sous: string, resume: string, stack: string[] },
    en: { titre: string, sous: string, resume: string, stack: string[] },
}

export const projets: Projet[] = [
    {
        "id": "hemicycle-12",
        "vedette": true,
        "image": "yani/projets/hemicycle-12.webp",
        "figure": false,
        "demo": "https://hemicycle-12.vercel.app",
        "demoLabel": null,
        "depots": [
            {
                "label": "Hémicycle 12",
                "url": "https://github.com/yanimohellebi26/hemicycle-12"
            },
            {
                "label": "12 Angry Agents (v1)",
                "url": "https://github.com/yanimohellebi26/12_angry_man_geopol"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project/hemicycle-12",
        "fr": {
            "titre": "Hémicycle 12",
            "sous": "Simulation multi-agents de délibération politique française",
            "resume": "Douze commissaires IA, servis par sept fournisseurs de LLM et ancrés par RAG, débattent et votent des projets de loi de la présidentielle. Premier résultat de mon mémoire : les modèles devinent le vote d'un citoyen d'après son profil plus qu'ils ne le simulent.",
            "stack": [
                "Python",
                "FastAPI",
                "WebSocket",
                "LiteLLM",
                "Pydantic",
                "Qdrant",
                "PostgreSQL",
                "NetworkX",
                "D3.js",
                "Docker",
                "pytest",
                "GitHub Actions"
            ]
        },
        "en": {
            "titre": "Hémicycle 12",
            "sous": "Multi-agent simulation of French political deliberation",
            "resume": "Twelve AI commissioners, served by seven LLM providers and grounded by RAG, debate and vote on the bills of the French presidential race. First result of my thesis: asked to play citizens, the models guess the vote from the profile more than they simulate a voter.",
            "stack": [
                "Python",
                "FastAPI",
                "WebSocket",
                "LiteLLM",
                "Pydantic",
                "Qdrant",
                "PostgreSQL",
                "NetworkX",
                "D3.js",
                "Docker",
                "pytest",
                "GitHub Actions"
            ]
        },
        "ratio": 1.5
    },
    {
        "id": "course-assistant-m1",
        "vedette": true,
        "image": "yani/projets/course-assistant-m1.webp",
        "figure": false,
        "demo": "https://rag-master1.vercel.app",
        "demoLabel": {
            "en": "Offline demo",
            "fr": "Démo hors ligne"
        },
        "depots": [
            {
                "label": "RAG-Master1 (v1)",
                "url": "https://github.com/yanimohellebi26/RAG-Master1"
            },
            {
                "label": "RAG-M1 (v2)",
                "url": "https://github.com/yanimohellebi26/RAG-M1"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project/course-assistant-m1",
        "fr": {
            "titre": "Assistant de cours M1",
            "sous": "Du RAG évalué au multi-agents",
            "resume": "Assistant RAG sur les cours du master 1, avec recherche hybride et réponses sourcées : 84 % de score global sur 13 questions, notées par un juge LLM dont j'ai mesuré l'instabilité. Une seconde version confie chaque question à l'un de six agents spécialisés.",
            "stack": [
                "Python",
                "Flask",
                "FastAPI",
                "LangChain",
                "ChromaDB",
                "Qdrant",
                "OpenAI",
                "BGE-M3",
                "SDK GitHub Copilot",
                "MCP",
                "React",
                "Docker",
                "pytest",
                "GitHub Actions"
            ]
        },
        "en": {
            "titre": "M1 Course Assistant",
            "sous": "From evaluated RAG to multi-agent",
            "resume": "RAG assistant over Master 1 course material, with hybrid search and cited answers. It scores 84% overall on a set of 13 questions, graded by an LLM judge whose instability between runs I measured. A second version routes each question to one of six specialised agents.",
            "stack": [
                "Python",
                "Flask",
                "FastAPI",
                "LangChain",
                "ChromaDB",
                "Qdrant",
                "OpenAI",
                "BGE-M3",
                "GitHub Copilot SDK",
                "MCP",
                "React",
                "Docker",
                "pytest",
                "GitHub Actions"
            ]
        },
        "ratio": 1.6
    },
    {
        "id": "cine-agent",
        "vedette": false,
        "image": "yani/projets/cine-agent.webp",
        "figure": false,
        "demo": "https://cineagent-sigma.vercel.app",
        "demoLabel": null,
        "depots": [
            {
                "label": "GitHub",
                "url": "https://github.com/yanimohellebi26/cineAgent"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project#p-cine-agent",
        "fr": {
            "titre": "CineAgent",
            "sous": "Fins alternatives de films écrites par des agents",
            "resume": "On saisit un film, on choisit un twist, et cinq agents LangGraph écrivent une autre fin en direct : recherche sur Wikipédia, plan, écriture, critique notée et mise en forme.",
            "stack": [
                "Python",
                "LangGraph",
                "LangChain",
                "FastAPI",
                "SSE",
                "SQLAlchemy",
                "API Wikipédia",
                "Gemini (Vertex AI)",
                "Next.js 16",
                "React 19",
                "Tailwind CSS",
                "pytest",
                "GitHub Actions",
                "Docker",
                "Vercel"
            ]
        },
        "en": {
            "titre": "CineAgent",
            "sous": "Alternate film endings written by agents",
            "resume": "Enter a film, pick a twist, and five LangGraph agents write another ending live: Wikipedia lookup, plan, writing, scored critique and layout.",
            "stack": [
                "Python",
                "LangGraph",
                "LangChain",
                "FastAPI",
                "SSE",
                "SQLAlchemy",
                "Wikipedia API",
                "Gemini (Vertex AI)",
                "Next.js 16",
                "React 19",
                "Tailwind CSS",
                "pytest",
                "GitHub Actions",
                "Docker",
                "Vercel"
            ]
        },
        "ratio": 1.6
    },
    {
        "id": "lyon",
        "vedette": true,
        "image": "yani/projets/lyon.webp",
        "figure": false,
        "demo": "https://lyon-inky.vercel.app/fr",
        "demoLabel": null,
        "depots": [
            {
                "label": "GitHub",
                "url": "https://github.com/yanimohellebi26/LyonByNight"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project/lyon",
        "fr": {
            "titre": "Lyon Night Guide",
            "sous": "Guide des nuits lyonnaises avec assistant LLM",
            "resume": "Guide de 791 bars et clubs lyonnais sur une carte Mapbox, avec filtres, comparateur et agenda hebdomadaire. L'assistant cherche d'abord dans les lieux locaux, puis un modèle rédige une réponse limitée à ces lieux. 108 tests unitaires et des tests de bout en bout.",
            "stack": [
                "Next.js 16",
                "React 19",
                "TypeScript",
                "Tailwind CSS v4",
                "shadcn/ui",
                "Mapbox GL JS",
                "Vercel AI SDK",
                "Gemini",
                "OpenAI",
                "Supabase",
                "next-intl",
                "Vitest",
                "Playwright"
            ]
        },
        "en": {
            "titre": "Lyon Night Guide",
            "sous": "Nightlife guide with an LLM assistant",
            "resume": "Online guide to 791 bars and clubs in Lyon on a Mapbox map, with filters, a comparison view and a weekly events calendar. The assistant searches the local venues first, then a model writes an answer limited to them. 108 unit tests and end-to-end tests cover it.",
            "stack": [
                "Next.js 16",
                "React 19",
                "TypeScript",
                "Tailwind CSS v4",
                "shadcn/ui",
                "Mapbox GL JS",
                "Vercel AI SDK",
                "Gemini",
                "OpenAI",
                "Supabase",
                "next-intl",
                "Vitest",
                "Playwright"
            ]
        },
        "ratio": 1.722
    },
    {
        "id": "pontifex",
        "vedette": false,
        "image": "yani/projets/pontifex.webp",
        "figure": false,
        "demo": null,
        "demoLabel": null,
        "depots": [
            {
                "label": "GitHub",
                "url": "https://github.com/yanimohellebi26/crypto"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project#p-pontifex",
        "fr": {
            "titre": "Pontifex",
            "sous": "Chiffre de Solitaire et assistant RAG",
            "resume": "Le chiffrement par flux Solitaire de Bruce Schneier dans une application Streamlit : chiffrement, démonstration pas à pas des opérations sur le paquet et analyse statistique du flux de clés, avec un assistant RAG qui répond à partir de l'article de Schneier.",
            "stack": [
                "Python",
                "Streamlit",
                "Google Gemini",
                "ChromaDB",
                "NumPy",
                "SciPy",
                "pandas",
                "Plotly",
                "Pillow",
                "pytest",
                "GitHub Actions"
            ]
        },
        "en": {
            "titre": "Pontifex",
            "sous": "Solitaire cipher and RAG assistant",
            "resume": "Bruce Schneier's Solitaire stream cipher in a Streamlit app: encryption, a step-by-step demo of the deck operations and a statistical analysis of the keystream, with a RAG assistant that answers from Schneier's paper.",
            "stack": [
                "Python",
                "Streamlit",
                "Google Gemini",
                "ChromaDB",
                "NumPy",
                "SciPy",
                "pandas",
                "Plotly",
                "Pillow",
                "pytest",
                "GitHub Actions"
            ]
        },
        "ratio": 1.818
    },
    {
        "id": "book-rec",
        "vedette": false,
        "image": "yani/projets/book-rec.webp",
        "figure": false,
        "demo": "https://recommendation-livre.vercel.app/",
        "demoLabel": null,
        "depots": [
            {
                "label": "GitHub",
                "url": "https://github.com/yanimohellebi26/recommendation-livre"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project#p-book-rec",
        "fr": {
            "titre": "BookBot",
            "sous": "Recommandation de livres",
            "resume": "Recommandation de livres, en ligne.",
            "stack": [
                "Python",
                "FastAPI",
                "Gemini",
                "API OpenAI",
                "API Open Library",
                "React",
                "Vite",
                "pytest",
                "GitHub Actions",
                "Vercel",
                "Render"
            ]
        },
        "en": {
            "titre": "BookBot",
            "sous": "Book recommendations",
            "resume": "Book recommendations, online.",
            "stack": [
                "Python",
                "FastAPI",
                "Gemini",
                "OpenAI API",
                "Open Library API",
                "React",
                "Vite",
                "pytest",
                "GitHub Actions",
                "Vercel",
                "Render"
            ]
        },
        "ratio": 1.6
    },
    {
        "id": "xai-graph",
        "vedette": true,
        "image": "yani/projets/xai-graph.webp",
        "figure": true,
        "demo": "https://xai-graph-neo4j.vercel.app",
        "demoLabel": null,
        "depots": [
            {
                "label": "GitHub",
                "url": "https://github.com/yanimohellebi26/xai-graph-neo4j"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project/xai-graph",
        "fr": {
            "titre": "XAI sur graphe",
            "sous": "Expliquer une prédiction avec Neo4j",
            "resume": "Sur un graphe Neo4j de films, j'ai comparé sept façons d'expliquer une prédiction de lien, face à un modèle transparent et à une boîte noire. Résultat : la qualité d'une explication dépend d'abord de la redondance des chemins.",
            "stack": [
                "Neo4j 5.26",
                "Graph Data Science",
                "Cypher",
                "Python",
                "NumPy",
                "pandas",
                "scikit-learn",
                "pytest",
                "Docker Compose",
                "Google Colab",
                "GitHub Actions"
            ]
        },
        "en": {
            "titre": "XAI on Graphs",
            "sous": "Explaining link predictions with Neo4j",
            "resume": "On a Neo4j graph of films, I compared seven ways of explaining a link prediction, against a transparent model and a black box. The finding: explanation quality depends first on path redundancy.",
            "stack": [
                "Neo4j 5.26",
                "Graph Data Science",
                "Cypher",
                "Python",
                "NumPy",
                "pandas",
                "scikit-learn",
                "pytest",
                "Docker Compose",
                "Google Colab",
                "GitHub Actions"
            ]
        },
        "ratio": 2.553
    },
    {
        "id": "point-cloud-3d",
        "vedette": false,
        "image": "yani/projets/point-cloud-3d.webp",
        "figure": false,
        "demo": "https://segmentation-semantique.vercel.app",
        "demoLabel": {
            "en": "Demo: city",
            "fr": "Démo : ville"
        },
        "depots": [
            {
                "label": "Ville",
                "url": "https://github.com/yanimohellebi26/segmentation-semantique"
            },
            {
                "label": "Maisons",
                "url": "https://github.com/yanimohellebi26/reconnaissance_maison-nuage-de-points"
            },
            {
                "label": "Cubes",
                "url": "https://github.com/yanimohellebi26/segmentation-face-cube"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project#p-point-cloud-3d",
        "fr": {
            "titre": "Vision 3D sur nuages de points",
            "sous": "Scènes urbaines, maisons, cubes",
            "resume": "Trois projets de segmentation sémantique point par point, commencés pendant un stage de recherche (LE2I, Université de Bourgogne).",
            "stack": [
                "Python",
                "PyTorch",
                "PointNet",
                "PointNet++",
                "KPConv",
                "ONNX Runtime Web",
                "Blender (API Python)",
                "NumPy",
                "Matplotlib"
            ]
        },
        "en": {
            "titre": "3D Vision on Point Clouds",
            "sous": "Urban scenes, houses, cubes",
            "resume": "Three per-point semantic segmentation projects, started during a research internship (LE2I, Université de Bourgogne).",
            "stack": [
                "Python",
                "PyTorch",
                "PointNet",
                "PointNet++",
                "KPConv",
                "ONNX Runtime Web",
                "Blender (Python API)",
                "NumPy",
                "Matplotlib"
            ]
        },
        "ratio": 1.6
    },
    {
        "id": "cheat",
        "vedette": false,
        "image": "yani/projets/cheat.webp",
        "figure": true,
        "demo": null,
        "demoLabel": null,
        "depots": [
            {
                "label": "GitHub",
                "url": "https://github.com/yanimohellebi26/detection_triche"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project#p-cheat",
        "fr": {
            "titre": "Aide à la surveillance d'examen",
            "sous": "Analyse vidéo",
            "resume": "Application FastAPI + React qui analyse la vidéo d'un examen et liste les passages horodatés à faire vérifier par un surveillant : candidat hors champ, plusieurs visages, visage très proche, tête tournée.",
            "stack": [
                "Python",
                "FastAPI",
                "OpenCV (YuNet",
                "ONNX)",
                "NumPy",
                "React",
                "Vite",
                "pytest",
                "GitHub Actions"
            ]
        },
        "en": {
            "titre": "Exam Proctoring Assistant",
            "sous": "Video analysis",
            "resume": "FastAPI + React app that analyses an exam video and lists timestamped passages a human proctor should review: candidate out of frame, several faces, face very close to the camera, head turned.",
            "stack": [
                "Python",
                "FastAPI",
                "OpenCV (YuNet",
                "ONNX)",
                "NumPy",
                "React",
                "Vite",
                "pytest",
                "GitHub Actions"
            ]
        },
        "ratio": 1.331
    },
    {
        "id": "spam",
        "vedette": false,
        "image": "yani/projets/spam.webp",
        "figure": true,
        "demo": "https://colab.research.google.com/github/yanimohellebi26/detecteur-spam/blob/main/demo.ipynb",
        "demoLabel": {
            "en": "Colab notebook",
            "fr": "Notebook Colab"
        },
        "depots": [
            {
                "label": "GitHub",
                "url": "https://github.com/yanimohellebi26/detecteur-spam"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project#p-spam",
        "fr": {
            "titre": "Détecteur de spam SMS",
            "sous": "Avec un bot Telegram",
            "resume": "Classifieur de spam SMS servi par un bot Telegram.",
            "stack": [
                "Python",
                "scikit-learn",
                "NLTK",
                "pandas",
                "Matplotlib",
                "python-telegram-bot",
                "pytest",
                "GitHub Actions"
            ]
        },
        "en": {
            "titre": "SMS Spam Detector",
            "sous": "With a Telegram bot",
            "resume": "SMS spam classifier served through a Telegram bot.",
            "stack": [
                "Python",
                "scikit-learn",
                "NLTK",
                "pandas",
                "Matplotlib",
                "python-telegram-bot",
                "pytest",
                "GitHub Actions"
            ]
        },
        "ratio": 2.215
    },
    {
        "id": "unbiased-reviews",
        "vedette": false,
        "image": "yani/projets/unbiased-reviews.webp",
        "figure": false,
        "demo": "https://neutraview.vercel.app",
        "demoLabel": null,
        "depots": [
            {
                "label": "NeutraView",
                "url": "https://github.com/yanimohellebi26/NeutraView"
            },
            {
                "label": "RAWVIEW",
                "url": "https://github.com/yanimohellebi26/review"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project#p-unbiased-reviews",
        "fr": {
            "titre": "Avis de films sans biais",
            "sous": "NeutraView et RAWVIEW",
            "resume": "Lire ou écrire des avis sans subir l'opinion des autres.",
            "stack": [
                "Python",
                "FastAPI",
                "Pydantic",
                "OpenAI",
                "SQLAlchemy",
                "PostgreSQL",
                "React",
                "Vite",
                "SvelteKit",
                "TypeScript",
                "Docker Compose",
                "pytest",
                "GitHub Actions"
            ]
        },
        "en": {
            "titre": "Unbiased Film Reviews",
            "sous": "NeutraView and RAWVIEW",
            "resume": "Reading or writing reviews without the pull of other people's opinion.",
            "stack": [
                "Python",
                "FastAPI",
                "Pydantic",
                "OpenAI",
                "SQLAlchemy",
                "PostgreSQL",
                "React",
                "Vite",
                "SvelteKit",
                "TypeScript",
                "Docker Compose",
                "pytest",
                "GitHub Actions"
            ]
        },
        "ratio": 1.827
    },
    {
        "id": "subsense",
        "vedette": false,
        "image": "yani/projets/subsense.webp",
        "figure": false,
        "demo": null,
        "demoLabel": null,
        "depots": [
            {
                "label": "GitHub",
                "url": "https://github.com/yanimohellebi26/instagram-video"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project#p-subsense",
        "fr": {
            "titre": "SubSense",
            "sous": "Analyse du discours de vidéos Instagram",
            "resume": "On colle le lien d'un reel Instagram : l'application transcrit le discours, puis un LLM en résume les thèmes, le ton et le style.",
            "stack": [
                "Python",
                "FastAPI",
                "yt-dlp",
                "FFmpeg",
                "API OpenAI (reconnaissance vocale",
                "GPT-4o mini)",
                "React",
                "Vite",
                "pytest",
                "Vitest",
                "GitHub Actions"
            ]
        },
        "en": {
            "titre": "SubSense",
            "sous": "Speech analysis of Instagram videos",
            "resume": "Paste an Instagram reel link: the app transcribes the speech, then an LLM sums up its themes, tone and style.",
            "stack": [
                "Python",
                "FastAPI",
                "yt-dlp",
                "FFmpeg",
                "OpenAI API (speech-to-text",
                "GPT-4o mini)",
                "React",
                "Vite",
                "pytest",
                "Vitest",
                "GitHub Actions"
            ]
        },
        "ratio": 2.5
    },
    {
        "id": "serie",
        "vedette": false,
        "image": "yani/projets/serie.webp",
        "figure": false,
        "demo": "https://gym-static-kohl.vercel.app/?visiteur",
        "demoLabel": null,
        "depots": [
            {
                "label": "GitHub",
                "url": "https://github.com/yanimohellebi26/gym-static"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project#p-serie",
        "fr": {
            "titre": "SÉRIE.",
            "sous": "Carnet de musculation mobile",
            "resume": "Carnet de musculation pour téléphone, en PWA et en application Android/iOS (Capacitor) : routines, saisie des séries à côté de la séance précédente, minuteur de repos, records et courbes de progression sur 646 exercices.",
            "stack": [
                "JavaScript",
                "esbuild",
                "Supabase (Auth",
                "PostgreSQL",
                "RLS)",
                "Capacitor",
                "MediaPipe",
                "API Gemini",
                "Vercel",
                "Playwright",
                "axe-core",
                "GitHub Actions"
            ]
        },
        "en": {
            "titre": "SÉRIE.",
            "sous": "Mobile workout log",
            "resume": "Phone-first workout log, as a PWA and an Android/iOS app (Capacitor): routines, set logging next to the previous session, rest timer, records and progress charts over 646 exercises.",
            "stack": [
                "JavaScript",
                "esbuild",
                "Supabase (Auth",
                "PostgreSQL",
                "RLS)",
                "Capacitor",
                "MediaPipe",
                "Gemini API",
                "Vercel",
                "Playwright",
                "axe-core",
                "GitHub Actions"
            ]
        },
        "ratio": 1.818
    },
    {
        "id": "ais",
        "vedette": true,
        "image": "yani/projets/ais.webp",
        "figure": false,
        "demo": "https://sea-sight-delta.vercel.app",
        "demoLabel": null,
        "depots": [
            {
                "label": "GitHub",
                "url": "https://github.com/yanimohellebi26/ais"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project/ais",
        "fr": {
            "titre": "Sea Sight",
            "sous": "Plateforme de trafic maritime AIS",
            "resume": "Plateforme d'équipe (neuf contributeurs) sur le trafic maritime de la NOAA. Ma part : le socle frontend et Docker, les comptes, et le modèle qui prédit les dix prochaines minutes d'un navire. Premier entraînement : 4,4 km d'erreur moyenne, surapprentissage diagnostiqué.",
            "stack": [
                "Java 17",
                "Spring Boot 3",
                "React 19",
                "TypeScript",
                "MapLibre",
                "Python",
                "FastAPI",
                "Celery",
                "PostgreSQL 16",
                "PostGIS",
                "PyTorch",
                "Docker Compose",
                "Prometheus",
                "Grafana",
                "GitHub Actions"
            ]
        },
        "en": {
            "titre": "Sea Sight",
            "sous": "AIS maritime traffic platform",
            "resume": "Team platform (nine contributors) that maps NOAA ship traffic data. My part: the front-end and Docker setup, accounts and roles, and the model that predicts a ship's next ten minutes. Its first run is 4.4 km off on average, with an overfitting that I diagnosed.",
            "stack": [
                "Java 17",
                "Spring Boot 3",
                "React 19",
                "TypeScript",
                "MapLibre",
                "Python",
                "FastAPI",
                "Celery",
                "PostgreSQL 16",
                "PostGIS",
                "PyTorch",
                "Docker Compose",
                "Prometheus",
                "Grafana",
                "GitHub Actions"
            ]
        },
        "ratio": 1.6
    },
    {
        "id": "movie-card",
        "vedette": false,
        "image": "yani/projets/movie-card.webp",
        "figure": false,
        "demo": "https://moviecard-seven.vercel.app/visiteur",
        "demoLabel": null,
        "depots": [
            {
                "label": "GitHub",
                "url": "https://github.com/yanimohellebi26/MovieCard"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project#p-movie-card",
        "fr": {
            "titre": "MovieCard",
            "sous": "Devenir cinéphile, carte après carte",
            "resume": "Une plateforme pour apprendre le cinéma mondial : 341 films de 1920 à aujourd'hui, des suggestions vers les genres et les pays encore inexplorés, et une carte à collectionner générée pour chaque film vu.",
            "stack": [
                "Next.js 16",
                "React 19",
                "TypeScript",
                "Tailwind CSS",
                "Framer Motion",
                "Recharts",
                "Supabase (Auth",
                "RLS)",
                "API TMDB",
                "Gemini",
                "Claude",
                "Vitest",
                "Vercel"
            ]
        },
        "en": {
            "titre": "MovieCard",
            "sous": "Learning world cinema, one card at a time",
            "resume": "A platform for learning world cinema: 341 films from 1920 to today, suggestions that steer you toward genres and countries you have not explored, and a collectible card generated for every film watched.",
            "stack": [
                "Next.js 16",
                "React 19",
                "TypeScript",
                "Tailwind CSS",
                "Framer Motion",
                "Recharts",
                "Supabase (Auth",
                "RLS)",
                "TMDB API",
                "Gemini",
                "Claude",
                "Vitest",
                "Vercel"
            ]
        },
        "ratio": 1.6
    },
    {
        "id": "portfolio",
        "vedette": false,
        "image": "yani/projets/portfolio.webp",
        "figure": false,
        "demo": "https://www.yanimohellebi.tech",
        "demoLabel": null,
        "depots": [
            {
                "label": "GitHub",
                "url": "https://github.com/yanimohellebi26/portfolio"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project#p-portfolio",
        "fr": {
            "titre": "Portfolio",
            "sous": "Ce site et son assistant",
            "resume": "Le site que vous parcourez : application React bilingue FR/EN, thèmes clair et sombre, palette de commandes (Ctrl+K) et liste de projets filtrable.",
            "stack": [
                "React",
                "Tailwind CSS",
                "Express",
                "Vercel Functions",
                "OpenAI API",
                "Jest"
            ]
        },
        "en": {
            "titre": "Portfolio",
            "sous": "This website and its assistant",
            "resume": "The site you are browsing: a bilingual FR/EN React app with light and dark themes, a command palette (Ctrl+K) and a filterable project list.",
            "stack": [
                "React",
                "Tailwind CSS",
                "Express",
                "Vercel Functions",
                "OpenAI API",
                "Jest"
            ]
        },
        "ratio": 1.6
    },
    {
        "id": "bucket-sort",
        "vedette": false,
        "image": "yani/projets/bucket-sort.webp",
        "figure": true,
        "demo": null,
        "demoLabel": null,
        "depots": [
            {
                "label": "GitHub",
                "url": "https://github.com/yanimohellebi26/Bucket_Sort"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project#p-bucket-sort",
        "fr": {
            "titre": "Bucket sort distribué",
            "sous": "Avec MPI",
            "resume": "Implémentation distribuée du Bucket Sort via MPI.",
            "stack": [
                "C",
                "MPI",
                "OpenMPI",
                "Python",
                "Matplotlib",
                "Bash"
            ]
        },
        "en": {
            "titre": "Distributed Bucket Sort",
            "sous": "With MPI",
            "resume": "Distributed implementation of Bucket Sort using MPI for parallel processing.",
            "stack": [
                "C",
                "MPI",
                "OpenMPI",
                "Python",
                "Matplotlib",
                "Bash"
            ]
        },
        "ratio": 2.846
    },
    {
        "id": "graph-color",
        "vedette": false,
        "image": "yani/projets/graph-color.webp",
        "figure": true,
        "demo": null,
        "demoLabel": null,
        "depots": [],
        "fiche": "https://www.yanimohellebi.tech/project#p-graph-color",
        "fr": {
            "titre": "Coloration de graphes",
            "sous": "Greedy contre DSatur",
            "resume": "Étude comparative d'algorithmes de coloration : Greedy vs DSatur.",
            "stack": [
                "Java",
                "Théorie des Graphes",
                "DSatur",
                "Greedy",
                "Benchmarks CSV"
            ]
        },
        "en": {
            "titre": "Graph Colouring",
            "sous": "Greedy against DSatur",
            "resume": "Comparative study of graph colouring algorithms: Greedy vs DSatur.",
            "stack": [
                "Java",
                "Graph Theory",
                "DSatur",
                "Greedy",
                "CSV Benchmarking"
            ]
        },
        "ratio": 1.0
    },
    {
        "id": "boutique-fleurs",
        "vedette": false,
        "image": "yani/projets/boutique-fleurs.webp",
        "figure": false,
        "demo": null,
        "demoLabel": null,
        "depots": [
            {
                "label": "GitHub",
                "url": "https://github.com/yanimohellebi26/boutique-roses"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project#p-boutique-fleurs",
        "fr": {
            "titre": "Boutique de fleurs",
            "sous": "Boutique de bureau en Java",
            "resume": "Projet d'équipe (4 personnes) en génie logiciel : une boutique de fleuriste pour le bureau, en Java Swing, construite autour des patrons MVC, DAO et Observateur.",
            "stack": [
                "Java 21",
                "Swing",
                "SQLite (JDBC)",
                "Maven",
                "JUnit 5",
                "Mockito",
                "JaCoCo",
                "GitHub Actions"
            ]
        },
        "en": {
            "titre": "Flower Shop",
            "sous": "Desktop shop in Java",
            "resume": "Team project (4 people) for a software engineering course: a desktop shop for a florist in Java Swing, built around the MVC, DAO and Observer patterns.",
            "stack": [
                "Java 21",
                "Swing",
                "SQLite (JDBC)",
                "Maven",
                "JUnit 5",
                "Mockito",
                "JaCoCo",
                "GitHub Actions"
            ]
        },
        "ratio": 1.786
    },
    {
        "id": "shield",
        "vedette": false,
        "image": "yani/projets/shield.webp",
        "figure": false,
        "demo": "https://shield-game-five.vercel.app",
        "demoLabel": null,
        "depots": [
            {
                "label": "GitHub",
                "url": "https://github.com/yanimohellebi26/shield"
            }
        ],
        "fiche": "https://www.yanimohellebi.tech/project#p-shield",
        "fr": {
            "titre": "SHIELD",
            "sous": "Jeu de cartes et de bluff en ligne",
            "resume": "Adaptation web d'un jeu de cartes maison, de 2 à 8 joueurs, contre l'ordinateur ou en ligne.",
            "stack": [
                "TypeScript",
                "React",
                "Vite",
                "React Three Fiber (Three.js)",
                "Zustand",
                "GSAP",
                "Colyseus",
                "Node.js",
                "Express",
                "Vitest",
                "fast-check",
                "Playwright",
                "Vercel",
                "Render"
            ]
        },
        "en": {
            "titre": "SHIELD",
            "sous": "Online card and bluff game",
            "resume": "Web adaptation of a house card game for 2 to 8 players, against the computer or online.",
            "stack": [
                "TypeScript",
                "React",
                "Vite",
                "React Three Fiber (Three.js)",
                "Zustand",
                "GSAP",
                "Colyseus",
                "Node.js",
                "Express",
                "Vitest",
                "fast-check",
                "Playwright",
                "Vercel",
                "Render"
            ]
        },
        "ratio": 1.778
    }
]
