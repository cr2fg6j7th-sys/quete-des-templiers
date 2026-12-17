import json,sys
st=[(0.16,0.9,"**Bon…**"),(1.04,1.62,"j'ai une **nouvelle**"),(1.64,2.5,"à vous **annoncer**,"),(2.56,3.46,"et **franchement**,"),(3.52,4.36,"j'ai du mal à la garder"),(4.4,5.2,"**pour moi**…"),(5.84,6.38,"Vous connaissez"),(6.4,7.66,"nos **quêtes de chevaliers** ?"),(7.7,8.5,"Les **énigmes**,"),(8.52,9.34,"le **Grand Maître**,"),(9.36,10.4,"le **trésor**…"),(10.44,11.54,"Eh bien **très bientôt**,"),(11.56,12.3,"il n'y aura plus que"),(12.32,13.3,"des **chevaliers**."),(13.32,13.66,"**Euh…**"),(13.68,14.36,"non, **attendez**,"),(14.4,15.6,"je **reformule** !"),(15.68,17.0,"Les chevaliers **restent**, hein !"),(17.01,17.64,"Mais il va y avoir"),(17.68,18.52,"**de nouvelles quêtes**,"),(18.56,19.96,"dans **plein d'autres thèmes** !"),(20.0,20.78,"**Lesquels** ?"),(20.8,21.72,"Ah… **ça**,"),(21.76,23.16,"c'est encore **un secret**."),(23.2,24.3,"Même pour vous…"),(24.45,25.5,"Alors, pour ne pas louper"),(25.52,26.3,"leur **arrivée**,"),(26.32,27.15,"**abonnez-vous** !"),(27.17,27.65,"Et dites-moi"),(27.68,28.45,"**en commentaire** :"),(28.5,30.1,"vous rêvez de **quel thème** ?")]
F=1/1.08
st=[(round(a*F,2),round(b*F,2),t) for a,b,t in st]
s={"titre":"De nouvelles quêtes arrivent bientôt","type":"type2","sujet":"Réel type 2 actualité : nouveaux thèmes de quêtes (annonce Nathan 17/12)","promesses":[],
"musique":sys.argv[1],"musique_db":-15,"voix_fichier":"voix-a.mp3","duree":30,
"titre_accroche":{"texte":"**Grande nouvelle**…\nmais chut 🤫","debut":0,"fin":3.4},
"sous_titres":[{"debut":a,"fin":b,"texte":t} for a,b,t in st],
"planche":[
 {"type":"vide","t":0,"fin":5.9,"x":270,"y":700,"rot":-5,"legende":"?"},
 {"type":"vide","t":0,"fin":7.7,"x":800,"y":690,"rot":4,"legende":"?"},
 {"type":"photo","t":5.9,"x":270,"y":700,"rot":-5,"image":"img/adoubement.jpg","cadrage":"50% 55%","legende":"Nos chevaliers"},
 {"type":"photo","t":7.7,"x":800,"y":690,"rot":4,"image":"img/enigme.jpg","cadrage":"50% 60%","legende":"Les énigmes"},
 {"type":"tampon","t":11.0,"x":330,"y":1130,"rot":-8,"texte":"TRÈS BIENTÔT"},
 {"type":"note","t":14.5,"x":800,"y":1170,"rot":5,"titre":"Oups !","texte":"Je reformule…"},
 {"type":"vide","t":17.7,"x":270,"y":1750,"rot":-4,"legende":"Votre idée ?"},
 {"type":"vide","t":18.6,"x":800,"y":1760,"rot":4,"legende":"Votre idée ?"},
 {"type":"tampon","t":22.6,"x":545,"y":2130,"rot":-7,"texte":"TOP SECRET"}
],
"liens":[],
"camera":[{"t":0,"x":540,"y":930,"z":0.92},{"t":16.9,"x":540,"y":980,"z":0.92},{"t":17.5,"x":540,"y":1800,"z":1.0},{"t":24.0,"x":540,"y":1830,"z":0.97},{"t":24.45,"x":540,"y":1500,"z":0.44},{"t":32.5,"x":540,"y":1500,"z":0.42}],
"fin":{"debut":24.45,"titre":"Et vous, quel thème\n**pour vos enfants ?**","photos":[
 {"image":"img/adoubement.jpg","cadrage":"50% 55%","legende":"Les chevaliers"},
 {"image":"img/idee1.jpg","cadrage":"50% 50%","legende":"Votre idée ?"},
 {"image":"img/idee2.jpg","cadrage":"50% 50%","legende":"Et la vôtre ?"}],
 "bouton":"💬 VOTRE IDÉE 👇","sous":"1 mot ou 1 emoji suffit 👇 · abonnez-vous 🔔"}}
for p in s["planche"]:
    p["t"]=round(p["t"]*F,2)
    if "fin" in p and p["fin"]: p["fin"]=round(p["fin"]*F,2)
for c in s["camera"][:-1]: c["t"]=round(c["t"]*F,2)
s["camera"][-1]["t"]=30
s["fin"]["debut"]=round(s["fin"]["debut"]*F,2)
json.dump(s,open('script.json','w'),ensure_ascii=False,indent=1)
