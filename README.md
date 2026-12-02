# Discord course file sorter

*[Version française](README.fr.md)*

A small Discord bot for a class server. Students drop their course files in one channel; the bot copies each file into the right course channel. It was built for a French BTS SIO class, and everything specific to that class lives in one settings file, [`salons.json`](salons.json), so you can adapt it to your own class without touching the code.

## What it does

- **Sorts files posted in the drop channel** (`#general` by default) into the course channels. It looks at:
  - the file name (`TD3_Maths.pdf`, `coursreseau2.pdf`…) and its extension (`.pkt` → networking, `.py` → development);
  - the text of the message;
  - the teacher's name, if it appears (see [Teachers](#teachers));
  - the content of the file: PDF, Word, PowerPoint, Excel, LibreOffice (odt, odp, ods), code and plain text, and whether the document is written in English.
- **Asks when unsure.** If two subjects are too close, or nothing can be read (a photo, a scan), a menu lets the sender pick the channel. It never guesses at random.
- **Answers requests.** When someone asks in the drop channel for a file that is already sorted ("qqn a le td 3 de maths ?"), the bot replies with a link to it.
- **Keeps course channels clean.** Messages without a file are deleted, with a short reminder.
- **Reports to you.** Unsorted files and errors are sent to a private channel of your choice through a webhook.
- **Creates the channels it needs** on first start, and sets its own avatar from `avatar.png`.

Channels are recognised even when you rename them with an emoji or an accent: `💬・Général` is still the drop channel `general`, and `📐・maths` is still `maths`.

## Install it on your server

### 1. Create the Discord bot

1. On the [Discord Developer Portal](https://discord.com/developers/applications), create an application, then open **Bot**.
2. Turn on **Message Content Intent**.
3. Copy the token (**Reset Token**).
4. Invite the bot with **OAuth2 > URL Generator**: scope `bot`, permissions **Manage Channels**, **View Channels**, **Send Messages**, **Manage Messages**, **Attach Files**, **Read Message History**.

### 2. Get the files

Download this repository (**Code > Download ZIP**, or `git clone`), then put next to `bot_bts_sio.py`:

| File | Needed | Content |
|---|---|---|
| `token.txt` | yes (or the `DISCORD_TOKEN` variable) | the bot token, on one line |
| `salons.json` | yes (included) | your channels, keywords and messages, see below |
| `profs.json` | no | your teachers, see below |
| `webhook.txt` | no | URL of a webhook in a private channel, for alerts |
| `avatar.png` | no (included) | image for the bot and the alert webhook |

`token.txt`, `webhook.txt` and `profs.json` are in `.gitignore`: never commit them.

### 3. Run it

**On Windows:** install Python 3.10 or later, then run `lancer_bot.bat` (the first time, run `py -m pip install -r requirements.txt`).

**With Docker** (for example a QNAP NAS with Container Station): put the bot folder on the server, change the volume path in `docker-compose.yml`, then create the application from that YAML. The container installs the requirements at each start, then runs the bot. On a small NAS, set a memory limit of 256 MB in the container's resource settings.

The log should show `Logged in as …`, `Channels OK on server: …` and how many course channels, files and teachers it knows. Run only one copy of the bot at a time, or every file is posted twice.

## Adapt it to your class: `salons.json`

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

| Setting | What it is |
|---|---|
| `salon_depot` | the channel where students drop their files |
| `categorie_cours` | category in which missing course channels are created |
| `salons` | one entry per course channel: its name, the label shown in the menu, and its keywords |
| `salon_anglais` | the channel that gets a bonus when a document is written in English (`null` to turn it off) |
| `nom_alertes` | name of the alert webhook |
| `extensions` | an extension alone sends the file to this channel |
| `mots_demande` | words that make a message a request for a file ("can someone send…") |
| `mots_ignores` | words ignored when looking for a requested file |
| `messages` | every text the bot writes; keep the `{…}` placeholders |

**Keywords:**
- Accents and capital letters do not matter (`Probabilité` = `probabilite`).
- `word` matches the whole word only; `word*` matches the start of a word (`reseau*` matches `reseaux`).
- Several words are allowed (`table de vérité`).
- Avoid very common words: they send files to the wrong channel.

After a change, restart the bot and run the tests.

### Teachers

A teacher's name is the most reliable hint, so the bot only keeps that teacher's subjects. Copy `profs.example.json` to `profs.json` and put your teachers in it:

```json
{
  "martin": [["sisr-b1-res", "sisr-atp"], "sisr-b1-res"],
  "durand": [["cyber", "sisr-b1-dev"], null]
}
```

Each entry is `name: [[subjects], default subject]`. With two subjects, the content decides; if it does not, the file goes to the default subject, or the menu asks when the default is `null`. If several teachers are named (a timetable, for example), this hint is ignored.

## Tests

```
python test_analyse.py
```

It checks the sorting on typical cases (every subject, teachers, misleading words) and the file requests, with the BTS SIO settings. If you change `salons.json` for another class, adapt the cases in the test to your subjects.

## Fine-tuning

In `bot_bts_sio.py`: the weights `POIDS_*`, `SCORE_MIN` and `ECART_MIN`. A higher `ECART_MIN` makes the bot ask more often instead of guessing.

## Limits

- Images and scanned PDFs have no readable text: they always go through the menu (no OCR, to stay light on a small server).
- The choice menu stops working if the bot restarts before someone picks a channel.
- The menu shows at most 25 channels (a Discord limit).

## License

[MIT](LICENSE): you can reuse and modify this code, as long as you keep the license notice.
