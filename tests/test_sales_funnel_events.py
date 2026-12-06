import importlib.util
from pathlib import Path
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "meverd_specialist_analysis.py"
SPEC = importlib.util.spec_from_file_location("sales_specialist_analysis", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def event(**changes):
    item = {
        "event_id": "EV-1", "mission_id": "MISSION-0100",
        "lead_id": "LEAD-1", "stage": "lead_qualified",
        "observed_at": "2026-12-01T10:00:00Z",
        "source_id": "crm-record", "source_url": "https://example.com/evidence/1",
        "evidence_ids": ["EVD-1", "QUAL-1"], "qualification_record_id": "QUAL-1",
    }
    item.update(changes)
    return item


def test_sales_passes_through_only_allowlisted_mission_events_and_strips_pii():
    result = MODULE.extract_sales_funnel_events("sales", {
        "manager_id": "sales", "mission_id": "MISSION-0100",
        "sales_funnel_events": [event(phone="+000000000", email="private@example.invalid")],
    })
    assert len(result) == 1
    assert result[0]["event_id"] == "EV-1"
    assert "phone" not in result[0] and "email" not in result[0]


def test_sales_rejects_cross_mission_events():
    with pytest.raises(ValueError, match="mission_id mismatch"):
        MODULE.extract_sales_funnel_events("sales", {
            "manager_id": "sales", "mission_id": "MISSION-0100",
            "sales_funnel_events": [event(mission_id="MISSION-0099")],
        })


def test_sales_cannot_self_assert_buyer_or_opportunity_verification():
    with pytest.raises(ValueError, match="stage is not owned"):
        MODULE.extract_sales_funnel_events("sales", {
            "manager_id": "sales", "mission_id": "MISSION-0100",
            "sales_funnel_events": [event(stage="buyer_verified")],
        })
    with pytest.raises(ValueError, match="stage is not owned"):
        MODULE.extract_sales_funnel_events("sales", {
            "manager_id": "sales", "mission_id": "MISSION-0100",
            "sales_funnel_events": [event(stage="opportunity_qualified")],
        })


def test_sales_empty_event_input_stays_empty():
    assert MODULE.extract_sales_funnel_events("sales", {
        "manager_id": "sales", "mission_id": "MISSION-0100"
    }) == []
