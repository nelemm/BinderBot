# Bot Discord de tri des fichiers de cours

*[English version](README.md)*

Un petit bot Discord pour un serveur de classe. Les élèves déposent leurs fichiers de cours dans un salon, et le bot copie chaque fichier dans le bon salon de cours. Il a été fait pour une classe de BTS SIO, et tout ce qui est propre à cette classe se trouve dans un seul fichier de réglages, [`salons.json`](salons.json) : tu peux donc l'adapter à ta classe sans toucher au code.

## Ce qu'il fait

- **Il trie les fichiers envoyés dans le salon de dépôt** (`#general` par défaut) vers les salons de cours. Il regarde :
  - le nom du fichier (`TD3_Maths.pdf`, `coursreseau2.pdf`…) et son extension (`.pkt` → réseau, `.py` → développement) ;
  - le texte du message ;
  - le nom du prof, s'il apparaît (voir [Profs](#profs)) ;
  - le contenu du fichier : PDF, Word, PowerPoint, Excel, LibreOffice (odt, odp, ods), code et texte, et si le document est rédigé en anglais.
- **Il demande quand il hésite.** Si deux matières sont trop proches, ou si rien n'est lisible (une photo, un scan), un menu permet à l'auteur de choisir le salon. Il ne devine jamais au hasard.
- **Il répond aux demandes.** Quand quelqu'un demande dans le salon de dépôt un fichier déjà rangé (« qqn a le td 3 de maths ? »), le bot répond avec son lien.
- **Il garde les salons de cours propres.** Les messages sans fichier sont supprimés, avec un court rappel.
- **Il te prévient.** Les fichiers non triés et les erreurs sont envoyés dans un salon privé de ton choix, par un webhook.
- **Il crée les salons dont il a besoin** au premier démarrage, et met sa propre photo à partir de `avatar.png`.

Les salons sont reconnus même si tu les renommes avec un emoji ou un accent : `💬・Général` reste le salon de dépôt `general`, et `📐・maths` reste `maths`.

## L'installer sur ton serveur

### 1. Créer le bot Discord

1. Sur le [portail développeur Discord](https://discord.com/developers/applications), crée une application, puis ouvre **Bot**.
2. Active **Message Content Intent**.
3. Copie le token (**Reset Token**).
4. Invite le bot avec **OAuth2 > URL Generator** : scope `bot`, permissions **Gérer les salons**, **Voir les salons**, **Envoyer des messages**, **Gérer les messages**, **Joindre des fichiers**, **Voir les anciens messages**.

### 2. Récupérer les fichiers

Télécharge ce dépôt (**Code > Download ZIP**, ou `git clone`), puis mets à côté de `bot_bts_sio.py` :

| Fichier | Obligatoire | Contenu |
|---|---|---|
| `token.txt` | oui (ou la variable `DISCORD_TOKEN`) | le token du bot, sur une ligne |
| `salons.json` | oui (fourni) | tes salons, mots-clés et messages, voir plus bas |
| `profs.json` | non | tes profs, voir plus bas |
| `webhook.txt` | non | l'URL d'un webhook dans un salon privé, pour les alertes |
| `avatar.png` | non (fourni) | l'image du bot et du webhook d'alertes |

`token.txt`, `webhook.txt` et `profs.json` sont dans `.gitignore` : ne les commite jamais.

### 3. Le lancer

**Sous Windows :** installe Python 3.10 ou plus récent, puis lance `lancer_bot.bat` (la première fois, lance `py -m pip install -r requirements.txt`).

**Avec Docker** (par exemple un NAS QNAP avec Container Station) : mets le dossier du bot sur le serveur, change le chemin du volume dans `docker-compose.yml`, puis crée l'application à partir de ce YAML. Le conteneur installe les dépendances à chaque démarrage, puis lance le bot. Sur un petit NAS, mets une limite de mémoire de 256 Mo dans les paramètres de ressources du conteneur.

Le journal doit afficher `Logged in as …`, `Channels OK on server: …`, puis le nombre de salons de cours, de fichiers et de profs connus. Ne lance qu'une seule copie du bot à la fois, sinon chaque fichier est posté deux fois.

## L'adapter à ta classe : `salons.json`

```json
{
  "salon_depot": "general",
  "categorie_cours": "📚 COURS",
  "salon_anglais": "anglais",
  "nom_alertes": "Bot BTS SIO",
  "salons": {
    "maths": {
      "label": "Maths",
      "keywords": ["math", "maths", "probabilité*", "matrice*", "table de vérité"]
    }
  },
  "extensions": {".py": "sisr-b1-dev", ".pkt": "sisr-b1-res"},
  "mots_demande": ["envoyer", "quelqu", "avez", "besoin"],
  "mots_ignores": ["cours", "fichier", "merci"],
  "messages": { "...": "..." }
}
```

| Réglage | Ce que c'est |
|---|---|
| `salon_depot` | le salon où les élèves déposent leurs fichiers |
| `categorie_cours` | la catégorie où sont créés les salons de cours manquants |
| `salons` | une entrée par salon de cours : son nom, le libellé affiché dans le menu, et ses mots-clés |
| `salon_anglais` | le salon qui reçoit un bonus quand un document est rédigé en anglais (`null` pour le désactiver) |
| `nom_alertes` | le nom du webhook d'alertes |
| `extensions` | une extension seule envoie le fichier dans ce salon |
| `mots_demande` | les mots qui font d'un message une demande de fichier (« quelqu'un peut envoyer… ») |
| `mots_ignores` | les mots ignorés quand le bot cherche un fichier demandé |
| `messages` | tous les textes écrits par le bot ; garde les `{…}` |

**Les mots-clés :**
- Les accents et les majuscules ne comptent pas (`Probabilité` = `probabilite`).
- `mot` ne trouve que le mot entier ; `mot*` trouve le début d'un mot (`reseau*` trouve `reseaux`).
- Plusieurs mots sont permis (`table de vérité`).
- Évite les mots trop courants : ils envoient des fichiers dans le mauvais salon.

Après un changement, redémarre le bot et lance les tests.

### Profs

Le nom du prof est l'indice le plus fiable : le bot ne garde alors que les matières de ce prof. Copie `profs.example.json` en `profs.json` et mets-y tes profs :

```json
{
  "martin": [["sisr-b1-res", "sisr-atp"], "sisr-b1-res"],
  "durand": [["cyber", "sisr-b1-dev"], null]
}
```

Chaque ligne est `nom: [[matières], matière par défaut]`. Avec deux matières, le contenu tranche ; sinon le fichier va dans la matière par défaut, ou le menu demande si elle vaut `null`. Si plusieurs profs sont cités (un emploi du temps, par exemple), cet indice est ignoré.

## Tests

```
python test_analyse.py
```

Il vérifie le tri sur des cas types (chaque matière, les profs, les mots trompeurs) et les demandes de fichiers, avec les réglages du BTS SIO. Si tu changes `salons.json` pour une autre classe, adapte les cas du test à tes matières.

## Réglages fins

Dans `bot_bts_sio.py` : les poids `POIDS_*`, `SCORE_MIN` et `ECART_MIN`. Un `ECART_MIN` plus grand fait demander le bot plus souvent au lieu de deviner.

## Limites

- Les images et les PDF scannés n'ont pas de texte lisible : ils passent toujours par le menu (pas d'OCR, pour rester léger sur un petit serveur).
- Le menu de choix ne marche plus si le bot redémarre avant que quelqu'un ait choisi.
- Le menu affiche au plus 25 salons (une limite de Discord).

## Licence

[MIT](LICENSE) : tu peux réutiliser et modifier ce code, à condition de garder la mention de licence.
