import json
from pathlib import Path

import pytest

from services.science_api import fieldpilot


PLOT = {
    "id": "plot-1", "name": "Test plot", "centroid": [88.64, 24.42],
    "areaHectares": 2.4, "countryCode": "BD", "regionId": "BD-RAJ-BARIND",
    "geometry": {"type": "Polygon", "coordinates": []},
}


class FakeClient:
    model = "test-tool-model"

    def __init__(self):
        self.calls = 0

    def complete(self, messages, tools):
        self.calls += 1
        if self.calls == 1:
            return {"choices": [{"message": {"content": None, "tool_calls": [{
                "id": "call-1", "type": "function",
                "function": {"name": "get_current_weather", "arguments": "{}"},
            }]}}]}
        return {"choices": [{"message": {"content": "Rain evidence was retrieved. Inspect field moisture before acting."}}]}


class RepeatingToolClient:
    model = "repeating-tool-model"

    def __init__(self):
        self.tool_lists = []

    def complete(self, messages, tools):
        self.tool_lists.append(tools)
        if tools:
            call_number = len(self.tool_lists)
            return {"choices": [{"message": {"content": None, "tool_calls": [{
                "id": f"call-{call_number}", "type": "function",
                "function": {"name": "get_plot_context", "arguments": "{}"},
            }]}}]}
        return {"choices": [{"message": {"content": "The available plot evidence is incomplete; check field soil and management records."}}]}


def test_plot_sanitizer_omits_geometry_and_bounds_coordinates():
    result = fieldpilot.sanitize_plot(PLOT)
    assert "geometry" not in result
    assert result["centroid"] == [88.64, 24.42]


def test_key_is_backend_only_and_required(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(fieldpilot.ProviderUnavailable, match="backend"):
        fieldpilot.GroqClient.from_environment()


def test_model_can_be_overridden_without_exposing_key(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "secret-test-value")
    monkeypatch.setenv("GROQ_MODEL", "configured-model")
    client = fieldpilot.GroqClient.from_environment()
    assert client.model == "configured-model"
    assert "secret-test-value" not in repr({"model": client.model})


def test_rotation_tool_is_strictly_barind_scoped():
    assert "compare_crop_rotations" in {x["function"]["name"] for x in fieldpilot.tool_definitions(fieldpilot.sanitize_plot(PLOT))}
    other = {**PLOT, "regionId": "US-IA"}
    assert "compare_crop_rotations" not in {x["function"]["name"] for x in fieldpilot.tool_definitions(fieldpilot.sanitize_plot(other))}


def test_unknown_tool_is_blocked():
    tools = fieldpilot.ScientificTools(fieldpilot.sanitize_plot(PLOT))
    with pytest.raises(fieldpilot.FieldPilotError, match="not available"):
        tools.execute("open_url", {"url": "https://example.com"})


def test_coordinates_and_urls_cannot_be_supplied_as_tool_arguments():
    tools = fieldpilot.ScientificTools(fieldpilot.sanitize_plot(PLOT))
    with pytest.raises(fieldpilot.FieldPilotError, match="unsupported arguments"):
        tools.execute("get_current_weather", {"lat": 0, "lon": 0, "url": "https://example.com"})


def test_tool_loop_returns_activity_and_never_forwards_geometry(monkeypatch):
    monkeypatch.setattr(fieldpilot.global_environment, "weather", lambda lat, lon: {
        "status": "completed", "timezone": "Asia/Dhaka", "current": {"precipitation": 2.0},
        "evidence": {"provider": "Open-Meteo", "kind": "weather", "url": "https://example.test/evidence", "limitation": "Gridded model."},
    })
    client = FakeClient()
    result = fieldpilot.chat({"plotContext": PLOT, "messages": [{"role": "user", "content": "Did it rain?"}]}, client)
    assert result["executedTools"][0]["tool"] == "get_current_weather"
    assert result["evidenceReferences"][0]["provider"] == "Open-Meteo"
    assert result["model"] == "test-tool-model"
    assert "geometry" not in json.dumps(result)


def test_final_iteration_forces_a_grounded_answer_instead_of_tool_loop_failure():
    client = RepeatingToolClient()
    result = fieldpilot.chat({"plotContext": PLOT, "messages": [{"role": "user", "content": "What evidence is missing?"}]}, client)
    assert result["status"] == "completed"
    assert client.tool_lists[-1] == []
    assert len(result["executedTools"]) == fieldpilot.MAX_ITERATIONS - 1


def test_bangla_mode_changes_system_instruction():
    prompt = fieldpilot.system_prompt(fieldpilot.sanitize_plot(PLOT), "bn")
    assert "Bangla" in prompt


def test_farmer_prompt_rejects_technical_report_format():
    prompt = fieldpilot.system_prompt(fieldpilot.sanitize_plot(PLOT), "en")
    assert "farmer-facing" in prompt
    assert "Do not reproduce a technical report" in prompt
    assert "no Markdown table" in prompt
    assert "under 220 words" in prompt
    assert "Never assign a soil texture class" in prompt
    assert "Do not recommend adding an amendment" in prompt


def test_representative_case_register_has_at_least_twenty_cases():
    cases = json.loads((Path(__file__).parents[1] / "tests" / "fieldpilot_cases.json").read_text(encoding="utf-8"))
    assert len(cases) >= 20
    assert {case["category"] for case in cases} >= {"weather", "soil", "crop", "water", "safety", "unsupported", "bangla"}
    allowed = {tool["function"]["name"] for tool in fieldpilot.BASE_TOOLS} | {"compare_crop_rotations"}
    assert all(set(case.get("expectedTools", [])) <= allowed for case in cases)
