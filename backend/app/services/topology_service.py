"""
Topology Simulation, Link Validation & Interactive CLI Engine (Cisco Packet Tracer Style)
Handles interactive canvas nodes, port-to-port cable connections, auto-cable selection,
cable media validation, interface-level IP subnet mismatch detection, L2/L3 ICMP Ping PDU
simulation, and per-device IOS CLI / PC Command Prompt execution.
"""

import re
import json
import ipaddress
from typing import Dict, Any, List, Optional, Tuple
from sqlalchemy.orm import Session
from backend.app.models.models import Device, TopologyLink, TopologyZone, GoldenConfig


# Standard Cisco Port definitions per device type (canonical defaults first, scalable for campus hubs)
DEFAULT_PORTS: Dict[str, List[str]] = {
    "router": (
        [f"GigabitEthernet0/{i}" for i in range(0, 16)]
        + ["FastEthernet0/0", "FastEthernet0/1", "Serial0/0/0", "Serial0/0/1", "Serial0/1/0", "Serial0/1/1"]
    ),
    "switch": (
        [f"FastEthernet0/{i}" for i in range(1, 49)]
        + [f"GigabitEthernet0/{i}" for i in range(1, 17)]
    ),
    "l3_switch": (
        [f"GigabitEthernet0/{i}" for i in range(1, 17)]
        + [f"FastEthernet0/{i}" for i in range(1, 49)]
    ),
    "pc": ["FastEthernet0"],
    "laptop": ["FastEthernet0"],
    "server": ["FastEthernet0", "GigabitEthernet0"],
}


def normalize_device_type(device_type: Optional[str], role: Optional[str] = None) -> str:
    """Normalize device_type into a known catalog key."""
    dt = (device_type or "").strip().lower()
    r = (role or "").strip().lower()
    if dt in DEFAULT_PORTS:
        return dt
    if "l3" in dt or "multilayer" in dt or "3560" in r or "layer 3" in r:
        return "l3_switch"
    if "router" in dt or "router" in r:
        return "router"
    if "server" in dt or "server" in r:
        return "server"
    if "laptop" in dt or "laptop" in r:
        return "laptop"
    if "pc" in dt or "end device" in r or "host" in r:
        return "pc"
    return "switch"


def is_end_device(device_type: Optional[str], role: Optional[str] = None) -> bool:
    return normalize_device_type(device_type, role) in ("pc", "laptop", "server")


def is_l3_capable(device_type: Optional[str], role: Optional[str] = None) -> bool:
    return normalize_device_type(device_type, role) in ("router", "l3_switch")


def get_device_ports(device: Device) -> List[str]:
    """Returns list of ports available on a device."""
    dt = normalize_device_type(device.device_type, device.role)
    return list(DEFAULT_PORTS.get(dt, DEFAULT_PORTS["switch"]))


def normalize_port_name(raw_port: str, valid_ports: List[str]) -> Optional[str]:
    """Normalize shorthand port names (Gi0/0, Fa0/1, Se0/0/0, Eth0) to exact device ports."""
    if not raw_port:
        return None
    cleaned = raw_port.strip()
    if cleaned in valid_ports:
        return cleaned

    lower = cleaned.lower()
    # Canonical prefix expansion
    expansions = [
        (r"^(gi|gig|gigabitethernet)\s*", "GigabitEthernet"),
        (r"^(fa|fast|fastethernet)\s*", "FastEthernet"),
        (r"^(se|ser|serial)\s*", "Serial"),
    ]
    candidate = cleaned
    for pattern, repl in expansions:
        if re.match(pattern, lower):
            candidate = re.sub(pattern, repl, cleaned, flags=re.IGNORECASE)
            break

    if candidate in valid_ports:
        return candidate

    # Case-insensitive exact match
    for vp in valid_ports:
        if vp.lower() == candidate.lower() or vp.lower() == lower:
            return vp

    # Substring suffix match (e.g. "0/0" -> GigabitEthernet0/0)
    for vp in valid_ports:
        if lower in vp.lower():
            return vp

    return None


def _get_device_options(device: Device) -> Dict[str, Any]:
    if not device.config_options:
        return {}
    try:
        data = json.loads(device.config_options)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _get_device_full_config(db: Session, device: Device) -> str:
    opts = _get_device_options(device)
    if opts.get("full_cli_config"):
        return str(opts["full_cli_config"])
    golden = (
        db.query(GoldenConfig)
        .filter(GoldenConfig.device_id == device.id)
        .order_by(GoldenConfig.version.desc())
        .first()
    )
    if golden and golden.config_text:
        return golden.config_text
    return ""


def parse_interface_ip_map(config_text: str) -> Dict[str, Tuple[str, str]]:
    """
    Parses `interface <name>` blocks with `ip address <ip> <mask>` from Cisco IOS CLI config.
    Returns {canonical_interface_name: (ip, mask)}.
    Also records parent physical port mapping if sub-interfaces exist (e.g. Gi0/0.10 -> first subif).
    """
    result: Dict[str, Tuple[str, str]] = {}
    if not config_text:
        return result

    current_iface: Optional[str] = None
    for raw_line in config_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("!"):
            continue
        m_if = re.match(r"^interface\s+(\S+)", line, re.IGNORECASE)
        if m_if:
            current_iface = m_if.group(1)
            continue
        if current_iface:
            m_ip = re.match(r"^ip\s+address\s+(\d+\.\d+\.\d+\.\d+)\s+(\d+\.\d+\.\d+\.\d+)", line, re.IGNORECASE)
            if m_ip:
                result[current_iface] = (m_ip.group(1), m_ip.group(2))
            elif line.lower().startswith("exit") or line.lower().startswith("router ") or line.lower() == "end":
                current_iface = None
    return result


def get_port_ip_info(
    db: Session, device: Device, port_name: str
) -> Optional[ipaddress.IPv4Interface]:
    """Resolves IPv4Interface for a specific device port (or primary IP for end devices)."""
    opts = _get_device_options(device)
    dt = normalize_device_type(device.device_type, device.role)

    if is_end_device(dt, device.role):
        ip_str = opts.get("ip_address") or device.ip
        mask_str = opts.get("subnet_mask") or "255.255.255.0"
        try:
            return ipaddress.IPv4Interface(f"{ip_str}/{mask_str}")
        except Exception:
            return None

    # Parse full config interfaces
    cfg_text = _get_device_full_config(db, device)
    if_map = parse_interface_ip_map(cfg_text)

    # Direct match or normalized shorthand
    for iface_key, (ip_str, mask_str) in if_map.items():
        if iface_key.lower() == port_name.lower():
            try:
                return ipaddress.IPv4Interface(f"{ip_str}/{mask_str}")
            except Exception:
                pass
        # Sub-interface doesn't directly match physical unless requested; keep physical precedence first

    # Handle abbreviated names inside config (e.g. Gi0/0 in config vs GigabitEthernet0/0)
    short_port = (
        port_name.replace("GigabitEthernet", "Gi")
        .replace("FastEthernet", "Fa")
        .replace("Serial", "Se")
    )
    for iface_key, (ip_str, mask_str) in if_map.items():
        if iface_key.lower() == short_port.lower():
            try:
                return ipaddress.IPv4Interface(f"{ip_str}/{mask_str}")
            except Exception:
                pass

    return None


def resolve_auto_cable_type(
    source_dev: Device, source_port: str, target_dev: Device, target_port: str
) -> str:
    """Determines the appropriate Cisco Packet Tracer cable type automatically."""
    if "Serial" in source_port or "Serial" in target_port:
        return "serial"

    src_cat = normalize_device_type(source_dev.device_type, source_dev.role)
    tgt_cat = normalize_device_type(target_dev.device_type, target_dev.role)

    src_group = "end" if src_cat in ("pc", "laptop", "server") else ("switch" if src_cat in ("switch", "l3_switch") else "router")
    tgt_group = "end" if tgt_cat in ("pc", "laptop", "server") else ("switch" if tgt_cat in ("switch", "l3_switch") else "router")

    # Same device class or PC<->Router uses Crossover in classic Cisco cabling
    if src_group == tgt_group or {src_group, tgt_group} == {"end", "router"}:
        return "crossover"

    return "straight_through"


def evaluate_link_health(
    db: Session,
    source_dev: Device,
    source_port: str,
    target_dev: Device,
    target_port: str,
    cable_type: str,
) -> Tuple[str, Optional[str], str]:
    """
    Evaluates link physical media, cable compatibility, and Layer 3 subnet compatibility.
    Returns (status, error_reason, link_speed).
    """
    status = "UP"
    error_reason: Optional[str] = None

    if "Serial" in source_port or "Serial" in target_port:
        link_speed = "1.544 Mbps (T1 Serial)"
    elif "Gigabit" in source_port or "Gigabit" in target_port:
        link_speed = "1 Gbps"
    else:
        link_speed = "100 Mbps"

    src_cat = normalize_device_type(source_dev.device_type, source_dev.role)
    tgt_cat = normalize_device_type(target_dev.device_type, target_dev.role)

    is_src_serial = "Serial" in source_port
    is_tgt_serial = "Serial" in target_port

    # Rule 1: Serial Cable Rules
    if cable_type == "serial":
        if not (is_src_serial and is_tgt_serial):
            return (
                "ERROR",
                "Media Mismatch: Serial DTE/DCE cable can only be connected between Serial interfaces (e.g. Serial0/0/0).",
                link_speed,
            )
    elif is_src_serial or is_tgt_serial:
        return (
            "ERROR",
            "Port Mismatch: Serial interface requires a Serial Cable (V.35 / Smart Serial).",
            link_speed,
        )

    # Rule 2: Straight-through vs Crossover check
    src_is_end = src_cat in ("pc", "laptop", "server")
    tgt_is_end = tgt_cat in ("pc", "laptop", "server")
    src_is_sw = src_cat in ("switch", "l3_switch")
    tgt_is_sw = tgt_cat in ("switch", "l3_switch")

    if cable_type == "straight_through":
        if (src_is_end and tgt_is_end) or (src_cat == "router" and tgt_cat == "router") or (src_is_sw and tgt_is_sw) or (src_is_end and tgt_cat == "router") or (src_cat == "router" and tgt_is_end):
            status = "WARNING"
            error_reason = "Cable Notice: Same-layer or Host-to-Router link normally uses a Crossover cable (Auto-MDIX active)."

    # Rule 3: L3 Subnet Validation
    src_iface = get_port_ip_info(db, source_dev, source_port)
    tgt_iface = get_port_ip_info(db, target_dev, target_port)

    if src_iface and tgt_iface:
        if src_iface.network != tgt_iface.network:
            return (
                "ERROR",
                f"Subnet Mismatch: {source_dev.name} {source_port} ({src_iface}) and {target_dev.name} {target_port} ({tgt_iface}) are in different IP subnets.",
                link_speed,
            )
    elif src_cat == "router" and tgt_cat == "router" and not is_src_serial:
        # Fallback check for unconfigured routers with distinct primary IPs (skipping 127.0.0.1 lab simulator)
        if source_dev.ip != "127.0.0.1" and target_dev.ip != "127.0.0.1":
            try:
                s_net = source_dev.ip.rsplit(".", 1)[0]
                t_net = target_dev.ip.rsplit(".", 1)[0]
                if s_net != t_net and not (src_iface or tgt_iface):
                    # Only flag if neither has interface config specifying otherwise
                    pass
            except Exception:
                pass

    # Rule 4: PC to Router direct link default gateway notice
    src_opts = _get_device_options(source_dev)
    tgt_opts = _get_device_options(target_dev)
    if status == "UP":
        if src_is_end and tgt_cat == "router":
            pc_gw = src_opts.get("default_gateway") or src_opts.get("gateway")
            r_ip = str(tgt_iface.ip) if tgt_iface else target_dev.ip
            if pc_gw and r_ip and pc_gw != r_ip and r_ip != "127.0.0.1":
                status = "WARNING"
                error_reason = f"Gateway Notice: PC Default Gateway ({pc_gw}) differs from Router interface IP ({r_ip})."
        elif src_cat == "router" and tgt_is_end:
            pc_gw = tgt_opts.get("default_gateway") or tgt_opts.get("gateway")
            r_ip = str(src_iface.ip) if src_iface else source_dev.ip
            if pc_gw and r_ip and pc_gw != r_ip and r_ip != "127.0.0.1":
                status = "WARNING"
                error_reason = f"Gateway Notice: PC Default Gateway ({pc_gw}) differs from Router interface IP ({r_ip})."

    return status, error_reason, link_speed


def validate_and_create_link(
    db: Session,
    source_device_id: int,
    source_port: str,
    target_device_id: int,
    target_port: str,
    cable_type: str = "straight_through",
) -> Dict[str, Any]:
    """
    Validates a physical and logical cable connection between two devices.
    Supports cable_type='auto' to select the right Cisco media automatically.
    """
    if source_device_id == target_device_id:
        return {"success": False, "error": "Cannot connect a device to itself."}

    source_dev = db.query(Device).filter(Device.id == source_device_id).first()
    target_dev = db.query(Device).filter(Device.id == target_device_id).first()

    if not source_dev or not target_dev:
        return {"success": False, "error": "Source or target device does not exist."}

    # Normalize port names against each device's available ports
    src_valid_ports = get_device_ports(source_dev)
    tgt_valid_ports = get_device_ports(target_dev)
    norm_src_port = normalize_port_name(source_port, src_valid_ports) or source_port
    norm_tgt_port = normalize_port_name(target_port, tgt_valid_ports) or target_port

    # Check if ports are already occupied
    occupied_source = db.query(TopologyLink).filter(
        ((TopologyLink.source_device_id == source_device_id) & (TopologyLink.source_port == norm_src_port)) |
        ((TopologyLink.target_device_id == source_device_id) & (TopologyLink.target_port == norm_src_port))
    ).first()

    if occupied_source:
        return {"success": False, "error": f"Port {norm_src_port} on {source_dev.name} is already connected to another cable."}

    occupied_target = db.query(TopologyLink).filter(
        ((TopologyLink.source_device_id == target_device_id) & (TopologyLink.source_port == norm_tgt_port)) |
        ((TopologyLink.target_device_id == target_device_id) & (TopologyLink.target_port == norm_tgt_port))
    ).first()

    if occupied_target:
        return {"success": False, "error": f"Port {norm_tgt_port} on {target_dev.name} is already connected to another cable."}

    resolved_cable = cable_type
    if cable_type == "auto":
        resolved_cable = resolve_auto_cable_type(source_dev, norm_src_port, target_dev, norm_tgt_port)

    status, error_reason, link_speed = evaluate_link_health(
        db, source_dev, norm_src_port, target_dev, norm_tgt_port, resolved_cable
    )

    link = TopologyLink(
        source_device_id=source_device_id,
        source_port=norm_src_port,
        target_device_id=target_device_id,
        target_port=norm_tgt_port,
        cable_type=resolved_cable,
        status=status,
        error_reason=error_reason,
        link_speed=link_speed,
    )
    db.add(link)
    db.commit()
    db.refresh(link)

    return {
        "success": True,
        "link": {
            "id": link.id,
            "source_device_id": link.source_device_id,
            "source_device_name": source_dev.name,
            "source_port": link.source_port,
            "target_device_id": link.target_device_id,
            "target_device_name": target_dev.name,
            "target_port": link.target_port,
            "cable_type": link.cable_type,
            "status": link.status,
            "error_reason": link.error_reason,
            "link_speed": link.link_speed,
        },
    }


def revalidate_all_links(db: Session) -> None:
    """Re-evaluates every TopologyLink status after IP or configuration updates."""
    links = db.query(TopologyLink).all()
    devices = {d.id: d for d in db.query(Device).all()}
    for link in links:
        src = devices.get(link.source_device_id)
        tgt = devices.get(link.target_device_id)
        if not src or not tgt:
            continue
        status, error_reason, link_speed = evaluate_link_health(
            db, src, link.source_port, tgt, link.target_port, link.cable_type
        )
        link.status = status
        link.error_reason = error_reason
        link.link_speed = link_speed
    db.commit()


def delete_link(db: Session, link_id: int) -> bool:
    """Removes a link between devices."""
    link = db.query(TopologyLink).filter(TopologyLink.id == link_id).first()
    if not link:
        return False
    db.delete(link)
    db.commit()
    return True


def get_canvas_topology(db: Session) -> Dict[str, Any]:
    """Retrieves all devices, coordinates, occupied ports, and validated active links."""
    devices = db.query(Device).all()
    links = db.query(TopologyLink).all()

    device_map = {d.id: d for d in devices}

    used_ports_by_dev: Dict[int, List[str]] = {}
    for l in links:
        used_ports_by_dev.setdefault(l.source_device_id, []).append(l.source_port)
        used_ports_by_dev.setdefault(l.target_device_id, []).append(l.target_port)

    nodes = []
    for d in devices:
        ports = get_device_ports(d)
        opts = _get_device_options(d)
        nodes.append({
            "id": d.id,
            "name": d.name,
            "ip": d.ip,
            "role": d.role,
            "device_type": normalize_device_type(d.device_type, d.role),
            "model": opts.get("model", d.role),
            "gateway": opts.get("default_gateway") or opts.get("gateway", ""),
            "subnet_mask": opts.get("subnet_mask", "255.255.255.0"),
            "has_ai_config": bool(opts.get("full_cli_config")),
            "status": d.status,
            "x": d.canvas_x if d.canvas_x is not None else 150.0,
            "y": d.canvas_y if d.canvas_y is not None else 150.0,
            "ports": ports,
            "used_ports": used_ports_by_dev.get(d.id, []),
        })

    links_data = []
    for l in links:
        src = device_map.get(l.source_device_id)
        tgt = device_map.get(l.target_device_id)
        if src and tgt:
            links_data.append({
                "id": l.id,
                "source_id": l.source_device_id,
                "source_name": src.name,
                "source_port": l.source_port,
                "target_id": l.target_device_id,
                "target_name": tgt.name,
                "target_port": l.target_port,
                "cable_type": l.cable_type,
                "status": l.status,  # UP (Green), WARNING (Amber), ERROR (Red)
                "error_reason": l.error_reason,
                "link_speed": l.link_speed,
            })

    zones_data = [
        {
            "id": z.id,
            "label": z.label,
            "x": z.x,
            "y": z.y,
            "w": z.w,
            "h": z.h,
            "color": z.color,
        }
        for z in db.query(TopologyZone).all()
    ]

    return {
        "nodes": nodes,
        "links": links_data,
        "zones": zones_data,
    }


def update_device_position(db: Session, device_id: int, x: float, y: float) -> bool:
    """Updates the (x, y) coordinates of a node on the canvas."""
    dev = db.query(Device).filter(Device.id == device_id).first()
    if not dev:
        return False
    dev.canvas_x = x
    dev.canvas_y = y
    db.commit()
    return True


def _find_healthy_bfs(
    adj: Dict[int, List[Tuple[int, TopologyLink]]],
    start_id: int,
    goal_id: int,
) -> Optional[List[int]]:
    """Finds shortest path strictly over healthy (non-ERROR) physical links."""
    queue: List[List[int]] = [[start_id]]
    visited = {start_id}
    while queue:
        path = queue.pop(0)
        curr = path[-1]
        if curr == goal_id:
            return path
        for neighbor, link_obj in adj.get(curr, []):
            if link_obj.status == "ERROR":
                continue
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(path + [neighbor])
    return None


def _find_routed_path_via_l3(
    adj: Dict[int, List[Tuple[int, TopologyLink]]],
    dev_map: Dict[int, Device],
    source_id: int,
    target_id: int,
) -> Optional[List[int]]:
    """
    Finds a Router-on-a-Stick / attached L3 Gateway path (source -> L2 -> L3 Gateway -> L2 -> target)
    when two End Devices in different VLANs/subnets share an L2 switch attached to an L3 Router/Switch.
    """
    l3_candidates = [
        nid for nid, dev in dev_map.items()
        if nid not in (source_id, target_id) and is_l3_capable(dev.device_type, dev.role)
    ]
    best_path: Optional[List[int]] = None
    for l3_id in l3_candidates:
        to_l3 = _find_healthy_bfs(adj, source_id, l3_id)
        if not to_l3:
            continue
        from_l3 = _find_healthy_bfs(adj, l3_id, target_id)
        if not from_l3:
            continue
        combined = to_l3 + from_l3[1:]
        if best_path is None or len(combined) < len(best_path):
            best_path = combined
    return best_path


def simulate_ping_pdu(db: Session, source_id: int, target_id: int) -> Dict[str, Any]:
    """
    Simulates sending an ICMP Ping PDU packet between two devices
    based on the current topology graph, link statuses, L2/L3 routing boundaries, and IP configs.
    """
    if source_id == target_id:
        return {
            "success": True,
            "status": "SUCCESS",
            "message": "Ping to loopback/local interface succeeded (0.1ms).",
            "path": [source_id],
            "packets": ["ICMP Echo Reply received from 127.0.0.1"],
        }

    source_dev = db.query(Device).filter(Device.id == source_id).first()
    target_dev = db.query(Device).filter(Device.id == target_id).first()

    if not source_dev or not target_dev:
        return {"success": False, "status": "ERROR", "message": "Source or destination device does not exist."}

    all_devices = db.query(Device).all()
    dev_map = {d.id: d for d in all_devices}
    links = db.query(TopologyLink).all()

    # Build adjacency list (prefer healthy links first in BFS)
    adj: Dict[int, List[Tuple[int, TopologyLink]]] = {}
    link_lookup: Dict[Tuple[int, int], TopologyLink] = {}
    for l in links:
        s, t = l.source_device_id, l.target_device_id
        adj.setdefault(s, []).append((t, l))
        adj.setdefault(t, []).append((s, l))
        link_lookup[(s, t)] = l
        link_lookup[(t, s)] = l

    for k in adj:
        adj[k].sort(key=lambda item: 0 if item[1].status != "ERROR" else 1)

    # BFS shortest path
    queue: List[List[int]] = [[source_id]]
    visited = {source_id}
    found_path: Optional[List[int]] = None

    while queue:
        path = queue.pop(0)
        curr = path[-1]
        if curr == target_id:
            found_path = path
            break
        for neighbor, _link_obj in adj.get(curr, []):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(path + [neighbor])

    if not found_path:
        return {
            "success": False,
            "status": "FAILED",
            "message": f"Request Timed Out (Destination Host Unreachable): No cable connection path exists between {source_dev.name} and {target_dev.name}.",
            "path": [],
            "packets": [
                f"ARP Request broadcast: Who has {target_dev.ip}? Tell {source_dev.ip}",
                "No ARP response received. Packet dropped.",
            ],
        }

    path_names = [dev_map[nid].name for nid in found_path if nid in dev_map]

    # Inspect physical links along the path
    for i in range(len(found_path) - 1):
        u, v = found_path[i], found_path[i + 1]
        link_obj = link_lookup.get((u, v))
        if link_obj and link_obj.status == "ERROR":
            return {
                "success": False,
                "status": "FAILED",
                "message": f"Packet dropped at link {dev_map[u].name} ({link_obj.source_port}) <-> {dev_map[v].name} ({link_obj.target_port}): {link_obj.error_reason}",
                "path": found_path,
                "path_names": path_names,
                "packets": [
                    f"ICMP Echo Request initiated from {source_dev.name} ({source_dev.ip})",
                    f"Physical/Logical link error on interface: {link_obj.error_reason}",
                    "Hardware Transmit Error: Line protocol is DOWN.",
                ],
            }

    # Check Layer 3 routing boundaries when both endpoints are End Devices
    packets: List[str] = []
    if is_end_device(source_dev.device_type, source_dev.role) and is_end_device(target_dev.device_type, target_dev.role):
        src_opts = _get_device_options(source_dev)
        tgt_opts = _get_device_options(target_dev)
        src_mask = src_opts.get("subnet_mask", "255.255.255.0")
        tgt_mask = tgt_opts.get("subnet_mask", "255.255.255.0")

        try:
            src_net = ipaddress.IPv4Interface(f"{source_dev.ip}/{src_mask}").network
            tgt_net = ipaddress.IPv4Interface(f"{target_dev.ip}/{tgt_mask}").network
        except Exception:
            src_net = tgt_net = None

        if src_net and tgt_net and src_net != tgt_net:
            has_l3_hop = any(
                is_l3_capable(dev_map[nid].device_type, dev_map[nid].role)
                for nid in found_path[1:-1]
            )
            if not has_l3_hop:
                routed = _find_routed_path_via_l3(adj, dev_map, source_id, target_id)
                if routed:
                    found_path = routed
                    path_names = [dev_map[nid].name for nid in found_path if nid in dev_map]
                else:
                    return {
                        "success": False,
                        "status": "FAILED",
                        "message": f"Routing Error: {source_dev.name} ({src_net}) and {target_dev.name} ({tgt_net}) are in different subnets, and no Layer 3 Router/Switch is on the path.",
                        "path": found_path,
                        "path_names": path_names,
                        "packets": [
                            f"1. Subnet check: {source_dev.ip} ({src_net}) -> {target_dev.ip} ({tgt_net}) requires a Layer 3 Gateway.",
                            "2. Packet traversed L2 Switch(es) only — no Router/L3 Switch found in path.",
                            "3. Destination Host Unreachable. Packet dropped.",
                        ],
                    }
            src_gw = src_opts.get("default_gateway") or src_opts.get("gateway")
            if not src_gw and not src_opts.get("is_dhcp"):
                return {
                    "success": False,
                    "status": "FAILED",
                    "message": f"Gateway Error: {source_dev.name} has no Default Gateway configured to reach remote subnet {tgt_net}.",
                    "path": found_path,
                    "path_names": path_names,
                    "packets": [
                        f"1. {source_dev.name} needs to reach remote subnet {tgt_net}.",
                        "2. Default Gateway is not set on host.",
                        "3. Transmit Failed: General failure.",
                    ],
                }
            packets.append(f"1. Gateway Lookup: {source_dev.name} forwards frame to Default Gateway {src_gw or 'DHCP-GW'} for subnet {tgt_net}.")
        else:
            packets.append(f"1. ARP Resolution: {source_dev.name} resolves MAC for local peer {target_dev.ip}.")
    else:
        packets.append(f"1. ARP Resolution: {source_dev.name} checks local ARP cache for {target_dev.name}.")

    packets.extend([
        f"2. ICMP Echo Request (Type 8) sent from {source_dev.name} ({source_dev.ip}) -> {target_dev.name} ({target_dev.ip})",
        f"3. Frame forwarded across path: {' -> '.join(path_names)}",
        f"4. ICMP Echo Reply (Type 0) returned from {target_dev.name} -> {source_dev.name}",
        f"5. Reply from {target_dev.ip}: bytes=32 time=2ms TTL=127",
    ])

    return {
        "success": True,
        "status": "SUCCESS",
        "message": "Ping Succeeded! 4/4 packets received (0% packet loss), average RTT = 1.8ms.",
        "path": found_path,
        "path_names": path_names,
        "packets": packets,
    }


def execute_device_cli(db: Session, device: Device, raw_cmd: str) -> str:
    """
    Executes interactive Packet Tracer style IOS CLI or PC Command Prompt commands.
    """
    cmd = (raw_cmd or "").strip()
    if not cmd:
        return ""
    lower = cmd.lower()
    dt = normalize_device_type(device.device_type, device.role)
    opts = _get_device_options(device)

    links = db.query(TopologyLink).filter(
        (TopologyLink.source_device_id == device.id) | (TopologyLink.target_device_id == device.id)
    ).all()
    all_devs = {d.id: d for d in db.query(Device).all()}

    if is_end_device(dt, device.role):
        gw = opts.get("default_gateway") or opts.get("gateway") or "0.0.0.0"
        mask = opts.get("subnet_mask") or "255.255.255.0"
        dns = opts.get("dns") or opts.get("dns_server") or "8.8.8.8"

        if lower in ("help", "?"):
            return "Available PC Commands:\n  ipconfig\n  ipconfig /all\n  ping <ip_or_hostname>\n  arp -a"
        if lower.startswith("ipconfig"):
            mode = "DHCP" if opts.get("is_dhcp") else "Static"
            return (
                f"FastEthernet0 Connection ({mode}):\n"
                f"   IPv4 Address. . . . . . . . . . . : {device.ip}\n"
                f"   Subnet Mask . . . . . . . . . . . : {mask}\n"
                f"   Default Gateway . . . . . . . . . : {gw}\n"
                f"   DNS Servers . . . . . . . . . . . : {dns}"
            )
        if lower.startswith("arp"):
            lines = ["Interface: " + device.ip + " --- 0x1", "  Internet Address      Physical Address      Type"]
            for d in all_devs.values():
                if d.id != device.id:
                    lines.append(f"  {d.ip:<20}  00-50-79-66-68-{d.id:02x}     dynamic")
            return "\n".join(lines)
        if lower.startswith("ping "):
            target_arg = cmd.split(None, 1)[1].strip()
            target_dev = next((d for d in all_devs.values() if d.ip == target_arg or d.name.lower() == target_arg.lower()), None)
            if not target_dev:
                return f"Pinging {target_arg} with 32 bytes of data:\nRequest timed out.\nPing statistics: Packets: Sent = 4, Received = 0, Lost = 4 (100% loss)"
            sim = simulate_ping_pdu(db, device.id, target_dev.id)
            if sim.get("success"):
                return (
                    f"Pinging {target_dev.name} [{target_dev.ip}] with 32 bytes of data:\n"
                    f"Reply from {target_dev.ip}: bytes=32 time=2ms TTL=127\n"
                    f"Reply from {target_dev.ip}: bytes=32 time=1ms TTL=127\n"
                    f"Reply from {target_dev.ip}: bytes=32 time=2ms TTL=127\n"
                    f"Reply from {target_dev.ip}: bytes=32 time=1ms TTL=127\n"
                    f"Path: {' -> '.join(sim.get('path_names', []))}\n"
                    f"Ping statistics: Sent = 4, Received = 4, Lost = 0 (0% loss)"
                )
            return f"Pinging {target_dev.name} [{target_dev.ip}] with 32 bytes of data:\n{sim.get('message')}\nPing statistics: Sent = 4, Received = 0, Lost = 4 (100% loss)"
        return f"'{cmd}' is not recognized. Type 'help' for supported PC commands."

    # Cisco IOS Commands (Router / Switch / L3 Switch)
    cfg_text = _get_device_full_config(db, device)
    if lower in ("?", "help"):
        return (
            "Exec commands:\n"
            "  show running-config       Show full IOS configuration\n"
            "  show ip interface brief   Show interface IP and link status\n"
            "  show cdp neighbors        Show connected neighbors & ports\n"
            "  show vlan brief           Show configured VLANs\n"
            "  show ip route             Show routing summary\n"
            "  ping <ip_or_hostname>     Test reachability across topology"
        )
    if lower in ("en", "enable"):
        return f"{device.name}# (Privileged EXEC mode active)"
    if lower.startswith("show run") or lower.startswith("sh run"):
        return cfg_text or f"hostname {device.name}\n! No extended configuration yet\nend"
    if lower.startswith("show ip int") or lower.startswith("sh ip int"):
        if_map = parse_interface_ip_map(cfg_text)
        port_link_status: Dict[str, str] = {}
        for l in links:
            if l.source_device_id == device.id:
                port_link_status[l.source_port] = l.status
            if l.target_device_id == device.id:
                port_link_status[l.target_port] = l.status

        lines = ["Interface              IP-Address      OK? Method Status                Protocol"]
        for p in get_device_ports(device)[:10]:
            ip_val = if_map.get(p, ("unassigned", ""))[0]
            if ip_val == "unassigned" and p == "GigabitEthernet0/0" and device.ip:
                ip_val = device.ip
            st = port_link_status.get(p, "administratively down")
            proto = "up" if st in ("UP", "WARNING") else "down"
            st_disp = "up" if st in ("UP", "WARNING") else "down"
            lines.append(f"{p:<22} {ip_val:<15} YES manual {st_disp:<21} {proto}")
        return "\n".join(lines)
    if lower.startswith("show cdp") or lower.startswith("sh cdp"):
        lines = ["Device ID        Local Intrfce     Holdtme    Capability  Port ID"]
        for l in links:
            if l.source_device_id == device.id and l.target_device_id in all_devs:
                nbr = all_devs[l.target_device_id]
                lines.append(f"{nbr.name:<16} {l.source_port:<17} 150        R S I       {l.target_port}")
            elif l.target_device_id == device.id and l.source_device_id in all_devs:
                nbr = all_devs[l.source_device_id]
                lines.append(f"{nbr.name:<16} {l.target_port:<17} 150        R S I       {l.source_port}")
        return "\n".join(lines)
    if lower.startswith("show vlan") or lower.startswith("sh vlan"):
        vlans = opts.get("vlans", [])
        lines = ["VLAN Name                             Status    Ports", "---- -------------------------------- --------- -------------------------------", "1    default                          active    Fa0/1-24"]
        for v in vlans:
            lines.append(f"{str(v.get('id', '10')):<4} {str(v.get('name', 'VLAN')):<32} active")
        return "\n".join(lines)
    if lower.startswith("show ip route") or lower.startswith("sh ip route"):
        if_map = parse_interface_ip_map(cfg_text)
        lines = [f"Codes: C - connected, O - OSPF, S - static", f"Routing Protocol: {opts.get('routing_protocol', 'Static/Connected')}"]
        for iface_name, (ip_s, mask_s) in if_map.items():
            try:
                net = ipaddress.IPv4Interface(f"{ip_s}/{mask_s}").network
                lines.append(f"C    {net} is directly connected, {iface_name}")
            except Exception:
                pass
        if len(lines) == 2:
            lines.append(f"C    {device.ip}/24 is directly connected, Primary")
        return "\n".join(lines)
    if lower.startswith("ping "):
        target_arg = cmd.split(None, 1)[1].strip()
        target_dev = next((d for d in all_devs.values() if d.ip == target_arg or d.name.lower() == target_arg.lower()), None)
        if not target_dev:
            return f"Type escape sequence to abort.\nSending 5, 100-byte ICMP Echos to {target_arg}, timeout is 2 seconds:\n.....\nSuccess rate is 0 percent (0/5)"
        sim = simulate_ping_pdu(db, device.id, target_dev.id)
        if sim.get("success"):
            return (
                f"Type escape sequence to abort.\n"
                f"Sending 5, 100-byte ICMP Echos to {target_dev.ip} ({target_dev.name}), timeout is 2 seconds:\n"
                f"!!!!!\n"
                f"Success rate is 100 percent (5/5), round-trip min/avg/max = 1/2/3 ms\n"
                f"Path: {' -> '.join(sim.get('path_names', []))}"
            )
        return (
            f"Type escape sequence to abort.\n"
            f"Sending 5, 100-byte ICMP Echos to {target_dev.ip} ({target_dev.name}), timeout is 2 seconds:\n"
            f".....\n"
            f"Success rate is 0 percent (0/5) - {sim.get('message')}"
        )

    return "% Invalid input detected or simulation command not supported. Type '?' for supported IOS commands."
