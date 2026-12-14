# CIPHER — Chain-Integrated Pipeline for Hashed Evidence Repository

An on-premise, zero-cloud surveillance system with edge hardware encryption, real-time threat detection, IPFS storage, and Merkle-batched blockchain attestation.

---

## Architecture

    [18650 Li-ion UPS] ──> [ESP32-S3 (N16R8) + HW AES-256] ──(GPIO)──> [5V Active Buzzer]
                                      │
                          Encrypted MJPEG (25–30 FPS / WS)
                                      ▼
                         [FastAPI ASGI Ingestion Gateway]
                          ├──> [AES Decryption & Rebroadcaster] ──> [Web & Flutter Apps (RBAC)]
                          ├──> [Local NVR Buffer (5-min MP4s + FIFO Cleanup)]
                          ├──> [RAM Ring Buffer (30s Pre + 30s Post Slicing)]
                          └──> [Redis Queue + Celery Workers]
                                 ├──> [YOLOv8 Nano (5–6 FPS): Weapons & Violence]
                                 └──> [Adaptive Occlusion / Tamper Detector]
                                             │
                                      (Threat Confirmed)
                                             ▼
                        [60s MP4] ──> [IPFS (CID)] ──> [Merkle Tree] ──> [EVM Smart Contract]

---

## Core Features

* **Edge Encryption & Anti-Tamper:** ESP32-S3 (N16R8, 8MB Octal PSRAM) streams 25–30 FPS MJPEG encrypted on-chip via hardware AES-256, backed by an 18650 Li-ion UPS and a GPIO-triggered 5V buzzer for lens occlusion alerts.
* **Async Ingestion Gateway:** FastAPI handles concurrent encrypted WebSocket streams while Redis and Celery decouple video I/O and NVR disk writes from vision inference.
* **Targeted Vision & Tamper Detection:** NMS-free YOLOv8 Nano runs at 5–6 FPS to detect weapons and active violence (excluding fall detection to avoid false alarms), paired with contrast/sharpness-based lens obstruction detection.
* **Tiered Storage & 60s Evidence Clips:** Continuous 5-minute MP4 segments are managed via FIFO cleanup, while a RAM ring buffer slices a 60-second clip (30s pre-event + 30s post-event) upon threat confirmation.
* **IPFS & Merkle Tree Attestation:** Flagged clips are pinned to a local IPFS node (generating a tamper-evident CID), hashed into a binary Merkle tree, and anchored on-chain via a single 32-byte Merkle root on an EVM Solidity contract—enabling $O(\log_2 N)$ proof verification with minimal gas cost.
* **RBAC Client Interfaces:** Vue.js web dashboard and Flutter mobile app enforce role separation across **System Admin** (device/key management), **Client** (live streams & push alerts), and **Auditor** (IPFS retrieval & Merkle proof verification).

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Edge Hardware** | ESP32-S3 (N16R8), Hardware AES-256, 18650 Li-ion UPS, 5V Active Buzzer |
| **Backend & Queue** | Python, FastAPI (ASGI), WebSockets, Celery, Redis |
| **Computer Vision** | YOLOv8 Nano (NMS-free), OpenCV, NumPy |
| **Storage & Ledger** | Local NVR (MP4/FIFO), IPFS, Solidity, Web3.py, Binary Merkle Trees |
| **Clients & Auth** | Vue.js Web App, Flutter Mobile App, RBAC Middleware |

---

## Team

Department of Computer Science and Engineering — **AISAT, Kochi** (2026–2027)

* **Aadith VS**
* **Agnes Graison**
* **Archana A**
* **Sreeram V Gopal**
