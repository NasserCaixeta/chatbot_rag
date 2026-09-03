import unicodedata


ANCIENT_GREECE_TERMS = (
    "grecia", "greg", "helade", "helen", "egeu", "minoic", "micenic", "polis",
    "atenas", "esparta", "macedon", "alexandre", "filipe ii", "solon", "clistenes",
    "pericles", "temistocles", "leonidas", "homero", "hesiodo", "herodoto", "tucidides",
    "socrates", "platao", "aristoteles", "pitagoras", "zeus", "hera", "atena",
    "poseidon", "apolo", "afrodite", "dioniso", "olimpo", "oraculo", "delfos",
    "pelopones", "persas", "aquem", "maratona", "termopilas", "salamina", "hoplita",
    "falange", "helota", "partenon", "acropole", "agora", "democracia", "oligarquia",
    "mitologia", "cidade-estado", "idade do bronze", "periodo arcaico", "periodo classico",
    "a.c.", "bce",
)

FOLLOW_UP_PREFIXES = (
    "e ", "mas ", "entao ", "por que", "como ", "quando ", "onde ", "ele ", "ela ",
    "isso ", "esse ", "essa ", "qual ", "quais ", "explique melhor", "continue",
)

CONTEMPORARY_MARKERS = (
    "atual", "atualmente", "hoje", "contemporane", "populacao", "prefeito",
    "presidente", "youtuber", "youtube", "instagram", "tiktok", "canal de video",
)


def _normalized(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(character for character in decomposed if not unicodedata.combining(character))


def _contains_scope_term(text: str) -> bool:
    normalized = _normalized(text)
    return any(term in normalized for term in ANCIENT_GREECE_TERMS)


def is_in_scope(question: str, previous_context: str = "") -> bool:
    normalized = _normalized(question).strip()
    if any(marker in normalized for marker in CONTEMPORARY_MARKERS):
        return False
    if _contains_scope_term(question):
        return True
    looks_like_follow_up = len(normalized.split()) <= 14 and any(
        normalized.startswith(prefix) for prefix in FOLLOW_UP_PREFIXES
    )
    return looks_like_follow_up and _contains_scope_term(previous_context)


def out_of_scope_message(language: str) -> str:
    if language.casefold().startswith("pt"):
        return (
            "Essa pergunta está fora do escopo deste tutor, que responde somente sobre a "
            "Grécia Antiga com base nos documentos disponíveis."
        )
    return (
        "That question is outside this tutor's scope. I can only answer about Ancient Greece "
        "using the available documents."
    )
