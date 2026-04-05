#!/usr/bin/env python
"""Test script for P2P tracker functionality"""

import socket
import json
import time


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


def test_tracker():
    """Test P2P tracker endpoints"""
    
    host = "127.0.0.1"
    port = 9000
    
    print("\n" + "=" * 70)
    print("P2P TRACKER TEST - Testing Peer Registration & Discovery")
    print("=" * 70)
    
    # Test 1: Get initial status
    print("\n[TEST 1] Get tracker status")
    print("-" * 70)
    response = send_request(host, port, "GET", "/status")
    print("Response:", json.dumps(response, indent=2))
    initial_count = response.get('active_peers', 0)
    
    # Test 2: Register first peer
    print("\n[TEST 2] Register Peer 1 (127.0.0.1:9001)")
    print("-" * 70)
    request_body = json.dumps({
        "ip": "127.0.0.1",
        "port": 9001
    })
    response = send_request(host, port, "POST", "/register", request_body)
    print("Response:", json.dumps(response, indent=2))
    peer1_id = response.get('peer_id')
    
    # Test 3: Register second peer
    print("\n[TEST 3] Register Peer 2 (127.0.0.1:9002)")
    print("-" * 70)
    request_body = json.dumps({
        "ip": "127.0.0.1",
        "port": 9002
    })
    response = send_request(host, port, "POST", "/register", request_body)
    print("Response:", json.dumps(response, indent=2))
    peer2_id = response.get('peer_id')
    
    # Test 4: Discover peers
    print("\n[TEST 4] Discover active peers")
    print("-" * 70)
    response = send_request(host, port, "GET", "/discover")
    print("Response:", json.dumps(response, indent=2))
    peers = response.get('peers', [])
    print("[INFO] Found {} active peers".format(response.get('count', 0)))
    
    # Test 5: Get status (should show 2 active peers)
    print("\n[TEST 5] Get tracker status after registration")
    print("-" * 70)
    response = send_request(host, port, "GET", "/status")
    print("Response:", json.dumps(response, indent=2))
    
    # Test 6: Request connection from peer 1 to peer 2
    print("\n[TEST 6] Request connection: Peer 1 -> Peer 2")
    print("-" * 70)
    if peer1_id and peer2_id:
        request_body = json.dumps({
            "source_peer_id": peer1_id,
            "target_peer_id": peer2_id
        })
        response = send_request(host, port, "POST", "/connect", request_body)
        print("Response:", json.dumps(response, indent=2))
        
        if response.get('status') == 'ready':
            target = response.get('target', {})
            print("[SUCCESS] Connection ready:")
            print("  - Target IP:   {}".format(target.get('ip')))
            print("  - Target Port: {}".format(target.get('port')))
    
    # Test 7: Request connection to non-existent peer
    print("\n[TEST 7] Request connection to non-existent peer")
    print("-" * 70)
    request_body = json.dumps({
        "source_peer_id": peer1_id,
        "target_peer_id": "127.0.0.1:9999"
    })
    response = send_request(host, port, "POST", "/connect", request_body)
    print("Response:", json.dumps(response, indent=2))
    
    # Test 8: Wait and check for keepalive (inactive peers after 30s)
    print("\n[TEST 8] Testing keepalive (waiting 35 seconds...)")
    print("-" * 70)
    print("[INFO] Peers will be marked inactive after 30 seconds of no refresh")
    print("[INFO] Waiting 35 seconds for keepalive to remove peers...")
    for i in range(35, 0, -5):
        print("[INFO] {} seconds remaining...".format(i))
        time.sleep(5)
    
    # Check status after timeout
    print("\n[TEST 9] Check status after keepalive timeout")
    print("-" * 70)
    response = send_request(host, port, "GET", "/status")
    print("Response:", json.dumps(response, indent=2))
    print("[INFO] Active peers after timeout: {}".format(response.get('active_peers', 0)))
    
    print("\n" + "=" * 70)
    print("P2P TRACKER TEST COMPLETE")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    try:
        test_tracker()
    except Exception as e:
        print("[ERROR] Test failed: {}".format(e))
        import traceback
        traceback.print_exc()
