import unicodedata

from chatbot_rag.rag.retrieval import RetrievedChunk


def _normalized(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(character for character in decomposed if not unicodedata.combining(character))


def _is_broad_history_request(question: str) -> bool:
    text = _normalized(question)
    subject = "grecia antiga" in text or "ancient greece" in text
    broad = any(marker in text for marker in (
        "resumo completo", "visao geral", "panorama", "historia da grecia antiga",
        "complete summary", "overview", "history of ancient greece",
    ))
    return subject and broad


def build_canonical_overview(
    question: str, evidence: list[RetrievedChunk], language: str
) -> str | None:
    """Build the common full-history overview without asking a small LLM to merge eras."""
    if not _is_broad_history_request(question):
        return None

    by_section = {
        item.title.split("_", 1)[0]: item.point_id
        for item in evidence
        if item.title[:2].isdigit() and "_" in item.title
    }
    if any(section not in by_section for section in ("01", "02", "03", "04", "05", "06",
                                                       "07", "08", "09", "10")):
        return None

    def cite(*sections: str) -> str:
        return " ".join(f"[{by_section[section]}]" for section in sections)

    if language.casefold().startswith("pt"):
        return "\n\n".join((
            f"- **Origens e Idade do Bronze:** os centros minoicos floresceram em Creta; os "
            f"micênicos, na Grécia continental. Após o colapso palaciano por volta de 1200 a.C., "
            f"novas comunidades deram origem às pólis a partir do século VIII a.C. {cite('01')}",
            f"- **Pólis e política:** a Grécia permaneceu majoritariamente fragmentada em cidades-estado "
            f"autônomas. Atenas desenvolveu uma democracia direta restrita aos cidadãos homens, enquanto "
            f"Esparta combinava reis, conselho, éforos e assembleia. {cite('02', '03', '04')}",
            f"- **Sociedade e economia:** agricultura, artesanato, navegação, comércio e colonização "
            f"sustentavam o mundo grego. Mulheres, estrangeiros e pessoas escravizadas eram excluídos "
            f"da cidadania política na maioria das pólis. {cite('02', '07')}",
            f"- **Guerras:** as Guerras Greco-Persas contiveram a expansão persa; depois, a rivalidade "
            f"entre Atenas e Esparta culminou na Guerra do Peloponeso (431–404 a.C.), enfraquecendo "
            f"as pólis. {cite('05', '06')}",
            f"- **Religião, filosofia e arte:** cultos cívicos, santuários e festivais conviviam com "
            f"mitos e deuses antropomórficos. Filosofia, teatro, história, arquitetura, cerâmica e "
            f"escultura tornaram-se legados centrais. {cite('08', '09')}",
            f"- **Macedônia e Helenismo:** Filipe II impôs a hegemonia macedônica em 338 a.C.; Alexandre "
            f"conquistou o Império Persa. Após 323 a.C., reinos sucessores difundiram e misturaram "
            f"tradições gregas e locais até a expansão romana. {cite('10')}",
        ))

    return "\n\n".join((
        f"- **Origins and Bronze Age:** Minoan centers flourished on Crete and Mycenaean centers on "
        f"mainland Greece. After the palace collapse around 1200 BCE, new communities eventually "
        f"formed poleis from the eighth century BCE. {cite('01')}",
        f"- **Poleis and politics:** Greece remained largely divided into autonomous city-states. "
        f"Athens developed direct democracy restricted to male citizens, while Sparta combined kings, "
        f"a council, ephors, and an assembly. {cite('02', '03', '04')}",
        f"- **Society and economy:** farming, crafts, seafaring, trade, and colonization supported Greek "
        f"communities. Women, foreigners, and enslaved people were usually excluded from political "
        f"citizenship. {cite('02', '07')}",
        f"- **Wars:** the Greco-Persian Wars checked Persian expansion; later, rivalry between Athens "
        f"and Sparta culminated in the Peloponnesian War (431–404 BCE), weakening the poleis. "
        f"{cite('05', '06')}",
        f"- **Religion, philosophy, and art:** civic cults, sanctuaries, and festivals coexisted with "
        f"myths and anthropomorphic gods. Philosophy, drama, history, architecture, pottery, and "
        f"sculpture became major legacies. {cite('08', '09')}",
        f"- **Macedon and the Hellenistic era:** Philip II imposed Macedonian hegemony in 338 BCE, and "
        f"Alexander conquered the Persian Empire. After 323 BCE, successor kingdoms mixed Greek and "
        f"local traditions until Roman expansion. {cite('10')}",
    ))
