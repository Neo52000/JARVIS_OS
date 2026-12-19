import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.safe_paths import export_path, safe_filename_part  # noqa: E402

HOSTILE = [
    "../../etc/passwd",
    "..\\..\\Windows\\win.ini",
    "/etc/passwd",
    "C:\\temp\\x",
    "a/../../b",
    "....//....//x",
    "..",
    "",
    "nom\x00.json",
]


@pytest.mark.parametrize("value", HOSTILE)
def test_part_sans_separateur(value):
    part = safe_filename_part(value)
    assert part
    assert not set(part) & set("/\\:\x00.")


@pytest.mark.parametrize("value", HOSTILE)
def test_export_reste_dans_le_dossier(tmp_path, value):
    base = tmp_path / "exports"
    base.mkdir()
    target = export_path(base, "campaign", value, "20261219")
    assert target.parent == base.resolve()
    assert target.name.startswith("campaign_")
    assert target.name.endswith("_20261219.json")


def test_nom_normal_conserve(tmp_path):
    target = export_path(tmp_path, "delivery", "Café Du Coin 52", "20261219")
    assert target.name == "delivery_Caf_Du_Coin_52_20261219.json"


def test_longueur_bornee():
    assert len(safe_filename_part("a" * 500)) == 60
