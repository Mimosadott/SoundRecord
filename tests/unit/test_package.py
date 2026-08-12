"""Package-level smoke tests without GUI or audio hardware."""

from soundrecord import __version__


def test_package_exposes_a_version() -> None:
    """The package has a version for diagnostics and packaging."""
    assert __version__ == "0.1.0"
