from ..client import GenesysClient
from ..fields import EMPTY, _blank
from ..tts_languages import TTS_LANGUAGES
from . import Log, ReportResult, register

# Genesys returns tags in lower case (en-us); the table uses en-US.
LANGUAGES = {tag.lower(): value for tag, value in TTS_LANGUAGES.items()}


def _or_empty(value):
    return EMPTY if value is None else value


def prompt_rows(prompt: dict) -> list[dict]:
    resources = prompt.get("resources") or []
    media_count = sum(1 for r in resources if not _blank(r.get("mediaUri")))
    rows = []
    for resource in resources:
        tag = resource.get("language")
        language, region, supported = LANGUAGES.get((tag or "").lower(), (None, None, False))
        rows.append({
            "GUID": prompt.get("id"),
            "Name": prompt.get("name"),
            "Description": prompt.get("description") or EMPTY,
            "Language Tag": tag,
            "Language": language or EMPTY,
            "Language Region": (region or "").strip() or EMPTY,
            "Language Supported": bool(supported),
            "MediaUri Count": media_count,
            "MediaUri": resource.get("mediaUri") or EMPTY,
            "TTS String": _or_empty(resource.get("ttsString")),
            "Upload Status": _or_empty(resource.get("uploadStatus")),
            "Language Default": _or_empty(resource.get("languageDefault")),
        })
    return rows


@register(
    key="get-prompts",
    title="Get Architect Prompts",
    category="Architect",
    context="Prompts",
    sub_context="Architect",
    description="User prompts with one row per language: TTS text, audio link, upload status, and whether the "
    "language is supported by Enhanced TTS / NLU.",
    source_script="GC CLI Get Architect Prompts v4.3.ps1",
)
def get_prompts(client: GenesysClient, log: Log) -> ReportResult:
    log("Getting prompts...")
    prompts = client.get_all("/api/v2/architect/prompts")
    log(f"  {len(prompts)} prompts")
    return ReportResult(rows=[row for p in prompts for row in prompt_rows(p)], raw=prompts)
