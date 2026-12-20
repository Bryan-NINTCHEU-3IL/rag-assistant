import re
import unicodedata

# Mots trop fréquents pour aider la recherche par mots-clés (sans accents, comme les tokens).
STOPWORDS = frozenset(
    """
    a au aux avec ce ces cet cette c ca d dans de des du elle elles en est et etre eux
    il ils j je l la le les leur leurs lui m ma mais me meme mes moi mon n ne nos notre
    nous on ou par pas pour qu que quel quelle quelles quels qui s sa sans se ses son
    sont sur t ta te tes toi ton tu un une vos votre vous y
    comment pourquoi quoi est-ce estce sert servent quels quelles dont
    """.split()
)

_TOKEN = re.compile(r"[a-z0-9]+")


def strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def tokenize(text: str) -> list[str]:
    """Découpe en mots minuscules sans accents, sans mots vides.

    « Qu'est-ce qu'une donnée à caractère personnel ? »
    -> ["donnee", "caractere", "personnel"]
    """
    tokens = _TOKEN.findall(strip_accents(text.lower()))
    return [t for t in tokens if t not in STOPWORDS and (len(t) > 1 or t.isdigit())]
