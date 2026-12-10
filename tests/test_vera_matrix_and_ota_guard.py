from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path

from kindle_companion.cli import main
from kindle_companion.compat import decide_route, product_code
from kindle_companion.manifest import load_manifest
from kindle_companion.models import DeviceIdentity
from kindle_companion.ota_guard import ensure_directory_ota_blocker, inspect_ota_protection


ROOT = Path(__file__).resolve().parents[1]


def test_2026_vera_range_and_blocked_advisory_routes() -> None:
    manifest = load_manifest(ROOT / "manifests" / "compatibility.json")

    assert product_code("Kindle Paperwhite 12th gen Signature") == "PW6"
    assert product_code("Kindle Paperwhite 10th gen") == "PW4"
    assert product_code("Kindle Scribe 2024") == "KS2"
    assert product_code("Kindle Scribe 2025") == "KS3"

    # PW6 on 5.19.6 matches the 2026 Véra advisory range without pretending to have CS-only hashes
    pw6_decision = decide_route(
        manifest,
        DeviceIdentity("Kindle Paperwhite 12", "PW6SERIAL"),
        "5.19.6",
    )
    assert pw6_decision.code == "ROUTE_ADVISORY"
    assert pw6_decision.advisory is True
    assert pw6_decision.allowed is False
    assert pw6_decision.route is not None
    assert pw6_decision.route.id == "vera-11th-12th-2026-range"

    # PW4 on 5.18.1.1.1 hits explicit AdBreak-patched blocked guardrail
    pw4_decision = decide_route(
        manifest,
        DeviceIdentity("Kindle Paperwhite 10", "PW4SERIAL"),
        "5.18.1.1.1",
    )
    assert pw4_decision.code == "FIRMWARE_BLOCKED"
    assert pw4_decision.allowed is False
    assert "AdBreak" in pw4_decision.message

    # Scribe 2025 hits explicit unsupported guardrail
    ks3_decision = decide_route(
        manifest,
        DeviceIdentity("Kindle Scribe 2025", "KS3SERIAL"),
        "5.19.2",
    )
    assert ks3_decision.code == "FIRMWARE_BLOCKED"
    assert ks3_decision.allowed is False


def test_ota_guard_detects_pending_bins_and_creates_directory_blocker(tmp_path: Path) -> None:
    root = tmp_path / "Kindle"
    root.mkdir()

    unprotected = inspect_ota_protection(root, min_free_mb=10, free_bytes_override=512 * 1024 * 1024)
    assert unprotected["status"] == "unprotected"
    assert unprotected["ota_safe"] is False

    # Pending update*.bin triggers urgent alert
    ota_bin = root / "update_kindle_all_new_paperwhite_5.20.2.bin"
    ota_bin.write_bytes(b"fake-ota")
    urgent = inspect_ota_protection(root, min_free_mb=10, free_bytes_override=512 * 1024 * 1024)
    assert urgent["status"] == "urgent_ota_payload_detected"
    assert urgent["pending_ota_bins"] == ["update_kindle_all_new_paperwhite_5.20.2.bin"]

    # Clean pending bin and apply directory blocker via CLI
    ota_bin.unlink()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = main(["--json", "ota-check", str(root), "--min-free-mb", "1", "--create-blocker"])
    assert rc == 0
    payload = json.loads(buf.getvalue())
    assert payload["ok"] is True
    assert payload["ota_protection"]["directory_blocker_present"] is True
    assert (root / "update.bin.tmp.partial").is_dir()

    # Subsequent ensure is idempotent
    second = ensure_directory_ota_blocker(root)
    assert second["blocker_created"] is False
    assert second["ota_safe"] is True
