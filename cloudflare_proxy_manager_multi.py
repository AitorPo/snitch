#!/usr/bin/env python3
"""
Cloudflare Proxy Manager - Multi-Server Version
Manages Cloudflare proxy status for multiple domains based on IP blocking information from hayahora.futbol
Designed to run as a one-shot script via systemd timer (cron-like behavior)
"""

import os
import socket
import sys
import time
from typing import List, Dict
import requests

from constants import CLOUDFLARE_DNS_RECORD_BASE_URL, EDIT_TOKEN, SERVERS


# File to store the Cloudflare IPs we're tracking
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CLOUDFLARE_IP_FILE = os.path.join(SCRIPT_DIR, '.cloudflare_ip_tracking_multi')


def save_cloudflare_ips(ips: List[str]):
    """Save the Cloudflare IPs we're tracking to a file"""
    try:
        with open(CLOUDFLARE_IP_FILE, 'w') as f:
            f.write('\n'.join(ips))
        print(f"Stored Cloudflare IPs: {', '.join(ips)}")
    except IOError as e:
        print(f"Warning: Could not save Cloudflare IPs: {e}", file=sys.stderr)


def load_cloudflare_ips() -> List[str]:
    """Load the stored Cloudflare IPs from file"""
    try:
        if os.path.exists(CLOUDFLARE_IP_FILE):
            with open(CLOUDFLARE_IP_FILE, 'r') as f:
                ips = [line.strip() for line in f.readlines() if line.strip()]
                if ips:
                    return ips
    except IOError as e:
        print(f"Warning: Could not load Cloudflare IPs: {e}", file=sys.stderr)
    return []


def get_dns_ips(server_name: str) -> List[str]:
    """Resolve A records for a specific server using only the standard library."""
    ips_set = set()
    try:
        info = socket.getaddrinfo(server_name, None)
        for result in info:
            ip = result[4][0]
            ips_set.add(ip)
    except socket.gaierror as e:
        print(f"Error resolving {server_name}: {e}", file=sys.stderr)
        return []
    return list(ips_set)


def check_ips_blocking_status(ips: List[str]) -> Dict[str, bool]:
    """
    Check blocking status for multiple IPs according to hayahora.futbol
    Returns dict mapping IP -> blocking status (True/False/None)
    """
    result = {}

    try:
        response = requests.get('https://hayahora.futbol/estado/data.json', timeout=10)
        response.raise_for_status()
        data = response.json()

        # Check each IP
        for ip in ips:
            found = False
            for item in data['data']:
                if item['ip'] == ip:
                    found = True
                    if 'stateChanges' in item and len(item['stateChanges']) > 0:
                        is_blocked = item['stateChanges'][-1]['state']
                        result[ip] = is_blocked
                    else:
                        result[ip] = None
                    break

            if not found:
                print(f"IP {ip} not found in hayahora.futbol data", file=sys.stderr)
                result[ip] = None

        return result

    except requests.RequestException as e:
        print(f"Error checking blocking status: {e}", file=sys.stderr)
        # Return None for all IPs on error
        return {ip: None for ip in ips}


def update_cloudflare_proxy(dns_id: str, server_name: str, server_ip: str, proxied: bool) -> bool:
    """
    Update Cloudflare DNS record proxy status for a specific server
    Returns True if update was successful, False otherwise
    """
    url = f"{CLOUDFLARE_DNS_RECORD_BASE_URL}/{dns_id}"

    headers = {
        "Authorization": f"Bearer {EDIT_TOKEN}",
        "Content-Type": "application/json",
    }

    payload = {
        "name": server_name,
        "type": "A",
        "ttl": 1,
        "content": server_ip,
        "proxied": proxied
    }

    try:
        response = requests.put(url, headers=headers, json=payload, timeout=10)
        response.raise_for_status()
        print(f"  {server_name}: DNS updated (proxied={proxied})")
        return True
    except requests.RequestException as e:
        print(f"  {server_name}: Error updating DNS: {e}", file=sys.stderr)
        return False


def main():
    """Main execution logic for managing multiple servers"""
    print("=== Cloudflare Proxy Manager (Multi-Server) ===")
    print(f"Managing {len(SERVERS)} server(s)")

    # Step 1: Load stored Cloudflare IPs (if any)
    stored_cloudflare_ips = load_cloudflare_ips()
    if stored_cloudflare_ips:
        print(f"Tracking Cloudflare IPs: {', '.join(stored_cloudflare_ips)}")

    # Step 2: Get current DNS IPs for all servers to determine current state
    print("\nResolving current DNS IPs for all servers...")
    server_states = {}  # {server_name: {'ips': [...], 'using_cloudflare': bool, 'dns_id': str, 'server_ip': str}}
    all_current_cloudflare_ips = set()

    for server_name, dns_id, server_ip in SERVERS:
        print(f"  {server_name}...", end=" ")
        current_ips = get_dns_ips(server_name)

        if not current_ips:
            print("FAILED to resolve", file=sys.stderr)
            continue

        is_using_cloudflare = server_ip not in current_ips
        server_states[server_name] = {
            'ips': current_ips,
            'using_cloudflare': is_using_cloudflare,
            'dns_id': dns_id,
            'server_ip': server_ip
        }

        print(f"{'Cloudflare proxy' if is_using_cloudflare else 'Direct IP'} ({', '.join(current_ips)})")

        # Collect Cloudflare IPs
        if is_using_cloudflare:
            cloudflare_ips = [ip for ip in current_ips if ip != server_ip]
            all_current_cloudflare_ips.update(cloudflare_ips)

    if not server_states:
        print("\nFailed to resolve any server IPs. Exiting.", file=sys.stderr)
        sys.exit(1)

    # Step 3: Determine which IPs to check based on proxy state
    # Check if ANY server is using Cloudflare proxy
    any_using_proxy = any(state['using_cloudflare'] for state in server_states.values())

    if any_using_proxy:
        # Proxy is enabled: Update stored IPs with current Cloudflare IPs
        if all_current_cloudflare_ips:
            current_cf_ips_list = sorted(list(all_current_cloudflare_ips))
            if set(current_cf_ips_list) != set(stored_cloudflare_ips):
                save_cloudflare_ips(current_cf_ips_list)
                stored_cloudflare_ips = current_cf_ips_list
            else:
                print("Stored IPs match current Cloudflare IPs")
        else:
            print("Warning: Proxy appears enabled but no Cloudflare IPs found", file=sys.stderr)
    else:
        # Proxy is disabled (direct connection): Keep checking stored IPs, don't overwrite
        if not stored_cloudflare_ips:
            print("\nNo Cloudflare IPs to track. All proxies remain disabled.")
            sys.exit(0)
        print(f"Proxy disabled - continuing to monitor stored IPs: {', '.join(stored_cloudflare_ips)}")

    # Step 4: Check if our stored Cloudflare IPs are blocked
    print(f"\nChecking blocking status for {len(stored_cloudflare_ips)} IP(s) on hayahora.futbol...")
    blocking_status = check_ips_blocking_status(stored_cloudflare_ips)

    # Display status for each IP
    for ip, is_blocked in blocking_status.items():
        if is_blocked is None:
            print(f"  {ip}: UNKNOWN")
        elif is_blocked:
            print(f"  {ip}: BLOCKED")
        else:
            print(f"  {ip}: NOT BLOCKED")

    # Check if we have any valid status
    if all(status is None for status in blocking_status.values()):
        print("\nCould not determine blocking status for any IP. Keeping current state.", file=sys.stderr)
        sys.exit(1)

    # Step 5: Determine desired proxy setting
    # Enable proxy if ALL tracked IPs are either NOT blocked or have unknown status
    # Disable proxy if ANY IP is blocked
    any_blocked = any(status is True for status in blocking_status.values())
    all_unknown = all(status is None for status in blocking_status.values())

    if any_blocked:
        should_enable_proxy = False
        print("\nDecision: DISABLE Cloudflare proxy for ALL servers (at least one IP is blocked)")
    elif all_unknown:
        # Keep current state if all unknown
        print("\nAll IPs have unknown status. Keeping current state for all servers.")
        sys.exit(0)
    else:
        should_enable_proxy = True
        print("\nDecision: ENABLE Cloudflare proxy for ALL servers (no IPs are blocked)")

    # Step 6: Update Cloudflare DNS for all servers if state needs to change
    servers_needing_update = [
        (server_name, state['dns_id'], state['server_ip'])
        for server_name, state in server_states.items()
        if state['using_cloudflare'] != should_enable_proxy
    ]

    if not servers_needing_update:
        print(f"\nNo changes needed - all servers already have proxy {'enabled' if should_enable_proxy else 'disabled'}")
        sys.exit(0)

    print(f"\nUpdating DNS records for {len(servers_needing_update)} server(s): proxied={should_enable_proxy}")
    all_success = True

    for server_name, dns_id, server_ip in servers_needing_update:
        success = update_cloudflare_proxy(dns_id, server_name, server_ip, should_enable_proxy)
        if not success:
            all_success = False

    if all_success:
        # If we just enabled the proxy, wait for DNS propagation and update stored IPs
        if should_enable_proxy:
            print("\nWaiting for DNS propagation (10 seconds)...")
            time.sleep(10)

            print("Fetching new Cloudflare IPs after enabling proxy...")
            new_cloudflare_ips = set()

            for server_name, dns_id, server_ip in SERVERS:
                new_ips = get_dns_ips(server_name)
                if new_ips:
                    cloudflare_ips = [ip for ip in new_ips if ip != server_ip]
                    new_cloudflare_ips.update(cloudflare_ips)

            if new_cloudflare_ips:
                new_cf_ips_list = sorted(list(new_cloudflare_ips))
                save_cloudflare_ips(new_cf_ips_list)
                print("Updated tracked IPs with fresh Cloudflare IPs")
            else:
                print("Warning: No Cloudflare IPs found after enabling proxy", file=sys.stderr)

        print("\nProxy management completed successfully")
        sys.exit(0)
    else:
        print("\nProxy management failed for some servers", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
