"""Generator state and place-of-supply consistency checks."""

from datetime import date
from pathlib import Path
from types import SimpleNamespace

from app.config import Settings
from app.validation.results import ValidationContext
from app.validation.rules.state_pos_mismatch import check_state_pos_mismatch
from generator.__main__ import generate


def test_clean_generated_invoices_do_not_emit_state_pos_mismatch(tmp_path: Path):
    result = generate(tmp_path / "samples", seed=42)
    clean = [entry for entry in result["entries"] if not entry["planted_errors"]]
    findings = []
    context = ValidationContext(
        settings=Settings(_env_file=None, app_env="test", secret_key="test"),
        today=date(2026, 12, 17),
    )
    for entry in clean:
        values = entry["invoice"]
        invoice = SimpleNamespace(
            buyer_gstin=values["buyer_gstin"],
            place_of_supply_code=values["place_of_supply"],
        )
        findings.extend(check_state_pos_mismatch(invoice, context))
    assert len(clean) == 110
    assert findings == []


def test_planted_inter_tax_split_buyer_state_matches_pos(tmp_path: Path):
    result = generate(tmp_path / "samples", seed=42)
    planted = [entry for entry in result["entries"]
               if entry["planted_errors"] and entry["planted_errors"][0]["rule_code"] == "TAX_SPLIT_INTER"]
    assert len(planted) == 3
    for entry in planted:
        values = entry["invoice"]
        assert values["buyer_gstin"][:2] == values["place_of_supply"]
