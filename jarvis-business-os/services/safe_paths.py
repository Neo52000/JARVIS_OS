"""Construction sûre des chemins d'export (CWE-22).

Les noms de fichiers d'export contiennent des données saisies par l'appelant
(niche, nom d'entreprise, nom de client). Ces valeurs ne doivent jamais
introduire de séparateur de chemin ni de segment `..`.
"""
import re
from pathlib import Path

_UNSAFE = re.compile(r"[^A-Za-z0-9_-]+")


def safe_filename_part(value: str, max_len: int = 60) -> str:
    """Réduit `value` à `[A-Za-z0-9_-]`, 60 caractères au plus, "x" si vide."""
    cleaned = _UNSAFE.sub("_", str(value)).strip("_")[:max_len]
    return cleaned or "x"


def export_path(base_dir: Path, prefix: str, label: str, stamp: str) -> Path:
    """Chemin `<prefix>_<label nettoyé>_<stamp>.json` garanti sous `base_dir`."""
    name = f"{prefix}_{safe_filename_part(label)}_{stamp}.json"
    base = Path(base_dir).resolve()
    target = (base / name).resolve()
    if not target.is_relative_to(base):
        raise ValueError("Chemin d'export hors du dossier autorisé.")
    return target
