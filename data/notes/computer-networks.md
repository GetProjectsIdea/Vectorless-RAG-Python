# Computer Networks: Exam Notes

<!-- page 1 -->
## 1 Network Models

Network models split communication into layers so each layer can be designed and changed independently.

### 1.1 OSI Model

The OSI reference model has seven layers: physical, data link, network, transport, session, presentation and application. The physical layer sends raw bits, the data link layer sends frames between neighbouring nodes, and the network layer routes packets across networks.

### 1.2 TCP/IP Model

The TCP/IP model used on the Internet has four layers: link, internet, transport and application. The session and presentation functions of OSI are handled inside applications.

<!-- page 2 -->
## 2 Data Link Layer

The data link layer frames data, detects errors and controls access to a shared medium.

### 2.1 Error Detection

A parity bit detects single-bit errors. A cyclic redundancy check (CRC) treats the frame as a polynomial and divides it by a generator polynomial; the remainder is sent with the frame and the receiver repeats the division. Hamming code adds enough redundant bits to correct single-bit errors, not only detect them.

### 2.2 Sliding Window Protocols

Stop-and-wait sends one frame and waits for an acknowledgement, which wastes bandwidth on long links. Go-Back-N lets the sender transmit a window of frames and, after a loss, resends that frame and all frames after it. Selective Repeat resends only the lost frame but needs buffering at the receiver.

<!-- page 3 -->
### 2.3 Medium Access Control

CSMA/CD, used in classic wired Ethernet, listens before sending and stops when a collision is detected, then waits a random backoff time. Wi-Fi uses CSMA/CA because a wireless station cannot reliably detect collisions while transmitting, so it tries to avoid them with random backoff and optional RTS/CTS messages.

## 3 Network Layer

The network layer delivers packets from the source host to the destination host, possibly across many routers.

### 3.1 IP Addressing and Subnetting

An IPv4 address has 32 bits. CIDR notation such as 192.168.1.0/24 means the first 24 bits are the network part. A /24 subnet has 256 addresses, of which 254 can be given to hosts because the network address and the broadcast address are reserved. IPv6 addresses have 128 bits.

<!-- page 4 -->
### 3.2 Routing Algorithms

Distance vector routing, used by RIP, shares each router's distance table with its neighbours and uses the Bellman-Ford equation; it can suffer from the count-to-infinity problem. Link state routing, used by OSPF, floods link information to all routers, and each router runs Dijkstra's algorithm to compute shortest paths.

## 4 Transport Layer

The transport layer gives process-to-process delivery using port numbers.

### 4.1 TCP

TCP is connection-oriented and reliable. A connection starts with the three-way handshake: SYN, SYN-ACK and ACK. TCP numbers bytes with sequence numbers, retransmits lost segments and delivers data in order.

<!-- page 5 -->
### 4.2 UDP

UDP is connectionless and has only an 8-byte header with source port, destination port, length and checksum. It gives no delivery guarantee, which makes it suitable for DNS queries, live video and online games where low delay matters more than retransmission.

### 4.3 Congestion Control

TCP congestion control keeps a congestion window. In slow start the window doubles every round-trip time until it reaches the slow start threshold. After that, congestion avoidance increases it by one segment per round trip. On a timeout the threshold is set to half the window and the window restarts from one segment, which is called additive increase, multiplicative decrease (AIMD).

<!-- page 6 -->
## 5 Application Layer

Application layer protocols define the messages exchanged by programs such as browsers and mail clients.

### 5.1 DNS

The Domain Name System translates names such as example.com into IP addresses. A resolver first asks a root server, then a top-level domain server and finally the authoritative name server. Answers are cached for the time given by their TTL value.

### 5.2 HTTP and HTTPS

HTTP is a stateless request-response protocol; methods include GET, POST, PUT and DELETE, and status code 404 means not found. HTTPS runs HTTP over TLS, which encrypts traffic and authenticates the server with a certificate.
