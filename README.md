# Printer Health Tool

Python desktop suite for monitoring network and local Windows printers, with modular discovery, SNMP collection and diagnostics.

## Components

| File | Purpose |
| --- | --- |
| `main.py` | Desktop management interface and workflow |
| `autodiscovery.py` / `autodiscovery_gui.py` | Device discovery and its GUI |
| `oid_registry.py` | Vendor OID profiles and detection |
| `snmp_engine.py` | SNMP collection engine |
| `windows_agents.py` | Windows local printer integration |
| `dashboard_template.html` | HTML dashboard |
| `tests/` | Test code |

## Development

Review `requirements.txt` and `config.yaml` before use. Install dependencies in a virtual environment and run `main.py` on a suitable Windows test workstation. Use only authorised hosts and credentials. Verify compatibility with your devices and installed Windows components before production deployment.
