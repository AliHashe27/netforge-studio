"""
Generates a clean, ready-to-use PDF catalog of 10 Cisco network projects
designed to be copied and pasted directly into NetForge Studio's Gemini Architect.
"""

from pathlib import Path
import markdown
from xhtml2pdf import pisa
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
OUT_PDF = ROOT / "docs" / "NetForge_Ready_Projects_Prompts.pdf"

PROJECTS_MD = """
# NetForge Studio — Ready-to-Build Network Projects Catalog

**How to use this guide:**
1. Open **NetForge Studio** (`http://127.0.0.1:8001/`) and go to the **Gemini AI Copilot Studio** tab (or click **Auto-Wire & Config**).
2. Copy the **Prompt to Copy & Paste** block for any project below.
3. Paste it into the prompt box and click **Send / Execute**.
4. Once built and all links turn **Green (UP)**, click **`.pkt`** to open in Cisco Packet Tracer or **`GNS3 Live`** to push to GNS3.

---

## Project 1: Multi-Branch Enterprise Campus with Data Centers (Full OSPF)
**Level:** Enterprise / Advanced | **Devices:** ~30–66 | **Protocols:** OSPF Area 0, VLANs, Static/Default Routing

### Prompt to Copy & Paste
```text
Build a complete enterprise campus network with 3 main zones:
1. Branch 1 (Left): Core router R-B1 connected to 4 department switches: SW-HR (HR & accounting, 192.168.10.0/24, 2 PCs), SW-IT (IT & department, 192.168.20.0/24, 2 PCs), SW-OPS (operation, 192.168.30.0/24, 2 PCs), and SW-SEC (security, 192.168.40.0/24, 2 PCs).
2. Central Backbone (Center): WE ISP router R-CORE connecting R-B1, R-B2, and R-DC using /30 WAN links (10.0.0.0/30, 10.0.0.4/30, 10.0.0.8/30).
3. Branch 2 (Right): Core router R-B2 connected to 4 floor switches (Floor 1 to Floor 4: SW-F1..SW-F4, subnets 172.16.10.0/24 to 172.16.40.0/24, 3 PCs per floor).
4. Data Centers (Bottom): R-DC router connected to 3 servers: SRV-GOOGLE (8.8.8.8), SRV-FB (4.4.4.4), and SRV-YT (20.20.20.20).
Configure OSPF Area 0 across all routers, assign valid default gateways to all PCs and servers, ensure all links are UP, and verify end-to-end Ping from every PC to every Data Center server.
```

---

## Project 2: Router-on-a-Stick Inter-VLAN Corporate Office
**Level:** CCNA / Intermediate | **Devices:** 10 | **Protocols:** 802.1Q Trunking, Sub-interfaces, DHCP, STP PortFast

### Prompt to Copy & Paste
```text
Design a Router-on-a-Stick Inter-VLAN corporate office network:
- 1 Core Router (R1) connected to 1 Distribution Switch (SW-CORE) via an 802.1Q trunk link.
- 2 Access Switches (SW-SALES and SW-IT) connected to SW-CORE via trunk ports.
- Configure VLAN 10 (Sales: 192.168.10.0/24, GW 192.168.10.1), VLAN 20 (IT: 192.168.20.0/24, GW 192.168.20.1), and VLAN 30 (Management: 192.168.30.0/24, GW 192.168.30.1).
- Configure sub-interfaces Gi0/0.10, Gi0/0.20, and Gi0/0.30 on R1 with encapsulation dot1Q and DHCP pools for VLAN 10 and VLAN 20.
- Place 2 PCs in Sales (VLAN 10), 2 PCs in IT (VLAN 20), and 1 Admin Server (192.168.30.10) in Management (VLAN 30).
- Enable Spanning-Tree PortFast on all access ports and verify Ping works between Sales PCs, IT PCs, and the Admin Server.
```

---

## Project 3: Dual-Site WAN with EIGRP & Serial Links
**Level:** CCNP / Intermediate | **Devices:** 12 | **Protocols:** EIGRP AS 100, Serial /30 WAN, DHCP

### Prompt to Copy & Paste
```text
Create a dual-site WAN topology connecting Cairo HQ and Alexandria Branch:
- Cairo HQ (Left): Router R-CAIRO connected to Switch SW-CAIRO-1 (subnet 192.168.1.0/24, 3 PCs) and Switch SW-CAIRO-2 (subnet 192.168.2.0/24, 1 File Server 192.168.2.10).
- Alexandria Branch (Right): Router R-ALEX connected to Switch SW-ALEX-1 (subnet 192.168.10.0/24, 3 PCs).
- Connect R-CAIRO and R-ALEX via a Serial WAN link (10.10.10.0/30, clock rate 64000) and a backup GigabitEthernet link (10.10.20.0/30).
- Configure EIGRP AS 100 on both routers with no auto-summary, advertise all LAN and WAN networks, configure DHCP pools on each router for its local PCs, and verify full end-to-end Ping reachability.
```

---

## Project 4: 3-Tier Campus Network with Layer 3 Core Switching
**Level:** Enterprise / Advanced | **Devices:** 16 | **Protocols:** L3 SVI Routing, OSPF, EtherChannel / Redundancy

### Prompt to Copy & Paste
```text
Build a 3-Tier Enterprise Campus Network using Layer 3 switching:
- Core Layer: 1 Edge Router (R-EDGE) connected to 2 Multilayer L3 Switches (L3-CORE-1 and L3-CORE-2) using /30 routed links (10.1.1.0/30 and 10.1.1.4/30).
- Distribution/Access Layer: 4 Access Switches (SW-ACC-1 to SW-ACC-4) dual-homed to L3-CORE-1 and L3-CORE-2.
- Configure SVIs on the L3 switches for VLAN 10 (172.16.10.0/24), VLAN 20 (172.16.20.0/24), VLAN 30 (172.16.30.0/24), and VLAN 40 (172.16.40.0/24).
- Place 2 PCs per access switch (8 PCs total) and 1 Enterprise Web Server (10.200.1.10/24) behind R-EDGE.
- Enable ip routing and OSPF Area 0 across R-EDGE, L3-CORE-1, and L3-CORE-2 so every PC can ping the Web Server.
```

---

## Project 5: ISP Edge with NAT/PAT, DMZ & Internal LAN
**Level:** Security & Edge / Intermediate | **Devices:** 11 | **Protocols:** NAT/PAT Overload, Static Routing, ACLs

### Prompt to Copy & Paste
```text
Build a secure ISP Edge & DMZ network architecture:
- Zones: Internal LAN (Left), Edge/Security (Center), DMZ & ISP Cloud (Right).
- Internal LAN: Switch SW-LAN with 3 PCs (192.168.50.10, 192.168.50.11, 192.168.50.12, GW 192.168.50.1).
- DMZ: Switch SW-DMZ with 2 Servers: SRV-WEB (172.16.1.10, GW 172.16.1.1) and SRV-MAIL (172.16.1.20, GW 172.16.1.1).
- Edge Router (R-EDGE) connects to SW-LAN (Gi0/0: 192.168.50.1/24), SW-DMZ (Gi0/1: 172.16.1.1/24), and ISP Router R-ISP (Gi0/2: 203.0.113.1/30).
- ISP Router (R-ISP) connects to External Server SRV-CLOUD (8.8.8.8/24).
- Configure NAT/PAT overload on R-EDGE for internal LAN to ISP, static/default routes between R-EDGE and R-ISP, and verify Ping from Internal PCs to DMZ Servers and SRV-CLOUD.
```

---

## Project 6: Smart Hospital Campus Network (Segmented Departments)
**Level:** Sector Blueprint / Intermediate | **Devices:** 18 | **Protocols:** OSPF Area 0, Segmented Subnets, DHCP

### Prompt to Copy & Paste
```text
Design a segmented Smart Hospital Campus network with 5 distinct zones:
1. Emergency & ICU (192.168.10.0/24): SW-ER with 2 PCs (ER-PC-1, ER-PC-2).
2. Radiology & Lab (192.168.20.0/24): SW-LAB with 2 PCs (LAB-PC-1, LAB-PC-2).
3. Pharmacy & Billing (192.168.30.0/24): SW-PHARM with 2 PCs (PHARM-PC-1, PHARM-PC-2).
4. Admin & IT (192.168.40.0/24): SW-ADMIN with 2 PCs (ADMIN-PC-1, ADMIN-PC-2).
5. Hospital Data Center (10.100.1.0/24): SW-DC with EHR Database Server (SRV-EHR: 10.100.1.10) and PACS Imaging Server (SRV-PACS: 10.100.1.20).
Connect all 4 department switches to Core Router R-HOSP-CORE, and connect R-HOSP-CORE to R-DC-GW via /30 link (10.0.0.0/30). Configure OSPF Area 0 and verify all hospital PCs can ping SRV-EHR and SRV-PACS.
```

---

## Project 7: University Multi-Building Campus (4 Faculties + Central Library)
**Level:** Campus / Intermediate | **Devices:** 21 | **Protocols:** OSPF Multi-Link, VLANs, Centralized Services

### Prompt to Copy & Paste
```text
Create a University Campus network with 4 faculty buildings and a central Data Center:
- Core Router R-UNI-CORE in the center connected to 4 Building Routers/Switches:
  - Engineering Faculty (10.10.1.0/24): SW-ENG with 3 Lab PCs.
  - Computer Science Faculty (10.10.2.0/24): SW-CS with 3 Lab PCs.
  - Business Faculty (10.10.3.0/24): SW-BUS with 2 PCs.
  - Medical Faculty (10.10.4.0/24): SW-MED with 2 PCs.
- Central Library & Portal Data Center (10.10.99.0/24): SW-LIB with SRV-PORTAL (10.10.99.10) and SRV-LMS (10.10.99.20).
Configure OSPF Area 0 across all routers, assign proper gateways to all 10 student PCs and 2 servers, and ensure 100% green links and end-to-end Ping connectivity.
```

---

## Project 8: Multi-Area OSPF Backbone (Area 0 + Area 1 + Area 2)
**Level:** CCNP / Advanced | **Devices:** 13 | **Protocols:** Multi-Area OSPF (ABR/Backbone)

### Prompt to Copy & Paste
```text
Build a Multi-Area OSPF network topology:
- Area 0 (Backbone): Core Router R-BACKBONE connected to ABR-WEST (10.0.1.0/30) and ABR-EAST (10.0.2.0/30).
- Area 1 (West Branch): ABR-WEST connected to SW-WEST-1 (192.168.11.0/24, 2 PCs) and SW-WEST-2 (192.168.12.0/24, 2 PCs).
- Area 2 (East Branch): ABR-EAST connected to SW-EAST-1 (192.168.21.0/24, 2 PCs) and Server SW-EAST-DC (192.168.22.0/24, SRV-APP: 192.168.22.10).
Configure Multi-Area OSPF cleanly (Area 0 on backbone links, Area 1 on West LANs, Area 2 on East LANs), configure full device gateways, and verify Ping from West PCs to East PCs and SRV-APP.
```

---

## Project 9: High-Availability Small Business with Dual ISP Uplinks
**Level:** SMB / Beginner-Intermediate | **Devices:** 10 | **Protocols:** Static Default Routes, Redundant Links, DHCP

### Prompt to Copy & Paste
```text
Design a resilient Small Business network with dual ISP redundancy:
- Core Router R-OFFICE connected to ISP-1 (R-ISP1, 200.1.1.0/30) and ISP-2 (R-ISP2, 200.2.2.0/30).
- Both R-ISP1 and R-ISP2 connect to External Cloud Server SRV-WEB (8.8.8.8/24 via 200.3.3.0/24).
- R-OFFICE connects to SW-STAFF (192.168.1.0/24, 3 PCs: PC-1, PC-2, PC-3) and SW-SERVERS (192.168.2.0/24, 1 Local NAS Server SRV-NAS: 192.168.2.10).
Configure OSPF or primary/floating static routes for failover, DHCP for staff PCs, and verify end-to-end Ping to both SRV-NAS and SRV-WEB.
```

---

## Project 10: Quick CCNA Lab — 2 Routers, 2 Switches, 4 PCs (Starter)
**Level:** Beginner / Quick Test | **Devices:** 8 | **Protocols:** OSPF Area 0, Static IPs

### Prompt to Copy & Paste
```text
Build a clean CCNA starter lab:
- 2 Routers (R1 and R2) connected together via Gi0/0 (10.0.0.0/30).
- R1 connects to SW1 (192.168.1.0/24) with PC1 (192.168.1.10) and PC2 (192.168.1.11).
- R2 connects to SW2 (192.168.2.0/24) with PC3 (192.168.2.10) and PC4 (192.168.2.11).
Configure OSPF Area 0 on R1 and R2, set default gateways (192.168.1.1 and 192.168.2.1), bring all interfaces UP, and verify Ping between PC1 and PC3.
```
"""

HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  @page {{
    size: A4;
    margin: 18mm 16mm 18mm 16mm;
    @bottom-center {{
      content: "NetForge Studio — Ready-to-Build Projects Catalog   |   Page " counter(page) " of " counter(pages);
      font-family: Helvetica, Arial, sans-serif;
      font-size: 8.5pt;
      color: #64748b;
    }}
  }}
  body {{
    font-family: Helvetica, Arial, sans-serif;
    font-size: 10pt;
    line-height: 1.48;
    color: #0f172a;
  }}
  .cover {{
    background-color: #0f172a;
    color: #f8fafc;
    padding: 28px 24px;
    border-radius: 6px;
    margin-bottom: 18px;
  }}
  .cover h1 {{
    color: #38bdf8;
    font-size: 20pt;
    margin: 0 0 6px 0;
    border: none;
  }}
  .cover p {{
    color: #cbd5e1;
    font-size: 10pt;
    margin: 0;
  }}
  h1 {{
    color: #0f172a;
    font-size: 16pt;
    border-bottom: 2px solid #0284c7;
    padding-bottom: 4px;
    margin-top: 14px;
  }}
  h2 {{
    color: #0369a1;
    font-size: 13pt;
    margin-top: 18px;
    margin-bottom: 4px;
    border-left: 4px solid #0284c7;
    padding-left: 8px;
    page-break-after: avoid;
  }}
  h3 {{
    color: #334155;
    font-size: 10pt;
    margin-top: 8px;
    margin-bottom: 4px;
    text-transform: uppercase;
    letter-spacing: 0.4px;
    page-break-after: avoid;
  }}
  p, li {{
    margin-top: 3px;
    margin-bottom: 5px;
  }}
  hr {{
    border: none;
    border-top: 1px solid #cbd5e1;
    margin: 14px 0;
  }}
  pre {{
    background-color: #f1f5f9;
    border: 1px solid #cbd5e1;
    border-left: 4px solid #0ea5e9;
    padding: 10px 12px;
    font-family: "Courier New", Courier, monospace;
    font-size: 8.6pt;
    line-height: 1.4;
    white-space: pre-wrap;
    word-wrap: break-word;
    color: #0f172a;
    page-break-inside: avoid;
  }}
  code {{
    font-family: "Courier New", Courier, monospace;
    font-size: 8.8pt;
    background-color: #f1f5f9;
    padding: 1px 3px;
  }}
</style>
</head>
<body>
  <div class="cover">
    <h1>NetForge Studio — Ready Projects Catalog</h1>
    <p>10 Copy-and-Paste Cisco Network Architecture Prompts for Instant Topology Generation, .pkt Export &amp; GNS3 Live Sync</p>
  </div>
  {body}
</body>
</html>
"""


def main():
    body_html = markdown.markdown(PROJECTS_MD, extensions=["fenced_code", "tables"])
    full_html = HTML_TEMPLATE.format(body=body_html)
    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PDF, "wb") as f:
        status = pisa.CreatePDF(full_html, dest=f, encoding="utf-8")
    if status.err:
        raise RuntimeError(f"PDF generation failed with {status.err} errors")
    reader = PdfReader(str(OUT_PDF))
    total_chars = sum(len(p.extract_text() or "") for p in reader.pages)
    print(f"Generated {OUT_PDF} | Size: {OUT_PDF.stat().st_size} bytes | Pages: {len(reader.pages)} | Chars: {total_chars}")


if __name__ == "__main__":
    main()
