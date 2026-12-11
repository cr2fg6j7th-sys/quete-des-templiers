"""Génère script.json pour l'annonce de la gagnante. Usage : python3 construire.py @pseudo"""
import json, sys
P = sys.argv[1] if len(sys.argv) > 1 else "@pseudo"
ST = [(0.0,1.0,"Le **concours** de Noël"),(1.04,2.0,"est **terminé** !"),(2.08,3.0,"Merci à tous"),(3.04,4.3,"pour votre participation."),
(4.48,6.12,"Le **tirage au sort** a parlé…"),(6.16,7.85,"et voici notre **gagnante** !"),(7.92,8.75,"**Bravo** !"),
(8.8,9.96,"Tu remportes une **aventure**"),(10.0,11.14,"Ma Quête Légendaire,"),(11.16,12.5,"à vivre avec **ton enfant**,"),
(12.52,13.46,"dans **ta ville**."),(13.48,15.1,"On t'a écrit en **privé**."),(15.2,16.3,"Attention :"),(16.36,17.48,"on ne contacte la gagnante"),
(17.52,18.6,"que **depuis ce compte**."),(18.64,20.3,"Merci à tous **d'avoir joué** !")]
s = {"titre": "Concours de Noël : la gagnante", "type": "type2",
 "sujet": "Réel type 2 : annonce de la gagnante du concours de Noël (tirage ven. 11/12)",
 "promesses": ["ville"], "musique": "piste-50753", "musique_db": -14, "voix_fichier": "voix.mp3", "duree": 24,
 "titre_accroche": {"texte": "Concours de Noël :\n**la gagnante !**", "debut": 0, "fin": 2.6},
 "sous_titres": [{"debut": a, "fin": b, "texte": t} for a, b, t in ST],
 "planche": [
  {"type": "vide", "t": 0, "fin": 4.48, "x": 270, "y": 700, "rot": -5, "legende": "?"},
  {"type": "vide", "t": 0, "fin": 7.92, "x": 800, "y": 690, "rot": 4, "legende": "?"},
  {"type": "tampon", "t": 1.5, "x": 545, "y": 1150, "rot": -8, "texte": "TERMINÉ"},
  {"type": "photo", "t": 4.48, "x": 270, "y": 700, "rot": -5, "image": "img/tirage.jpg", "cadrage": "50% 50%", "legende": "Le tirage"},
  {"type": "photo", "t": 7.92, "x": 800, "y": 690, "rot": 4, "image": "img/joie.jpg", "cadrage": "45% 55%", "legende": "La gagnante !"},
  {"type": "note", "t": 9.52, "x": 290, "y": 1620, "rot": -4, "titre": "À gagner", "texte": "Une aventure Ma Quête Légendaire"},
  {"type": "note", "t": 11.52, "x": 790, "y": 1640, "rot": 3, "titre": "Pour qui ?", "texte": "Toi et ton enfant, dans ta ville"},
  {"type": "note", "t": 13.76, "x": 290, "y": 1900, "rot": 3, "titre": "Message privé", "texte": "Regarde tes messages 📩"},
  {"type": "tampon", "t": 16.8, "x": 760, "y": 1930, "rot": -6, "texte": "COMPTE OFFICIEL"}],
 "liens": [{"d": "M 485 1640 C 560 1590 620 1610 650 1660", "t": 11.5}, {"d": "M 600 1700 C 520 1780 440 1800 380 1840", "t": 13.8}],
 "encart": {"grand": P, "petit": "notre gagnante du concours de Noël 🎉", "debut": 6.32, "fin": 8.75},
 "camera": [{"t": 0, "x": 540, "y": 930, "z": 0.92}, {"t": 9.2, "x": 540, "y": 950, "z": 0.92}, {"t": 9.7, "x": 540, "y": 1720, "z": 1.05},
            {"t": 13.4, "x": 540, "y": 1740, "z": 1.02}, {"t": 13.9, "x": 540, "y": 1860, "z": 1.05}, {"t": 17.9, "x": 540, "y": 1870, "z": 1.0},
            {"t": 18.5, "x": 540, "y": 1400, "z": 0.5}, {"t": 24, "x": 540, "y": 1400, "z": 0.48}],
 "fin": {"debut": 18.64, "titre": "Merci à tous\n**d'avoir joué !**",
         "photos": [{"image": "img/tirage.jpg", "cadrage": "50% 50%", "legende": "Le tirage"},
                    {"image": "img/joie.jpg", "cadrage": "45% 55%", "legende": "La gagnante"},
                    {"image": "img/joie.jpg", "cadrage": "30% 70%", "legende": "L'aventure"}],
         "bouton": "🎉 FÉLICITATIONS !", "sous": "Bravo " + P + " · merci à tous !"}}
json.dump(s, open("script.json", "w"), ensure_ascii=False, indent=1)
