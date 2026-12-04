"""
Phase 1 Automated Test Suite: Network Lab Verification & Reachability
Tests Cisco bootstrap configurations, topology definitions, and SSH reachability.
"""

import os
import sys
import time
from pathlib import Path
import pytest
import paramiko

# Add project root to path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from scripts.cisco_lab_simulator import MockLabCluster, LAB_DEVICES
from scripts.verify_lab_connectivity import check_tcp_port, check_ssh_login


@pytest.fixture(scope="module")
def lab_simulator():
    """Starts the 10-device Cisco simulator for testing and shuts it down afterward."""
    cluster = MockLabCluster()
    cluster.start()
    time.sleep(1.0)
    yield cluster
    cluster.stop()


def test_bootstrap_configs_exist_and_valid():
    """Verify that all 10 Cisco bootstrap config files exist with proper security & SSH commands."""
    expected_devices = ["R1", "R2", "SW1", "SW2", "SW3", "SW4", "SW5", "SW6", "SW7", "SW8"]
    configs_dir = BASE_DIR / "labs" / "bootstrap_configs"

    assert configs_dir.exists(), "Bootstrap configs directory must exist"

    for dev in expected_devices:
        cfg_file = configs_dir / f"{dev}.cfg"
        assert cfg_file.exists(), f"Config file for {dev} must exist"
        content = cfg_file.read_text(encoding="utf-8")

        # Verify essential Cisco bootstrap security directives
        assert f"hostname {dev}" in content, f"{dev} must define hostname"
        assert "username admin privilege 15 secret cisco123" in content, f"{dev} must define admin user"
        assert "ip ssh version 2" in content, f"{dev} must enable SSH v2"
        assert "line vty 0 4" in content, f"{dev} must configure VTY lines"
        assert "transport input ssh" in content, f"{dev} must enforce SSH on VTY"


def test_eve_ng_topology_file():
    """Verify that EVE-NG topology file exists and includes all 10 devices."""
    eve_file = BASE_DIR / "labs" / "eve-ng" / "cisco_10_devices_topology.unl"
    assert eve_file.exists(), "EVE-NG topology file must exist"
    xml_content = eve_file.read_text(encoding="utf-8")

    for dev in ["R1", "R2", "SW1", "SW2", "SW3", "SW4", "SW5", "SW6", "SW7", "SW8"]:
        assert f'name="{dev}"' in xml_content, f"EVE-NG topology must define node {dev}"


@pytest.mark.parametrize("dev_name,info", list(LAB_DEVICES.items()))
def test_device_tcp_reachability(lab_simulator, dev_name, info):
    """Test TCP socket reachability for every simulated Cisco device."""
    is_open, latency = check_tcp_port(info["ip"], info["port"], timeout=2.0)
    assert is_open is True, f"Device {dev_name} on {info['ip']}:{info['port']} must be reachable"
    assert latency > 0, "Latency should be positive"


@pytest.mark.parametrize("dev_name,info", list(LAB_DEVICES.items()))
def test_device_ssh_authentication(lab_simulator, dev_name, info):
    """Test SSH login with admin/cisco123 and Cisco IOS response for every device."""
    ssh_ok, msg = check_ssh_login(info["ip"], info["port"], user="admin", password="cisco123", timeout=3.0)
    assert ssh_ok is True, f"SSH login to {dev_name} failed: {msg}"
    assert "Cisco" in msg or "OK" in msg


def test_ssh_bad_credentials_rejected(lab_simulator):
    """Verify that bad credentials are rejected on devices."""
    info = LAB_DEVICES["R1"]
    ssh_ok, msg = check_ssh_login(info["ip"], info["port"], user="admin", password="wrongpassword", timeout=3.0)
    assert ssh_ok is False, "Bad credentials must be rejected"
    assert "Auth Failed" in msg
