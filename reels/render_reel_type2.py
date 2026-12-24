#!/usr/bin/env python3
"""Rendu d'un « Réel type 2 » (consigne 12) : DA du modèle reference/type2/modele.mp4, couleurs et typos du classique.

    python3 reels/render_reel_type2.py sorties/<dossier>/script.json sorties/<dossier>/reel.mp4 [--force] [--apercu 1,6,12]

Script (JSON) :
  titre, musique, duree,
  titre_accroche {texte, debut, fin}          grand titre serif en haut (début), **mot** en bordeaux
  sous_titres [{debut, fin, texte}]           pastille « karaoké » (y 1290), 2 à 6 mots, **mot** en bordeaux
  planche [{type: photo|vide|note|tampon, t, fin?, x, y, rot?, image, cadrage?, legende, titre, texte}]
                                               éléments posés sur la grande planche (coordonnées planche, largeur 1080)
  liens [{d: "M x y L x y …", t}]             traits pointillés tracés progressivement
  camera [{t, x, y, z}]                       position de la caméra sur la planche (centre écran y = ecran_y, 880)
  encart {grand, petit, debut, fin}           encart marine fixe en haut (promesse de faits-produit.md)
  fin {debut, titre, photos [{image, cadrage, legende}], bouton, sous}   carte finale
"""
import argparse, json, math, subprocess, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from sons import bande_son
import voix as VOIX

ICI = Path(__file__).resolve().parent
FPS, W, H = 30, 1080, 1920


def evenements(s):
    """bruitages calés sur l'animation du gabarit type 2"""
    ev = []
    for o in s.get("planche", []):
        nom = {"photo": "pop", "vide": "pop", "note": "papier", "tampon": "tampon"}[o["type"]]
        ev.append((o["t"], nom, {"pop": .45, "papier": .5, "tampon": .7}[nom]))
    for l in s.get("liens", []):
        ev.append((l["t"], "trait", .25))
    cam = s.get("camera", [])
    for a, b in zip(cam, cam[1:]):                       # grands déplacements de caméra
        if abs(b["y"] - a["y"]) > 350 or abs(b.get("z", 1) - a.get("z", 1)) > .25:
            ev.append((a["t"], "whoosh", .3))
    if s.get("encart"):
        ev.append((s["encart"]["debut"], "pop", .35))
    f = s.get("fin")
    if f:
        ev.append((f["debut"] + .1, "eclat", .45))
        ev.append((f["debut"] + 1.1, "ding", .35))
    return ev


def charger(sp: Path):
    s = json.loads(sp.read_text(encoding="utf-8"))
    base, err = sp.parent, []
    def img(o):
        p = (base / o["image"]).resolve()
        if not p.exists():
            err.append(f"image introuvable {p}")
        o["image"] = p.as_uri()
    for o in s.get("planche", []):
        if o["type"] == "photo":
            img(o)
    for o in s.get("fin", {}).get("photos", []):
        img(o)
    for g in s.get("sous_titres", []):
        if len(g["texte"].replace("**", "")) > 30:
            err.append(f"sous-titre trop long (> 30 caractères) : « {g['texte']} »")
    if not 18 <= s["duree"] <= 30:
        err.append(f"durée {s['duree']} s hors de 18-30 s")
    return s, err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script"); ap.add_argument("sortie")
    ap.add_argument("--force", action="store_true"); ap.add_argument("--apercu")
    a = ap.parse_args()
    sp, sortie = Path(a.script).resolve(), Path(a.sortie).resolve()
    pistes = None
    s0 = json.loads(sp.read_text(encoding="utf-8"))
    if s0.get("voix_fichier"):                         # voix (ou bande-son complète) enregistrée ailleurs, posée à t = 0
        import numpy as np
        f = (sp.parent / s0["voix_fichier"]).resolve()
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ac", "1", "-ar", "44100", "-f", "f32le", "-"], capture_output=True, check=True).stdout
        pistes = [(0.0, np.frombuffer(raw, np.float32).copy())]
        s, err = charger(sp)
    elif s0.get("voix"):                                 # voix off : sous-titres et repères calés sur la voix réelle
        print("Voix off :")
        pistes, st, rep = VOIX.preparer(s0, sp.parent / "voix")
        s0["sous_titres"] = st
        def caler(o):
            if "sur" in o:
                i, j = o["sur"]; o["t"] = round(rep[(i, j)] + o.get("decalage", 0), 3)
            if "fin_sur" in o:
                i, j = o["fin_sur"]; o["fin"] = round(rep[(i, j)], 3)
        for o in s0.get("planche", []) + s0.get("liens", []): caler(o)
        if s0.get("encart") and "sur" in s0["encart"]:
            i, j = s0["encart"]["sur"]; s0["encart"]["debut"] = rep[(i, j)]; s0["encart"]["fin"] = s0["encart"]["debut"] + s0["encart"].get("duree", 2.6)
        tmpj = sp.parent / "_script_voix.json"; tmpj.write_text(json.dumps(s0, ensure_ascii=False), encoding="utf-8")
        s, err = charger(tmpj); tmpj.unlink()
    else:
        s, err = charger(sp)
    if err and not a.force:
        sys.exit("Script refusé :\n- " + "\n- ".join(err))
    html = (ICI / "gabarit-type2.html").read_text(encoding="utf-8")
    html = html.replace("__FONTS__", (ICI / "fonts").as_uri()).replace("__DATA__", json.dumps(s, ensure_ascii=False))
    if s0.get("theme_css"):                              # habillage exceptionnel (ex. couleurs de Noël), demandé par Nathan
        html = html.replace("</style>", s0["theme_css"] + "\n</style>", 1)
    tmp = sp.parent / "_reel2.html"; tmp.write_text(html, encoding="utf-8")
    duree = s["duree"]; n = int(round(duree * FPS))
    with sync_playwright() as p:
        nav = p.chromium.launch()
        page = nav.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        page.goto(tmp.as_uri())
        page.evaluate("document.fonts.ready")
        page.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth > 0)")
        page.evaluate("ajuster()")
        pb = []
        for t in [x / 2 for x in range(int(duree * 2))]:
            page.evaluate(f"render({t + .2})")
            pb += [f"{t + .2:.1f} s : {e}" for e in page.evaluate("controle()")]
        if pb:
            print("Contrôle des zones :\n- " + "\n- ".join(dict.fromkeys(pb)))
            if not a.force:
                nav.close(); tmp.unlink(missing_ok=True); sys.exit("Rendu arrêté.")
        else:
            print("Contrôle des zones : OK")
        if a.apercu:
            for t in [float(x) for x in a.apercu.split(",")]:
                page.evaluate(f"render({t})")
                f = sortie.with_name(f"{sortie.stem}_{t:05.2f}s.jpg"); f.parent.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(f), type="jpeg", quality=92); print(f)
            nav.close(); tmp.unlink(missing_ok=True); return
        wav = sortie.with_suffix(".tmp.wav")
        bande_son(s, duree, wav, sp.parent, evenements(s), pistes)
        tmp_mp4 = sortie.with_suffix(".tmp.mp4")
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                               "-i", str(wav), "-map", "0:v", "-map", "1:a", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100",
                               "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
                               "-c:a", "aac", "-b:a", "160k", "-t", f"{duree:.3f}", "-movflags", "+faststart", str(tmp_mp4)],
                              stdin=subprocess.PIPE)
        for k in range(n):
            page.evaluate(f"render({k / FPS})")
            ff.stdin.write(page.screenshot(type="jpeg", quality=94))
        ff.stdin.close()
        if ff.wait():
            sys.exit("ffmpeg a échoué")
        nav.close()
    tmp_mp4.replace(sortie); wav.unlink(missing_ok=True); tmp.unlink(missing_ok=True)
    print(f"Vidéo : {sortie} ({duree:.1f} s, {n} images)")


if __name__ == "__main__":
    main()
