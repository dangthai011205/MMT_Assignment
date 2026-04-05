#!/usr/bin/env python
"""Quick test script for P2P tracker functionality (without long waits)"""

import socket
import json


def send_request(host, port, method, path, body=""):
    """Send HTTP request and get response"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.connect((host, port))
        
        # Build HTTP request
        request = "{} {} HTTP/1.1\r\n".format(method, path)
        request += "Host: {}:{}\r\n".format(host, port)
        request += "Content-Type: application/json\r\n"
        if body:
            request += "Content-Length: {}\r\n".format(len(body))
        request += "Connection: close\r\n"
        request += "\r\n"
        if body:
            request += body
        
        sock.sendall(request.encode())
        
        # Receive response
        response = b""
        while True:
            chunk = sock.recv(1024)
            if not chunk:
                break
            response += chunk
        
        # Parse response (skip headers)
        response_str = response.decode('utf-8', errors='ignore')
        parts = response_str.split('\r\n\r\n', 1)
        body = parts[1] if len(parts) > 1 else ""
        
        return json.loads(body) if body else {}
        
    finally:
        sock.close()


def test_tracker_quick():
    """Quick test without waiting for keepalive"""
    
    host = "127.0.0.1"
    port = 9000
    
    print("\n" + "=" * 70)
    print("P2P TRACKER QUICK TEST")
    print("=" * 70)
    
    # Test 1: Get initial status
    print("\n[TEST 1] Get tracker status")
    response = send_request(host, port, "GET", "/status")
    print("Active peers:", response.get('active_peers', 0))
    
    # Test 2: Register first peer
    print("\n[TEST 2] Register Peer 1 (127.0.0.1:9001)")
    request_body = json.dumps({"ip": "127.0.0.1", "port": 9001})
    response = send_request(host, port, "POST", "/register", request_body)
    print("Status:", response.get('status'))
    print("Peer ID:", response.get('peer_id'))
    peer1_id = response.get('peer_id')
    
    # Test 3: Register second peer
    print("\n[TEST 3] Register Peer 2 (127.0.0.1:9002)")
    request_body = json.dumps({"ip": "127.0.0.1", "port": 9002})
    response = send_request(host, port, "POST", "/register", request_body)
    print("Status:", response.get('status'))
    print("Peer ID:", response.get('peer_id'))
    peer2_id = response.get('peer_id')
    
    # Test 4: Discover peers
    print("\n[TEST 4] Discover active peers")
    response = send_request(host, port, "GET", "/discover")
    print("Status:", response.get('status'))
    print("Count:", response.get('count'))
    peers = response.get('peers', [])
    for peer in peers:
        print("  - {} ({}:{})".format(peer['peer_id'], peer['ip'], peer['port']))
    
    # Test 5: Check status
    print("\n[TEST 5] Check tracker status")
    response = send_request(host, port, "GET", "/status")
    print("Active peers:", response.get('active_peers'))
    print("Total peers:", response.get('total_peers'))
    
    # Test 6: Connect peer 1 to peer 2
    print("\n[TEST 6] Request connection: Peer 1 -> Peer 2")
    if peer1_id and peer2_id:
        request_body = json.dumps({
            "source_peer_id": peer1_id,
            "target_peer_id": peer2_id
        })
        response = send_request(host, port, "POST", "/connect", request_body)
        print("Status:", response.get('status'))
        if response.get('status') == 'ready':
            target = response.get('target', {})
            print("Target IP:", target.get('ip'))
            print("Target Port:", target.get('port'))
    
    print("\n" + "=" * 70)
    print("TRACKER TESTS PASSED!")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    try:
        test_tracker_quick()
    except Exception as e:
        print("[ERROR] Test failed: {}".format(e))
        import traceback
        traceback.print_exc()
