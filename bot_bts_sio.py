"""
Discord bot that sorts course files posted in one channel into the right course channel.

- Files posted in the drop channel (#general by default) are copied into the matching course
  channel, using the file name, the message text, the teacher's name and the file content
  (PDF, Word, PowerPoint, Excel, LibreOffice, code, plain text). When unsure, a menu asks.
- When someone asks for a file in the drop channel, the bot replies with a link if it is already sorted.
- Course channels accept files only (messages without a file are deleted).
- Unsorted files and errors are reported to a private channel through a webhook.

Settings: salons.json (channels, keywords, messages). Next to the script: token.txt (or DISCORD_TOKEN),
and optionally webhook.txt, profs.json and avatar.png.
"""
import io
import json
import os
import re
import traceback
import unicodedata
from pathlib import Path

import discord

ICI = Path(__file__).parent


def normaliser(texte: str) -> str:
    # splits camelCase and letters/digits ("TDmath3" -> "TD math 3"), removes accents, emoji and punctuation
    texte = re.sub(r"([a-z])([A-Z])", r"\1 \2", texte)
    texte = re.sub(r"([A-Za-z])(\d)|(\d)([A-Za-z])", lambda m: " ".join(g for g in m.groups() if g), texte)
    texte = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", texte)


def lire_json(nom: str, defaut=None):
    fichier = ICI / nom
    return json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else defaut


def lire_token() -> str:
    tok = os.environ.get("DISCORD_TOKEN", "").strip()
    fichier = ICI / "token.txt"
    if not tok and fichier.exists():
        tok = fichier.read_text(encoding="utf-8").strip()
    if not tok:
        raise SystemExit("No token: put it in token.txt or in the DISCORD_TOKEN variable.")
    return tok


# ---------------------------------------------------------------- settings (salons.json)
def norm_cle(cle: str) -> str:
    """Keyword as the bot compares it: "Réseau*" -> "reseau*" (accents and case do not matter)."""
    return " ".join(normaliser(cle.rstrip("*")).split()) + ("*" if cle.endswith("*") else "")


CONFIG = lire_json("salons.json")
if not CONFIG:
    raise SystemExit("salons.json is missing next to the script.")
# channel -> (menu label, keywords). Keyword: "word" = whole word, "word*" = word start, spaces allowed.
SALONS_COURS = {s: (c["label"], [norm_cle(k) for k in c["keywords"]]) for s, c in CONFIG["salons"].items()}
EXTENSIONS = {ext.lower(): s for ext, s in CONFIG.get("extensions", {}).items()}
SALON_DEPOT = CONFIG.get("salon_depot", "general")
SALON_ANGLAIS = CONFIG.get("salon_anglais")  # channel that gets a bonus for documents written in English, or null
TEXTES = CONFIG["messages"]

# Teacher's name (file name, message or document) = strongest hint: only their subjects remain.
# Two subjects: the content decides; otherwise their default subject, or the menu if it is null.
# {"name": [["channel", ...], "default channel or null"]}; real names stay local (see profs.example.json).
PROFS = {normaliser(nom).strip(): (tuple(m), d) for nom, (m, d) in lire_json("profs.json", {}).items()}

# Weights: the file name counts more than the message text, which counts more than the content.
POIDS_NOM, POIDS_TEXTE, POIDS_CONTENU, POIDS_LANGUE = 35, 30, 20, 12
SCORE_MIN, ECART_MIN = 8, 1.5  # below this, the menu asks (better than a wrong channel)
TAILLE_MAX_LECTURE = 20 * 1024 * 1024

EXT_TEXTE = {".txt", ".md", ".py", ".html", ".css", ".php", ".sql", ".js", ".csv", ".java", ".c", ".cpp",
             ".cs", ".json", ".xml", ".sh", ".ps1", ".bat", ".conf", ".cfg", ".ini", ".yml", ".yaml", ".ipynb", ".rtf"}
# Office / LibreOffice files are zips of XML: read with the standard library
XML_OFFICE = {".docx": r"word/(document|header\d*|footer\d*)\.xml", ".pptx": r"ppt/slides/slide\d+\.xml",
              ".xlsx": r"xl/(sharedStrings|worksheets/sheet\d+)\.xml", ".odt": r"content\.xml", ".odp": r"content\.xml",
              ".ods": r"content\.xml"}

MOTS_EN = {"the", "and", "is", "are", "of", "to", "you", "with", "this", "that", "what", "for", "your", "it",
           "in", "be", "have", "was", "were", "how", "which"}
MOTS_FR = {"le", "la", "les", "des", "est", "et", "une", "un", "du", "pour", "dans", "que", "qui", "sont",
           "sur", "avec", "au", "aux", "ce", "cette", "il", "elle"}
MOTS_DEMANDE = set(normaliser(" ".join(CONFIG.get("mots_demande", []))).split())
MOTS_VIDES = MOTS_FR | MOTS_EN | MOTS_DEMANDE | set(normaliser(" ".join(CONFIG.get("mots_ignores", []))).split())


def _motif(cle: str) -> str:
    base = re.escape(cle.rstrip("*")).replace(r"\ ", r"\s+")
    return r"\b" + base + (r"[a-z0-9]*" if cle.endswith("*") else "") + r"\b"


MOTIFS = {s: re.compile("|".join(_motif(c) for c in cles)) for s, (_, cles) in SALONS_COURS.items()}

# Channels are recognised by their normalised name: "💬・Général" is the drop channel "general".
DEPOT = normaliser(SALON_DEPOT).strip()
NOMS_SALONS = {normaliser(s).strip(): s for s in SALONS_COURS}


def cle_salon(salon) -> str | None:
    """Course channel key for a Discord channel, or None."""
    return NOMS_SALONS.get(normaliser(salon.name).strip())


def est_depot(salon) -> bool:
    return normaliser(salon.name).strip() == DEPOT


# ---------------------------------------------------------------- sorting
def compter(texte: str) -> dict:
    """Number of keywords found per channel (whole words only)."""
    norm = normaliser(texte)
    return {s: len(m.findall(norm)) for s, m in MOTIFS.items()}


def compter_nom(nom: str) -> dict:
    """Like compter(), but also finds glued words in file names: "coursreseau2", "tdmaths"."""
    norm = normaliser(nom)
    mots, colle = norm.split(), norm.replace(" ", "")
    res = compter(nom)
    for salon, (_, cles) in SALONS_COURS.items():
        longs = {c.rstrip("*").replace(" ", "") for c in cles if len(c.rstrip("*")) >= 4}
        res[salon] = max(res[salon], sum(colle.count(c) for c in longs if c not in mots))
    return res


def est_anglais(texte: str) -> bool:
    mots = normaliser(texte).split()
    en = sum(m in MOTS_EN for m in mots)
    fr = sum(m in MOTS_FR for m in mots)
    return en >= 15 and en > 2 * fr


def extraire_contenu(nom: str, data: bytes) -> str:
    ext = Path(nom).suffix.lower()
    try:
        if ext == ".pdf":
            from pypdf import PdfReader
            pages = PdfReader(io.BytesIO(data)).pages[:15]
            return " ".join((p.extract_text() or "") for p in pages)
        if ext in XML_OFFICE:
            import html
            import zipfile
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                xml = " ".join(z.read(n).decode("utf-8", "ignore") for n in z.namelist()
                               if re.fullmatch(XML_OFFICE[ext], n))
            # end of paragraph/cell = space; other tags sometimes split a word in two
            xml = re.sub(r"</(w:p|a:p|text:p|text:h|si|c|w:tab)>|<w:tab/>|<w:br/>", " ", xml)
            return html.unescape(re.sub(r"<[^>]+>", "", xml))[:500_000]
        if ext in EXT_TEXTE:
            return data[:200_000].decode("utf-8", "ignore")
    except Exception as e:
        print(f"Cannot read {nom}: {e}")
    return ""


def calculer_scores(nom_fichier: str, message: str, contenu: str) -> dict:
    scores = {s: 0.0 for s in SALONS_COURS}
    ext = Path(nom_fichier).suffix.lower()
    if EXTENSIONS.get(ext) in scores:
        scores[EXTENSIONS[ext]] += POIDS_NOM
    for s, n in compter_nom(Path(nom_fichier).stem).items():
        scores[s] += POIDS_NOM * min(n, 2)
    for s, n in compter(message or "").items():
        scores[s] += POIDS_TEXTE * min(n, 2)
    # content: share of each subject among the keywords found (a long document does not max out everything)
    hits = compter(contenu or "")
    total = sum(hits.values())
    if total >= 3:
        for s, n in hits.items():
            scores[s] += POIDS_CONTENU * n / total
    if SALON_ANGLAIS in scores and est_anglais(f"{message} {contenu}"):
        scores[SALON_ANGLAIS] += POIDS_LANGUE
    mots = set(normaliser(f"{nom_fichier} {message} {contenu}").split())
    matieres, defauts = set(), set()
    for prof in mots & PROFS.keys():
        matieres.update(PROFS[prof][0])
        defauts.add(PROFS[prof][1])
    matieres &= scores.keys()
    if 0 < len(matieres) <= 2:  # too many teachers named (a timetable...): ignore this hint
        scores = {s: scores[s] for s in matieres}
        meilleur = max(scores, key=scores.get)
        autre = max((v for s, v in scores.items() if s != meilleur), default=0)
        if scores[meilleur] > 0 and scores[meilleur] >= ECART_MIN * autre:
            scores[meilleur] += 100
        elif len(defauts) == 1 and next(iter(defauts)) in scores:
            scores[defauts.pop()] += 100
    return {s: round(v, 1) for s, v in scores.items() if v}


def deviner_salon(nom_fichier: str, message: str, contenu: str):
    classement = sorted(calculer_scores(nom_fichier, message, contenu).items(), key=lambda x: -x[1])
    if not classement or classement[0][1] < SCORE_MIN:
        return None
    # two subjects too close: do not guess, the menu asks
    if len(classement) > 1 and classement[0][1] < ECART_MIN * classement[1][1]:
        return None
    return classement[0][0]


# ---------------------------------------------------------------- files already sorted
# Rebuilt at start-up from the course channels, then kept up to date: nothing is stored on disk.
FICHIERS_CONNUS = []  # {"mots": set, "nom": str, "url": str, "salon": str}


def memoriser(salon: str, nom: str, url: str, texte: str = ""):
    mots = set(normaliser(f"{Path(nom).stem} {salon} {texte}").split()) - MOTS_VIDES
    FICHIERS_CONNUS.append({"mots": mots, "nom": nom, "url": url, "salon": salon})


def est_demande(texte: str) -> bool:
    return "?" in texte or bool(set(normaliser(texte).split()) & MOTS_DEMANDE)


def chercher_fichiers(texte: str, n: int = 3) -> list:
    """Sorted files sharing at least 2 useful words with the request (or all of them if it has fewer), newest first."""
    demande = {m for m in normaliser(texte).split() if len(m) > 1 or m.isdigit()} - MOTS_VIDES
    trouves = [(len(demande & f["mots"]), i, f) for i, f in enumerate(FICHIERS_CONNUS)]
    trouves = [t for t in trouves if t[0] >= min(2, len(demande)) and t[0]]
    meilleur = max((t[0] for t in trouves), default=0)
    return [f for score, _, f in sorted(trouves, key=lambda t: (-t[0], -t[1])) if score == meilleur][:n]


# ---------------------------------------------------------------- discord
intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)

FICHIER_WEBHOOK = ICI / "webhook.txt"
FICHIER_AVATAR = ICI / "avatar.png"
NOM_ALERTES = CONFIG.get("nom_alertes", "Course file sorter")


async def alerter(texte):
    """Sends an alert to a private channel through the webhook in webhook.txt (None = set its name and avatar)."""
    if not FICHIER_WEBHOOK.exists():
        return
    url = FICHIER_WEBHOOK.read_text(encoding="utf-8").strip()
    if not url:
        return
    try:
        import aiohttp
        async with aiohttp.ClientSession() as session:
            wh = discord.Webhook.from_url(url, session=session)
            if texte is None:
                await wh.edit(name=NOM_ALERTES, avatar=FICHIER_AVATAR.read_bytes())
                return
            await wh.send(texte[:2000], username=NOM_ALERTES)
    except Exception as e:
        print(f"Cannot send alert: {e}")


async def envoyer(guild, nom_salon, auteur, nom_fichier, data):
    salon = next((c for c in guild.text_channels if cle_salon(c) == nom_salon), None)
    if not salon:
        return None
    envoi = await salon.send(TEXTES["envoye_par"].format(auteur=auteur.mention, depot=SALON_DEPOT),
                             file=discord.File(io.BytesIO(data), filename=nom_fichier))
    memoriser(nom_salon, nom_fichier, envoi.jump_url)
    return salon


class ChoixSalon(discord.ui.View):
    """Menu shown when the bot could not find the subject."""

    def __init__(self, auteur, fichiers):
        super().__init__(timeout=24 * 3600)
        self.auteur, self.fichiers = auteur, fichiers  # fichiers = [(name, bytes)]
        select = discord.ui.Select(
            placeholder=TEXTES["menu"],
            options=[discord.SelectOption(label=lib, value=s) for s, (lib, _) in SALONS_COURS.items()][:25])
        select.callback = self.choisi
        self.add_item(select)

    async def choisi(self, interaction: discord.Interaction):
        if interaction.user.id != self.auteur.id and not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message(TEXTES["auteur_seul"], ephemeral=True)
            return
        nom_salon = interaction.data["values"][0]
        await interaction.response.defer()
        lignes = []
        for nom, data in self.fichiers:
            salon = await envoyer(interaction.guild, nom_salon, self.auteur, nom, data)
            if salon:
                lignes.append(f"`{nom}` → {salon.mention}")
        await interaction.message.edit(content=TEXTES["fichiers_ranges"] + "\n" + "\n".join(lignes), view=None)
        self.stop()

    async def on_error(self, interaction, error, item):
        trace = "".join(traceback.format_exception(error))[-1500:]
        await alerter(TEXTES["alerte_bug"].format(ou="menu", trace=trace))


async def creer_structure(guild: discord.Guild):
    """Creates the drop channel and the missing course channels (existing ones are kept, even renamed with an emoji)."""
    existants = {normaliser(c.name).strip() for c in guild.channels}
    if DEPOT not in existants:
        await guild.create_text_channel(SALON_DEPOT)
    manquants = [s for s in SALONS_COURS if normaliser(s).strip() not in existants]
    if not manquants:
        return
    cat_cours = discord.utils.get(guild.categories, name=CONFIG.get("categorie_cours", "COURS"))
    if not cat_cours:
        cat_cours = await guild.create_category(
            CONFIG.get("categorie_cours", "COURS"),
            overwrites={guild.default_role: discord.PermissionOverwrite(
                send_messages=True, attach_files=True, add_reactions=False,
                create_public_threads=False, create_private_threads=False)})
    for nom in manquants:
        await guild.create_text_channel(nom, category=cat_cours, topic=TEXTES["sujet_salon"])


@client.event
async def on_error(event, *args, **kwargs):
    trace = traceback.format_exc()
    print(trace)
    await alerter(TEXTES["alerte_bug"].format(ou=event, trace=trace[-1500:]))


@client.event
async def on_ready():
    print(f"Logged in as {client.user}")
    if FICHIER_AVATAR.exists() and not client.user.avatar:
        await client.user.edit(avatar=FICHIER_AVATAR.read_bytes())
    if FICHIER_AVATAR.exists():
        await alerter(None)
    if not client.guilds:
        print("!! The bot is on NO server: invite it with the OAuth2 link (scope 'bot').")
    for guild in client.guilds:
        try:
            await creer_structure(guild)
            print(f"Channels OK on server: {guild.name}")
        except discord.Forbidden:
            print(f"!! Permission denied on {guild.name}: give the bot 'Manage Channels'.")
    FICHIERS_CONNUS.clear()
    for guild in client.guilds:
        for salon in guild.text_channels:
            cle = cle_salon(salon)
            if cle:
                try:
                    async for m in salon.history(limit=3000, oldest_first=True):
                        for pj in m.attachments:
                            memoriser(cle, pj.filename, m.jump_url, m.content)
                except discord.Forbidden:
                    print(f"!! Cannot read #{salon.name}: give the bot 'Read Message History'.")
    print(f"{len(SALONS_COURS)} course channels, {len(FICHIERS_CONNUS)} course files known, {len(PROFS)} teachers")


@client.event
async def on_guild_join(guild: discord.Guild):
    await creer_structure(guild)
    print(f"Added to {guild.name}: channels created")


@client.event
async def on_message(message: discord.Message):
    if message.author.bot or not message.guild:
        return

    # --- Drop channel: sort the files posted ---
    if est_depot(message.channel) and message.attachments:
        ranges, inconnus = [], []
        for pj in message.attachments:
            data = await pj.read()
            contenu = extraire_contenu(pj.filename, data) if pj.size <= TAILLE_MAX_LECTURE else ""
            nom_salon = deviner_salon(pj.filename, message.content, contenu)
            salon = await envoyer(message.guild, nom_salon, message.author, pj.filename, data) if nom_salon else None
            if salon:
                ranges.append(f"`{pj.filename}` → {salon.mention}")
            else:
                inconnus.append((pj.filename, data))
        if ranges:
            await message.reply(TEXTES["fichiers_ranges"] + "\n" + "\n".join(ranges), mention_author=False)
        if inconnus:
            noms = ", ".join(f"`{n}`" for n, _ in inconnus)
            await alerter(TEXTES["alerte_non_trie"].format(serveur=message.guild.name, noms=noms,
                                                           auteur=message.author.display_name, lien=message.jump_url))
            await message.reply(TEXTES["non_reconnu"].format(noms=noms),
                                view=ChoixSalon(message.author, inconnus), mention_author=False)
        return

    # --- Drop channel: someone asks for a file that is already sorted ---
    if est_depot(message.channel) and est_demande(message.content):
        trouves = chercher_fichiers(message.content)
        if trouves:
            await message.reply(TEXTES["deja_range"] + "\n" + "\n".join(
                TEXTES["lien_fichier"].format(nom=f["nom"], salon=f["salon"], url=f["url"]) for f in trouves),
                mention_author=False)
        return

    cle = cle_salon(message.channel)
    if not cle:
        return
    # --- Course channels: files posted directly are remembered for requests ---
    if message.attachments:
        for pj in message.attachments:
            memoriser(cle, pj.filename, message.jump_url, message.content)
        return
    # --- Course channels: files only ---
    try:
        await message.delete()
        await message.channel.send(TEXTES["fichiers_seulement"].format(auteur=message.author.mention, depot=SALON_DEPOT),
                                   delete_after=5)
    except discord.Forbidden:
        pass


if __name__ == "__main__":
    client.run(lire_token())
