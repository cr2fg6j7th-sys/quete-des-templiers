# End-to-end test of the paid app in headless Chromium, against dev/serve.mjs (fake Stripe)
# with OpenStreetMap services mocked by synthetic places. Run: python3 dev/e2e_paid.py
import asyncio, hashlib, json, subprocess, sys, time, urllib.request
from pathlib import Path
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
PORT = 8791
BASE = f"http://127.0.0.1:{PORT}"
fixture = json.loads(subprocess.check_output(["node", "-e", """
const C={lat:48.5,lon:7.47};let id=1;
const m=(dn,de)=>({lat:C.lat+dn/111320,lon:C.lon+de/(111320*Math.cos(C.lat*Math.PI/180))});
const node=(dn,de,tags)=>Object.assign({type:'node',id:id++,tags},m(dn,de));
console.log(JSON.stringify({elements:[
 node(20,-150,{amenity:'place_of_worship',religion:'christian',name:'Église Saint-Martin'}),
 node(-30,60,{amenity:'fountain',name:'Fontaine du Marché'}),
 node(0,300,{historic:'city_gate',name:'Porte Haute'}),
 node(10,-420,{historic:'city_gate',name:'Porte Basse'}),
 node(-250,100,{leisure:'park',name:'Parc des Remparts'}),
 node(150,20,{historic:'memorial',memorial:'war_memorial',name:'Monument aux morts'}),
 node(80,-60,{historic:'memorial',memorial:'statue',name:"Jeanne d'Arc"})]}));
"""]))
PLACES = ["Saint-Martin", "Fontaine du Marché", "Porte Haute", "Porte Basse", "Parc des Remparts", "Monument aux morts", "Jeanne d'Arc"]
search = [{"lat": "48.5", "lon": "7.47", "display_name": "Place de l'Église, Bourg-Test, Bas-Rhin, France", "name": "Place de l'Église", "address": {"village": "Bourg-Test"}}]
# national address base: same spot (merged with the OpenStreetMap answer), and a second address
ban = {"type": "FeatureCollection", "features": [
    {"type": "Feature", "geometry": {"type": "Point", "coordinates": [7.47002, 48.50001]}, "properties": {"label": "Place de l'Église 67999 Bourg-Test", "score": 0.92, "city": "Bourg-Test"}},
    {"type": "Feature", "geometry": {"type": "Point", "coordinates": [7.48, 48.51]}, "properties": {"label": "Rue de l'Église 67999 Autre-Bourg", "score": 0.5, "city": "Autre-Bourg"}}]}
fails = []
def check(cond, label):
    print(("ok   " if cond else "FAIL ") + label)
    if not cond: fails.append(label)

OSM_CALLS = []
async def new_page(browser, errs):
    ctx = await browser.new_context(viewport={"width": 390, "height": 860})
    pg = await ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("request", lambda r: OSM_CALLS.append(r.url) if "overpass" in r.url else None)
    await pg.route("**/overpass-api.de/**", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(fixture)))
    await pg.route("**/nominatim.openstreetmap.org/search**", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(search)))
    await pg.route("**/data.geopf.fr/**", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(ban)))
    return ctx, pg

async def main():
    (ROOT / "dist").mkdir(exist_ok=True)
    (ROOT / "dist" / "osm-fixture.json").write_text(json.dumps(fixture), encoding="utf-8")
    seq = "".join("\x1e" + json.dumps({"type": "Feature", "geometry": {"type": "Point", "coordinates": [e["lon"], e["lat"]]},
                   "properties": dict(e["tags"], **{"@type": e["type"], "@id": e["id"]})}) + "\n" for e in fixture["elements"])
    (ROOT / "dist" / "fixture.geojsonseq").write_text(seq, encoding="utf-8")
    subprocess.run(["node", str(ROOT / "dev" / "places" / "build.mjs"), str(ROOT / "dist" / "fixture.geojsonseq"), str(ROOT / "site" / "places")], check=True)
    srv = subprocess.Popen(["node", str(ROOT / "dev" / "serve.mjs"), str(PORT)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    for _ in range(50):
        try: urllib.request.urlopen(BASE + "/", timeout=1); break
        except Exception: time.sleep(0.1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch()
            errs = []
            ctx, pg = await new_page(b, errs)
            await pg.goto(BASE + "/")
            body0 = await pg.inner_text("body")
            check("Une chasse au trésor de chevaliers" in body0 and "7 à 10 ans" in body0 and "Essayez une énigme chez vous" in body0 and "Comment se passe la quête" in body0,
                  "accueil : titre, infos clés et démo avant le formulaire")
            await pg.click("text=Essayez une énigme chez vous")
            await pg.wait_for_timeout(500)
            check(await pg.locator("#hero-name").is_visible(), "lien « Essayez une énigme chez vous » : ouvre la création de l'aperçu")
            await pg.goto(BASE + "/")
            await pg.click("button.big >> nth=0")
            await pg.fill("#hero-name", "Michael")
            await pg.click("label[for=occ-anniv]")   # the occasion: a birthday (the Grand Maître names it)
            await pg.evaluate("document.querySelectorAll('details.more').forEach(d=>d.open=true)")   # "Préciser le point de départ"
            await pg.fill("#start-q", "place de l'église Bourg-Test")
            await pg.click("button:has-text('Chercher')")
            await pg.wait_for_selector("text=Rue de l'Église 67999 Autre-Bourg", timeout=8000)
            labels = await pg.eval_on_selector_all("button.result", "b=>b.map(x=>x.textContent)")
            check(labels == ["Place de l'Église 67999 Bourg-Test", "Rue de l'Église 67999 Autre-Bourg"], "adresses : base nationale d'abord, doublon OpenStreetMap fusionné " + str(labels))
            await pg.click("text=Place de l'Église 67999 Bourg-Test")
            await pg.wait_for_selector("text=Ce qui vous attend", timeout=8000)
            store = await pg.evaluate("localStorage.getItem('quete-templiers-v3')")
            dom = await pg.content()
            check(not any(x in store for x in PLACES) and not any(x in dom for x in PLACES), "aperçu : aucun lieu dans la page ni dans le téléphone")
            check('"quest":null' in store and '"token":"' in store, "aperçu : seul un jeton chiffré est gardé")
            check("function choose" not in dom, "le moteur de choix des lieux n'est pas dans la page")
            check(not OSM_CALLS, "aperçu fait depuis notre copie des lieux, sans appeler OpenStreetMap")
            await pg.screenshot(path=str(ROOT / "dist" / "p1-apercu.png"), full_page=True)
            # the proof at the top: the Grand Master calls the child by name (Michael: the recorded name that sounds the same)
            listen = await pg.inner_text(".listen")
            heard = []
            pg.on("request", lambda r: heard.append(r.url) if "/audio/voix/prologue-" in r.url else None)
            await pg.click(".listen-main")
            await pg.wait_for_timeout(500)
            check("Écouter le Grand Maître appeler Michael" in listen and "moins d'une minute" in listen and await pg.get_attribute(".listen-main", "aria-pressed") == "true"
                  and any("prologue-dehors-m" in u for u in heard), "aperçu : la voix du Grand Maître en haut, au prénom, lue au clic " + repr(heard[:2]))
            await pg.click(".listen-main")
            # the price bar shows from the first screen, and leads to the payment card
            check(await pg.is_visible(".paybar"), "aperçu : barre de prix visible dès le premier écran")
            await pg.click(".paybar a")
            await pg.wait_for_timeout(900)
            check(not await pg.is_visible(".paybar") and await pg.evaluate("(()=>{const r=document.getElementById('payer').getBoundingClientRect();return r.top<innerHeight&&r.bottom>0})()"),
                  "barre de prix : mène au paiement et se cache devant lui")
            # keep the preview: an e-mail to oneself (no address asked), or a link to the other parent
            # (built with --mail, « M'envoyer l'aperçu » first opens the field of dev/e2e_mail.py; the mail app comes second)
            if await pg.locator("#mail-keep").count(): await pg.click(".keep button:has-text(\"M'envoyer l'aperçu\")")
            mail = await pg.get_attribute(".keep a[href^='mailto:']", "href")
            check(mail.startswith("mailto:?subject=") and "%3Fapercu%3D" in mail and "%26n%3DMichael" in mail, "aperçu : « M'envoyer l'aperçu » écrit un e-mail sans destinataire, avec le lien")
            await pg.evaluate("document.querySelector('.keep a[href^=\"mailto:\"]').addEventListener('click',e=>e.preventDefault())")
            await pg.click(".keep a[href^='mailto:']")
            # send the preview to the other parent: it opens on another phone, places still hidden
            await pg.evaluate("navigator.clipboard.writeText=t=>{window.__copied=t;return Promise.resolve()};navigator.share=undefined")
            await pg.click("text=Envoyer à l'autre parent")
            check("Lien de l'aperçu copié" in await pg.inner_text(".keep"), "aperçu : copie du lien confirmée à l'écran")
            shared = (await pg.evaluate("window.__copied")).split(" ")[-1]
            check("?apercu=" in shared and "&n=Michael" in shared, "aperçu : lien à envoyer à l'autre parent")
            ctxS, pgS = await new_page(b, errs)
            await pgS.goto(shared.replace("http://127.0.0.1:%d" % PORT, BASE))
            await pgS.wait_for_selector("text=Ce qui vous attend", timeout=8000)
            bodyS = await pgS.inner_text("body"); domS = await pgS.content()
            check("La quête de Michael" in bodyS and "Débloquer la quête" in bodyS and not any(x in domS for x in PLACES) and "?apercu" not in pgS.url,
                  "aperçu reçu : même quête, prête à payer, lieux cachés, adresse nettoyée")
            await ctxS.close()
            n0 = len(json.loads(urllib.request.urlopen(BASE + "/__sessions").read()))
            await pg.evaluate("scrollTo(0,0)")
            bg = await pg.eval_on_selector("#payer button.big", "b=>getComputedStyle(b).backgroundColor")
            await pg.click("#payer button.big")
            await pg.wait_for_timeout(700)
            n1 = len(json.loads(urllib.request.urlopen(BASE + "/__sessions").read()))
            check(n1 == n0 and "fake-checkout" not in pg.url and await pg.is_visible("#consent-err") and "Cochez d'abord" in await pg.inner_text("#consent-err"),
                  "paiement refusé sans la case cochée : pas de paiement, message visible")
            check(bg == "rgb(160, 50, 68)" and await pg.evaluate("document.activeElement.id") == "consent"
                  and await pg.get_attribute("#consent", "aria-describedby") == "consent-err" and await pg.evaluate("document.querySelector('.consent').classList.contains('need')"),
                  f"bouton de paiement jamais gris ({bg}) ; la case est mise en évidence et reçoit le focus")
            await pg.check("#consent")
            check(not await pg.is_visible("#consent-err"), "case cochée : le message disparaît")
            await pg.uncheck("#consent")
            await pg.check("#consent")
            await pg.click("button:has-text('Débloquer la quête')")
            await pg.wait_for_url("**/fake-checkout**", timeout=5000)
            body = await pg.inner_text("body")
            check("2490" in body and "Michael" in body and "renoncé au droit de rétractation" in body, "page de paiement : prix, prénom, mention de renonciation")
            sessions = json.loads(urllib.request.urlopen(BASE + "/__sessions").read())
            meta = sessions[-1]["metadata"]
            check(meta.get("n") == "Michael" and meta.get("consent") and meta.get("t0") and not any(x in json.dumps(meta) for x in PLACES), "Stripe : prénom, accord daté, lieux chiffrés")
            prm = sessions[-1]["params"]
            check(prm.get("branding_settings[display_name]") == "Ma Quête Légendaire" and prm.get("branding_settings[logo][url]", "").endswith("/stripe-logo.png"), "Stripe : page de paiement aux couleurs de la marque")
            # cancel, then pay
            await pg.click("#cancel")
            await pg.wait_for_selector("text=Paiement annulé", timeout=5000)
            check("?annule" not in pg.url, "retour après annulation : aperçu et message")
            banner = await pg.inner_text(".cancelled")
            seen = await pg.evaluate("(()=>{const r=document.querySelector('.cancelled').getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight})()")
            check(seen and "rien n'a été débité. Votre aperçu est gardé." in banner and "maquetelegendaire@gmail.com" in banner and "M'envoyer l'aperçu" in banner
                  and not await pg.is_checked("#consent"), "retour après annulation : bandeau visible en haut du paiement, aide, case non cochée")
            await pg.check("#consent")
            await pg.click("button:has-text('Débloquer la quête')")
            await pg.wait_for_url("**/fake-checkout**", timeout=5000)
            await pg.click("#pay")
            await pg.wait_for_selector("text=Le guide du Grand Maître", timeout=8000)
            check("?paid" not in pg.url, "retour de paiement : quête ouverte, adresse nettoyée")
            check("Votre lien de quête" in await pg.inner_text("body"), "guide : carte du lien de quête")
            mail = await pg.get_attribute("a:has-text(\"par e-mail\")", "href")
            check(mail.startswith("mailto:?subject=") and "quete%3Dcs_test_" in mail, "guide : lien de quête envoyable par e-mail")
            # the voice of this quest is kept on the phone
            await pg.wait_for_function("(document.getElementById('offline-status')||{}).textContent.includes('enregistrée')", timeout=20000)
            check(True, "voix de la quête enregistrée dans le téléphone")
            # invitation as an image
            await pg.fill("#inv-date", "2026-11-21")
            await pg.fill("#inv-time", "14:30")
            await pg.fill("#inv-place", "Place de l'Église")
            await pg.click("text=Créer l'invitation")
            await pg.wait_for_function("(()=>{const i=document.querySelector('img.parchment');return i&&i.naturalWidth===1080})()", timeout=8000)
            await pg.locator("img.parchment").first.screenshot(path=str(ROOT / "dist" / "p3-invitation.png"))
            check(await pg.is_visible("text=Envoyer ou enregistrer l'image"), "invitation en image prête à envoyer")
            # without network: reload, the page and the voice come from the phone
            await ctx.set_offline(True)
            await pg.reload()
            await pg.wait_for_selector("text=Le guide du Grand Maître", timeout=8000)
            st206 = await pg.evaluate("""(async()=>{const k=JSON.parse(localStorage.getItem('quete-templiers-v3'));
              const r=await fetch('audio/voix/'+(k.hero==='f'?'intro-dehors-f':'intro-dehors-m')+'.mp3',{headers:{Range:'bytes=0-99'}});return [r.status,(await r.arrayBuffer()).byteLength]})()""")
            check(st206 == [206, 100], f"sans réseau : page rouverte et voix servie par morceaux {st206}")
            await ctx.set_offline(False)
            sid = json.loads(urllib.request.urlopen(BASE + "/__sessions").read())[-1]["id"]
            await pg.screenshot(path=str(ROOT / "dist" / "p2-guide.png"), full_page=True)
            # play the whole quest
            await pg.click("text=Commencer la quête")
            await pg.click("text=Première étape")
            n = await pg.evaluate("JSON.parse(localStorage.getItem('quete-templiers-v3')).quest.steps.length")
            answers = await pg.evaluate("JSON.parse(localStorage.getItem('quete-templiers-v3')).quest.steps.map(s=>s.choices[s.answer])")
            first_place = await pg.inner_text("h2")
            for i in range(n):
                await pg.click("text=Nous y sommes")
                if i == 1:  # reload mid-quest keeps progress
                    await pg.reload(); await pg.wait_for_selector("text=Défi réussi", timeout=4000)
                await pg.click("text=Défi réussi")
                await pg.click(f"button.choice:has-text(\"{answers[i]}\")")
                await pg.wait_for_selector("text=Lettre gagnée", timeout=4000)
                if i == 2:
                    await pg.wait_for_timeout(700)
                    await pg.screenshot(path=str(ROOT / "dist" / "p5-lettre-gagnee.png"))
                await pg.click("text=Trouver le mot secret" if i == n - 1 else "text=Étape suivante")
            word = await pg.evaluate("JSON.parse(localStorage.getItem('quete-templiers-v3')).quest.word")
            await pg.wait_for_timeout(300)
            await pg.screenshot(path=str(ROOT / "dist" / "p6-mot-secret.png"), full_page=True)
            # the letters won: Cinzel, a little medieval and easy to read, not the gothic one (Nathan, 28/11/2026)
            fams = await pg.evaluate("[getComputedStyle(document.querySelector('.letter')).fontFamily, document.querySelector('.shields svg text').getAttribute('font-family')]")
            loaded = await pg.evaluate("document.fonts.check('700 40px Cinzel')")
            check(all(f.lstrip('"').startswith("Cinzel") and "Unifraktur" not in f for f in fams) and loaded, f"lettres gagnées en Cinzel ({fams}, chargée : {loaded})")
            await pg.fill("#secret", "fidèle" if word == "FIDELE" else word.lower())
            await pg.click("text=Ouvrir le Sceau")
            await pg.wait_for_selector("text=Le trésor est à vous", timeout=4000)
            check("Michael" in await pg.inner_text(".diploma"), f"quête jouée jusqu'au diplôme ({n} étapes, mot {word})")
            occ = await pg.evaluate("JSON.parse(localStorage.getItem('quete-templiers-v3')).occasion")
            check(occ == "anniv" and "Joyeux anniversaire" in await pg.inner_text("body"), f"anniversaire choisi : gardé après le paiement ({occ}) et souhaité à la fin")
            await pg.evaluate("window.print=()=>{window.__printed=document.querySelectorAll('#print .dip').length}")
            await pg.locator("button:has-text('Imprimer les diplômes')").click()
            kids = await pg.evaluate("JSON.parse(localStorage.getItem('quete-templiers-v3')).kids")
            pages = await pg.evaluate("window.__printed")
            check(pages == kids, f"diplômes imprimables : celui du héros et un par compagnon ({pages} pages A4)")
            # the QR code printed on the diploma leads to the site, counted as "diplome"
            await pg.emulate_media(media="print")
            pdf = ROOT / "dist" / "diplomes.pdf"
            await pg.pdf(path=str(pdf), prefer_css_page_size=True, print_background=True)
            await pg.emulate_media(media="screen")
            subprocess.run(["pdftoppm", "-r", "200", "-png", "-f", "1", "-l", "1", "-singlefile", str(pdf), str(ROOT / "dist" / "p5-diplome-imprime")], check=True)
            import cv2
            found = cv2.QRCodeDetector().detectAndDecode(cv2.imread(str(ROOT / "dist" / "p5-diplome-imprime.png")))[0]
            check(found.endswith("/?ref=diplome"), f"QR code du diplôme imprimé lisible : {found}")
            await pg.click("text=Créer le diplôme en image")
            await pg.wait_for_function("(()=>{const i=document.querySelector('img.parchment');return i&&i.naturalWidth===1080})()", timeout=8000)
            await pg.locator("img.parchment").first.screenshot(path=str(ROOT / "dist" / "p4-diplome.png"))
            import base64, cv2, numpy as np
            png = await pg.evaluate("(()=>{const i=document.querySelector('img.parchment'),c=document.createElement('canvas');c.width=i.naturalWidth;c.height=i.naturalHeight;c.getContext('2d').drawImage(i,0,0);return c.toDataURL('image/png').split(',')[1]})()")
            (ROOT / "dist" / "p4-diplome-image.png").write_bytes(base64.b64decode(png))
            img = cv2.imdecode(np.frombuffer(base64.b64decode(png), np.uint8), cv2.IMREAD_COLOR)
            found = cv2.QRCodeDetector().detectAndDecode(img)[0]
            check(found.endswith("/?ref=diplome"), f"diplôme en image, avec un QR code lisible : {found}")
            await pg.evaluate("navigator.clipboard.writeText=t=>{window.__copied=t;return Promise.resolve()};navigator.share=undefined")
            await pg.click("text=Partager la quête")
            copied = await pg.evaluate("window.__copied")
            check(copied and copied.endswith("?ref=fete") and "cs_" not in copied, "diplôme : partage de la présentation, jamais du lien payé")
            sw = await pg.evaluate("document.documentElement.scrollWidth")
            check(sw <= 390, "pas de défilement horizontal")
            await ctx.close()
            # another phone opens the reopen link
            ctx2, pg2 = await new_page(b, errs)
            await pg2.goto(f"{BASE}/?quete={sid}")
            await pg2.wait_for_selector("text=Le guide du Grand Maître", timeout=8000)
            st = json.loads(await pg2.evaluate("localStorage.getItem('quete-templiers-v3')"))
            check(st["name"] == "Michael" and st["unlocked"] and len(st["quest"]["steps"]) == n, "lien de quête : même quête sur un autre téléphone")
            await ctx2.close()
            # unpaid session and fake session
            sessions = json.loads(urllib.request.urlopen(BASE + "/__sessions").read())
            unpaid = sessions[0]["id"]
            ctx3, pg3 = await new_page(b, errs)
            await pg3.goto(f"{BASE}/?quete={unpaid}")
            await pg3.wait_for_selector("text=n'a pas pu s'ouvrir", timeout=8000)
            check("pas encore confirmé" in await pg3.inner_text("body"), "session non payée : refus")
            await pg3.goto(f"{BASE}/?quete=cs_test_inventee1234567890")
            await pg3.wait_for_selector("text=n'a pas pu s'ouvrir", timeout=8000)
            check("pas valable" in await pg3.inner_text("body"), "session inventée : refus")
            # API refusals
            r = await pg3.evaluate("""fetch('api/checkout',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({token:'abc',consent:true})}).then(r=>r.status)""")
            check(r == 400, "jeton trafiqué : refusé")
            r = await pg3.evaluate("""fetch('api/unlock',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({session:'cs_test_x'})}).then(r=>r.status)""")
            check(r == 400, "identifiant de session invalide : refusé")
            # indoor quest, paid build
            await pg3.goto(BASE + "/")
            await pg3.evaluate("localStorage.clear()")
            await pg3.goto(BASE + "/?ref=fete")
            await pg3.click("button.big >> nth=0")
            await pg3.fill("#hero-name", "Léa")
            await pg3.click("text=Chevalière")
            await pg3.click("label[for=mode-maison]")
            await pg3.click("#create-home")
            await pg3.wait_for_selector("text=quête à la maison", timeout=6000)
            prolog = await pg3.text_content(".prolog")
            check("Et j'ai besoin" in prolog and "anniversaire" not in prolog, "sans occasion choisie : le prologue ne parle pas d'anniversaire")
            await pg3.check("#consent")
            await pg3.click("button:has-text('Débloquer la quête')")
            await pg3.wait_for_url("**/fake-checkout**", timeout=5000)
            await pg3.click("#pay")
            await pg3.wait_for_selector("text=Le guide du Grand Maître", timeout=8000)
            st = json.loads(await pg3.evaluate("localStorage.getItem('quete-templiers-v3')"))
            check(st["quest"]["indoorOnly"] and st["hero"] == "f" and st["quest"]["scrambled"] == "ELFIED", "quête à la maison payée et ouverte")
            # the hunt at home: hiding list, cards to print, then each step starts with the search of a card
            hide = await pg3.inner_text("text=La chasse aux lettres >> xpath=..")
            await pg3.evaluate("window.print=()=>{window.__cards=[...document.querySelectorAll('#print .lc .lc-letter')].map(x=>x.textContent).join('')}")
            await pg3.click("text=Imprimer les cartes des lettres")
            cards = await pg3.evaluate("window.__cards")
            await pg3.emulate_media(media="print")
            await pg3.pdf(path=str(ROOT / "dist" / "cartes-lettres.pdf"), prefer_css_page_size=True, print_background=True)
            await pg3.emulate_media(media="screen")
            subprocess.run(["pdftoppm", "-r", "60", "-png", "-f", "1", "-l", "1", "-singlefile", str(ROOT / "dist" / "cartes-lettres.pdf"), str(ROOT / "dist" / "p6-cartes-lettres")], check=True)
            await pg3.click("text=Commencer la quête")
            await pg3.click("text=Première étape")
            await pg3.wait_for_selector("text=Où est cachée la lettre ?", timeout=4000)
            where = await pg3.inner_text("#app")
            await pg3.screenshot(path=str(ROOT / "dist" / "p7-maison-cachette.png"), full_page=True)
            await pg3.click("text=Lettre trouvée !")
            await pg3.wait_for_selector("text=Défi réussi", timeout=4000)
            found = await pg3.inner_text("#app")
            await pg3.screenshot(path=str(ROOT / "dist" / "p7b-maison-recit.png"), full_page=True)
            await pg3.click("text=Défi réussi")
            riddle = await pg3.inner_text("#app")
            check(cards == "ELFIED" and "dans une chaussure" in hide and "où vous voulez" not in hide and "dans une chaussure" in where,
                  f"chasse aux lettres à la maison : 6 cartes à imprimer ({cards}), cachettes listées, énigme puis récit")
            check("La chaussure du chevalier" in found and "poulaines" in found and "marche de l'armure" in found and "poulaines" in riddle and "clocher" not in riddle,
                  "à la maison : le récit, le défi et l'énigme parlent de la cachette (la chaussure)")
            sessions = json.loads(urllib.request.urlopen(BASE + "/__sessions").read())
            check(sessions[-1]["metadata"].get("ref") == "fete" and "?ref" not in pg3.url, "provenance « fete » suivie jusqu'au paiement")
            await ctx3.close()
            # "Partir d'ici": position granted, refused, or no first name yet
            ctxG = await b.new_context(viewport={"width": 390, "height": 860}, geolocation={"latitude": 48.5, "longitude": 7.47}, permissions=["geolocation"])
            pgG = await ctxG.new_page(); pgG.on("pageerror", lambda e: errs.append(str(e)))
            await pgG.route("**/data.geopf.fr/**", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(ban)))
            await pgG.goto(BASE + "/")
            await pgG.click("button.big >> nth=0")
            await pgG.evaluate("document.querySelectorAll('details.more').forEach(d=>d.open=true)")   # "Préciser le point de départ"
            await pgG.click("text=Partir d'ici")
            check("Indiquez le prénom de l'enfant" in await pgG.inner_text("#hero-name-err"), "« Partir d'ici » sans prénom : demande le prénom d'abord, sous le champ")
            await pgG.fill("#hero-name", "Lina")
            await pgG.evaluate("document.querySelectorAll('details.more').forEach(d=>d.open=true)")   # "Préciser le point de départ"
            await pgG.click("text=Partir d'ici")
            await pgG.wait_for_selector("text=Ce qui vous attend", timeout=10000)
            stG = json.loads(await pgG.evaluate("localStorage.getItem('quete-templiers-v3')"))
            check(stG["town"] == "Bourg-Test" and stG["start"]["lat"] == 48.5, "« Partir d'ici » : aperçu depuis la position, commune retrouvée")
            await ctxG.close()
            ctxD = await b.new_context(viewport={"width": 390, "height": 860})
            pgD = await ctxD.new_page(); pgD.on("pageerror", lambda e: errs.append(str(e)))
            await pgD.goto(BASE + "/")
            await pgD.evaluate("void (navigator.geolocation.getCurrentPosition=(ok,ko)=>setTimeout(()=>ko({code:1}),50))")
            await pgD.click("button.big >> nth=0")
            await pgD.fill("#hero-name", "Lina")
            await pgD.evaluate("document.querySelectorAll('details.more').forEach(d=>d.open=true)")   # "Préciser le point de départ"
            await pgD.click("text=Partir d'ici")
            await pgD.wait_for_selector("text=refuse de donner la position", timeout=5000)
            await pgD.evaluate("void (navigator.geolocation.getCurrentPosition=(ok,ko)=>setTimeout(()=>ko({code:3}),50))")
            await pgD.evaluate("document.querySelectorAll('details.more').forEach(d=>d.open=true)")   # "Préciser le point de départ"
            await pgD.click("text=Partir d'ici")
            await pgD.wait_for_selector("text=La position n'a pas été trouvée", timeout=5000)
            check(True, "« Partir d'ici » : position refusée ou introuvable, message clair et recherche d'adresse proposée")
            await ctxD.close()
            # without our copy of the places, and the main map server busy: our server fetches the places
            idx = ROOT / "site" / "places" / "index.json"; idx.rename(idx.with_suffix(".off"))
            ctx4 = await b.new_context(viewport={"width": 390, "height": 860})
            pg4 = await ctx4.new_page()
            await pg4.route("**/overpass-api.de/**", lambda r: r.fulfill(status=504, body="Gateway Timeout"))
            await pg4.route("**/nominatim.openstreetmap.org/search**", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(search)))
            await pg4.route("**/data.geopf.fr/**", lambda r: r.abort())
            await pg4.goto(BASE + "/")
            await pg4.click("button.big >> nth=0")
            await pg4.fill("#hero-name", "Léo")
            await pg4.evaluate("document.querySelectorAll('details.more').forEach(d=>d.open=true)")   # "Préciser le point de départ"
            await pg4.fill("#start-q", "place de l'église Bourg-Test")
            await pg4.click("button:has-text('Chercher')")
            await pg4.click("text=Place de l'Église, Bourg-Test")
            await pg4.wait_for_selector("text=Ce qui vous attend", timeout=10000)
            check(True, "sans copie des lieux et carte injoignable : relais par notre serveur ; base d'adresses injoignable : OpenStreetMap seul")
            await ctx4.close()
            idx.with_suffix(".off").rename(idx)
            # Arthur at « Obernai » (commune list mocked, fixture places): first screen, demo film, form, elisions
            obernai = {"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [7.47, 48.5]},
                       "properties": {"label": "Obernai", "name": "Obernai", "city": "Obernai", "citycode": "67348", "postcode": "67210", "type": "municipality", "score": 0.95}}]}
            ctxA = await b.new_context(viewport={"width": 390, "height": 860})
            pgA = await ctxA.new_page(); pgA.on("pageerror", lambda e: errs.append(str(e)))
            await pgA.route("**/overpass-api.de/**", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(fixture)))
            await pgA.route("**/data.geopf.fr/**", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(obernai)))
            await pgA.route("**/geo.api.gouv.fr/**", lambda r: r.fulfill(status=200, content_type="application/json",
                            body=json.dumps({"mairie": {"type": "Point", "coordinates": [7.47, 48.5]}} if "/communes/67348" in r.request.url else [])))
            asked = []
            pgA.on("request", lambda r: asked.append(r.url))
            await pgA.goto(BASE + "/")
            ctas = await pgA.eval_on_selector_all("#app button, #app a.btn", "b=>b.map(x=>x.textContent.trim())")
            check(ctas.count("Créer mon aperçu gratuit") >= 4 and not any("Créer l'aperçu" in x or x == "Créer ma quête" for x in ctas), "accueil : un seul libellé pour ouvrir le formulaire")
            top = await pgA.evaluate("['h1','.keyinfo','.mhero button.big','.ha-img','#essai'].map(s=>Math.round(document.querySelector(s).getBoundingClientRect().top))")
            check(top[0] < top[1] < top[2] < 860 and top[2] < top[3] < top[4], f"mobile : titre, infos clés et bouton avant l'image, puis la démo {top}")
            await pgA.wait_for_timeout(1500)
            check(not await pgA.evaluate("!!document.querySelector('.essai video')") and not any((u.endswith(".mp3") and "/audio/musique/" not in u) or "demo-quete.mp4" in u or "demo-quete.webm" in u for u in asked),
                  "ouverture : ni voix ni vidéo de démo chargées (seule la musique d'ambiance peut démarrer)")
            music = await pgA.evaluate("(()=>{const b=document.getElementById('music');return b&&{inhead:b.classList.contains('inhead'),on:b.getAttribute('aria-pressed'),t:b.textContent}})()")
            check(music and music["inhead"] and "Musique" in music["t"], f"musique : interrupteur « Musique » dans l'en-tête ({music})")
            await pgA.evaluate("document.getElementById('etape').scrollIntoView()")
            await pgA.wait_for_timeout(300)
            check(await pgA.locator("text=Étape de démonstration").count() == 1 and "Essayez une énigme chez vous" in await pgA.inner_text("#essai-t"),
                  "démonstration : titre « Essayez une énigme chez vous » et étape de la fontaine")
            await pgA.click(".gm-listen")
            await pgA.wait_for_timeout(600)
            check(await pgA.get_attribute(".gm-listen", "aria-pressed") == "true" and "Le Grand Maître parle" in await pgA.inner_text(".gm-status")
                  and any("indice-fountain-0" in u for u in asked), "étape : la voix du Grand Maître se lance au clic, avec un état de lecture")
            await pgA.click(".gm-listen")
            await pgA.click(".essai .choice >> nth=1")
            check("Indice : Les chevaux avaient soif aussi." in await pgA.inner_text(".essai .ex-fb"), "énigme : après une erreur, un indice et un nouvel essai")
            await pgA.click(".essai .choice >> nth=0")
            check(await pgA.is_visible("text=Lettre E gagnée !") and await pgA.is_visible("text=vous voyez le lieu exact et pouvez ouvrir l'itinéraire à pied"),
                  "énigme : la lettre E est gagnée, avec la ligne pour l'adulte")
            await pgA.click(".film-open")
            await pgA.wait_for_timeout(2500)
            vid = await pgA.evaluate("(()=>{const v=document.querySelector('.film video');return {t:v.currentTime,p:v.paused,src:v.currentSrc}})()")
            check(vid["t"] > 0.5 and not vid["p"] and "demo-quete" in vid["src"], f"vidéo du parcours : chargée et lue au clic ({vid})")
            await pgA.click(".essai-cta button.big")
            bodyF = await pgA.inner_text("body")
            check(all(x in bodyF for x in ("Votre enfant", "L'occasion", "C'est pour…", "Le départ", "Dans ma ville", "À la maison")) and "sur 3" not in bodyF and await pgA.is_checked("#mode-ville"),
                  "formulaire sur un écran : choix ville / maison, trois cartes, sans « Étape 1 sur 3 »")
            await pgA.click("form.town button[type=submit]")
            check(await pgA.is_visible("#hero-name-err") and await pgA.get_attribute("#hero-name", "aria-invalid") == "true", "formulaire : l'erreur s'affiche sous le prénom")
            await pgA.fill("#hero-name", "Arthur")
            check(not await pgA.is_visible("#hero-name-err"), "formulaire : l'erreur disparaît quand on tape")
            await pgA.click("form.town button[type=submit]")
            check(await pgA.is_visible("#commune-err"), "formulaire : l'erreur s'affiche sous la ville")
            await pgA.click("[aria-label='Un enfant de plus']"); await pgA.click("[aria-label='Un enfant de plus']")
            await pgA.fill("#commune", "Ober")
            await pgA.click("label[for=mode-maison]")
            hidden = not await pgA.is_visible("#commune") and await pgA.is_visible("#create-home")
            await pgA.click("label[for=mode-ville]")
            kept = (await pgA.input_value("#hero-name"), await pgA.input_value("#kids"), await pgA.input_value("#commune"))
            check(hidden and kept == ("Arthur", "10", "Ober"), f"mode maison : commune masquée ; retour en ville : champs gardés {kept}")
            await pgA.fill("#commune", "Obernai")
            await pgA.click("#commune-list li >> nth=0", timeout=5000)
            chosen = await pgA.inner_text(".chosen")
            check(chosen == "✓ Départ : mairie d'Obernai (67210)", "commune choisie : " + chosen)
            await pgA.click("form.town button[type=submit]")
            await pgA.wait_for_selector("text=Ce qui vous attend", timeout=10000)
            bodyP = await pgA.inner_text("body")
            check("La quête d'Arthur" in bodyP and "Dans les rues d'Obernai." in bodyP and "Débloquer la quête d'Arthur" in bodyP and " de Arthur" not in bodyP and " de Obernai" not in bodyP,
                  "aperçu : « La quête d'Arthur », « Dans les rues d'Obernai », bloc d'achat")
            folded = await pgA.text_content("details.fold")
            check("Disponible dans votre aperçu" in folded and "Dans la quête complète" in folded and "se révèlent un par un pendant la partie" in folded and "Carte schématique" in bodyP
                  and "Écouter le Grand Maître appeler Arthur" in bodyP and "Débloquer la quête complète · 24,90" in bodyP and "S'il pleut : la même quête à la maison" in bodyP,
                  "aperçu : voix au prénom, carte schématique, gratuit / complet repliés, prix sur le bouton")
            top = await pgA.evaluate("Math.round(document.querySelector('#payer button.big').getBoundingClientRect().top+scrollY)")
            check(top <= 2 * 664, f"aperçu : bouton de paiement à deux écrans d'iPhone au plus ({top} px)")
            await pgA.screenshot(path=str(ROOT / "dist" / "p0-arthur-obernai.png"), full_page=True)
            await pgA.click("text=Modifier le prénom, la ville ou le départ")
            kept = (await pgA.input_value("#hero-name"), await pgA.input_value("#kids"), await pgA.input_value("#commune"))
            check(kept == ("Arthur", "10", "Obernai (67210)"), f"retour au formulaire : champs gardés {kept}")
            await pgA.evaluate("(()=>{const s=JSON.parse(localStorage.getItem('quete-templiers-v3'));s.name='Hugo';s.town='Le Havre';s.screen='preview';localStorage.setItem('quete-templiers-v3',JSON.stringify(s))})()")
            await pgA.reload(); await pgA.wait_for_selector("text=Ce qui vous attend", timeout=6000)
            bodyH = await pgA.inner_text("body")
            check("Hugo, votre quête est prête !" in bodyH and "Dans les rues du Havre." in bodyH and "Débloquer la quête pour Hugo" in bodyH, "noms ambigus : « Hugo, votre quête est prête ! », « du Havre »")
            await pgA.click("text=Modifier le prénom, la ville ou le départ")
            await pgA.fill("#hero-name", "Arthur")
            await pgA.click("label[for=mode-maison]")
            await pgA.click("#create-home")
            await pgA.wait_for_selector("text=Ce qui vous attend", timeout=6000)
            bodyM = await pgA.inner_text("body")
            check("La quête d'Arthur" in bodyM and "À jouer à la maison" in bodyM and "six cachettes" in await pgA.text_content("details.fold") and "Plan schématique" in bodyM
                  and "S'il pleut" not in bodyM
                  and "Modifier le prénom ou le lieu de jeu" in bodyM, "quête à la maison : plan de la maison, cachettes expliquées, lien de modification adapté")
            await pgA.check("#consent")
            await pgA.click("button:has-text('Débloquer la quête')")
            await pgA.wait_for_url("**/fake-checkout**", timeout=5000)
            check("Ajouter un code promotionnel" in await pgA.inner_text("body"), "paiement : la page Stripe propose le champ code promo (NOEL10)")
            check("Arthur" in await pgA.inner_text("body"), "quête à la maison : page de paiement (Stripe factice) atteinte, sans payer")
            await ctxA.close()
            # anonymous counts of the visit, and the report's access to them
            counts = json.loads(urllib.request.urlopen(BASE + "/__counts").read())
            events = {k.split("|")[1] for k in counts}
            want = {"home", "setup", "preview", "checkout", "unlock", "achat", "demo", "diploma", "apercu", "apercu-ouvert", "horsligne", "share", "geo-refus", "geo-echec", "prologue", "annule", "apercu-garde", "apercu-retour", "paybar", "commune-liste", "occ-anniv"}
            check(want <= events and all(len(k.split("|")) == 4 for k in counts), "compteurs anonymes : " + ", ".join(sorted(events)))
            key = hashlib.sha256(b"stats:sk_test_local").hexdigest()
            req = lambda body: urllib.request.Request(BASE + "/api/stats", data=json.dumps(body).encode(), headers={"content-type": "application/json"}, method="POST")
            st = json.loads(urllib.request.urlopen(req({"key": key, "days": 2})).read())
            day = time.strftime("%Y-%m-%d", time.gmtime())
            check(st["ok"] and st["days"][day]["preview"].get("fete") == 1, "compteurs lisibles par le rapport (provenance comprise)")
            try: urllib.request.urlopen(req({"key": "faux"})); bad = 200
            except urllib.error.HTTPError as e: bad = e.code
            check(bad == 403, "compteurs refusés sans la bonne clé")
            check(not errs, "aucune erreur JavaScript " + str(errs[:3]))
            await b.close()
    finally:
        srv.terminate()
    print("\n" + ("TOUT EST BON" if not fails else f"{len(fails)} échec(s)"))
    sys.exit(1 if fails else 0)

asyncio.run(main())
