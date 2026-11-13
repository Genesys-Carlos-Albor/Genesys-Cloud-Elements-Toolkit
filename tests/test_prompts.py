from gctoolkit.reports import prompts
from gctoolkit.tts_languages import TTS_LANGUAGES


def test_one_row_per_language_with_tts_lookup():
    prompt = {"id": "p1", "name": "Welcome", "resources": [
        {"language": "en-us", "mediaUri": "https://x/en.wav", "ttsString": "Hi", "uploadStatus": "transcoded", "languageDefault": True},
        {"language": "xx-yy", "ttsString": "", "languageDefault": False},
    ]}
    english, unknown = prompts.prompt_rows(prompt)
    assert (english["Language"], english["Language Supported"], english["MediaUri"]) == ("English", True, "https://x/en.wav")
    assert english["Description"] == "Empty"
    assert english["MediaUri Count"] == unknown["MediaUri Count"] == 1
    assert (unknown["Language"], unknown["Language Region"], unknown["Language Supported"]) == ("Empty", "Empty", False)
    assert (unknown["MediaUri"], unknown["TTS String"], unknown["Upload Status"]) == ("Empty", "", "Empty")


def test_prompt_without_resources_has_no_rows():
    assert prompts.prompt_rows({"id": "p", "name": "n", "resources": []}) == []


def test_language_table_is_filled_down():
    assert TTS_LANGUAGES["ar-SA"][0] == "Arabic"
    assert all(language for language, _, _ in TTS_LANGUAGES.values())
