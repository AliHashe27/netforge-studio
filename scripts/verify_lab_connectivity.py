"""
Cisco Devices Connectivity & Reachability Verifier
Tests Ping/Socket reachability, SSH authentication, and executes verification commands.
Works with both Live EVE-NG/GNS3 network and Local Lab Simulator.
"""

import sys
import os
import time
import socket
import logging
import argparse
from typing import Dict, Any, List
from pathlib import Path
import paramiko

# Suppress Paramiko internal banner disconnect messages on fast socket probes
logging.getLogger("paramiko").setLevel(logging.CRITICAL)

# Add project root to path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

# Target device tables
LIVE_DEVICES = [
    {"name": "R1",  "ip": "192.168.100.11", "port": 22, "role": "Core Router"},
    {"name": "R2",  "ip": "192.168.100.12", "port": 22, "role": "Core/Edge Router"},
    {"name": "SW1", "ip": "192.168.100.21", "port": 22, "role": "Dist Switch A"},
    {"name": "SW2", "ip": "192.168.100.22", "port": 22, "role": "Dist Switch B"},
    {"name": "SW3", "ip": "192.168.100.23", "port": 22, "role": "Access Switch"},
    {"name": "SW4", "ip": "192.168.100.24", "port": 22, "role": "Access Switch"},
    {"name": "SW5", "ip": "192.168.100.25", "port": 22, "role": "Access Switch"},
    {"name": "SW6", "ip": "192.168.100.26", "port": 22, "role": "Access Switch"},
    {"name": "SW7", "ip": "192.168.100.27", "port": 22, "role": "Access Switch"},
    {"name": "SW8", "ip": "192.168.100.28", "port": 22, "role": "Access Switch"},
]

SIMULATED_DEVICES = [
    {"name": "R1",  "ip": "127.0.0.1", "port": 2201, "role": "Core Router", "mgmt_ip": "192.168.100.11"},
    {"name": "R2",  "ip": "127.0.0.1", "port": 2202, "role": "Core/Edge Router", "mgmt_ip": "192.168.100.12"},
    {"name": "SW1", "ip": "127.0.0.1", "port": 2211, "role": "Dist Switch A", "mgmt_ip": "192.168.100.21"},
    {"name": "SW2", "ip": "127.0.0.1", "port": 2212, "role": "Dist Switch B", "mgmt_ip": "192.168.100.22"},
    {"name": "SW3", "ip": "127.0.0.1", "port": 2223, "role": "Access Switch", "mgmt_ip": "192.168.100.23"},
    {"name": "SW4", "ip": "127.0.0.1", "port": 2224, "role": "Access Switch", "mgmt_ip": "192.168.100.24"},
    {"name": "SW5", "ip": "127.0.0.1", "port": 2225, "role": "Access Switch", "mgmt_ip": "192.168.100.25"},
    {"name": "SW6", "ip": "127.0.0.1", "port": 2226, "role": "Access Switch", "mgmt_ip": "192.168.100.26"},
    {"name": "SW7", "ip": "127.0.0.1", "port": 2227, "role": "Access Switch", "mgmt_ip": "192.168.100.27"},
    {"name": "SW8", "ip": "127.0.0.1", "port": 2228, "role": "Access Switch", "mgmt_ip": "192.168.100.28"},
]


def check_tcp_port(ip: str, port: int, timeout: float = 2.0) -> (bool, float):
    start = time.perf_counter()
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        sock.connect((ip, port))
        latency = (time.perf_counter() - start) * 1000.0
        return True, latency
    except Exception:
        return False, 0.0
    finally:
        sock.close()


def check_ssh_login(ip: str, port: int, user: str, password: str, timeout: float = 3.0) -> (bool, str):
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(
            hostname=ip,
            port=port,
            username=user,
            password=password,
            timeout=timeout,
            look_for_keys=False,
            allow_agent=False,
        )
        stdin, stdout, stderr = client.exec_command("terminal length 0\nshow version\n")
        output = stdout.read().decode("utf-8", errors="ignore")
        if "Cisco" in output or "uptime" in output:
            summary = "OK (Cisco IOS detected)"
        else:
            summary = "OK (SSH Authenticated)"
        return True, summary
    except paramiko.AuthenticationException:
        return False, "Auth Failed (Bad credentials)"
    except Exception as e:
        return False, f"SSH Error: {type(e).__name__}"
    finally:
        client.close()


def verify_all_devices(devices: List[Dict[str, Any]], user: str, password: str) -> bool:
    print("\n" + "=" * 90)
    print(f" {'DEVICE':<6} | {'ROLE':<18} | {'TARGET IP:PORT':<21} | {'PORT':<6} | {'LATENCY':<9} | {'SSH AUTH':<20}")
    print("=" * 90)

    all_passed = True

    for dev in devices:
        name = dev["name"]
        role = dev["role"]
        ip = dev["ip"]
        port = dev["port"]
        target_str = f"{ip}:{port}"

        # 1. Socket reachability
        is_open, latency = check_tcp_port(ip, port)
        
        if not is_open:
            all_passed = False
            print(f" {name:<6} | {role:<18} | {target_str:<21} | {'DOWN':<6} | {'N/A':<9} | {'UNREACHABLE':<20}")
            continue

        latency_str = f"{latency:.1f} ms"

        # 2. SSH authentication
        ssh_ok, ssh_msg = check_ssh_login(ip, port, user, password)
        if not ssh_ok:
            all_passed = False
            status_str = f"FAILED: {ssh_msg}"
        else:
            status_str = f"SUCCESS: {ssh_msg}"

        print(f" {name:<6} | {role:<18} | {target_str:<21} | {'UP':<6} | {latency_str:<9} | {status_str:<20}")

    print("=" * 90)
    if all_passed:
        print(" [PASS] RESULT: ALL 10 CISCO DEVICES ARE FULLY REACHABLE AND AUTHENTICATED!\n")
    else:
        print(" [FAIL] RESULT: ONE OR MORE DEVICES FAILED CONNECTIVITY OR AUTHENTICATION CHECKS.\n")

    return all_passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify Cisco Lab Connectivity")
    parser.add_argument("--mode", choices=["simulated", "live"], default="simulated",
                        help="Check local simulated cluster or live EVE-NG/GNS3 network")
    parser.add_argument("--auto-start", action="store_true", default=True,
                        help="Automatically start simulator if not already running in simulated mode")
    parser.add_argument("--user", default="admin", help="SSH Username")
    parser.add_argument("--password", default="cisco123", help="SSH Password")
    args = parser.parse_args()

    cluster = None
    if args.mode == "simulated" and args.auto_start:
        is_running, _ = check_tcp_port("127.0.0.1", 2201, timeout=0.2)
        if not is_running:
            from scripts.cisco_lab_simulator import MockLabCluster
            cluster = MockLabCluster()
            cluster.start()
            print(" [*] Auto-started Cisco Lab Simulator for reachability test.")

    try:
        target_list = SIMULATED_DEVICES if args.mode == "simulated" else LIVE_DEVICES
        success = verify_all_devices(target_list, args.user, args.password)
    finally:
        if cluster:
            cluster.stop()

    sys.exit(0 if success else 1)
