import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import requests

from ..client import ApiError, GenesysClient
from ..fields import unique_by_id
from . import Log, ReportResult, register

WORKERS = 4
# Characters the PowerShell script strips from folder names, plus ones Windows and macOS reject.
FOLDER_CHARS = re.compile(r'[\[\]!@#$%^&*+()={};:<>/\\?~"|\x00-\x1f]')
FILE_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _clean(name: str, pattern: re.Pattern, fallback: str) -> str:
    cleaned = re.sub(" {2,}", " ", pattern.sub("", name or "")).strip(" .")
    return cleaned or fallback


def backup_names(actions: list[dict]) -> dict[str, str]:
    """id -> name for the backup folder and file: the action name, with the integration name added
    (or the id, as a last resort) when several actions share a name."""
    def disambiguate(names: dict[str, str], suffix) -> dict[str, str]:
        counts = Counter(n.lower() for n in names.values())
        return {i: f"{n} ({suffix(i)})" if counts[n.lower()] > 1 else n for i, n in names.items()}

    by_id = {a["id"]: a for a in actions}
    names = {i: a.get("name") or i for i, a in by_id.items()}
    names = disambiguate(names, lambda i: by_id[i].get("category"))
    return disambiguate(names, lambda i: i)


def action_file(folder: Path, name: str, fallback: str, day: date) -> Path:
    """<folder>/<name>/<name>_<yyyy-MM-dd>.json, named like the PowerShell backups."""
    folder_name = _clean(name, FOLDER_CHARS, fallback)
    file_name = _clean(name, FILE_CHARS, fallback)
    return folder / folder_name / f"{file_name}_{day:%Y-%m-%d}.json"


def _save_action(client: GenesysClient, action: dict, backup_name: str, folder: Path, log: Log) -> tuple[dict | None, str]:
    """Save one action's contract and config. Returns (details, saved path or failure reason)."""
    name = action.get("name") or action["id"]
    try:
        details = client.get(f"/api/v2/integrations/actions/{action['id']}", expand="contract", includeConfig="true")
        if not details:
            log(f"  {name}: no details returned.")
            return None, "Details not found"
        path = action_file(folder, backup_name, action["id"], date.today())
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(details, indent=2, ensure_ascii=False), encoding="utf-8")
    except (ApiError, requests.RequestException, OSError) as err:
        log(f"  {name}: failed to save: {err}")
        return None, "Download failed"
    return details, str(path)


@register(
    key="get-data-actions",
    title="Get Integration Data Actions",
    category="IT and Integrations",
    context="Data Actions",
    sub_context="IT and Integrations",
    description="Every integration data action with its request method and URL, plus a JSON backup of each "
    "action's contract and configuration in its own folder.",
    source_script="GC CLI Get Integration Data Actions v1.6.ps1",
    file_context="DataActions",
    name_separator="_",
    writes_files=True,
)
def get_data_actions(client: GenesysClient, log: Log, folder: Path) -> ReportResult:
    log("Getting data actions...")
    actions = unique_by_id(client.get_all("/api/v2/integrations/actions"))
    log(f"  {len(actions)} data actions; saving each one's contract and configuration to {folder}")
    names = backup_names(actions)
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        saved = list(pool.map(lambda a: _save_action(client, a, names[a["id"]], folder, log), actions))
    log(f"Saved {sum(1 for details, _ in saved if details)} of {len(actions)} data actions.")

    rows = []
    for action, (details, path) in zip(actions, saved):
        request = ((details or {}).get("config") or {}).get("request") or {}
        rows.append({
            "Name": action.get("name"),
            "GUID": action.get("id"),
            "IntegrationId": action.get("integrationId"),
            "IntegrationName": action.get("category"),
            "Version": action.get("version"),
            "Secure": action.get("secure"),
            "RequestMethod": request.get("requestType"),
            "RequestUri": request.get("requestUrlTemplate"),
            "SaveDirectory": path,
        })
    return ReportResult(rows=rows, raw=actions)
