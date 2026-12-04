"""
Device Management & Network Interaction Service
Handles device communication, discovery, and live/simulated configuration extraction.
"""

import time
import socket
from pathlib import Path
from typing import Dict, Any, Tuple
import paramiko
from sqlalchemy.orm import Session
from backend.app.models.models import Device
from backend.app.core.config import settings

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
BOOTSTRAP_DIR = BASE_DIR / "labs" / "bootstrap_configs"


def test_device_connection(device: Device) -> Tuple[bool, float, str]:
    """Test TCP socket and SSH connectivity to a device."""
    start = time.perf_counter()
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(2.0)
    try:
        sock.connect((device.ip, device.port))
    except Exception as e:
        return False, 0.0, f"Unreachable: {type(e).__name__}"
    finally:
        sock.close()

    latency = (time.perf_counter() - start) * 1000.0

    # SSH test
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(
            hostname=device.ip,
            port=device.port,
            username=device.username,
            password=device.password_enc,
            timeout=3.0,
            look_for_keys=False,
            allow_agent=False
        )
        stdin, stdout, stderr = client.exec_command("terminal length 0\nshow version\n")
        output = stdout.read().decode("utf-8", errors="ignore")
        return True, latency, "Connected (SSH Authenticated)"
    except paramiko.AuthenticationException:
        return False, latency, "Authentication Failed"
    except Exception as e:
        return False, latency, f"SSH Error: {type(e).__name__}"
    finally:
        client.close()


def get_device_running_config(device: Device) -> str:
    """Fetch current running-config from device or fallback to bootstrap config in simulated mode."""
    # Fast socket pre-check to prevent blocking
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(0.15)
    is_open = False
    try:
        sock.connect((device.ip, device.port))
        is_open = True
    except Exception:
        is_open = False
    finally:
        sock.close()

    if is_open:
        try:
            client = paramiko.SSHClient()
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            client.connect(
                hostname=device.ip,
                port=device.port,
                username=device.username,
                password=device.password_enc,
                timeout=1.5,
                look_for_keys=False,
                allow_agent=False
            )
            stdin, stdout, stderr = client.exec_command("show run\n")
            output = stdout.read().decode("utf-8", errors="ignore")
            client.close()
            if "hostname" in output:
                return output
        except Exception:
            pass

    # Fallback to local bootstrap config file for instant offline demo/simulation
    cfg_file = BOOTSTRAP_DIR / f"{device.name}.cfg"
    if cfg_file.exists():
        return cfg_file.read_text(encoding="utf-8")

    return f"hostname {device.name}\n! No config available\nend\n"
