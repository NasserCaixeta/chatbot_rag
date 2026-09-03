from chatbot_rag.rag.scope import is_in_scope, out_of_scope_message


def test_rejects_modern_person_unrelated_to_ancient_greece() -> None:
    assert not is_in_scope("Quem foi Julio Cocielo do Canal Canalha?")
    assert not is_in_scope("Qual é a população atual de Atenas?")


def test_accepts_ancient_greece_questions() -> None:
    assert is_in_scope("O que era uma pólis na Grécia Antiga?")
    assert is_in_scope("O que era a ágora?")
    assert is_in_scope("Quem foi Sólon?")
    assert is_in_scope("Explique a Guerra do Peloponeso")


def test_accepts_short_follow_up_when_conversation_is_in_scope() -> None:
    assert is_in_scope("E como ele morreu?", "Alexandre da Macedônia conquistou o Império Persa.")


def test_does_not_use_history_to_allow_a_new_unrelated_subject() -> None:
    assert not is_in_scope(
        "Quem foi Julio Cocielo do Canal Canalha?",
        "Atenas foi uma importante pólis da Grécia Antiga.",
    )


def test_out_of_scope_message_explains_the_domain() -> None:
    assert "Grécia Antiga" in out_of_scope_message("pt")
