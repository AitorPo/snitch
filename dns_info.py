#!/usr/bin/env python3
"""
Cloudflare DNS Info
Fetches and displays DNS record information from Cloudflare API
"""

import sys
import json
from typing import List, Dict, Optional
import requests
from constants import READ_TOKEN, CLOUDFLARE_DNS_RECORD_BASE_URL


def get_all_dns_records(record_type: Optional[str] = None, name: Optional[str] = None) -> List[Dict]:
    """
    Fetch all DNS records from Cloudflare

    Args:
        record_type: Filter by record type (A, AAAA, CNAME, etc.)
        name: Filter by record name (domain)

    Returns:
        List of DNS record dictionaries
    """
    headers = {
        "Authorization": f"Bearer {READ_TOKEN}",
        "Content-Type": "application/json",
    }

    params = {}
    if record_type:
        params['type'] = record_type
    if name:
        params['name'] = name

    try:
        response = requests.get(
            CLOUDFLARE_DNS_RECORD_BASE_URL,
            headers=headers,
            params=params,
            timeout=10
        )
        response.raise_for_status()
        data = response.json()

        if data.get('success'):
            return data.get('result', [])
        else:
            print(f"Error: {data.get('errors', 'Unknown error')}", file=sys.stderr)
            return []

    except requests.RequestException as e:
        print(f"Error fetching DNS records: {e}", file=sys.stderr)
        return []


def get_dns_record_by_id(dns_id: str) -> Optional[Dict]:
    """
    Fetch a specific DNS record by ID

    Args:
        dns_id: The DNS record ID

    Returns:
        DNS record dictionary or None
    """
    headers = {
        "Authorization": f"Bearer {READ_TOKEN}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.get(
            f"{CLOUDFLARE_DNS_RECORD_BASE_URL}/{dns_id}",
            headers=headers,
            timeout=10
        )
        response.raise_for_status()
        data = response.json()

        if data.get('success'):
            return data.get('result')
        else:
            print(f"Error: {data.get('errors', 'Unknown error')}", file=sys.stderr)
            return None

    except requests.RequestException as e:
        print(f"Error fetching DNS record: {e}", file=sys.stderr)
        return None


def format_record(record: Dict) -> str:
    """Format a DNS record for display"""
    proxied_status = "PROXIED" if record.get('proxied') else "DIRECT"
    return (
        f"Name: {record.get('name')}\n"
        f"  Type: {record.get('type')}\n"
        f"  Content: {record.get('content')}\n"
        f"  Proxied: {proxied_status}\n"
        f"  TTL: {record.get('ttl')}\n"
        f"  ID: {record.get('id')}\n"
    )


def main():
    """Main execution"""
    import argparse

    parser = argparse.ArgumentParser(
        description='Fetch DNS information from Cloudflare API',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Get all DNS records
  %(prog)s

  # Get only A records
  %(prog)s --type A

  # Get records for specific domain
  %(prog)s --name <YOUR_DOMAIN>

  # Get specific record by ID
  %(prog)s --id <DNS_RECORD_ID>

  # Output as JSON
  %(prog)s --json
        """
    )

    parser.add_argument(
        '--type',
        help='Filter by record type (A, AAAA, CNAME, MX, TXT, etc.)'
    )
    parser.add_argument(
        '--name',
        help='Filter by domain name'
    )
    parser.add_argument(
        '--id',
        help='Get specific record by ID'
    )
    parser.add_argument(
        '--json',
        action='store_true',
        help='Output as JSON'
    )

    args = parser.parse_args()

    # Fetch records
    if args.id:
        # Fetch specific record by ID
        record = get_dns_record_by_id(args.id)
        if record:
            if args.json:
                print(json.dumps(record, indent=2))
            else:
                print("=== DNS Record ===")
                print(format_record(record))
        else:
            sys.exit(1)
    else:
        # Fetch all records (with optional filters)
        records = get_all_dns_records(record_type=args.type, name=args.name)

        if not records:
            print("No DNS records found.")
            sys.exit(0)

        if args.json:
            print(json.dumps(records, indent=2))
        else:
            print(f"=== Found {len(records)} DNS Record(s) ===\n")
            for i, record in enumerate(records, 1):
                print(f"[{i}] {format_record(record)}")


if __name__ == '__main__':
    main()
