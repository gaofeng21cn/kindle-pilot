<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/branding/kindle-pilot-logo-dark.webp" />
    <source media="(prefers-color-scheme: light)" srcset="assets/branding/kindle-pilot-logo.webp" />
    <img src="assets/branding/kindle-pilot-logo.webp" alt="Kindle Pilot logo" width="132" decoding="async" />
  </picture>
</p>

<p align="center"><strong>English</strong> | <a href="./README.md">中文</a></p>

<h1 align="center">Kindle Pilot</h1>

<p align="center"><strong>Let your Agent set up, organize, and maintain your Kindle.</strong></p>

Kindle Pilot gives your Agent the Skill, workflows, compatibility manifests,
and CLI tools needed to provision and maintain a Kindle—from identifying device
models and selecting verified jailbreak routes to installing KOReader and YueDu,
curating native collections, and running temporary Wi-Fi maintenance while
leaving touchscreen taps and QR scans in your hands.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/branding/kindle-pilot-overview-dark.webp" />
    <source media="(prefers-color-scheme: light)" srcset="assets/branding/kindle-pilot-overview.webp" />
    <img src="assets/branding/kindle-pilot-overview.webp" alt="Kindle Pilot Agent-guided setup & wireless maintenance overview" width="100%" decoding="async" loading="lazy" />
  </picture>
</p>

## Quick Start in One Prompt

1. Connect your Kindle to your Mac via USB and unlock it (fully exit KOReader
   first if it is currently open).
2. Open an Agent with network, local command, and USB device access.
3. Send this prompt:

~~~text
Follow https://github.com/gaofeng21cn/kindle-pilot and its Agent guide to configure my connected Kindle: preserve the native library, set up KOReader, YueDu, WeChat Reading, and Fanqie Novel, and configure wireless maintenance for future sessions. Tell me whenever touchscreen taps or QR scans are needed, then verify and continue.
~~~

No manual pre-installation is needed. The Agent reads the
[Agent Skill](skills/kindle-pilot/SKILL.md), checks host dependencies (`macOS`,
`Python 3.10+`, `OpenMTP`) and compatibility, asks you for the exact firmware
version shown in Kindle **Device Info**, and provisions KOReader, YueDu, the
Kindle library plugin, and wireless maintenance in a single USB session.

If you have already installed the `kindle-pilot` Skill, invoke it directly:

~~~text
$kindle-pilot Configure my connected Kindle for local books, WeChat Reading, and Fanqie Novel, preserve my native library, and set up wireless maintenance.
~~~

## What Kindle Pilot Handles

| Need | How Kindle Pilot Handles It |
| --- | --- |
| **First-Time Provisioning** | Identifies device and firmware, selects a listed jailbreak route, checksums materials, guides touchscreen actions, and installs the reading stack |
| **Local Books & Comics** | Installs KOReader and YueDu, helps organize local folders, and verifies representative books open cleanly |
| **WeChat Reading & Fanqie** | Configures supported YueDu book sources, guides mobile QR login, and checks bookshelf and chapter rendering |
| **Preserve Native Kindle** | Retains native library and Send-to-Kindle so existing KFX comics stay readable without per-book conversion |
| **Native Collections** | Reuses topic and source collections while keeping dedicated entries for multi-volume series |
| **Wireless Maintenance** | Provisioned during initial USB setup; share a 6-digit numeric pairing code from KOReader for Wi-Fi checks and backups (30m auto-off) |
| **Ongoing Diagnostics** | Inspects installation receipts, isolates USB/MTP or plugin issues, and resumes from saved state (`setup.json`) |

## How You & Your Agent Collaborate

| Step | Owner |
| --- | --- |
| Host dependency checks, route selection, SHA-256 verification, single-client OpenMTP transfers, and plugin deployment | Agent |
| Kindle browser steps, font calibration, opening jailbreak books, search-bar commands, and reboot confirmations | You (guided step-by-step by the Agent) |
| Mobile QR code scans, account confirmation, and representative book spot-checks | You (recorded and verified by the Agent) |

## Supported Hardware & Cable-Free Follow-Up

Host automation currently targets **macOS, Python 3.10+, and OpenMTP**:

| Kindle Model | Verified Firmware | Jailbreak Route |
| --- | --- | --- |
| **Colorsoft Signature Edition** | `5.20.1.0.2` | Véra |

Models, firmware versions, and upstream digests are governed by
[manifests/compatibility.json](manifests/compatibility.json). Once wireless
maintenance is active, keep your Kindle and Mac on the same Wi-Fi, open
**KindlePilot 无线维护 → 配对此电脑并开始维护** in KOReader, and send the 6-digit
code (preserving leading zeros, 120s TTL; see
[Wireless Maintenance](docs/WIRELESS_MAINTENANCE.md)):

~~~text
$kindle-pilot My Kindle pairing code is 005219—check my reading environment and library.
~~~

## OPL Package Management & Developer Entrypoints

**Kindle Pilot** (`kindle-pilot`) declares its canonical identity, modules, and
CLI (`bin/kindle-pilot`) in root [`opl-package.json`](opl-package.json)
(`opl.package.v2`) and `capabilities/kindle-pilot.json`. OPL Framework v2
manages installation, updates, and uninstallation via `opl pack` against
immutable GHCR OCI releases (`:latest-stable`) without touching user books,
plugins, or local pairing records.

~~~sh
# Inspect package metadata and capability catalog (device_status=not_checked)
PYTHONPATH=src python3 -m kindle_companion --json software-info
PYTHONPATH=src python3 -m kindle_companion --json capabilities

# Run host unit tests, bytecode checks, and package contract validation
PYTHONPATH=src python3 -m unittest discover -s tests -v
python3 -m compileall -q src scripts
python3 scripts/check-package.py
~~~

- **Documentation**: [Agent Skill](skills/kindle-pilot/SKILL.md) · [Capabilities](docs/CAPABILITIES.md) · [Workflow](docs/WORKFLOW.md) · [Native Collections](docs/NATIVE_COLLECTIONS.md) · [Wireless Maintenance](docs/WIRELESS_MAINTENANCE.md) · [Architecture](docs/ARCHITECTURE.md).
- **License & Provenance**: Own code is [MIT-licensed](LICENSE); upstream attributions (KindleModding Véra, KOReader, YueDu, `kindle.koplugin`) live in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
