# Audit path traversal du 19/12/2026

Périmètre : CWE-22, CWE-23, CWE-36 (et CWE-73 pour le nom de fichier). Dépôt jarvis_os, branche de base `main`.
Méthode : lecture du code, correctif minimal, test pytest, règle Semgrep maison avec fixtures.

## Pile

API FastAPI (`jarvis-business-os/`), interface Vite/React (`frontend/`), deux fonctions Deno Supabase (`ai-chat`, `jarvis-agent`). Aucune authentification sur l'API, CORS `allow_origins=["*"]`.

## Cartographie

| Entrée | Source du chemin | Contrôle avant correctif | Verdict |
| --- | --- | --- | --- |
| `POST /pod/product`, `POST /pod/batch`, champ `niche` (`workflows/pod_workflow.py:43`) | Corps JSON | `.replace(' ', '_')` seulement | Vulnérable, corrigé |
| `POST /local/calendar`, champ `business_name` (`workflows/local_business_workflow.py`, `create_calendar`) | Corps JSON | `.replace(' ', '_')` seulement | Vulnérable, corrigé |
| `POST /local/campaign`, champ `business_name` (`create_campaign`) | Corps JSON | `.replace(' ', '_')` seulement | Vulnérable, corrigé |
| `POST /delivery/client/{client_id}`, nom du client (`workflows/client_delivery.py:60`) | Nom saisi via `POST /local/client`, stocké en mémoire | `.replace(" ", "_").lower()` seulement | Vulnérable, corrigé |
| `workflows/automated_tasks.py` | Noms fixes | Aucune donnée d'entrée | Sûr |
| `POST /voice/transcribe` | Fichier temporaire, suffixe fixe | Nom du fichier envoyé non utilisé | Sûr |
| `api/main.py`, `StaticFiles` et `FileResponse` | Chemins fixes | Aucune donnée d'entrée | Sûr |
| `{client_id}` des routes clients | Clé de dictionnaire | Pas d'accès fichier | Sûr |
| `automation/system_control.py`, `list_files(directory)`, `create_file(filepath)` | Argument libre | Liste blanche d'extensions pour `create_file` seulement | Non appelé par une route ni un agent. Risque si exposé plus tard |
| `supabase/functions/*`, `frontend/src` | Aucun accès fichier ni Storage trouvé | Sans objet | Sans objet |

## Vulnérabilités confirmées

4 points d'écriture, une seule cause (CWE-22 / CWE-73) : un nom de fichier d'export construit avec une valeur de requête, nettoyée uniquement des espaces.

Exemple : `niche = "../../x"` donne `exports/pod_batch_../../x_<date>.json`. Le fichier écrit est du JSON, le nom se termine toujours par `_AAAAMMJJ.json`, le contenu est celui d'une génération IA. Exploitabilité :
- Sous Windows (`install.bat` et `start.bat` existent), la normalisation lexicale rend la sortie du dossier possible.
- Sous Linux, l'ouverture échoue si le dossier intermédiaire `pod_batch_..` n'existe pas, mais une valeur comme `a/../../x` reste à surveiller selon les dossiers présents.
- Aucune authentification, donc n'importe quel client réseau atteint les routes.
Impact : écriture de fichiers JSON hors de `data/exports`, avec écrasement possible d'un fichier du même nom. Pas d'exécution de code démontrée.

## Correctifs

Commit `fix(security)` :
- `jarvis-business-os/services/safe_paths.py` : `safe_filename_part` (garde `[A-Za-z0-9_-]`, 60 caractères, `x` si vide) et `export_path` (résout le chemin et vérifie `is_relative_to(base)`, sinon `ValueError`).
- Les 4 points d'écriture appellent `export_path`.
- `jarvis-business-os/tests/test_safe_paths.py` : 20 tests, 9 valeurs hostiles (`../`, antislash, absolu, lecteur Windows, `....//`, vide, octet nul).
- Changement de comportement : les caractères accentués ou spéciaux d'un nom deviennent `_`. Le nom du client `delivery_` n'est plus mis en minuscules.

## Garde-fou ajouté

- `.semgrep/path-traversal.yml` (Python et TypeScript) et fixtures `.semgrep/tests/`.
- `.github/workflows/semgrep.yml` (push et pull_request) : `p/secrets --error`, `semgrep --test` Python puis TypeScript, scan maison `--error` sur `jarvis-business-os`, `supabase/functions`, `frontend/src`.
- Aucun `nosemgrep` ajouté.
- Limite : la règle suit les données dans un fichier. Ici le corps JSON arrive dans `api/routes/*.py` et le chemin est construit dans `workflows/*.py`. La règle n'aurait pas signalé la version vulnérable (vérifié sur l'ancien `pod_workflow.py` : 0 finding). Le test pytest couvre ce cas.

## Tests réellement exécutés

- `python -m pytest tests -q` dans `jarvis-business-os/` : 20 passés.
- `python -m py_compile` sur `workflows/*.py` et `services/safe_paths.py` : OK.
- L'import complet des workflows n'a pas pu être testé : `chromadb` n'est pas installé dans l'environnement.
- `semgrep --test` : fixture Python 1/1, fixture TypeScript 2/2.
- `semgrep scan --config=.semgrep/path-traversal.yml --error` sur les trois cibles : 0 finding, 71 fichiers.
- `p/secrets` : non exécuté en local, `semgrep.dev` est bloqué par le proxy. Il tournera en CI.

## Risques résiduels

- API sans authentification et CORS ouvert à toutes les origines : à décider (hors périmètre de ce lot).
- `jarvis-business-os/.env` est suivi par git depuis le commit 91b9516. La clé `MISTRAL_API_KEY` y est un texte d'exemple, sans valeur réelle repérée. Le fichier ne devrait pas être versionné : à retirer de l'index et à ajouter à `.gitignore` (non fait ici).
- `automation/system_control.py` : `list_files` et `create_file` acceptent un chemin libre. À durcir avant toute exposition.
- Les anciens fichiers déjà écrits hors `data/exports` par une exploitation passée ne sont pas détectés.
- La règle ne prouve pas l'absence de faille. Elle signale les flux directs connus.
