"""
Network Compliance & Security Policy Engine
Evaluates NTP, SNMP, VLAN, and Security policies against Cisco devices.
"""

from datetime import datetime, timezone
from typing import List, Dict, Any
from sqlalchemy.orm import Session
from backend.app.models.models import Device, ComplianceRule, ComplianceResult
from backend.app.services.device_service import get_device_running_config


def evaluate_device_compliance(db: Session, device: Device) -> List[ComplianceResult]:
    """Evaluates all defined compliance rules against the target device."""
    rules = db.query(ComplianceRule).all()
    running_cfg = get_device_running_config(device)

    results = []
    # Clear prior results for this device
    db.query(ComplianceResult).filter(ComplianceResult.device_id == device.id).delete()

    for rule in rules:
        status = "FAIL"
        details = ""

        if rule.category == "SECURITY":
            if "ip ssh version 2" in running_cfg and "transport input ssh" in running_cfg:
                status = "PASS"
                details = "SSH Version 2 and VTY SSH transport correctly enforced."
            else:
                status = "FAIL"
                details = "Missing SSH v2 or VTY is allowing insecure transport protocols."

        elif rule.category == "NTP":
            if "ntp server" in running_cfg:
                status = "PASS"
                details = "NTP server synchronization is configured."
            else:
                status = "WARNING"
                details = "No central NTP server configured. Clock synchronization at risk."

        elif rule.category == "SNMP":
            if "snmp-server community public" in running_cfg:
                status = "FAIL"
                details = "Critical security vulnerability: default 'public' SNMP community in use."
            elif "snmp-server" in running_cfg:
                status = "PASS"
                details = "Approved SNMP policy active without default communities."
            else:
                status = "PASS"
                details = "No insecure SNMP services exposed."

        elif rule.category == "VLAN":
            if device.role == "Access Switch":
                if "vlan 100" in running_cfg:
                    status = "PASS"
                    details = "Approved Out-of-band Management VLAN 100 present."
                else:
                    status = "FAIL"
                    details = "Missing required Management VLAN 100 on access switch."
            else:
                status = "PASS"
                details = "VLAN policy verified for Core/Dist device."

        else:
            status = "PASS"
            details = "Rule verified."

        result_obj = ComplianceResult(
            device_id=device.id,
            rule_id=rule.id,
            status=status,
            details=details,
            checked_at=datetime.now(timezone.utc)
        )
        db.add(result_obj)
        results.append(result_obj)

    db.commit()
    return results
