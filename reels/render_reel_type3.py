#!/usr/bin/env python3
"""Rendu d'un « Réel type 3 » : « Les légendes de nos villes » (consigne 16).

    python3 reels/render_reel_type3.py sorties/<dossier>/script.json sorties/<dossier>/reel.mp4 [--force] [--apercu 1,6,12]

Script (JSON) :
  titre, serie, lieu {nom, sous}, duree, voix_fichier, musique, musique_db
  plans [{debut, fin, image, cadrage?, zoom [z0,z1]?, dx [x0,x1]?, dy [y0,y1]?, transition: coupe|flash|coup|glisse, filtre?}]
  tampons [{t, fin?, texte, rot?}]            mots forts écrasés sur l'image (secousse du cadre)
  sous_titres [{debut, fin, texte}]           karaoké (y 1410), ≤ 30 caractères, **mot** en bordeaux
  fin {debut, titre, badge, bouton1, bouton2, t_bouton1, t_bouton2}   « réponse au prochain épisode »
  habillage "humain" (gabarit-type3-humain.html, préféré depuis le 05/12/2026) : images plein écran, caméra à l'épaule,
    grain, légendes 1-3 mots calées sur les mots (mots.json, voir mots_voix.py), transitions coupe|coup|file|flash,
    titre_ecran (en haut), carton {debut, texte} final ; pas de tampons ni de carte « fin »
"""
import argparse, json, subprocess, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from sons import bande_son

ICI = Path(__file__).resolve().parent
FPS, W, H = 30, 1080, 1920


def evenements(s):
    ev = []
    humain = s.get("habillage") == "humain"
    for k, p in enumerate(s.get("plans", [])):
        if k == 0:
            continue
        tr = p.get("transition", "coupe")
        if humain and tr == "coupe":
            continue                      # habillage humain : coupes franches sans bruitage
        nom = {"coupe": "tic", "flash": "whoosh", "coup": "eclat", "glisse": "whoosh", "file": "whoosh"}.get(tr, "tic")
        ev.append((p["debut"] - (.06 if nom == "whoosh" else 0), nom, {"tic": .25, "whoosh": .3, "eclat": .22 if humain else .3}[nom]))
    for o in s.get("tampons", []):
        ev.append((o["t"] + .12, "tampon", .6))
    if s.get("carton"):
        ev.append((s["carton"]["debut"], "pop", .4))
    f = s.get("fin")
    if f:
        ev.append((f["debut"] + .1, "eclat", .4))
        ev.append((f.get("t_bouton1", f["debut"] + 1.4), "pop", .4))
        ev.append((f.get("t_bouton2", f["debut"] + 1.8), "ding", .35))
    return ev


def charger(sp: Path):
    s = json.loads(sp.read_text(encoding="utf-8"))
    base, err = sp.parent, []
    plans = s.get("plans", [])
    for p in plans:
        f = (base / p["image"]).resolve()
        if not f.exists():
            err.append(f"image introuvable {f}")
        p["image"] = f.as_uri()
    for a, b in zip(plans, plans[1:]):
        if abs(a["fin"] - b["debut"]) > .01:
            err.append(f"plans non contigus ({a['fin']} → {b['debut']})")
    if plans and plans[0]["debut"] > 0:
        err.append("le 1er plan doit commencer à 0")
    for p in plans:
        if p["fin"] - p["debut"] > 3.2:
            err.append(f"plan trop long ({p['debut']}→{p['fin']}) : montage dynamique = 3,2 s maximum")
    for g in s.get("sous_titres", []):
        if len(g["texte"].replace("**", "")) > 30:
            err.append(f"sous-titre trop long (> 30 caractères) : « {g['texte']} »")
    if s.get("sous_titres") and s["sous_titres"][0]["debut"] > .3:
        err.append("sous-titres absents de la 1re image")
    if not 20 <= s["duree"] <= 45:
        err.append(f"durée {s['duree']} s hors de 20-45 s")
    return s, err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script"); ap.add_argument("sortie")
    ap.add_argument("--force", action="store_true"); ap.add_argument("--apercu")
    a = ap.parse_args()
    sp, sortie = Path(a.script).resolve(), Path(a.sortie).resolve()
    s, err = charger(sp)
    pistes = None
    if s.get("voix_fichier"):
        import numpy as np
        f = (sp.parent / s["voix_fichier"]).resolve()
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ac", "1", "-ar", "44100", "-f", "f32le", "-"], capture_output=True, check=True).stdout
        pistes = [(s.get("voix_debut", 0.0), np.frombuffer(raw, np.float32).copy())]
    if err and not a.force:
        sys.exit("Script refusé :\n- " + "\n- ".join(err))
    gabarit = "gabarit-type3-humain.html" if s.get("habillage") == "humain" else "gabarit-type3.html"
    html = (ICI / gabarit).read_text(encoding="utf-8")
    html = html.replace("__FONTS__", (ICI / "fonts").as_uri()).replace("__DATA__", json.dumps(s, ensure_ascii=False))
    tmp = sp.parent / "_reel3.html"; tmp.write_text(html, encoding="utf-8")
    duree = s["duree"]; n = int(round(duree * FPS))
    with sync_playwright() as p:
        nav = p.chromium.launch()
        page = nav.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        page.goto(tmp.as_uri())
        page.evaluate("document.fonts.ready")
        page.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth > 0)")
        page.evaluate("ajuster()")
        pb = []
        for t in [x / 4 for x in range(int(duree * 4))]:
            page.evaluate(f"render({t + .1})")
            pb += [f"{t + .1:.2f} s : {e}" for e in page.evaluate("controle()")]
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
