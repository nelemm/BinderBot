"""Checks the file sorting: python test_analyse.py (run it again after changing keywords)."""
import json
from pathlib import Path

import bot_bts_sio as bot

# Fictional teachers from the example file, so the test does not depend on the local profs.json
exemple = json.loads((Path(__file__).parent / "profs.example.json").read_text(encoding="utf-8"))
bot.PROFS = {nom: (tuple(m), d) for nom, (m, d) in exemple.items()}

CAS = [
    # (file name, message, content, expected channel or None for the menu)
    ("TD3_Maths.pdf", "", "", "maths"),
    ("coursreseau2.pdf", "", "", "sisr-b1-res"),
    ("lab.pkt", "", "", "sisr-b1-res"),
    ("exo.py", "", "def f(x): return x", "sisr-b1-dev"),
    ("scan.pdf", "le cours de maths d'aujourd'hui", "", "maths"),
    ("doc.pdf", "", "Configurer les VLAN sur le commutateur Cisco, adressage IPv4, masque /26, passerelle et DHCP.", "sisr-b1-res"),
    ("doc.pdf", "", "Le phishing et les rançongiciels selon l'ANSSI. Mot de passe robuste, RGPD et CNIL.", "cyber"),
    ("doc.pdf", "", "Requête SQL SELECT avec jointure, MCD et MLD Merise, clé primaire, boucle tant que en Python.", "sisr-b1-dev"),
    ("doc.pdf", "", "Synthèse : le corpus comprend un roman et un poème. Écriture personnelle et argumentation.", "culture-generale"),
    ("doc.pdf", "", "GLPI pour la gestion de parc, inventaire OCS, tickets d'incident et helpdesk ITIL.", "sisr-atp"),
    ("doc.pdf", "", "Read the text and answer the questions. What is the role of the help desk? The technician is in "
                    "charge of the users. It is used to talk about what you have to do with your partner and the team.", "anglais"),
    ("Cyber_TP.pdf", "", "Configurer les VLAN sur le commutateur Cisco, adressage IPv4, masque et passerelle.", "cyber"),
    # teachers: a two-subject teacher goes to their default subject unless the content clearly says otherwise
    ("doc.pdf", "", "M. Martin - Le phishing et les rançongiciels selon l'ANSSI. Mot de passe robuste, RGPD.", "sisr-b1-res"),
    ("Cyber_Martin.pdf", "", "", "sisr-b1-res"),
    ("doc.pdf", "", "M. MARTIN - GLPI pour la gestion de parc, inventaire OCS, tickets d'incident, helpdesk ITIL.", "sisr-atp"),
    ("doc.pdf", "", "Mme Durand - Requête SQL SELECT avec jointure, MCD et MLD Merise, boucle tant que en Python.", "sisr-b1-dev"),
    ("doc.pdf", "", "Mme Durand - Le phishing et les rançongiciels selon l'ANSSI. Mot de passe robuste, RGPD.", "cyber"),
    ("doc.pdf", "", "Mme Durand - consignes du devoir", None),
    ("scan.pdf", "cours de Bernard", "", "maths"),
    ("doc.pdf", "", "Emploi du temps : Martin, Bernard, Durand, Smith", None),
    # nothing to read, or misleading words: the menu asks
    ("photo.jpg", "", "", None),
    ("doc.pdf", "", "Rendez-vous à cet endroit, il fera probablement beau. Voir https://www.exemple.fr", None),
]

erreurs = [(n, m, a, bot.deviner_salon(n, m, c)) for n, m, c, a in CAS if bot.deviner_salon(n, m, c) != a]
for e in erreurs:
    print("ERROR", e)

# Requests for files already sorted
bot.memoriser("maths", "TD3_Maths.pdf", "url-td3")
bot.memoriser("cyber", "Cours_RGPD.pdf", "url-rgpd")
DEMANDES = [("qqn a le td 3 de maths ?", ["TD3_Maths.pdf"]), ("vous avez le cours sur le rgpd ?", ["Cours_RGPD.pdf"]),
            ("on mange où ce midi ?", [])]
for texte, attendu in DEMANDES:
    trouve = [f["nom"] for f in bot.chercher_fichiers(texte)]
    if trouve != attendu:
        erreurs.append((texte, attendu, trouve))
        print("ERROR", texte, attendu, trouve)

total = len(CAS) + len(DEMANDES)
print(f"{total - len(erreurs)}/{total} OK")
assert not erreurs
