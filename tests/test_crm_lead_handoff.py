"""Sales-to-CRM handoff and evidence-boundary tests."""
import importlib.util
from pathlib import Path
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "meverd_specialist_analysis.py"
SPEC = importlib.util.spec_from_file_location("sales_specialist_analysis", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def lead_fixture():
    return {
        "business_name": "Example Carton Factory",
        "source_id": "public_directory",
        "evidence_id": "PUB-LEAD-001",
        "source_url": "https://directory.example/business/001",
        "captured_at_utc": "2026-12-06T09:00:00Z",
    }


def test_crm_handoff_preserves_only_minimal_traceable_public_business_fields():
    result = MODULE.build_crm_lead_handoff({
        "mission_id": "MISSION-0037",
        "buyer_leads": [{**lead_fixture(), "phone": "+000000000", "email": "private@example.invalid"}],
    })
    assert result["summary"]["crm_leads_accepted"] == 1
    lead = result["leads"][0]
    assert lead["source_evidence_id"] == "PUB-LEAD-001"
    assert lead["verified"] is False
    assert lead["contact_allowed"] is False
    assert lead["demand_confirmed"] is False
    assert "phone" not in lead and "email" not in lead


def test_crm_handoff_rejects_leads_without_traceable_provenance():
    result = MODULE.build_crm_lead_handoff({
        "mission_id": "MISSION-0037",
        "buyer_leads": [{"business_name": "Untraceable lead"}],
    })
    assert result["summary"]["crm_leads_accepted"] == 0
    assert result["rejected"][0]["reason"] == "https_source_url_missing"


def test_crm_handoff_deduplicates_source_evidence():
    lead = lead_fixture()
    result = MODULE.build_crm_lead_handoff({
        "mission_id": "MISSION-0037",
        "buyer_leads": [lead, lead],
    })
    assert result["summary"]["crm_leads_accepted"] == 1
    assert result["summary"]["leads_rejected_for_missing_or_invalid_provenance"] == 1


def test_candidate_register_is_summary_only_for_sales_and_never_demand():
    register = {
        "schema_version": "meverd.market-candidate-register.v1",
        "mission_id": "MISSION-0037",
        "summary": {
            "candidate_count": 1,
            "seller_offer_observation_count": 2,
            "verified_evidence_count": 0,
            "confirmed_demand_count": 0,
            "sku_matches_confirmed": 0,
        },
        "candidates": [{
            "mission_id": "MISSION-0037", "verified": False,
            "sku_match_confirmed": False, "demand_status": "not_assessed",
        }],
    }
    out = MODULE.summarize_candidate_register(register, "MISSION-0037")
    assert out["candidate_count"] == 1
    assert out["seller_offer_observation_count"] == 2
    assert out["confirmed_demand_count"] == 0


def test_sales_rejects_cross_mission_candidate_register():
    register = {
        "schema_version": "meverd.market-candidate-register.v1",
        "mission_id": "MISSION-0036",
        "summary": {"candidate_count": 0},
        "candidates": [],
    }
    with pytest.raises(ValueError, match="mission_id mismatch"):
        MODULE.summarize_candidate_register(register, "MISSION-0037")


def test_sales_report_emits_handoff_and_keeps_external_actions_disabled():
    source = {
        "mission_id": "MISSION-0037", "manager_id": "sales", "demo_mode": False,
        "findings": {"public_leads_identified": 1},
        "missing_inputs": [], "evidence": [], "buyer_leads": [lead_fixture()],
    }
    report = MODULE.analyse("sales", source)
    assert report["crm_handoff"]["summary"]["crm_leads_accepted"] == 1
    assert report["findings"]["confirmed_demand"] == 0
    assert report["external_actions_performed"] is False
    assert report["execution_performed"] is False
