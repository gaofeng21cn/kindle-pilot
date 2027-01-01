from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from kindle_companion.compat import compare_versions, decide_route, product_code
from kindle_companion.discovery import discover
from kindle_companion.manifest import load_manifest
from kindle_companion.models import CompanionError, DeviceIdentity
from kindle_companion.mtp import MtpClient, parse_storage_info, quote_batch_arg
from kindle_companion.pairing import _atomic_overwrite_private
from kindle_companion.state import load_state, record_step, save_state, update_state
from kindle_companion.verify import verify_asset


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = load_manifest(ROOT / "manifests" / "compatibility.json")


class CompanionTests(unittest.TestCase):
    def test_version_comparison_handles_trailing_zero(self) -> None:
        self.assertEqual(compare_versions("5.20.1", "5.20.1.0.2"), -1)
        self.assertEqual(compare_versions("5.20.1.0.2", "5.20.1.0.2"), 0)

    def test_colorsoft_route_is_exact(self) -> None:
        self.assertEqual(product_code("Kindle Colorsoft Signature Edition"), "CS")
        decision = decide_route(
            MANIFEST,
            DeviceIdentity("Kindle Colorsoft Signature Edition", "TESTSERIAL0001"),
            "5.20.1.0.2",
        )
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.route.id, "vera-cs-5.20.1.0.2")

    def test_unknown_firmware_is_rejected(self) -> None:
        decision = decide_route(
            MANIFEST,
            DeviceIdentity("Kindle Colorsoft Signature Edition", "serial"),
            "5.20.2",
        )
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.code, "FIRMWARE_UNSUPPORTED")

    def test_discovery_parses_macos_output(self) -> None:
        product = "Kindle Colorsoft Signature Edition TESTSERIAL0001"
        ioreg = '"USB Serial Number" = "TESTSERIAL0001"'
        identity = discover(product_output=product, ioreg_output=ioreg)
        self.assertEqual(identity.product, "Kindle Colorsoft Signature Edition")
        self.assertEqual(identity.serial, "TESTSERIAL0001")

    def test_discovery_reports_missing_device(self) -> None:
        with self.assertRaises(CompanionError) as raised:
            discover(product_output="", ioreg_output="")
        self.assertEqual(raised.exception.code, "DEVICE_NOT_FOUND")

    def test_storage_info_parser(self) -> None:
        parsed = parse_storage_info(
            "used 13503012864 (49%), free 13568237568 bytes of 27071250432"
        )
        self.assertEqual(parsed["free_bytes"], 13568237568)

    def test_mtp_marks_transfer_error_even_when_exit_zero(self) -> None:
        completed = Mock(returncode=0, stdout="error: SendObjectInfo: StoreFull", stderr="")
        runner = Mock(return_value=completed)
        with tempfile.TemporaryDirectory() as directory:
            client = MtpClient(Path("/tmp/mtp-cli"), runner=runner)
            with self.assertRaises(CompanionError) as raised:
                client.run(("storage-info 65537", "exit"))
        self.assertEqual(raised.exception.code, "MTP_TRANSFER_FAILED")

    def test_mtp_quotes_paths_with_spaces(self) -> None:
        self.assertEqual(quote_batch_arg("/tmp/My Kindle/file.bin"), '"/tmp/My Kindle/file.bin"')

    def test_mtp_missing_device_is_failure_even_with_zero_exit(self) -> None:
        completed = Mock(returncode=0, stdout="no mtp device found", stderr="")
        with self.assertRaises(CompanionError) as raised:
            MtpClient(Path("/tmp/mtp-cli"), runner=Mock(return_value=completed)).run(("exit",))
        self.assertEqual(raised.exception.code, "MTP_TRANSFER_FAILED")

    def test_state_requires_confirmation_for_manual_steps(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            state = load_state(path)
            with self.assertRaises(CompanionError) as raised:
                record_step(state, "trigger_jailbreak", "done")
            self.assertEqual(raised.exception.code, "CONFIRMATION_REQUIRED")
            state["device"] = {"product": "Kindle Colorsoft Signature Edition", "serial": "serial"}
            state["route_status"] = "supported"
            record_step(state, "download_assets", "done", "sha256 verified")
            record_step(state, "transfer_assets", "done", "remote byte-size readback")
            record_step(state, "font_calibration", "done", "user observed", confirmed=True)
            record_step(state, "trigger_jailbreak", "done", "JAILBROKEN visible", confirmed=True)
            save_state(path, state)
            self.assertEqual(load_state(path)["steps"]["trigger_jailbreak"]["status"], "done")

    def test_state_dag_reverse_cascade_invalidation_and_atomic_session_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "state.json"
            state = load_state(path)
            state["device"] = {"product": "Kindle Colorsoft Signature Edition", "serial": "serial"}
            state["route_status"] = "supported"

            record_step(state, "download_assets", "done", "ok")
            record_step(state, "transfer_assets", "done", "ok")
            record_step(state, "font_calibration", "done", "ok", confirmed=True)
            record_step(state, "trigger_jailbreak", "done", "ok", confirmed=True)
            record_step(state, "remove_fillers", "done", "ok")
            record_step(state, "kpm_ready", "done", "ok", confirmed=True)
            record_step(state, "install_koreader", "done", "ok")

            # Resetting transfer_assets to blocked must cascade invalidate all transitive downstream done steps
            record_step(state, "transfer_assets", "blocked", "USB replug required")
            self.assertEqual(state["steps"]["download_assets"]["status"], "done")
            self.assertEqual(state["steps"]["transfer_assets"]["status"], "blocked")
            for downstream in (
                "font_calibration",
                "trigger_jailbreak",
                "remove_fillers",
                "kpm_ready",
                "install_koreader",
            ):
                self.assertEqual(state["steps"][downstream]["status"], "pending", downstream)

            save_state(path, state)
            reloaded = load_state(path)
            self.assertEqual(reloaded["steps"]["install_koreader"]["status"], "pending")

            # Corrupted status on disk fails closed with STATE_SHAPE
            bad_doc = json.loads(path.read_text(encoding="utf-8"))
            bad_doc["steps"]["download_assets"]["status"] = "corrupted_state"
            path.write_text(json.dumps(bad_doc), encoding="utf-8")
            with self.assertRaises(CompanionError) as raised:
                load_state(path)
            self.assertEqual(raised.exception.code, "STATE_SHAPE")

            # Atomic private overwrite preserves 0600 permissions and exact JSON bytes
            sess_path = root / "session.json"
            _atomic_overwrite_private(sess_path, b'{"identity_verified": true}\n')
            self.assertEqual(sess_path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(json.loads(sess_path.read_text(encoding="utf-8"))["identity_verified"], True)

    def test_asset_hash(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "asset.bin"
            path.write_bytes(b"kindle")
            result = verify_asset(
                path,
                "a26c2f2e3b4a7bca8c0a8c6b2b1d6a4f1ec4a1b8c9b0a3d3f6b5f8a2bb6e7ce1",
            )
            self.assertFalse(result["ok"])

    def test_mtp_delete_paths_enforces_case_insensitive_blacklist(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            client = MtpClient(Path(directory) / "mtp-cli", runner=Mock())
            with self.assertRaises(CompanionError) as raised:
                client.delete_paths(["/Documents"])
            self.assertEqual(raised.exception.code, "DELETE_SCOPE")

    def test_update_state_serializes_concurrent_cli_rmw(self) -> None:
        import subprocess
        import sys
        import threading

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            base = load_state(path)
            base["device"] = {"product": "Kindle Colorsoft Signature Edition", "serial": "serial"}
            base["route_status"] = "supported"
            save_state(path, base)

            entered = threading.Event()
            release = threading.Event()

            def first() -> None:
                def mutate(state: dict[str, object]) -> None:
                    entered.set()
                    release.wait(timeout=5)
                    state["device"] = {"product": "Kindle", "serial": "S1"}  # type: ignore[index]
                    record_step(state, "download_assets", "done", "t1")  # type: ignore[arg-type]

                update_state(path, mutate)

            def second() -> None:
                entered.wait(timeout=5)
                update_state(path, lambda state: state.__setitem__("firmware", "5.20.1.0.2"))

            t1 = threading.Thread(target=first)
            t2 = threading.Thread(target=second)
            t1.start()
            t2.start()
            self.assertTrue(entered.wait(timeout=5))
            release.set()
            t1.join(timeout=5)
            t2.join(timeout=5)
            self.assertFalse(t1.is_alive())
            self.assertFalse(t2.is_alive())
            merged = load_state(path)
            self.assertEqual(merged["steps"]["download_assets"]["status"], "done")
            self.assertEqual(merged["firmware"], "5.20.1.0.2")

            # Verify two concurrent CLI processes targeting distinct updates do not lose state
            proc_env = {**__import__("os").environ, "PYTHONPATH": str(ROOT / "src")}
            p1 = subprocess.Popen(
                [
                    sys.executable, "-m", "kindle_companion.cli",
                    "--state", str(path), "--json",
                    "record-step", "transfer_assets", "--status", "done", "--evidence", "p1",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=proc_env,
            )
            p2 = subprocess.Popen(
                [
                    sys.executable, "-m", "kindle_companion.cli",
                    "--state", str(path), "--json",
                    "record-step", "prevent_update", "--status", "blocked", "--evidence", "p2",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=proc_env,
            )
            out1, err1 = p1.communicate(timeout=10)
            out2, err2 = p2.communicate(timeout=10)
            self.assertEqual(p1.returncode, 0, out1 + err1)
            self.assertEqual(p2.returncode, 0, out2 + err2)
            final = load_state(path)
            self.assertEqual(final["steps"]["transfer_assets"]["status"], "done")
            self.assertEqual(final["steps"]["prevent_update"]["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
