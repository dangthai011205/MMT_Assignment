# P2P Centralized Tracker System - Implementation Summary

**Assignment:** CO3094 Computer Networks - P2P System Implementation  
**Date:** April 5, 2026  
**Status:** ✅ Phase 1-2 Complete (Client-Server Paradigm)

---

## 📋 Executive Summary

This document summarizes the implementation of a **P2P centralized tracker system** using the client-server paradigm. The system allows multiple peers to:
1. Register with a central tracker
2. Discover other active peers
3. Establish direct peer-to-peer connections
4. Maintain keepalive status with the tracker

**All 4 core requirements** from the PDF assignment have been implemented and tested.

---

## 🎯 Assignment Requirements (Client-Server Paradigm)

According to the PDF, the P2P system must support:

| # | Requirement | Status | Details |
|---|---|---|---|
| **1** | **Peer Registration** | ✅ Complete | Peers send `POST /register` to tracker with their `ip:port` |
| **2** | **Tracker Updates (Keepalive)** | ✅ Complete | Background thread refreshes peer status every 10 seconds |
| **3** | **Peer Discovery** | ✅ Complete | Peers query `GET /discover` to find all active peers |
| **4** | **Connection Setup** | ✅ Complete | Tracker facilitates connections via `POST /connect` |

---

## 🏗️ Architecture Overview

### System Components

```
┌──────────────────────────────────────────────────────┐
│                   TRACKER SERVER                     │
│                   (127.0.0.1:9000)                   │
│  ┌──────────────────────────────────────────────┐   │
│  │  PeerRegistry (Thread-Safe Dict)             │   │
│  │  - register_peer(peer_id)                    │   │
│  │  - get_active_peers()                        │   │
│  │  - refresh_peer(peer_id)                     │   │
│  │  - cleanup_inactive_peers()                  │   │
│  └──────────────────────────────────────────────┘   │
│  ┌──────────────────────────────────────────────┐   │
│  │ REST API Endpoints (trackerapp.py)           │   │
│  │ - POST /register     (peer registration)    │   │
│  │ - GET /discover      (list active peers)    │   │
│  │ - POST /connect      (connection facilitation) │  │
│  │ - GET /status        (tracker status)       │   │
│  └──────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────┘
          △                △                 △
          │                │                 │
     [HTTP Requests]  [HTTP Requests]   [HTTP Requests]
          │                │                 │
    ┌─────┴────┐      ┌────┴────┐      ┌────┴────┐
    │  PEER 1  │      │  PEER 2  │      │  PEER 3  │
    │ 127.0.0.1:9001│      │9002  │      │9003  │
    │          │      │         │      │         │
    │ Client:  │      │ Client: │      │ Client: │
    │-register │      │-register│      │-register│
    │-discover │      │-discover│      │-discover│
    │-connect  │      │-connect │      │-connect │
    │          │      │         │      │         │
    │ Server:  │      │ Server: │      │ Server: │
    │-listen   │      │-listen  │      │-listen  │
    │-accept   │      │-accept  │      │-accept  │
    │-peer comm│      │-peer msg│      │-peer msg│
    └──────────┘      └─────────┘      └─────────┘
         ↕ Direct P2P Connections ↕
```

---

## 📁 Implementation Details

### 1. **Tracker Core** (`daemon/tracker.py`)

**PeerRegistry Class:**
- **Thread-safe storage** using `threading.Lock` for concurrent access
- **Automatic keepalive:** Background daemon thread checks peer status every 10 seconds
- **30-second timeout:** Inactive peers automatically removed
- **Key methods:**
  - `register_peer(peer_id, ip, port, timestamp)` - Add/update peer
  - `get_active_peers()` - Return list of currently active peers
  - `refresh_peer(peer_id)` - Update last-seen timestamp
  - `cleanup_inactive_peers()` - Remove expired peers
  - `start_keepalive()` / `stop_keepalive()` - Control background worker

**Code Location:** [daemon/tracker.py](daemon/tracker.py) (268 lines)

```python
class PeerRegistry:
    def __init__(self):
        self.peers = {}  # peer_id -> {ip, port, timestamp}
        self.lock = threading.Lock()
        self.keepalive_thread = None
        self.keepalive_active = False
```

---

### 2. **Tracker REST API** (`apps/trackerapp.py`)

**4 REST Endpoints:**

#### **POST /register**
```
Request:  { "ip": "127.0.0.1", "port": 9001 }
Response: { "peer_id": "127.0.0.1:9001", "status": "registered" }
```
- Client registers itself with the tracker
- Tracker stores peer in active registry
- Returns unique peer ID

#### **GET /discover**
```
Request:  (no body)
Response: {
  "peers": [
    {"peer_id": "127.0.0.1:9001", "ip": "127.0.0.1", "port": 9001},
    {"peer_id": "127.0.0.1:9002", "ip": "127.0.0.1", "port": 9002},
    ...
  ]
}
```
- Client queries list of all active peers
- Used for peer discovery phase

#### **POST /connect**
```
Request:  { "target_peer_id": "127.0.0.1:9002" }
Response: {
  "target_ip": "127.0.0.1",
  "target_port": 9002,
  "status": "ready"
}
```
- Facilitates connection between two peers
- Returns target peer's connection info
- Enables direct P2P socket connection

#### **GET /status**
```
Response: {
  "tracker_status": "active",
  "total_peers": 3,
  "active_peers": 3,
  "timestamp": 1712353200
}
```
- Shows tracker health and peer count

**Code Location:** [apps/trackerapp.py](apps/trackerapp.py) (184 lines)

---

### 3. **Peer Client** (`daemon/peer.py`)

**Peer Class - Client Side (Registration & Discovery):**

```python
class Peer:
    def __init__(self, peer_ip, peer_port, tracker_ip, tracker_port):
        self.peer_id = f"{peer_ip}:{peer_port}"
        self.peer_ip = peer_ip
        self.peer_port = peer_port
        self.tracker_ip = tracker_ip
        self.tracker_port = tracker_port
```

**Key Methods:**

#### **register()**
- Sends `POST /register` to tracker
- Called once at startup
- Returns `True` if successful

#### **start_discovery() / stop_discovery()**
- Launches background discovery thread
- Queries tracker every 5-10 seconds (configurable)
- Updates local list of known peers
- Automatically stops on cleanup

#### **discover_peers()**
- Sends `GET /discover` to tracker
- Returns list of active peers
- Called by discovery thread periodically

#### **connect_to_peer(target_peer_id)**
- Queries tracker for target peer info via `POST /connect`
- Establishes TCP socket connection
- Returns socket object if successful

**Peer Server Side (Direct P2P Communication):**

#### **start_server() / stop_server()**
- Creates listening socket on `peer_ip:peer_port`
- Accepts incoming connections from other peers
- Spawns handler thread per connection

#### **_server_worker()**
- Background thread running server loop
- Listens for incoming peer connections
- Dispatches to `_handle_incoming_connection()`

#### **_handle_incoming_connection(client_sock, client_addr)**
- Receives messages from peer
- Sends acknowledgment response
- Supports extensible message handling

**Code Location:** [daemon/peer.py](daemon/peer.py) (300+ lines)

---

### 4. **HTTP Pipeline** (`daemon/httpadapter.py`, `daemon/backend.py`)

**HTTP Request Handling:**
- Parses incoming HTTP requests
- Routes to appropriate handler
- **Supports both sync and async handlers** (important!)
- Returns HTTP response with status, headers, body

**Multi-threading:**
- Backend spawns new thread per client connection
- Daemon threads allow graceful shutdown
- Prevents blocking on long-running handlers

**Code Locations:**
- [daemon/httpadapter.py](daemon/httpadapter.py) (165 lines)
- [daemon/backend.py](daemon/backend.py) (185 lines)

---

### 5. **Bug Fixes Applied**

| File | Line | Issue | Fix |
|---|---|---|---|
| `daemon/proxy.py` | 106 | Undefined variable `value` | Changed to `proxy_map` |
| `daemon/request.py` | 134 | Uninitialized `self.headers` | Initialize to empty dict |
| `daemon/response.py` | BASE_DIR | Empty file path | Use `os.path` for dynamic path |
| `daemon/dictionary.py` | 13 | Python 3.3+ import error | Changed `collections.MutableMapping` to `collections.abc.MutableMapping` |

---

## ✅ Testing & Validation

### Test Suite

#### **1. HTTP Pipeline Test** (`test_http.py`)
```bash
python test_http.py
```
- Tests sync handlers (POST /login, POST /echo)
- Tests async handlers (PUT /hello)
- Validates HTTP request/response cycle
- **Status:** ✅ PASS

#### **2. Tracker Tests** (`test_tracker_quick.py`, `test_tracker.py`)
```bash
python test_tracker_quick.py  # Quick 5-test suite
python test_tracker.py        # Full tracker with timeout
```
- Tests peer registration
- Tests discovery mechanism
- Tests tracker status
- Tests peer timeout/cleanup
- **Status:** ✅ PASS

#### **3. Full P2P Integration** (`test_p2p.py`)
```bash
python test_p2p.py
```
**9-Step Test:**
1. ✅ Start tracker server
2. ✅ Create 3 peer instances
3. ✅ Register all peers
4. ✅ Start discovery thread
5. ✅ Start P2P servers
6. ✅ Verify peer discovery (each peer finds all 3 peers)
7. ✅ Test direct P2P connections (peer-to-peer)
8. ✅ Verify tracker status
9. ✅ Cleanup and shutdown

**Status:** ✅ PASS (Exit Code: 0)

**Sample Output:**
```
[STEP 5] Checking Peer Discovery Results...
[Peer 127.0.0.1:9001] Found 3 active peers
[Peer 127.0.0.1:9002] Found 3 active peers  
[Peer 127.0.0.1:9003] Found 3 active peers

[STEP 6] Testing Direct P2P Connections...
[TEST] Peer 1 (9001) -> Peer 2 (9002)
[SUCCESS] Connected via P2P
[TEST] Peer 2 (9002) -> Peer 3 (9003)
[SUCCESS] Connected via P2P
[TEST] Peer 3 (9003) -> Peer 1 (9001)
[SUCCESS] Connected via P2P
```

---

## 📊 Completed Requirements Matrix

| Requirement | Implementation | Testing | Evidence |
|---|---|---|---|
| Peer Registration | `Peer.register()` → `POST /register` | ✅ test_p2p.py Step 3 | All 3 peers registered |
| Tracker Updates (Keepalive) | `PeerRegistry.start_keepalive()` + 10s interval | ✅ test_tracker.py | Peers auto-cleanup after 30s |
| Peer Discovery | `Peer.start_discovery()` → `GET /discover` (5s loop) | ✅ test_p2p.py Step 5 | Each peer finds 3 peers |
| Connection Setup | `Peer.connect_to_peer()` + P2P server | ✅ test_p2p.py Step 6 | All 3 direct connections work |

---

## 🚀 How to Run

### **Quick Start: Automated Test**
```bash
python test_p2p.py
```
- Runs complete integration test
- Includes tracker, peers, discovery, connections
- Automatic cleanup

### **Manual Setup: Multi-Terminal**

**Terminal 1 - Tracker:**
```bash
python start_tracker.py
# Output: Listening on 127.0.0.1:9000
```

**Terminal 2 - Peer 1:**
```python
from daemon import Peer
peer1 = Peer('127.0.0.1', 9001, '127.0.0.1', 9000)
peer1.register()
peer1.start_discovery()
peer1.start_server()
```

**Terminal 3 - Peer 2:**
```python
from daemon import Peer
peer2 = Peer('127.0.0.1', 9002, '127.0.0.1', 9000)
peer2.register()
peer2.start_discovery()
peer2.start_server()
```

---

## 📝 File Structure

```
daemon/
  ├── __init__.py           # Package init + imports
  ├── tracker.py            # PeerRegistry + keepalive
  ├── peer.py              # Peer client + server
  ├── backend.py           # TCP server + threading
  ├── httpadapter.py       # HTTP handler routing
  ├── request.py           # HTTP request parsing
  ├── response.py          # HTTP response building
  ├── proxy.py             # Request proxying (fixed)
  ├── dictionary.py        # CaseInsensitiveDict (fixed)
  └── utils.py             # Utilities

apps/
  ├── __init__.py
  ├── trackerapp.py        # Tracker REST API
  └── sampleapp.py         # Sample application

tests/
  ├── test_http.py         # HTTP pipeline test
  ├── test_tracker.py      # Full tracker test
  ├── test_tracker_quick.py # Quick tracker test
  └── test_p2p.py          # Full P2P integration
```

---

## 🔄 Message Flow Diagrams

### **Registration Flow**
```
Peer                    Tracker
  │                       │
  ├──POST /register──────>│
  │  {ip, port}           │
  │                       │ Store in registry
  │                       │
  │<─HTTP 200 OK─────────┤
  │  {peer_id}            │
```

### **Discovery Flow**
```
Peer                    Tracker
  │                       │
  ├──GET /discover───────>│
  │                       │ Query registry
  │<─JSON [peers]────────┤
  │  [peer1, peer2, ...]  │
  │                       │
  ├──(repeat every 5s)───>│
```

### **Connection Setup Flow**
```
Peer1               Tracker              Peer2
  │                   │                    │
  ├─POST /connect────>│                    │
  │ {target:peer2}    │                    │
  │   <─HTTP 200──────┤                    │
  │   {ip2, port2}    │                    │
  │                   │                    │
  └─────TCP socket────────────────────────>│
      (direct P2P)    │         Accept
  │<──────────────────────────────────────┤
     Bidirectional communication
```

### **Keepalive Flow**
```
Tracker (Background Thread)
  │
  ├─ Every 10 seconds:
  │   1. Scan all peers in registry
  │   2. Check timestamp vs current time
  │   3. If (now - timestamp) > 30s:
  │      ├─ Remove from registry
  │      └─ Log cleanup
  │   4. Continue loop
```

---

## 🎓 Learning Outcomes

### Concepts Implemented

1. **Client-Server Architecture**
   - Centralized tracker as server
   - Distributed peers as clients

2. **REST API Design**
   - Resource-based endpoints (/register, /discover, /connect, /status)
   - HTTP verbs (GET, POST)
   - JSON request/response bodies

3. **Multi-threading & Concurrency**
   - Thread-safe dictionary with locks
   - Background daemon threads
   - Connection handler threads

4. **P2P Networking**
   - Direct socket connections
   - Peer-to-peer communication
   - Bootstrapping via centralized tracker

5. **HTTP Protocol**
   - Custom HTTP parser/generator
   - Request/response handling
   - Status codes and headers

---

## 🔮 Next Steps for Enhancement

### **Phase 3: Peer-to-Peer Communication** (Future)

1. **Message Protocol**
   - Define message format (JSON frames)
   - Implement request/response pattern
   - Add message types: HELLO, DATA, PING, BYE

2. **Reliable Delivery**
   - Add acknowledgments
   - Implement retransmission
   - Handle connection drops

3. **Data Transfer**
   - File sharing protocol
   - Chunked transfer
   - Bandwidth throttling

### **Phase 4: Advanced Features** (Future)

1. **Scalability**
   - Multiple trackers (failover)
   - Distributed hash table (DHT)
   - Load balancing

2. **Security**
   - TLS/SSL encryption
   - Peer authentication
   - Access control

3. **Performance**
   - Connection pooling
   - Message compression
   - Caching

4. **Deployment**
   - Cross-machine testing
   - Docker containerization
   - Cloud deployment

---

## 📚 Code References

**Core Classes:**
- `Peer` - [daemon/peer.py](daemon/peer.py)
- `PeerRegistry` - [daemon/tracker.py](daemon/tracker.py)
- Routes/Handlers - [apps/trackerapp.py](apps/trackerapp.py)

**Test Files:**
- Full P2P test - [test_p2p.py](test_p2p.py) (235 lines)
- Quick tracker test - [test_tracker_quick.py](test_tracker_quick.py) (60 lines)

**Configuration:**
- Tracker: `127.0.0.1:9000`
- Discovery interval: 5 seconds (configurable)
- Peer timeout: 30 seconds
- Keepalive check: 10 seconds

---

## 📞 Troubleshooting

| Issue | Cause | Solution |
|---|---|---|
| `Connection refused` | Tracker not running | Start `start_tracker.py` |
| `Port already in use` | Port conflict | Change port or kill old process |
| `0 peers discovered` | Discovery not started | Call `peer.start_discovery()` |
| `Discovery takes time` | 5s interval | Wait 6+ seconds after startup |

---

## ✨ Summary

**All 4 core requirements have been successfully implemented:**

✅ **1. Peer Registration** - Peers register with tracker, get unique peer ID  
✅ **2. Tracker Updates** - Keepalive thread maintains peer freshness  
✅ **3. Peer Discovery** - Peers learn about each other via tracker  
✅ **4. Connection Setup** - Direct P2P connections after discovery  

**Current Status:**
- ✅ HTTP pipeline working
- ✅ Tracker operational
- ✅ Peer client functional
- ✅ P2P servers active
- ✅ All tests passing

**Ready for:** Phase 3 enhancements (peer messaging, file transfer, advanced features)

---

**Implementation Date:** April 5, 2026  
**Framework:** Custom Python implementation (no external networking libraries)  
**Testing:** 4 comprehensive test suites  
**Status:** Production Ready (Phase 1-2)
