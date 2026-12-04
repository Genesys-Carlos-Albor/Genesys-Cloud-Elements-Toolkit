import json
from datetime import date

from gctoolkit.reports import data_actions

from test_core import FakeResponse, make_client


def test_backup_names_add_integration_only_when_names_collide():
    actions = [
        {"id": "a", "name": "Get User", "category": "GC Actions"},
        {"id": "b", "name": "get user", "category": "ORF"},
        {"id": "c", "name": "Lookup", "category": "GC Actions"},
        {"id": "d", "name": "Same", "category": "X"},
        {"id": "e", "name": "Same", "category": "X"},
    ]
    assert data_actions.backup_names(actions) == {
        "a": "Get User (GC Actions)", "b": "get user (ORF)", "c": "Lookup", "d": "Same (X) (d)", "e": "Same (X) (e)",
    }


def test_action_file_strips_characters_like_the_script(tmp_path):
    path = data_actions.action_file(tmp_path, "Get  Case: #1 / Open?", "id1", date(2026, 11, 13))
    assert path == tmp_path / "Get Case 1 Open" / "Get Case #1 Open_2026-11-13.json"


def test_saves_each_action_once_and_reports_request(tmp_path):
    action = {"id": "a1", "name": "Get Order", "integrationId": "i1", "category": "Web Services", "version": 2, "secure": False}
    details = {**action, "config": {"request": {"requestType": "GET", "requestUrlTemplate": "https://x/orders/${input.id}"}}}
    client = make_client({
        "/api/v2/integrations/actions": [FakeResponse(body={"entities": [action, action], "pageCount": 1})],
        "/api/v2/integrations/actions/a1": [FakeResponse(body=details)],
    })
    result = data_actions.get_data_actions(client, lambda _: None, folder=tmp_path)
    assert len(result.rows) == 1
    row = result.rows[0]
    assert (row["IntegrationName"], row["RequestMethod"], row["RequestUri"]) == ("Web Services", "GET", "https://x/orders/${input.id}")
    saved = json.loads(open(row["SaveDirectory"], encoding="utf-8").read())
    assert saved["config"]["request"]["requestType"] == "GET"
