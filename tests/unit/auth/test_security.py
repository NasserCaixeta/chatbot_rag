from uuid import uuid4

from chatbot_rag.auth.security import (
    create_access_token,
    decode_token,
    hash_password,
    verify_password,
)
from chatbot_rag.models import UserRole


def test_password_round_trip_does_not_store_plaintext() -> None:
    encoded = hash_password("correct horse battery staple")

    assert encoded != "correct horse battery staple"
    assert verify_password("correct horse battery staple", encoded)
    assert not verify_password("wrong password", encoded)


def test_access_token_contains_identity_and_role() -> None:
    user_id = uuid4()

    token = create_access_token(user_id, UserRole.STUDENT)
    claims = decode_token(token, expected_type="access")

    assert claims.sub == str(user_id)
    assert claims.role == UserRole.STUDENT
