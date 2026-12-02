"""
Discord bot for a BTS SIO class server.

- Creates the course channels if they are missing.
- Course channels accept files only (messages without a file are deleted).
- Files posted in #general are sorted into the right course channel, using the file name,
  the message text, the teacher's name and the file content (PDF, Word, PowerPoint, Excel,
  LibreOffice, code, plain text). When the subject is unclear, a menu asks where to put it.
- When someone asks for a file in #general, the bot replies with a link if it is already sorted.
- Unsorted files and errors are reported to a private channel through a webhook.

Files next to the script: token.txt (or DISCORD_TOKEN), webhook.txt and profs.json (optional),
avatar.png (optional). User-facing messages are in French, for a French class.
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


# ---------------------------------------------------------------- token
def lire_token() -> str:
    tok = os.environ.get("DISCORD_TOKEN", "").strip()
    fichier = ICI / "token.txt"
    if not tok and fichier.exists():
        tok = fichier.read_text(encoding="utf-8").strip()
    if not tok:
        raise SystemExit("No token: put it in token.txt or in the DISCORD_TOKEN variable.")
    return tok


# ---------------------------------------------------------------- course channels
# Keyword: "word" = whole word, "word*" = word start (reseau* -> reseaux), spaces allowed.
# Keywords are written without accents, in lower case (the text is normalised the same way).
SALONS_COURS = {
    # channel           : (menu label, keywords)
    "sisr-atp":         ("SISR ATP", ["atp", "atelier*", "professionnalisation", "glpi", "ticket*", "incident*",
                                      "helpdesk", "itil", "inventaire", "ocs", "parc informatique", "cahier des charges",
                                      "portefeuille de competences", "situation professionnelle", "gestion de parc"]),
    "anglais":          ("Anglais", ["anglais", "english", "eng", "ang", "vocabulary", "grammar", "lv1", "toeic",
                                     "irregular verbs", "comprehension ecrite", "comprehension orale", "expression orale"]),
    "maths":            ("Maths", ["math", "maths", "mathematique*", "probabilite*", "algebre", "binaire",
                                   "hexadecimal*", "booleen*", "boole", "matrice*", "matriciel*", "statistique*",
                                   "denombrement", "arithmetique", "modulo", "congruence*", "graphe*", "suites numeriques",
                                   "suite numerique", "logique propositionnelle", "table de verite", "karnaugh", "theoreme*",
                                   "equation*", "variable aleatoire", "loi binomiale", "numeration", "pgcd", "nombres premiers"]),
    "culture-generale": ("Culture générale", ["culture generale", "cg", "cgen", "cge", "cgc", "francais",
                                              "dissertation*", "synthese", "ecriture personnelle", "litterature",
                                              "corpus", "argumentation", "argumentati*", "roman*", "poeme*", "poesie",
                                              "cejm", "eco", "economie", "economique*", "droit", "juridique*",
                                              "management", "contrat*", "marche concurrentiel",
                                              "code civil", "code du travail"]),
    "cyber":            ("Cyber", ["cyber", "cybersecurite", "securite", "secu", "rgpd", "cnil", "chiffrement",
                                   "dechiffrement", "chiffrer", "crypto*", "pentest*", "malware*", "phishing", "hameconnage",
                                   "ransomware", "rancongiciel*", "anssi", "ebios", "vulnerabilit*", "authentification",
                                   "mot de passe", "mots de passe", "hachage", "hash", "sha", "md5", "certificat*",
                                   "pki", "ssl", "tls", "intrusion*", "menace*", "attaque*", "pare feu",
                                   "virus", "antivirus", "sauvegarde*", "disponibilite", "integrite", "confidentialite",
                                   "dict", "cia", "owasp", "injection sql", "xss"]),
    "sisr-b1-dev":      ("SISR B1 Dév", ["dev", "developpement", "programmation", "python", "html",
                                         "css", "php", "javascript", "js", "java", "sql", "algo", "algorithme*",
                                         "algorithmique", "b1dev", "boucle*", "tant que", "procedure*", "class", "poo",
                                         "programmation objet", "orientee objet",
                                         "base de donnees", "bdd", "requete*", "select", "mcd", "mld", "merise",
                                         "jointure*", "cle primaire", "cle etrangere", "git", "github", "api", "json",
                                         "framework", "mvc", "def", "elif", "localhost"]),
    "sisr-b1-res":      ("SISR B1 Réseau", ["res", "reseau*", "network*", "cisco", "vlan*", "ip", "ipv4", "ipv6",
                                            "adresse ip", "adressage", "subnet*", "sousreseau*", "sous reseau*", "masque*",
                                            "cidr", "vlsm", "passerelle", "routage", "routeur*", "router", "switch*",
                                            "commutateur*", "commutation", "dhcp", "dns", "osi", "tcp", "udp", "packet",
                                            "tracer", "pkt", "b1res", "ethernet", "wifi", "lan", "wan", "nat", "arp",
                                            "icmp", "ping", "trame*", "paquet*", "mac", "port", "ports", "protocole*",
                                            "topologie*", "cablage", "rj45", "fibre", "active directory", "windows server",
                                            "serveur*", "linux", "debian", "ssh", "telnet", "spanning tree", "stp", "ospf", "rip"]),
}

# Weights: the file name counts more than the message text, which counts more than the content.
POIDS_NOM, POIDS_TEXTE, POIDS_CONTENU, POIDS_LANGUE = 35, 30, 20, 12
SCORE_MIN, ECART_MIN = 8, 1.5  # below this, the menu asks (better than a wrong channel)
TAILLE_MAX_LECTURE = 20 * 1024 * 1024


# Teacher's name (file name, message or document) = strongest hint: only their subjects remain.
# Teacher with two subjects: the content decides; otherwise their default subject, or the menu if none.
# Real names stay out of the repository: profs.json is local (see profs.example.json).
def lire_profs() -> dict:
    fichier = ICI / "profs.json"
    if not fichier.exists():
        return {}
    # {"name": [["channel", ...], "default channel or null"]}, name in lower case without accents
    return {nom: (tuple(matieres), defaut) for nom, (matieres, defaut) in
            json.loads(fichier.read_text(encoding="utf-8")).items()}


PROFS = lire_profs()

# A known extension alone is a strong hint
EXTENSIONS = {".pkt": "sisr-b1-res", ".pka": "sisr-b1-res", ".py": "sisr-b1-dev", ".ipynb": "sisr-b1-dev",
              ".html": "sisr-b1-dev", ".php": "sisr-b1-dev", ".sql": "sisr-b1-dev", ".js": "sisr-b1-dev",
              ".java": "sisr-b1-dev", ".c": "sisr-b1-dev", ".cpp": "sisr-b1-dev", ".cs": "sisr-b1-dev",
              ".css": "sisr-b1-dev", ".looping": "sisr-b1-dev"}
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


def _motif(cle: str) -> str:
    base = re.escape(cle.rstrip("*")).replace(r"\ ", r"\s+")
    return r"\b" + base + (r"[a-z0-9]*" if cle.endswith("*") else "") + r"\b"


MOTIFS = {s: re.compile("|".join(_motif(c) for c in cles)) for s, (_, cles) in SALONS_COURS.items()}


def normaliser(texte: str) -> str:
    # splits camelCase and letters/digits: "TDmath3" -> "TD math 3", "coursReseau" -> "cours Reseau"
    texte = re.sub(r"([a-z])([A-Z])", r"\1 \2", texte)
    texte = re.sub(r"([A-Za-z])(\d)|(\d)([A-Za-z])", lambda m: " ".join(g for g in m.groups() if g), texte)
    texte = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", texte)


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


# ---------------------------------------------------------------- files already sorted
# Rebuilt at start-up from the course channels, then kept up to date: nothing is stored on disk.
FICHIERS_CONNUS = []  # {"mots": set, "nom": str, "url": str, "salon": str}
MOTS_DEMANDE = {"envoie", "envoyer", "envoyez", "renvoie", "partage", "partager", "dispo", "disponible",
                "quelqu", "qui", "aurait", "auriez", "avez", "vous", "besoin", "cherche", "trouve", "ou"}
MOTS_VIDES = MOTS_FR | MOTS_EN | MOTS_DEMANDE | {"cours", "fichier", "fichiers", "doc", "document", "svp", "stp",
                                                  "merci", "quelqu", "un", "de", "a", "en", "le", "pdf", "moi", "je"}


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
    if ext in EXTENSIONS:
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
    if est_anglais(f"{message} {contenu}"):
        scores["anglais"] += POIDS_LANGUE
    mots = set(normaliser(f"{nom_fichier} {message} {contenu}").split())
    matieres, defauts = set(), set()
    for prof in mots & PROFS.keys():
        matieres.update(PROFS[prof][0])
        defauts.add(PROFS[prof][1])
    if 0 < len(matieres) <= 2:  # too many teachers named (a timetable...): ignore this hint
        scores = {s: scores[s] for s in matieres}
        meilleur = max(scores, key=scores.get)
        autre = max((v for s, v in scores.items() if s != meilleur), default=0)
        if scores[meilleur] > 0 and scores[meilleur] >= ECART_MIN * autre:
            scores[meilleur] += 100
        elif len(defauts) == 1 and None not in defauts:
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


# ---------------------------------------------------------------- discord
intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)

FICHIER_WEBHOOK = ICI / "webhook.txt"
FICHIER_AVATAR = ICI / "avatar.png"
NOM_ALERTES = "Bot BTS SIO"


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
    salon = discord.utils.get(guild.text_channels, name=nom_salon)
    if not salon:
        return None
    envoi = await salon.send(f"📎 Envoyé par {auteur.mention} depuis #general",
                             file=discord.File(io.BytesIO(data), filename=nom_fichier))
    memoriser(nom_salon, nom_fichier, envoi.jump_url)
    return salon


class ChoixSalon(discord.ui.View):
    """Menu shown when the bot could not find the subject."""

    def __init__(self, auteur, fichiers):
        super().__init__(timeout=24 * 3600)
        self.auteur, self.fichiers = auteur, fichiers  # fichiers = [(name, bytes)]
        select = discord.ui.Select(
            placeholder="Dans quel salon ranger ce fichier ?",
            options=[discord.SelectOption(label=lib, value=s) for s, (lib, _) in SALONS_COURS.items()])
        select.callback = self.choisi
        self.add_item(select)

    async def choisi(self, interaction: discord.Interaction):
        if interaction.user.id != self.auteur.id and not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message("Seul l'auteur du fichier peut choisir.", ephemeral=True)
            return
        nom_salon = interaction.data["values"][0]
        await interaction.response.defer()
        lignes = []
        for nom, data in self.fichiers:
            salon = await envoyer(interaction.guild, nom_salon, self.auteur, nom, data)
            if salon:
                lignes.append(f"`{nom}` → {salon.mention}")
        await interaction.message.edit(content="Fichiers rangés :\n" + "\n".join(lignes), view=None)
        self.stop()

    async def on_error(self, interaction, error, item):
        await alerter(f"🐞 **Bug** dans le menu de choix :\n```{''.join(traceback.format_exception(error))[-1500:]}```")


async def creer_structure(guild: discord.Guild):
    existants = {c.name for c in guild.channels}

    cat_gen = discord.utils.get(guild.categories, name="💬 DISCUSSION") or \
        await guild.create_category("💬 DISCUSSION")
    if "general" not in existants:
        await guild.create_text_channel("general", category=cat_gen, topic="Discussion libre de la classe")

    cat_cours = discord.utils.get(guild.categories, name="📚 COURS")
    if not cat_cours:
        cat_cours = await guild.create_category(
            "📚 COURS",
            overwrites={guild.default_role: discord.PermissionOverwrite(
                send_messages=True, attach_files=True, add_reactions=False,
                create_public_threads=False, create_private_threads=False)})
    for nom in SALONS_COURS:
        if nom not in existants:
            await guild.create_text_channel(
                nom, category=cat_cours,
                topic="📎 Fichiers de cours uniquement – les messages sans fichier sont supprimés")

    cat_voc = discord.utils.get(guild.categories, name="🔊 VOCAL") or await guild.create_category("🔊 VOCAL")
    if "Vocal" not in existants:
        await guild.create_voice_channel("Vocal", category=cat_voc)


@client.event
async def on_error(event, *args, **kwargs):
    trace = traceback.format_exc()
    print(trace)
    await alerter(f"🐞 **Bug** dans `{event}` :\n```{trace[-1500:]}```")


@client.event
async def on_ready():
    print(f"Logged in as {client.user}")
    if FICHIER_AVATAR.exists() and not client.user.avatar:
        await client.user.edit(avatar=FICHIER_AVATAR.read_bytes())
    if FICHIER_AVATAR.exists():
        await alerter(None)
    FICHIERS_CONNUS.clear()
    for guild in client.guilds:
        for salon in guild.text_channels:
            if salon.name in SALONS_COURS:
                async for m in salon.history(limit=3000, oldest_first=True):
                    for pj in m.attachments:
                        memoriser(salon.name, pj.filename, m.jump_url, m.content)
    print(f"{len(FICHIERS_CONNUS)} course files known, {len(PROFS)} teachers")
    if not client.guilds:
        print("!! The bot is on NO server: invite it with the OAuth2 link (scope 'bot').")
    for guild in client.guilds:
        try:
            await creer_structure(guild)
            print(f"Channels OK on server: {guild.name}")
        except discord.Forbidden:
            print(f"!! Permission denied on {guild.name}: give the bot 'Manage Channels'.")


@client.event
async def on_guild_join(guild: discord.Guild):
    await creer_structure(guild)
    print(f"Added to {guild.name}: channels created")


@client.event
async def on_message(message: discord.Message):
    if message.author.bot or not message.guild:
        return

    # --- #general: sort the files posted ---
    if message.channel.name == "general" and message.attachments:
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
            await message.reply("Fichiers rangés :\n" + "\n".join(ranges), mention_author=False)
        if inconnus:
            noms = ", ".join(f"`{n}`" for n, _ in inconnus)
            await alerter(f"❓ **Fichier non trié** sur **{message.guild.name}**\n"
                          f"Fichier(s) : {noms}\nEnvoyé par : {message.author.display_name}\n"
                          f"Message : {message.jump_url}")
            await message.reply(f"Je n'ai pas reconnu la matière de {noms}. Choisis le salon :",
                                view=ChoixSalon(message.author, inconnus), mention_author=False)
        return

    # --- #general: someone asks for a file that is already sorted ---
    if message.channel.name == "general" and est_demande(message.content):
        trouves = chercher_fichiers(message.content)
        if trouves:
            await message.reply("Déjà rangé :\n" + "\n".join(
                f"`{f['nom']}` dans #{f['salon']} → {f['url']}" for f in trouves), mention_author=False)
        return

    # --- Course channels: files posted directly are remembered for requests ---
    if message.channel.name in SALONS_COURS and message.attachments:
        for pj in message.attachments:
            memoriser(message.channel.name, pj.filename, message.jump_url, message.content)

    # --- Course channels: files only ---
    if message.channel.name in SALONS_COURS and not message.attachments:
        try:
            await message.delete()
            await message.channel.send(
                f"{message.author.mention} ce salon est réservé aux fichiers de cours 📎 "
                f"– discute dans #general.", delete_after=5)
        except discord.Forbidden:
            pass


if __name__ == "__main__":
    client.run(lire_token())
