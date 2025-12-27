import requests
from typing import List, Dict, Optional

from constants import CLOUDFLARE_DNS_RECORD_BASE_URL, EDIT_TOKEN, READ_TOKEN

class CloudflareProxyError(Exception):
    """Custom exception for Cloudflare proxy operations"""
    pass

def update_dns_record_proxy(
    record_id: str,
    name: str,
    record_type: str,
    content: str,
    ttl: int,
    proxied: bool
) -> bool:
    """
    Update a DNS record's proxy status

    Args:
        record_id: DNS record ID
        name: Domain name
        record_type: Record type (A, AAAA, etc.)
        content: IP address
        ttl: Time to live
        proxied: Whether to enable proxy

    Returns:
        True if successful

    Raises:
        CloudflareProxyError: If update fails
    """
    url = f"{CLOUDFLARE_DNS_RECORD_BASE_URL}/{record_id}"

    headers = {
        "Authorization": f"Bearer {EDIT_TOKEN}",
        "Content-Type": "application/json",
    }

    payload = {
        "name": name,
        "type": record_type,
        "ttl": ttl,
        "content": content,
        "proxied": proxied
    }

    try:
        response = requests.put(url, headers=headers, json=payload, timeout=10)
        response.raise_for_status()
        data = response.json()

        if not data.get('success'):
            errors = data.get('errors', 'Unknown error')
            raise CloudflareProxyError(f"Failed to update {name}: {errors}")

        return True

    except requests.RequestException as e:
        raise CloudflareProxyError(f"Failed to update {name}: {e}")

def get_dns_record_by_id(dns_id: str) -> Optional[Dict]:
    """
    Fetch a specific DNS record by ID

    Args:
        dns_id: The DNS record ID

    Returns:
        DNS record dictionary or None if not found

    Raises:
        CloudflareProxyError: If API request fails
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
            errors = data.get('errors', 'Unknown error')
            raise CloudflareProxyError(f"Cloudflare API error: {errors}")

    except requests.RequestException as e:
        raise CloudflareProxyError(f"Failed to fetch DNS record {dns_id}: {e}")
    

def set_proxy_for_dns_ids(dns_ids: List[str], enable: bool) -> Dict[str, any]:
    """
    Enable or disable proxy for a list of DNS record IDs

    Args:
        dns_ids: List of DNS record IDs
        enable: True to enable proxy, False to disable

    Returns:
        Dictionary with results:
        {
            'updated': int,
            'already_set': int,
            'failed': int,
            'errors': List[str],
            'details': List[Dict]
        }
    """
    result = {
        'updated': 0,
        'already_set': 0,
        'failed': 0,
        'errors': [],
        'details': []
    }

    for dns_id in dns_ids:
        try:
            # Fetch current record
            record = get_dns_record_by_id(dns_id)

            if not record:
                result['failed'] += 1
                error_msg = f"DNS record {dns_id} not found"
                result['errors'].append(error_msg)
                result['details'].append({
                    'dns_id': dns_id,
                    'status': 'not_found',
                    'error': error_msg
                })
                continue

            name = record.get('name', 'unknown')
            content = record.get('content', 'unknown')
            proxied = record.get('proxied', False)

            # Check if already in desired state
            if proxied == enable:
                result['already_set'] += 1
                result['details'].append({
                    'dns_id': dns_id,
                    'name': name,
                    'content': content,
                    'status': 'already_set',
                    'proxied': proxied
                })
                continue

            # Update proxy status
            update_dns_record_proxy(
                record_id=record.get('id'),
                name=name,
                record_type=record.get('type'),
                content=content,
                ttl=record.get('ttl', 1),
                proxied=enable
            )

            result['updated'] += 1
            result['details'].append({
                'dns_id': dns_id,
                'name': name,
                'content': content,
                'status': 'updated',
                'proxied': enable
            })

        except CloudflareProxyError as e:
            result['failed'] += 1
            error_msg = str(e)
            result['errors'].append(error_msg)
            result['details'].append({
                'dns_id': dns_id,
                'status': 'failed',
                'error': error_msg
            })

    return result