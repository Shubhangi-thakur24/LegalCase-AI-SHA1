from backend.document_intelligence.provision_identifier import ProvisionIdentifier


def test_provision_identifier_constitution():
    identifier = ProvisionIdentifier()
    text = "Under Article 14 of the Constitution"
    provisions = identifier.identify(text)
    assert len(provisions) > 0
