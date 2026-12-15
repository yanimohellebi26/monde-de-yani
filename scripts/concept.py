"""
Génère une image de concept avec Nano Banana (Gemini, Vertex AI).

    python3 scripts/concept.py concepts/ile.png "prompt..." [image_de_reference.png ...]

La clé vient de VERTEX_API_KEY / VERTEX_PROJECT (variables d'environnement, ou le
fichier indiqué par GEMINI_ENV). Une image à la fois : le quota par minute est bas.
"""
import base64, json, os, sys, time, urllib.request

MODEL = os.environ.get("CONCEPT_MODEL", "gemini-nano-banana-3")


def load_env():
    path = os.environ.get("GEMINI_ENV")
    if path and os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip().replace("\r", "")
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k, v.strip().strip('"'))
    return os.environ["VERTEX_API_KEY"], os.environ["VERTEX_PROJECT"]


def main():
    out, prompt, refs = sys.argv[1], sys.argv[2], sys.argv[3:]
    key, project = load_env()
    parts = []
    for r in refs:
        mime = "image/png" if r.endswith(".png") else "image/jpeg"
        parts.append({"inlineData": {"mimeType": mime, "data": base64.b64encode(open(r, "rb").read()).decode()}})
    parts.append({"text": prompt})
    body = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": os.environ.get("RATIO", "16:9")}},
    }
    url = f"https://aiplatform.googleapis.com/v1/projects/{project}/locations/global/publishers/google/models/{MODEL}:generateContent"
    for attempt in range(4):
        req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            data = json.load(urllib.request.urlopen(req, timeout=180))
            break
        except urllib.error.HTTPError as e:
            msg = e.read().decode()[:300]
            if e.code == 429 and attempt < 3:
                time.sleep(20 * (attempt + 1))
                continue
            sys.exit(f"HTTP {e.code}: {msg}")
    for p in data["candidates"][0]["content"]["parts"]:
        if "inlineData" in p:
            os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
            open(out, "wb").write(base64.b64decode(p["inlineData"]["data"]))
            print("ok", out)
            return
    sys.exit("pas d'image dans la réponse: " + json.dumps(data)[:300])


if __name__ == "__main__":
    main()
