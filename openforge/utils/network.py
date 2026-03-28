"""
UDP networking utilities for device discovery and communication.
"""

import socket
import json
from typing import List, Tuple, Optional


def udp_broadcast(
    message: dict | str,
    port: int,
    timeout: float = 3.0,
    max_responses: int = 50,
) -> List[Tuple[dict, str]]:
    """Send a UDP broadcast and collect responses.
    
    Args:
        message: JSON-serializable message or raw string
        port: UDP port to broadcast on
        timeout: Seconds to wait for responses
        max_responses: Maximum number of responses to collect
        
    Returns:
        List of (response_dict, ip_address) tuples
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(timeout)
    
    if isinstance(message, dict):
        data = json.dumps(message).encode("utf-8")
    else:
        data = message.encode("utf-8")
    
    sock.sendto(data, ("255.255.255.255", port))
    
    responses = []
    try:
        while len(responses) < max_responses:
            raw, addr = sock.recvfrom(2048)
            try:
                parsed = json.loads(raw.decode("utf-8"))
                responses.append((parsed, addr[0]))
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass
    except socket.timeout:
        pass
    finally:
        sock.close()
    
    return responses


def udp_send(
    ip: str,
    port: int,
    message: dict | str,
    timeout: float = 2.0,
) -> Optional[dict]:
    """Send a UDP message to a specific IP and wait for a response.
    
    Args:
        ip: Target IP address
        port: Target UDP port
        message: JSON-serializable message or raw string
        timeout: Seconds to wait for response
        
    Returns:
        Parsed JSON response dict, or None if no response
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(timeout)
    
    if isinstance(message, dict):
        data = json.dumps(message).encode("utf-8")
    else:
        data = message.encode("utf-8")
    
    try:
        sock.sendto(data, (ip, port))
        raw, _ = sock.recvfrom(2048)
        return json.loads(raw.decode("utf-8"))
    except (socket.timeout, json.JSONDecodeError):
        return None
    finally:
        sock.close()
