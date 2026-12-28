from app.configuration.domains.model import Domain
from app.resource_names.enums import ResourceNameValidityType
from app.resource_names.validator import NamespaceValidator
from app.settings import settings


def test_validate__uses_the_same_max_length_as_length_limits(session, monkeypatch):
    monkeypatch.setattr(settings, "NAMESPACE_MAX_LENGTH", 5)

    assert NamespaceValidator.length_limits().max_length == 5
    assert (
        NamespaceValidator(Domain).validate("abcdef", session)
        == ResourceNameValidityType.INVALID_LENGTH
    )
