# Discord course file sorter

*[Version française](README.fr.md)*

A small Discord bot for a class server (built for a French BTS SIO class). Students drop their course files in `#general`; the bot copies each file into the right course channel.

## What it does

- **Sorts files posted in `#general`** into the course channels. It looks at:
  - the file name (`TD3_Maths.pdf`, `coursreseau2.pdf`…) and its extension (`.pkt` → networking, `.py` → development);
  - the text of the message;
  - the teacher's name, if it appears (see [Teachers](#teachers));
  - the content of the file: PDF, Word, PowerPoint, Excel, LibreOffice (odt, odp, ods), code and plain text, and whether the document is written in English.
- **Asks when unsure.** If two subjects are too close, or nothing can be read (a photo, a scan), a menu lets the sender pick the channel. It never guesses at random.
- **Answers requests.** When someone asks in `#general` for a file that is already sorted ("qqn a le td 3 de maths ?"), the bot replies with a link to it.
- **Keeps course channels clean.** Messages without a file are deleted, with a short reminder.
- **Reports to you.** Unsorted files and errors are sent to a private channel of your choice through a webhook.
- **Creates the channels** it needs on first start, and sets its own avatar from `avatar.png`.

The messages shown to students are in French; the channel names and keywords are in `bot_bts_sio.py` (`SALONS_COURS`).

## Setup

### 1. Create the Discord bot

1. On the [Discord Developer Portal](https://discord.com/developers/applications), create an application, then open **Bot**.
2. Turn on **Message Content Intent**.
3. Copy the token (**Reset Token**).
4. Invite the bot with the OAuth2 URL generator: scope `bot`, permissions **Manage Channels**, **View Channels**, **Send Messages**, **Manage Messages**, **Attach Files**, **Read Message History**.

### 2. Files next to `bot_bts_sio.py`

| File | Needed | Content |
|---|---|---|
| `token.txt` | yes (or the `DISCORD_TOKEN` variable) | the bot token, on one line |
| `webhook.txt` | no | URL of a webhook in a private channel, for alerts |
| `profs.json` | no | your teachers, see below |
| `avatar.png` | no | image for the bot and the alert webhook |

`token.txt`, `webhook.txt` and `profs.json` are in `.gitignore`: never commit them.

### Teachers

A teacher's name is the most reliable hint, so the bot only keeps that teacher's subjects. Copy `profs.example.json` to `profs.json` and put your teachers in it:

```json
{
  "martin": [["sisr-b1-res", "sisr-atp"], "sisr-b1-res"],
  "durand": [["cyber", "sisr-b1-dev"], null]
}
```

Each entry is `name: [[subjects], default subject]`, with the name in lower case and without accents. With two subjects, the content decides; if it does not, the file goes to the default subject, or the menu asks when the default is `null`. If several teachers are named (a timetable, for example), this hint is ignored.

## Run it

### With Docker (for example a QNAP NAS with Container Station)

Put the bot folder on the NAS, change the volume path in `docker-compose.yml`, then create the application from that YAML. The container installs the requirements at each start, then runs the bot. On a small NAS, set a memory limit of 256 MB in the container's resource settings.

### On Windows

Install Python 3.10 or later, then:

```
py -m pip install -r requirements.txt
lancer_bot.bat
```

Run only one copy of the bot at a time, or every file is posted twice.

## Tests

```
python test_analyse.py
```

It checks the sorting on typical cases (every subject, teachers, misleading words) and the file requests. Run it again after changing keywords or weights.

## Customise

- **Channels and keywords:** `SALONS_COURS` in `bot_bts_sio.py`. A keyword ending with `*` matches the start of a word (`reseau*` matches `reseaux`).
- **Weights and thresholds:** `POIDS_*`, `SCORE_MIN` and `ECART_MIN`. A higher `ECART_MIN` makes the bot ask more often instead of guessing.
- **Extensions:** `EXTENSIONS` maps an extension to a channel.

## Limits

- Images and scanned PDFs have no readable text: they always go through the menu (no OCR, to stay light on a small NAS).
- The choice menu stops working if the bot restarts before someone picks a channel.

## License

[MIT](LICENSE): you can reuse and modify this code, as long as you keep the license notice.
