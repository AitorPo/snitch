#!/usr/bin/env python3
"""
Enable/Disable Cloudflare Proxy CLI
Command-line interface for managing Cloudflare proxy status
"""

import argparse
import sys

from cloudflare_proxy import set_proxy_for_dns_ids
from constants import DNS_RECORD_IDS


def main():
    """Main execution logic"""
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description='Enable or disable Cloudflare proxy for specific DNS records',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Disable proxy for configured DNS records
  %(prog)s disable

  # Enable proxy for configured DNS records
  %(prog)s enable
        """
    )

    parser.add_argument(
        'action',
        choices=['enable', 'disable'],
        help='Action to perform: enable or disable proxy'
    )

    args = parser.parse_args()

    # Determine desired proxy state
    enable_proxy = (args.action == 'enable')
    action_word = "Enable" if enable_proxy else "Disable"

    print(f"=== {action_word} Cloudflare Proxy for Specific DNS Records ===\n")

    dns_ids = list(DNS_RECORD_IDS.values())
    print(f"Target: {len(dns_ids)} DNS record(s)")
    print(f"Action: {action_word} proxy\n")

    # Execute the operation
    result = set_proxy_for_dns_ids(dns_ids, enable=enable_proxy)

    # Display details
    print("Results:")
    for detail in result['details']:
        status_symbol = {
            'updated': '✓',
            'already_set': '-',
            'failed': '✗',
            'not_found': '?'
        }.get(detail['status'], '?')

        name = detail.get('name', detail.get('dns_id', 'unknown'))
        status_msg = detail['status'].replace('_', ' ').upper()

        if detail['status'] == 'updated':
            print(f"  {status_symbol} {name}: {status_msg} (proxied={detail['proxied']})")
        elif detail['status'] == 'already_set':
            state = "enabled" if detail['proxied'] else "disabled"
            print(f"  {status_symbol} {name}: Already {state}")
        elif detail['status'] == 'failed':
            print(f"  {status_symbol} {name}: FAILED - {detail.get('error', 'Unknown error')}")
        else:
            print(f"  {status_symbol} {name}: {status_msg}")

    # Summary
    print("\n=== Summary ===")
    print(f"Records updated: {result['updated']}")
    print(f"Already set: {result['already_set']}")
    print(f"Failed: {result['failed']}")

    if result['errors']:
        print("\nErrors:")
        for error in result['errors']:
            print(f"  - {error}")

    # Exit with appropriate code
    if result['failed'] > 0:
        sys.exit(1)
    else:
        print(f"\nProxy {args.action}d successfully!")
        sys.exit(0)


if __name__ == '__main__':
    main()
