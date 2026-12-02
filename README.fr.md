# Bot Discord de tri des fichiers de cours

*[English version](README.md)*

Un petit bot Discord pour un serveur de classe (fait pour une classe de BTS SIO). Les élèves déposent leurs fichiers de cours dans `#general`, et le bot copie chaque fichier dans le bon salon de cours.

## Ce qu'il fait

- **Il trie les fichiers envoyés dans `#general`** vers les salons de cours. Il regarde :
  - le nom du fichier (`TD3_Maths.pdf`, `coursreseau2.pdf`…) et son extension (`.pkt` → réseau, `.py` → développement) ;
  - le texte du message ;
  - le nom du prof, s'il apparaît (voir [Profs](#profs)) ;
  - le contenu du fichier : PDF, Word, PowerPoint, Excel, LibreOffice (odt, odp, ods), code et texte, et si le document est rédigé en anglais.
- **Il demande quand il hésite.** Si deux matières sont trop proches, ou si rien n'est lisible (une photo, un scan), un menu permet à l'auteur de choisir le salon. Il ne devine jamais au hasard.
- **Il répond aux demandes.** Quand quelqu'un demande dans `#general` un fichier déjà rangé (« qqn a le td 3 de maths ? »), le bot répond avec son lien.
- **Il garde les salons de cours propres.** Les messages sans fichier sont supprimés, avec un court rappel.
- **Il te prévient.** Les fichiers non triés et les erreurs sont envoyés dans un salon privé de ton choix, par un webhook.
- **Il crée les salons** dont il a besoin au premier démarrage, et met sa propre photo à partir de `avatar.png`.

Les messages vus par les élèves sont en français. Les noms des salons et les mots-clés sont dans `bot_bts_sio.py` (`SALONS_COURS`).

## Installation

### 1. Créer le bot Discord

1. Sur le [portail développeur Discord](https://discord.com/developers/applications), crée une application, puis ouvre **Bot**.
2. Active **Message Content Intent**.
3. Copie le token (**Reset Token**).
4. Invite le bot avec le générateur d'URL OAuth2 : scope `bot`, permissions **Gérer les salons**, **Voir les salons**, **Envoyer des messages**, **Gérer les messages**, **Joindre des fichiers**, **Voir les anciens messages**.

### 2. Fichiers à côté de `bot_bts_sio.py`

| Fichier | Obligatoire | Contenu |
|---|---|---|
| `token.txt` | oui (ou la variable `DISCORD_TOKEN`) | le token du bot, sur une ligne |
| `webhook.txt` | non | l'URL d'un webhook dans un salon privé, pour les alertes |
| `profs.json` | non | tes profs, voir ci-dessous |
| `avatar.png` | non | l'image du bot et du webhook d'alertes |

`token.txt`, `webhook.txt` et `profs.json` sont dans `.gitignore` : ne les commite jamais.

### Profs

Le nom du prof est l'indice le plus fiable : le bot ne garde alors que les matières de ce prof. Copie `profs.example.json` en `profs.json` et mets-y tes profs :

```json
{
  "martin": [["sisr-b1-res", "sisr-atp"], "sisr-b1-res"],
  "durand": [["cyber", "sisr-b1-dev"], null]
}
```

Chaque ligne est `nom: [[matières], matière par défaut]`, avec le nom en minuscules et sans accents. Avec deux matières, le contenu tranche ; sinon le fichier va dans la matière par défaut, ou le menu demande si elle vaut `null`. Si plusieurs profs sont cités (un emploi du temps, par exemple), cet indice est ignoré.

## Lancer le bot

### Avec Docker (par exemple un NAS QNAP avec Container Station)

Mets le dossier du bot sur le NAS, change le chemin du volume dans `docker-compose.yml`, puis crée l'application à partir de ce YAML. Le conteneur installe les dépendances à chaque démarrage, puis lance le bot. Sur un petit NAS, mets une limite de mémoire de 256 Mo dans les paramètres de ressources du conteneur.

### Sous Windows

Installe Python 3.10 ou plus récent, puis :

```
py -m pip install -r requirements.txt
lancer_bot.bat
```

Ne lance qu'une seule copie du bot à la fois, sinon chaque fichier est posté deux fois.

## Tests

```
python test_analyse.py
```

Il vérifie le tri sur des cas types (chaque matière, les profs, les mots trompeurs) et les demandes de fichiers. Relance-le après chaque changement de mots-clés ou de poids.

## Personnaliser

- **Salons et mots-clés :** `SALONS_COURS` dans `bot_bts_sio.py`. Un mot-clé qui finit par `*` correspond au début d'un mot (`reseau*` trouve `reseaux`).
- **Poids et seuils :** `POIDS_*`, `SCORE_MIN` et `ECART_MIN`. Un `ECART_MIN` plus grand fait demander le bot plus souvent au lieu de deviner.
- **Extensions :** `EXTENSIONS` associe une extension à un salon.

## Limites

- Les images et les PDF scannés n'ont pas de texte lisible : ils passent toujours par le menu (pas d'OCR, pour rester léger sur un petit NAS).
- Le menu de choix ne marche plus si le bot redémarre avant que quelqu'un ait choisi.

## Licence

[MIT](LICENSE) : tu peux réutiliser et modifier ce code, à condition de garder la mention de licence.
