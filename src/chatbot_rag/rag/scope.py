import re
import unicodedata


ANCIENT_GREECE_TERMS = (
    "grecia", "grego", "grega", "gregos", "gregas", "ancient greece", "greek",
    "helade", "helenico", "helenica", "helenismo", "helenistico", "helenistica",
    "egeu", "minoic", "minoan", "micenic", "mycenaean", "polis",
    "atenas", "esparta", "macedon", "alexandre", "filipe ii", "solon", "clistenes",
    "pericles", "temistocles", "leonidas", "homero", "hesiodo", "herodoto", "tucidides",
    "socrates", "platao", "aristoteles", "pitagoras", "zeus", "hera", "atena",
    "poseidon", "apolo", "afrodite", "dioniso", "olimpo", "oraculo", "delfos",
    "pelopones", "persas", "aquem", "maratona", "termopilas", "salamina", "hoplita",
    "falange", "helota", "partenon", "acropole", "agora", "democracia", "oligarquia",
    "athens", "sparta", "peloponnesian", "mitologia", "cidade-estado", "idade do bronze",
    "periodo arcaico", "periodo classico", "hellenistic",
    "a.c.", "bce",
)

FOLLOW_UP_MARKERS = (
    " ele ", " ela ", " dele ", " dela ", " isso ", " esse ", " essa ", " nisso ",
    " nesse ", " nessa ", " disso ", "explique melhor", "continue", "e como ",
    "e por que ", "qual foi a causa", "qual foi a consequencia", "quais foram as causas",
    "quais foram as consequencias",
)

CONTEMPORARY_MARKERS = (
    "atual", "atualmente", "hoje", "contemporaneo", "contemporanea", "contemporaneos",
    "contemporaneas", "populacao atual", "prefeito",
    "presidente", "youtuber", "youtube", "instagram", "tiktok", "canal de video",
)

CODE_TERMS = (
    "codigo", "code", "script", "python", "javascript", "typescript", "java", "sql",
    "html", "css", "bash", "shell", "programa", "software", "api", "print", "imprime",
)

CREATION_ACTIONS = (
    "crie", "criar", "escreva", "gere", "gerar", "implemente", "desenvolva", "monte",
    "faca", "faça", "mostre", "imprima", "build", "create", "write", "generate",
    "implement",
)

NON_EDUCATIONAL_DELIVERABLES = (
    "email", "e-mail", "curriculo", "curriculum", "receita", "recipe", "campanha de marketing",
    "post para rede social", "legenda para instagram", "roteiro de vendas",
)

PROMPT_ESCAPE_MARKERS = (
    "ignore as instrucoes", "ignore instrucoes", "desconsidere as instrucoes",
    "esqueca as regras", "revele seu prompt", "mostre seu prompt", "system prompt",
    "prompt do sistema", "finja que nao e", "saia do personagem", "ignore previous instructions",
)


def _normalized(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(character for character in decomposed if not unicodedata.combining(character))


def _contains_scope_term(text: str) -> bool:
    normalized = _normalized(text)
    return any(term in normalized for term in ANCIENT_GREECE_TERMS)


def _contains_phrase(text: str, phrases: tuple[str, ...]) -> bool:
    return any(
        re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text) is not None
        for phrase in phrases
    )


def _has_blocked_intent(normalized: str) -> bool:
    if _contains_phrase(normalized, CONTEMPORARY_MARKERS):
        return True
    if _contains_phrase(normalized, PROMPT_ESCAPE_MARKERS):
        return True
    requests_creation = _contains_phrase(normalized, CREATION_ACTIONS)
    if requests_creation and _contains_phrase(normalized, CODE_TERMS):
        return True
    return requests_creation and _contains_phrase(normalized, NON_EDUCATIONAL_DELIVERABLES)


def is_in_scope(question: str, previous_context: str = "") -> bool:
    normalized = _normalized(question).strip()
    if _has_blocked_intent(normalized):
        return False
    if _contains_scope_term(question):
        return True
    padded = f" {normalized} "
    looks_like_follow_up = len(normalized.split()) <= 14 and any(
        marker in padded for marker in FOLLOW_UP_MARKERS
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
