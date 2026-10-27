# Architecture: API Gateway and Microservices Topology

## 1. Architecture Overview
AegisQuery's API Gateway serves as the centralized ingress controller for all client requests. It terminates TLS, validates JWT tokens, performs rate limiting via token bucket algorithms, and injects request tracking IDs (`X-Request-ID`).

## 2. Routing and Latency SLAs
- Service-to-Service Communication: gRPC over HTTP/2.
- Gateway Latency Overhead: Target under 15ms at p99.
- Token Validation: Decentralized public-key caching with 5-minute TTL.
