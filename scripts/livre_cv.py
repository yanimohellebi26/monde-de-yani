"""Les deux pages du livre du CV (blender/bellecour.py, livre()) : à gauche l'accroche de l'ancienne affiche, à droite
le CV public tel quel (static/yani/cv/cv-*.webp). Sortie : static/yani/affiches/livre-fr.webp et livre-en.webp.

    python3 scripts/livre_cv.py        (Chrome installé, Pillow)
"""
import os
import subprocess
import tempfile

from PIL import Image

ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Y = os.path.join(ICI, "static", "yani")
L, H = 2360, 1652                                   # 5,5 × 3,85 m
TEXTES = {
    "fr": ("Ingénieur IA", "Agents LLM, RAG, évaluation",
           ["Master 2 IASD, Université Paris Dauphine&#8288;–&#8288;PSL", "Ingénieur R&amp;D IA en alternance, Siemens Digital Industries Software",
            "Classé 1<sup>er</sup> de la promotion en Master 1"], "Disponible en septembre 2027", "Paris &amp; Lyon"),
    "en": ("AI Engineer", "LLM agents, RAG, evaluation",
           ["Master 2 IASD, Université Paris Dauphine&#8288;–&#8288;PSL", "AI R&amp;D Engineer (apprenticeship), Siemens Digital Industries Software",
            "Ranked 1st in the Master 1 cohort"], "Available September 2027", "Paris &amp; Lyon, France"),
}


def page(lg):
    metier, sujets, faits, dispo, ville = TEXTES[lg]
    return f"""<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="file://{Y}/polices/polices.css">
<style>
*{{box-sizing:border-box;margin:0}} body{{width:{L}px;height:{H}px;background:#f6eedb;position:relative;overflow:hidden;color:#16264f}}
.g{{position:absolute;left:0;top:0;width:50%;height:100%;padding:120px 120px 0 130px;font-family:'Bricolage Grotesque'}}
.g:before{{content:'';position:absolute;inset:52px 70px 52px 56px;border:5px solid #b98a2f}}
h1{{font:600 208px/0.98 Fraunces;letter-spacing:-5px}}
h2{{font-weight:800;font-size:112px;line-height:1.05;margin-top:62px;color:#a8362b}}
p{{font-size:59px;font-weight:600;margin-top:14px}}
ul{{list-style:none;padding:0;margin-top:52px}} li{{font-size:44px;line-height:1.22;font-weight:500;margin-top:24px;padding-left:46px;position:relative}}
li:before{{content:'';position:absolute;left:4px;top:19px;width:20px;height:20px;background:#b98a2f;transform:rotate(45deg)}}
sup{{font-size:.62em;line-height:0}}
b{{display:inline-block;margin-top:62px;background:#16264f;color:#f6eedb;font-size:58px;font-weight:800;padding:24px 42px 28px}}
.v{{position:absolute;bottom:104px;left:130px;font-size:46px;font-weight:600}}
.d{{position:absolute;right:0;top:0;width:50%;height:100%;mix-blend-mode:multiply}}
.pli{{position:absolute;left:50%;top:0;width:260px;height:100%;transform:translateX(-50%);background:linear-gradient(90deg,#0000,#4a35181f 38%,#4a351870 50%,#4a35181f 62%,#0000)}}
</style><div class=g><h1>Yani<br>Mohellebi</h1><h2>{metier}</h2><p>{sujets}</p><ul>{''.join(f'<li>{f}</li>' for f in faits)}</ul><b>{dispo}</b>
<div class=v>{ville}<br>yanimohellebi.tech</div></div><img class=d src="file://{Y}/cv/cv-{lg}.webp"><div class=pli></div>"""


for lg in TEXTES:
    with tempfile.TemporaryDirectory() as d:
        html, png = os.path.join(d, "p.html"), os.path.join(d, "p.png")
        open(html, "w").write(page(lg))
        subprocess.run(["google-chrome", "--headless=new", "--disable-gpu", "--allow-file-access-from-files", "--hide-scrollbars", f"--user-data-dir={d}/profil",
                        f"--window-size={L},{H + 200}", "--virtual-time-budget=4000", f"--screenshot={png}", "file://" + html], check=True, capture_output=True)
        Image.open(png).convert("RGB").crop((0, 0, L, H)).save(os.path.join(Y, "affiches", f"livre-{lg}.webp"), quality=84, method=6)
