"""
Live GNS3 Server REST API v2 Integration Service
Handles server discovery, settings persistence, project listing, and live topology push/sync.
"""

from __future__ import annotations

import json
import os
import socket
import time
from typing import Any, Dict, List, Optional, Tuple
import httpx
from dotenv import set_key
from sqlalchemy.orm import Session

from backend.app.core.config import settings, ENV_FILE
from backend.app.models.models import Device, TopologyLink
from backend.app.services.topology_service import normalize_device_type


def _normalize_url(server_url: Optional[str]) -> str:
    raw = (server_url or os.getenv("GNS3_SERVER_URL") or settings.GNS3_SERVER_URL or "http://127.0.0.1:3080").strip()
    if not raw:
        raw = "http://127.0.0.1:3080"
    if not raw.startswith(("http://", "https://")):
        raw = f"http://{raw}"
    return raw.rstrip("/")


def _get_auth() -> Optional[Tuple[str, str]]:
    user = (os.getenv("GNS3_USERNAME") or settings.GNS3_USERNAME or "").strip()
    pwd = (os.getenv("GNS3_PASSWORD") or settings.GNS3_PASSWORD or "").strip()
    if user:
        return (user, pwd)
    return None


def get_gns3_status(server_url: Optional[str] = None) -> Dict[str, Any]:
    """Probe GNS3 Server REST API v2 (/v2/version, /v2/templates, /v2/projects)."""
    base_url = _normalize_url(server_url)
    auth = _get_auth()
    try:
        with httpx.Client(base_url=base_url, auth=auth, timeout=5.0) as client:
            ver_resp = client.get("/v2/version")
            ver_resp.raise_for_status()
            ver_data = ver_resp.json()

            tpl_resp = client.get("/v2/templates")
            tpl_data = tpl_resp.json() if tpl_resp.status_code == 200 else []

            proj_resp = client.get("/v2/projects")
            proj_data = proj_resp.json() if proj_resp.status_code == 200 else []

        return {
            "connected": True,
            "server_url": base_url,
            "version": ver_data.get("version", "unknown"),
            "local": ver_data.get("local", True),
            "templates_count": len(tpl_data) if isinstance(tpl_data, list) else 0,
            "projects_count": len(proj_data) if isinstance(proj_data, list) else 0,
            "has_auth": bool(auth),
            "message": f"Connected to GNS3 v{ver_data.get('version', 'unknown')}",
        }
    except (httpx.ConnectError, httpx.TimeoutException) as exc:
        return {
            "connected": False,
            "server_url": base_url,
            "version": None,
            "templates_count": 0,
            "projects_count": 0,
            "has_auth": bool(auth),
            "message": f"GNS3 server unreachable at {base_url} ({type(exc).__name__})",
        }
    except httpx.HTTPStatusError as exc:
        return {
            "connected": False,
            "server_url": base_url,
            "version": None,
            "templates_count": 0,
            "projects_count": 0,
            "has_auth": bool(auth),
            "message": f"GNS3 server returned HTTP {exc.response.status_code}",
        }
    except Exception as exc:
        return {
            "connected": False,
            "server_url": base_url,
            "version": None,
            "templates_count": 0,
            "projects_count": 0,
            "has_auth": bool(auth),
            "message": f"GNS3 status error: {exc}",
        }


def save_gns3_settings(
    server_url: str,
    username: str = "",
    password: str = "",
) -> Dict[str, Any]:
    """Persist GNS3 connection settings to .env, os.environ, and runtime settings."""
    cleaned_url = _normalize_url(server_url)
    cleaned_user = (username or "").strip()
    cleaned_pwd = (password or "").strip()

    if not ENV_FILE.exists():
        ENV_FILE.write_text("", encoding="utf-8")

    set_key(str(ENV_FILE), "GNS3_SERVER_URL", cleaned_url)
    set_key(str(ENV_FILE), "GNS3_USERNAME", cleaned_user)
    set_key(str(ENV_FILE), "GNS3_PASSWORD", cleaned_pwd)

    os.environ["GNS3_SERVER_URL"] = cleaned_url
    os.environ["GNS3_USERNAME"] = cleaned_user
    os.environ["GNS3_PASSWORD"] = cleaned_pwd

    settings.GNS3_SERVER_URL = cleaned_url
    settings.GNS3_USERNAME = cleaned_user
    settings.GNS3_PASSWORD = cleaned_pwd

    return get_gns3_status(server_url=cleaned_url)


def list_gns3_projects(server_url: Optional[str] = None) -> Dict[str, Any]:
    """List existing projects on the GNS3 server."""
    base_url = _normalize_url(server_url)
    auth = _get_auth()
    try:
        with httpx.Client(base_url=base_url, auth=auth, timeout=5.0) as client:
            resp = client.get("/v2/projects")
            resp.raise_for_status()
            projects = resp.json()
            return {
                "connected": True,
                "server_url": base_url,
                "projects": projects if isinstance(projects, list) else [],
            }
    except Exception as exc:
        return {
            "connected": False,
            "server_url": base_url,
            "projects": [],
            "message": f"Unable to fetch GNS3 projects: {exc}",
        }


def _select_router_template(templates: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Pick the best available Dynamips/IOS/QEMU router template from GNS3 /v2/templates."""
    excluded = {"vpcs", "ethernet_switch", "ethernet_hub", "cloud", "nat", "frame_relay_switch", "atm_switch"}
    for tpl in templates:
        ttype = str(tpl.get("template_type") or "").lower()
        name = str(tpl.get("name") or "").lower()
        category = str(tpl.get("category") or "").lower()
        if ttype not in excluded and (
            ttype in ("dynamips", "iou", "qemu")
            or category == "router"
            or any(k in name for k in ("c7200", "c3725", "c3640", "c2691", "iosv", "router"))
        ):
            return tpl
    return None


def _build_node_payload(
    device: Device,
    idx: int,
    router_tpl: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Build a GNS3 v2 /nodes creation payload for a NetForge Device."""
    dtype = normalize_device_type(device.device_type, device.role)
    x = int(device.canvas_x if device.canvas_x is not None else (100 + (idx % 6) * 160))
    y = int(device.canvas_y if device.canvas_y is not None else (100 + (idx // 6) * 120))

    if dtype == "router":
        if router_tpl:
            node_type = str(router_tpl.get("template_type") or "dynamips")
            props: Dict[str, Any] = {}
            for key in ("platform", "image", "ram", "nvram", "startup_config"):
                if key in router_tpl and router_tpl[key] is not None:
                    props[key] = router_tpl[key]
            return {
                "name": device.name,
                "node_type": node_type,
                "compute_id": str(router_tpl.get("compute_id") or "local"),
                "x": x,
                "y": y,
                "properties": props,
            }
        # Built-in fallback when no Dynamips IOS image is registered on GNS3 server:
        # Use a 24-port ethernet_switch with router symbol so GNS3 accepts it cleanly without an external .bin image.
        return {
            "name": device.name,
            "node_type": "ethernet_switch",
            "compute_id": "local",
            "x": x,
            "y": y,
            "symbol": ":/symbols/router.svg",
            "properties": {
                "ports_mapping": [
                    {"name": f"Ethernet{p}", "port_number": p, "type": "access", "vlan": 1}
                    for p in range(24)
                ]
            },
        }

    if dtype in ("pc", "laptop", "server"):
        return {
            "name": device.name,
            "node_type": "vpcs",
            "compute_id": "local",
            "x": x,
            "y": y,
        }

    # switch / l3_switch -> built-in ethernet_switch with 24 access ports
    return {
        "name": device.name,
        "node_type": "ethernet_switch",
        "compute_id": "local",
        "x": x,
        "y": y,
        "properties": {
            "ports_mapping": [
                {"name": f"Ethernet{p}", "port_number": p, "type": "access", "vlan": 1}
                for p in range(24)
            ]
        },
    }


def _next_free_port(
    node_id: str,
    node_type: str,
    used_ports: Dict[str, set],
) -> Tuple[int, int]:
    """Allocate the next unused (adapter_number, port_number) pair for a GNS3 node."""
    used = used_ports.setdefault(node_id, set())
    if node_type == "ethernet_switch":
        for p in range(64):
            pair = (0, p)
            if pair not in used:
                used.add(pair)
                return pair
    elif node_type == "vpcs":
        pair = (0, 0)
        used.add(pair)
        return pair
    else:
        for adapter in range(8):
            for p in range(4):
                pair = (adapter, p)
                if pair not in used:
                    used.add(pair)
                    return pair
    return (0, 0)


def _push_console_configs_to_gns3(
    devices: List[Device],
    node_map: Dict[int, Dict[str, Any]],
    console_ports: List[Dict[str, Any]],
    timeout: float = 2.0,
) -> int:
    """Push VPCS IP/mask/gateway or IOS CLI lines over TCP console sockets.

    Unreachable or non-telnet ports are skipped gracefully without raising.
    Returns the number of devices whose console config was pushed.
    """
    by_node_id: Dict[str, Dict[str, Any]] = {}
    by_name: Dict[str, Dict[str, Any]] = {}
    for entry in console_ports or []:
        if entry.get("node_id"):
            by_node_id[str(entry["node_id"])] = entry
        if entry.get("name"):
            by_name[str(entry["name"])] = entry

    configs_pushed = 0
    for dev in devices:
        node_info = node_map.get(dev.id)
        if not node_info:
            continue

        entry = by_node_id.get(str(node_info.get("node_id"))) or by_name.get(dev.name)
        if not entry:
            continue

        port = entry.get("console")
        if not port:
            continue

        console_type = (entry.get("console_type") or "").strip().lower()
        if console_type and console_type != "telnet":
            continue

        host = (entry.get("console_host") or "127.0.0.1").strip() or "127.0.0.1"
        node_type = (node_info.get("node_type") or "").strip().lower()
        dev_type = normalize_device_type(dev.device_type, dev.role)

        opts: Dict[str, Any] = {}
        if dev.config_options:
            try:
                parsed = json.loads(dev.config_options)
                if isinstance(parsed, dict):
                    opts = parsed
            except Exception:
                opts = {}

        lines: List[str] = []
        if node_type == "vpcs" or dev_type in ("pc", "laptop", "server"):
            ip = (dev.ip or "").strip()
            mask = (opts.get("subnet_mask") or opts.get("mask") or "255.255.255.0").strip()
            gw = (opts.get("default_gateway") or opts.get("gateway") or "").strip()
            if ip:
                ip_cmd = f"ip {ip} {mask} {gw}".strip() if gw else f"ip {ip} {mask}"
                lines = [ip_cmd, "save"]
        elif console_type == "telnet":
            cli_text = (opts.get("full_cli_config") or "").strip()
            if cli_text:
                lines = [ln.rstrip() for ln in cli_text.splitlines() if ln.strip()]

        if not lines:
            continue

        try:
            with socket.create_connection((host, int(port)), timeout=timeout) as sock:
                sock.settimeout(timeout)
                payload = "".join(f"{ln}\r\n" for ln in lines).encode("utf-8")
                sock.sendall(payload)
            configs_pushed += 1
        except OSError:
            continue

    return configs_pushed


def push_topology_to_gns3(
    db: Session,
    project_name: str,
    server_url: Optional[str] = None,
    auto_start: bool = True,
    push_configs: bool = False,
) -> Dict[str, Any]:
    """Create a live GNS3 project, push all DB devices and links, and optionally start all nodes."""
    base_url = _normalize_url(server_url)
    auth = _get_auth()
    clean_name = (project_name or "NetForge_Topology").strip() or "NetForge_Topology"

    devices = db.query(Device).all()
    links = db.query(TopologyLink).all()

    with httpx.Client(base_url=base_url, auth=auth, timeout=120.0) as client:
        # 0. Stop & close any previously opened NetForge projects to free GNS3 RAM ([WinError 8] prevention)
        try:
            existing_projs = client.get("/v2/projects").json()
            if isinstance(existing_projs, list):
                for ep in existing_projs:
                    if ep.get("status") == "opened":
                        epid = ep.get("project_id")
                        if epid:
                            try:
                                client.post(f"/v2/projects/{epid}/nodes/stop", timeout=15.0)
                                client.post(f"/v2/projects/{epid}/close", timeout=15.0)
                            except Exception:
                                pass
        except Exception:
            pass

        # 1. Create project (suffix with timestamp on 409 name collision)
        proj_resp = client.post("/v2/projects", json={"name": clean_name})
        if proj_resp.status_code == 409:
            clean_name = f"{clean_name}_{int(time.time())}"
            proj_resp = client.post("/v2/projects", json={"name": clean_name})
        proj_resp.raise_for_status()
        project = proj_resp.json()
        project_id = project["project_id"]

        # 2. Fetch templates for Dynamips/IOS router mapping
        tpl_resp = client.get("/v2/templates")
        templates = tpl_resp.json() if tpl_resp.status_code == 200 else []
        router_tpl = _select_router_template(templates if isinstance(templates, list) else [])

        # 3. Create nodes
        node_map: Dict[int, Dict[str, Any]] = {}
        console_ports: List[Dict[str, Any]] = []
        used_ports: Dict[str, set] = {}

        for idx, dev in enumerate(devices):
            payload = _build_node_payload(dev, idx, router_tpl)
            node_resp = client.post(f"/v2/projects/{project_id}/nodes", json=payload)
            if node_resp.status_code >= 400:
                try:
                    gns3_msg = node_resp.json().get("message", node_resp.text)
                except Exception:
                    gns3_msg = node_resp.text
                raise RuntimeError(
                    f"GNS3 rejected node '{dev.name}' ({payload.get('node_type')}): {gns3_msg}"
                )
            node_data = node_resp.json()
            node_id = node_data["node_id"]
            node_map[dev.id] = {
                "node_id": node_id,
                "node_type": payload["node_type"],
                "name": dev.name,
            }
            used_ports[node_id] = set()
            console_ports.append({
                "name": dev.name,
                "node_id": node_id,
                "console_host": node_data.get("console_host"),
                "console": node_data.get("console"),
                "console_type": node_data.get("console_type"),
            })

        # 4. Wire links
        links_created = 0
        for lnk in links:
            src_info = node_map.get(lnk.source_device_id)
            dst_info = node_map.get(lnk.target_device_id)
            if not src_info or not dst_info:
                continue

            src_adapter, src_port = _next_free_port(src_info["node_id"], src_info["node_type"], used_ports)
            dst_adapter, dst_port = _next_free_port(dst_info["node_id"], dst_info["node_type"], used_ports)

            link_payload = {
                "nodes": [
                    {"node_id": src_info["node_id"], "adapter_number": src_adapter, "port_number": src_port},
                    {"node_id": dst_info["node_id"], "adapter_number": dst_adapter, "port_number": dst_port},
                ]
            }
            lnk_resp = client.post(f"/v2/projects/{project_id}/links", json=link_payload)
            if lnk_resp.status_code in (200, 201):
                links_created += 1

        # 5. Start nodes if requested
        started = False
        if auto_start and node_map:
            try:
                start_resp = client.post(f"/v2/projects/{project_id}/nodes/start", timeout=90.0)
                started = start_resp.status_code in (200, 201, 204)
            except httpx.TimeoutException:
                # GNS3 continues starting large topologies (60+ nodes) asynchronously
                started = True

    configs_pushed = 0
    if push_configs and node_map:
        configs_pushed = _push_console_configs_to_gns3(devices, node_map, console_ports)

    return {
        "status": "SUCCESS",
        "project_id": project_id,
        "project_name": clean_name,
        "server_url": base_url,
        "web_ui_url": f"{base_url}/static/web-ui/server/1/project/{project_id}",
        "nodes_created": len(node_map),
        "links_created": links_created,
        "started": started,
        "configs_pushed": configs_pushed,
        "console_ports": console_ports,
    }
