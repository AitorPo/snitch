# Cloudflare Proxy Management Scripts

Utilities for inspecting Cloudflare DNS records and toggling the proxy flag for one or more domains. The multi-server manager can automatically switch Cloudflare on/off based on blocking data from `https://hayahora.futbol/estado/data.json`.

## Requirements
- Python 3.9+ with `requests` installed (`pip install requests`)
- Cloudflare Zone ID plus API tokens:
  - `READ_TOKEN` with DNS read scope
  - `EDIT_TOKEN` with DNS edit scope
- DNS record IDs for the domains you want to manage

## Configuration
1) Open `constants.py` and replace the placeholders:
   - `ZONE_ID`: Cloudflare zone ID for the domain
   - `READ_TOKEN` and `EDIT_TOKEN`: API tokens (keep them out of version control)
   - `SERVERS`: list of tuples `(domain, dns_record_id, origin_ip)` for multi-server management
   - `DNS_RECORD_IDS`: mapping `{domain: dns_record_id}` for the enable/disable CLI
2) To discover DNS record IDs you can run `python3 dns_info.py --name example.com --type A --json`.

## Scripts
- `dns_info.py`: List DNS records or fetch a specific record.
  - Examples: `python3 dns_info.py --type A`, `python3 dns_info.py --id <DNS_ID>`, append `--json` for JSON output.
- `disable_proxy_for_tracked_ips.py`: Enable or disable the proxy flag for the records in `DNS_RECORD_IDS`.
  - Usage: `python3 disable_proxy_for_tracked_ips.py disable` or `python3 disable_proxy_for_tracked_ips.py enable`.
- `cloudflare_proxy_manager_multi.py`: One-shot manager for all entries in `SERVERS`.
  - Resolves current DNS A records, tracks Cloudflare IPs in `.cloudflare_ip_tracking_multi`, checks each IP against `hayahora.futbol`, and enables the proxy if none are blocked (disables it if any are blocked). Run with `python3 cloudflare_proxy_manager_multi.py`.
- `cloudflare_proxy.py`: Helper library used by the CLI; typically not invoked directly.

## Automating with systemd (optional)
1) Edit `cloudflare_proxy_manager_multi.service` and `cloudflare_proxy_manager_multi.timer` so `ExecStart` and `WorkingDirectory` point to this repository and your Python interpreter.
2) Copy both files to `/etc/systemd/system/`, then run:
   - `sudo systemctl daemon-reload`
   - `sudo systemctl enable --now cloudflare_proxy_manager_multi.timer`
3) Check status/logs with `systemctl status cloudflare_proxy_manager_multi.service` and `journalctl -u cloudflare_proxy_manager_multi.service`.

## Notes
- The IP tracking file `.cloudflare_ip_tracking_multi` lives beside the scripts; delete it if you want to reset tracked Cloudflare IPs.
- If the blocking API returns only unknown states, the multi-server script leaves the current proxy settings unchanged.
- Keep your tokens out of source control and rotate them if committed accidentally.
