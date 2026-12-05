# Security and Privacy

NetFather is a **read-only local-network monitoring application** for Linux desktops. It is not a firewall, router, parental-control gateway, vulnerability scanner, or traffic inspection tool.

## Security boundaries

- NetFather observes local network metadata; it does not modify routes, firewall rules or device connectivity.
- It does not block devices, enforce policies, scan ports, fingerprint operating systems, capture packet payloads or record visited websites.
- It must run as a normal desktop user. The GUI must never be launched as root.
- No privileged helper, pkexec, raw packet socket, CAP_NET_RAW or broad system-bus permission is required for the baseline product. The application uses NETLINK_ROUTE for kernel metadata.
- Local network metadata can still be sensitive. Do not publish real device inventories, IP/MAC addresses, hostnames, logs or database files in public issues.

## Data and privacy

Network observations may include IP addresses, MAC addresses, hostnames, interface names, vendor hints and last-seen timestamps.

- Keep observations on the local device.
- Do not send device identifiers or network inventory to remote lookup services.
- Do not collect traffic payloads, visited sites or application browsing activity.
- Do not infer unknown identity fields. Unknown is a valid result.
- Retain only the minimum information needed for the live monitoring experience.
- A MAC address can be randomized and is not guaranteed to identify a person or permanent device.
- An IP address is a temporary network path, not a permanent device identity.

## Presence correctness is a security property

- A missing neighbor-cache entry is not proof that a device is offline.
- INCOMPLETE/FAILED/STALE cache states must not be presented as fresh positive reachability.
- Failed or partial observation sources must not be interpreted as a successful empty network.
- Offline status requires explicit NUD FAILED evidence after the grace period; stale or missing cache entries remain unknown.
- Network/interface changes must not mix observations from different local networks.
- Shutdown must stop workers and close sockets before UI/state teardown.

## Flatpak permissions

Use the smallest permissions compatible with tested behavior. Do not request host filesystem access, broad system bus, root, device access or host command execution to preserve legacy features. If sandbox policy prevents an observation, show a clear unknown/degraded state.

## Reporting a vulnerability

Please do not publish sensitive exploit details in a public issue.

Use GitHub private vulnerability reporting when available. Include the affected commit/version, Linux distribution, kernel version and a minimal reproduction. Anonymize network metadata and remove credentials, tokens and private keys from logs.

If private reporting is unavailable, open a minimal public issue requesting a private contact path without disclosing exploit details.
