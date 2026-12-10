"""OTA firmware update blocker & pre-flight storage safety audit for Kindle roots."""

from __future__ import annotations

from pathlib import Path
import shutil
from typing import Any

from .models import CompanionError


BLOCKER_NAME = "update.bin.tmp.partial"


def inspect_ota_protection(
    kindle_root: Path,
    *,
    min_free_mb: int = 256,
    free_bytes_override: int | None = None,
) -> dict[str, Any]:
    root = Path(kindle_root)
    if not root.exists() or not root.is_dir():
        raise CompanionError("KINDLE_ROOT_NOT_FOUND", f"Kindle root directory not found: {root}")

    blocker_path = root / BLOCKER_NAME
    blocker_is_dir = blocker_path.is_dir()
    blocker_is_file = blocker_path.exists() and not blocker_is_dir

    pending_bins = sorted(
        item.name
        for item in root.iterdir()
        if item.is_file()
        and item.name.lower().startswith("update")
        and item.name.lower().endswith(".bin")
    )

    renameotabin_installed = (root / "extensions" / "renameotabin").is_dir()
    koreader_installed = (root / "koreader").is_dir()

    if free_bytes_override is not None:
        free_bytes = int(free_bytes_override)
    else:
        free_bytes = int(shutil.disk_usage(root).free)
    free_mb = round(free_bytes / (1024 * 1024), 2)
    storage_cushion_ok = free_bytes >= int(min_free_mb) * 1024 * 1024

    recommendations: list[str] = []
    if blocker_is_file:
        recommendations.append(
            f"URGENT: {BLOCKER_NAME} exists as a file (active partial OTA download). Keep Airplane Mode ON, remove the partial file, and replace it with a directory blocker."
        )
    if pending_bins:
        recommendations.append(
            f"URGENT: Pending firmware payload(s) detected in root ({', '.join(pending_bins)}). Delete before rebooting or enabling Wi-Fi."
        )
    if not renameotabin_installed and not blocker_is_dir:
        recommendations.append(
            f"Create `{BLOCKER_NAME}/` directory on USB root before enabling Wi-Fi for Véra, or install `renameotabin` immediately after jailbreak."
        )
    if not storage_cushion_ok:
        recommendations.append(
            f"Free space ({free_mb} MiB) is below safety cushion ({min_free_mb} MiB); free storage before running KPM, KOReader, or native collection SQLite checks."
        )

    if blocker_is_file or pending_bins:
        status = "urgent_ota_payload_detected"
    elif (renameotabin_installed or blocker_is_dir) and storage_cushion_ok:
        status = "protected"
    else:
        status = "unprotected"

    return {
        "kindle_root": str(root),
        "status": status,
        "ota_safe": status == "protected",
        "directory_blocker_present": blocker_is_dir,
        "partial_ota_file_present": blocker_is_file,
        "pending_ota_bins": pending_bins,
        "renameotabin_installed": renameotabin_installed,
        "koreader_installed": koreader_installed,
        "free_bytes": free_bytes,
        "free_mb": free_mb,
        "min_free_mb": int(min_free_mb),
        "storage_cushion_ok": storage_cushion_ok,
        "recommendations": recommendations,
    }


def ensure_directory_ota_blocker(kindle_root: Path) -> dict[str, Any]:
    root = Path(kindle_root)
    if not root.exists() or not root.is_dir():
        raise CompanionError("KINDLE_ROOT_NOT_FOUND", f"Kindle root directory not found: {root}")
    blocker_path = root / BLOCKER_NAME
    if blocker_path.exists() and not blocker_path.is_dir():
        raise CompanionError(
            "OTA_PARTIAL_FILE_EXISTS",
            f"Refusing to overwrite existing file {blocker_path}; inspect and remove partial OTA file first.",
        )
    created = False
    if not blocker_path.exists():
        blocker_path.mkdir(parents=False, exist_ok=True)
        marker = blocker_path / ".keep-ota-blocked"
        marker.write_text("Directory blocker created by Kindle Pilot.\n", encoding="utf-8")
        created = True
    report = inspect_ota_protection(root)
    report["blocker_created"] = created
    return report
