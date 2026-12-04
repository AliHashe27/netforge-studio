"""
Configuration Drift Detection & Normalization Engine
Compares current device running-config with the approved Golden Configuration.
"""

import difflib
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from backend.app.models.models import Device, GoldenConfig, DriftEvent
from backend.app.services.device_service import get_device_running_config


def normalize_cisco_config(config_text: str) -> List[str]:
    """
    Normalizes Cisco configuration lines:
    Strips comments, empty lines, timestamps, dynamic certificate markers.
    """
    normalized = []
    for line in config_text.splitlines():
        trimmed = line.strip()
        # Filter comments and transient timestamps
        if not trimmed or trimmed.startswith("!") or trimmed.startswith("ntp clock-period"):
            continue
        if trimmed.startswith("Current configuration :"):
            continue
        normalized.append(line.rstrip())
    return normalized


def scan_device_drift(db: Session, device: Device) -> Optional[DriftEvent]:
    """Scans a device for configuration drift against its Golden Configuration."""
    golden = db.query(GoldenConfig).filter(
        (GoldenConfig.device_id == device.id) | (GoldenConfig.group_name == device.group_name)
    ).order_by(GoldenConfig.version.desc()).first()

    if not golden:
        return None

    running_raw = get_device_running_config(device)
    golden_lines = normalize_cisco_config(golden.config_text)
    running_lines = normalize_cisco_config(running_raw)

    diff = list(difflib.unified_diff(
        golden_lines,
        running_lines,
        fromfile=f"Golden-Config-v{golden.version}",
        tofile="Current-Running-Config",
        lineterm=""
    ))

    if not diff:
        return None  # In-Sync / No Drift

    # Analyze diff lines
    added = 0
    removed = 0
    diff_text = "\n".join(diff)

    severity = "LOW"
    for line in diff:
        if line.startswith("+") and not line.startswith("+++"):
            added += 1
            content = line[1:].strip().lower()
            if "router" in content or "access-list" in content or "ip route" in content:
                severity = "CRITICAL"
            elif "vlan" in content or "crypto" in content or "username" in content:
                if severity != "CRITICAL":
                    severity = "HIGH"
            elif "interface" in content:
                if severity not in ("CRITICAL", "HIGH"):
                    severity = "MEDIUM"
        elif line.startswith("-") and not line.startswith("---"):
            removed += 1

    event = DriftEvent(
        device_id=device.id,
        severity=severity,
        diff_text=diff_text,
        added_lines=added,
        removed_lines=removed,
        status="DETECTED",
        detected_at=datetime.now(timezone.utc)
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event
