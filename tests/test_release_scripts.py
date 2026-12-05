from scripts.check_architecture import normalize_machine


def test_release_architecture_aliases_are_normalized() -> None:
    assert normalize_machine("x86_64") == "x64"
    assert normalize_machine("AMD64") == "x64"
    assert normalize_machine("aarch64") == "arm64"
    assert normalize_machine("ARM64") == "arm64"
