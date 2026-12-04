"""
Cisco Lab Simulator & Mock SSH Server
Simulates 10 Cisco IOS / IOS-XE devices with authentic SSH authentication and CLI command responses.
Enables local automated verification and CI/CD testing without requiring physical or heavy virtual hardware.
"""

import sys
import os
import time
import socket
import logging
import threading
from pathlib import Path
import paramiko
from paramiko import SSHException

# Suppress paramiko internal tracebacks on sudden client disconnects
logging.getLogger("paramiko").setLevel(logging.CRITICAL)
logging.getLogger("paramiko.transport").setLevel(logging.CRITICAL)

# Define lab device profiles
LAB_DEVICES = {
    "R1": {"ip": "127.0.0.1", "port": 2201, "role": "Core Router", "mgmt_ip": "192.168.100.11"},
    "R2": {"ip": "127.0.0.1", "port": 2202, "role": "Core/Edge Router", "mgmt_ip": "192.168.100.12"},
    "SW1": {"ip": "127.0.0.1", "port": 2211, "role": "Dist Switch A", "mgmt_ip": "192.168.100.21"},
    "SW2": {"ip": "127.0.0.1", "port": 2212, "role": "Dist Switch B", "mgmt_ip": "192.168.100.22"},
    "SW3": {"ip": "127.0.0.1", "port": 2223, "role": "Access Switch", "mgmt_ip": "192.168.100.23"},
    "SW4": {"ip": "127.0.0.1", "port": 2224, "role": "Access Switch", "mgmt_ip": "192.168.100.24"},
    "SW5": {"ip": "127.0.0.1", "port": 2225, "role": "Access Switch", "mgmt_ip": "192.168.100.25"},
    "SW6": {"ip": "127.0.0.1", "port": 2226, "role": "Access Switch", "mgmt_ip": "192.168.100.26"},
    "SW7": {"ip": "127.0.0.1", "port": 2227, "role": "Access Switch", "mgmt_ip": "192.168.100.27"},
    "SW8": {"ip": "127.0.0.1", "port": 2228, "role": "Access Switch", "mgmt_ip": "192.168.100.28"},
}

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIGS_DIR = BASE_DIR / "labs" / "bootstrap_configs"

# Generate or load an RSA host key for the SSH server
KEY_PATH = BASE_DIR / "scripts" / "mock_rsa.key"
if not KEY_PATH.exists():
    host_key = paramiko.RSAKey.generate(2048)
    host_key.write_private_key_file(str(KEY_PATH))
else:
    host_key = paramiko.RSAKey(filename=str(KEY_PATH))


class CiscoSSHInterface(paramiko.ServerInterface):
    def __init__(self, hostname: str):
        self.hostname = hostname
        self.authenticated = False
        self.event = threading.Event()
        self.mode = "shell"
        self.command = ""

    def check_channel_request(self, kind, chanid):
        if kind == 'session':
            return paramiko.OPEN_SUCCEEDED
        return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

    def check_auth_password(self, username, password):
        if username == "admin" and password == "cisco123":
            self.authenticated = True
            return paramiko.AUTH_SUCCESSFUL
        return paramiko.AUTH_FAILED

    def get_allowed_auths(self, username):
        return "password"

    def check_channel_shell_request(self, channel):
        self.mode = "shell"
        self.event.set()
        return True

    def check_channel_pty_request(self, channel, term, width, height, pixelwidth, pixelheight, modes):
        return True

    def check_channel_exec_request(self, channel, command):
        self.mode = "exec"
        if isinstance(command, bytes):
            command = command.decode("utf-8", errors="ignore")
        self.command = command
        self.event.set()
        return True


def get_command_output(hostname: str, cmd: str) -> str:
    cmd = cmd.strip().lower()
    
    if cmd in ("show version", "sh ver"):
        return f"""Cisco IOS Software, IOSv Software (VIOS-ADVENTERPRISEK9-M), Version 15.9(3)M3, RELEASE SOFTWARE (fc1)
Technical Support: http://www.cisco.com/techsupport
Copyright (c) 1986-2026 by Cisco Systems, Inc.

ROM: Bootstrap program is IOSv
{hostname} uptime is 4 days, 18 hours, 32 minutes
System returned to ROM by reload
System image file is "flash0:/vios-adventerprisek9-m.spa.159-3.m3"
Last reload reason: Normal Reload

Cisco IOSv (revision 1.0) with 524288K/1048576K bytes of memory.
Processor board ID 91DF3563
4 Gigabit Ethernet interfaces
DRAM configuration is 64 bits wide with parity disabled.
256K bytes of non-volatile configuration memory.
2097152K bytes of ATA System CompactFlash 0 (Read/Write)
Configuration register is 0x2102
"""

    if cmd in ("show ip int br", "show ip interface brief"):
        mgmt_ip = LAB_DEVICES.get(hostname, {}).get("mgmt_ip", "192.168.100.1")
        if hostname.startswith("SW"):
            return f"""Interface                  IP-Address      OK? Method Status                Protocol
GigabitEthernet0/0         unassigned      YES unset  up                    up      
GigabitEthernet0/1         unassigned      YES unset  up                    up      
GigabitEthernet0/2         unassigned      YES unset  up                    up      
GigabitEthernet0/3         unassigned      YES unset  up                    up      
Vlan100                    {mgmt_ip}   YES NVRAM  up                    up      
"""
        else:
            return f"""Interface                  IP-Address      OK? Method Status                Protocol
GigabitEthernet0/0         {mgmt_ip}   YES NVRAM  up                    up      
GigabitEthernet0/1         10.0.0.1        YES NVRAM  up                    up      
GigabitEthernet0/2         10.10.1.1       YES NVRAM  up                    up      
GigabitEthernet0/3         10.20.1.1       YES NVRAM  up                    up      
"""

    if cmd in ("show processes cpu", "sh proc cpu"):
        return f"""CPU utilization for five seconds: 8%/0%; one minute: 9%; five minutes: 7%
 PID Runtime(ms)   Invoked      uSecs   5Sec   1Min   5Min TTY Process 
   1           0         3          0  0.00%  0.00%  0.00%   0 Chunk Manager    
   2          12        73        164  0.00%  0.00%  0.00%   0 Load Meter       
   3         340       823        413  0.08%  0.05%  0.03%   0 Check heaps      
   4           0         1          0  0.00%  0.00%  0.00%   0 Pool Manager     
"""

    if cmd in ("show run", "show running-config"):
        cfg_file = CONFIGS_DIR / f"{hostname}.cfg"
        if cfg_file.exists():
            return cfg_file.read_text(encoding="utf-8")
        return f"hostname {hostname}\nend\n"

    if cmd in ("terminal length 0", "term len 0"):
        return ""

    if cmd in ("exit", "quit"):
        return "Connection closed by foreign host.\n"

    return f"% Invalid input detected at '^' marker.\n"


def handle_client(sock: socket.socket, hostname: str):
    transport = None
    try:
        try:
            transport = paramiko.Transport(sock)
            transport.add_server_key(host_key)
            server = CiscoSSHInterface(hostname)
            transport.start_server(server=server)
        except (ConnectionResetError, ConnectionAbortedError, SSHException, OSError):
            return

        try:
            chan = transport.accept(10)
        except (ConnectionResetError, ConnectionAbortedError, SSHException, OSError):
            return

        if chan is None:
            return

        server.event.wait(5)
        if not server.event.is_set():
            return

        # Direct exec mode
        if server.mode == "exec":
            cmd = (server.command or "").strip()
            output = ""
            for line in cmd.splitlines():
                line = line.strip()
                if line:
                    resp = get_command_output(hostname, line)
                    if resp:
                        output += resp + "\r\n"
            try:
                chan.send(output)
                chan.send_exit_status(0)
                chan.close()
            except (ConnectionResetError, ConnectionAbortedError, SSHException, OSError):
                pass
            return

        # Interactive shell mode (Netmiko)
        prompt = f"{hostname}#"
        try:
            chan.send(f"\r\n{hostname}>\r\n{prompt} ")
        except (ConnectionResetError, ConnectionAbortedError, SSHException, OSError):
            return

        buf = ""
        while True:
            try:
                char = chan.recv(1).decode("utf-8", errors="ignore")
            except (ConnectionResetError, ConnectionAbortedError, SSHException, OSError):
                break
            if not char:
                break
            if char in ('\r', '\n'):
                try:
                    chan.send("\r\n")
                except (ConnectionResetError, ConnectionAbortedError, SSHException, OSError):
                    break
                cmd = buf.strip()
                if cmd in ("exit", "quit"):
                    break
                if cmd:
                    resp = get_command_output(hostname, cmd)
                    if resp:
                        formatted = resp.replace("\r\n", "\n").replace("\n", "\r\n")
                        try:
                            chan.send(formatted)
                            if not formatted.endswith("\r\n"):
                                chan.send("\r\n")
                        except (ConnectionResetError, ConnectionAbortedError, SSHException, OSError):
                            break
                try:
                    chan.send(f"{prompt} ")
                except (ConnectionResetError, ConnectionAbortedError, SSHException, OSError):
                    break
                buf = ""
            elif char in ('\x08', '\x7f'):  # Backspace
                if len(buf) > 0:
                    buf = buf[:-1]
                    try:
                        chan.send("\b \b")
                    except (ConnectionResetError, ConnectionAbortedError, SSHException, OSError):
                        break
            else:
                buf += char
                try:
                    chan.send(char)  # Echo back
                except (ConnectionResetError, ConnectionAbortedError, SSHException, OSError):
                    break

    except (ConnectionResetError, ConnectionAbortedError, SSHException, OSError):
        pass
    except Exception:
        pass
    finally:
        if transport:
            try:
                transport.close()
            except (ConnectionResetError, ConnectionAbortedError, SSHException, OSError):
                pass
            except Exception:
                pass
        try:
            sock.close()
        except (ConnectionResetError, ConnectionAbortedError, SSHException, OSError):
            pass
        except Exception:
            pass


def run_device_server(hostname: str, host: str, port: int, stop_event: threading.Event):
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        server_sock.bind((host, port))
        server_sock.listen(5)
        server_sock.settimeout(0.5)
        while not stop_event.is_set():
            try:
                client_sock, _ = server_sock.accept()
                t = threading.Thread(target=handle_client, args=(client_sock, hostname), daemon=True)
                t.start()
            except socket.timeout:
                continue
            except (ConnectionResetError, ConnectionAbortedError, SSHException, OSError):
                continue
    finally:
        try:
            server_sock.close()
        except Exception:
            pass


class MockLabCluster:
    def __init__(self):
        self.stop_event = threading.Event()
        self.threads = []

    def start(self):
        for name, info in LAB_DEVICES.items():
            t = threading.Thread(
                target=run_device_server,
                args=(name, info["ip"], info["port"], self.stop_event),
                daemon=True,
                name=f"MockServer-{name}"
            )
            t.start()
            self.threads.append(t)
        time.sleep(0.3)

    def stop(self):
        self.stop_event.set()
        for t in self.threads:
            t.join(timeout=1.0)


if __name__ == "__main__":
    cluster = MockLabCluster()
    cluster.start()
    print("==================================================================")
    print(" Cisco Lab Simulator Started (10 Virtual Cisco Devices Active)")
    print("==================================================================")
    for dev, info in LAB_DEVICES.items():
        print(f" [+] {dev:5} | {info['role']:20} | Port: {info['port']} (Simulating {info['mgmt_ip']})")
    print("==================================================================")
    print(" Press Ctrl+C to terminate.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping simulator...")
        cluster.stop()
        print("Simulator stopped.")
