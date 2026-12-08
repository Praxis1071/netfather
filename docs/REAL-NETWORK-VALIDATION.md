# Real-network validation guide

This guide is for validating NetFather on a real CachyOS/Arch Linux LAN. CI and mocked socket tests do not prove that a particular router, phone, printer or IoT device will answer discovery requests.

## Safety and scope

- Run NetFather as the normal desktop user; do not use sudo, pkexec or elevated capabilities.
- Test only a LAN you own or are authorized to monitor.
- Do not add port scans, service probes outside the discovery protocols, packet capture or firewall changes to this test.
- A missing response is not proof that a device is offline. Record the device as not discovered by that method.
- Do not publish unredacted IP, MAC, hostname, serial number or device UUID values in issue reports.

## 1. Record the test environment

Choose one interface at a time (Ethernet first, then Wi-Fi). Replace IFACE with the interface name from ip -br link.

\`\`\`bash
ip -br link
ip -4 address show dev IFACE
ip -6 address show dev IFACE scope link
ip -4 route show default
ip -6 route show default
ip neigh show dev IFACE
ip -6 neigh show dev IFACE
\`\`\`

Record:
- Distribution and kernel version (cat /etc/os-release, uname -r)
- Interface name and whether it is Ethernet or Wi-Fi
- IPv4 subnet/prefix and gateway
- Whether the interface has a link-local IPv6 address
- Whether the LAN contains at least two other devices you can identify

Do not paste raw output publicly; redact addresses and hardware identifiers first.

## 2. Direct-run discovery test

From the repository root:

\`\`\`bash
python3 netfather.py
\`\`\`

1. Start **Live Monitor** and wait at least 60 seconds so two discovery cycles can complete.
2. Confirm the gateway and the current host are not incorrectly listed as remote devices.
3. Compare discovered devices against the router's connected-client list and devices you can independently identify.
4. For each device, note which evidence is visible: neighbor table, ICMP reply, mDNS/DNS-SD, SSDP/UPnP or WS-Discovery.
5. Check that mDNS names appear as labels when the device advertises an A/AAAA record with a .local owner name.
6. Stop monitoring, start it again, and verify that results from the previous run do not reappear unexpectedly.

## 3. Device behavior matrix

Use at least one known device for each applicable case.

| Scenario | What to verify |
|---|---|
| Device responds to ICMP | It appears as online after a positive Echo Reply |
| Device blocks ICMP but advertises mDNS/SSDP/WSD | It can still appear through the relevant discovery protocol |
| Device is asleep or powered off | One timeout does not mark it offline |
| Device reconnects | It is rediscovered without duplicating its identity unnecessarily |
| DHCP renews or the local address changes | Old-subnet results do not leak into the new context |
| IPv6 link-local is available | IPv6 multicast replies are accepted only from the selected interface |
| Multicast is blocked by Wi-Fi/AP isolation | A clear limitation is recorded; no false offline state is inferred |
| Device uses MAC randomization | The UI does not claim a stable physical identity based on IP alone |

## 4. Network transition tests

Perform these only when it is safe to interrupt the test machine's connectivity:

- Disconnect and reconnect Ethernet.
- Disconnect and reconnect Wi-Fi.
- Move between two authorized Wi-Fi access points if roaming is available.
- Renew the DHCP lease using the network manager's normal UI.
- Change the default route by switching networks.

After each transition, check that the map follows the active interface and that delayed results from the old interface are ignored.

## 5. Flatpak test

After building/installing the current manifest, launch the Flatpak as the normal user and repeat sections 2–4. CI currently verifies build/install, GTK imports and NETLINK_ROUTE access inside the sandbox; it does not replace this real-LAN check.

If the Flatpak cannot observe a network event that the direct run can observe, record the exact difference before changing permissions. Do not grant broad permissions as a first workaround.

## 6. Results template

| Field | Result |
|---|---|
| Date / time | |
| Distribution / kernel | |
| Interface type / name | |
| IPv4 subnet / IPv6 link-local | |
| Direct run or Flatpak | |
| Known devices on the LAN | |
| Devices discovered by NetFather | |
| Methods that succeeded | |
| Devices not discovered and their known behavior | |
| DHCP/interface transition result | |
| CPU/RAM after 30 minutes | |
| Errors or warnings | |

A test is successful when observations are repeatable and presence states remain conservative—not when every device is found. Devices that do not answer ICMP, do not participate in multicast discovery, or are isolated by the access point may be inherently invisible to these methods.
