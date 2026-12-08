"""Standards-based, link-local device discovery over mDNS and SSDP.

These protocols discover devices that advertise services; they complement,
rather than replace, IPv4 neighbor resolution and ICMP probing.
"""
from __future__ import annotations

import ipaddress
import select
import socket
import struct
import threading
import time
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Callable, Iterable


MDNS_MULTICAST = "224.0.0.251"
MDNS_PORT = 5353
SSDP_MULTICAST = "239.255.255.250"
SSDP_IPV6_MULTICAST = "ff02::c"
SSDP_PORT = 1900
WSD_PORT = 3702
SOAP_NAMESPACE = "https://www.w3.org/2003/05/soap-envelope"
WSA_NAMESPACE = "https://schemas.xmlsoap.org/ws/2004/08/addressing"
WSD_NAMESPACE = "https://schemas.xmlsoap.org/ws/2005/04/discovery"
WSDP_NAMESPACE = "https://schemas.xmlsoap.org/ws/2006/02/devprof"
MDNS_META_SERVICE = "_services._dns-sd._udp.local"
COMMON_MDNS_SERVICES = (
    "_http._tcp.local",
    "_https._tcp.local",
    "_ipp._tcp.local",
    "_ipps._tcp.local",
    "_printer._tcp.local",
    "_airplay._tcp.local",
    "_raop._tcp.local",
    "_googlecast._tcp.local",
    "_smb._tcp.local",
    "_device-info._tcp.local",
    "_workstation._tcp.local",
)


@dataclass(frozen=True, slots=True)
class MdnsRecords:
    addresses: tuple[str, ...] = ()
    service_types: tuple[str, ...] = ()
    service_instances: tuple[str, ...] = ()
    hostnames: tuple[str, ...] = ()
    address_hostnames: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class ServiceDiscoverySummary:
    addresses: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    hostnames: tuple[tuple[str, str], ...] = ()


def _encode_dns_name(name: str) -> bytes:
    labels = name.rstrip(".").split(".")
    encoded = bytearray()
    for label in labels:
        raw = label.encode("idna")
        if not raw or len(raw) > 63:
            raise ValueError("invalid DNS label length")
        encoded.append(len(raw))
        encoded.extend(raw)
    encoded.append(0)
    return bytes(encoded)


def decode_dns_name(packet: bytes, offset: int) -> tuple[str, int]:
    """Decode a DNS name, including compression pointers, with loop guards."""
    labels: list[str] = []
    cursor = offset
    next_offset: int | None = None
    visited: set[int] = set()

    while True:
        if cursor >= len(packet):
            raise ValueError("truncated DNS name")
        length = packet[cursor]
        if length & 0xC0 == 0xC0:
            if cursor + 1 >= len(packet):
                raise ValueError("truncated DNS compression pointer")
            pointer = ((length & 0x3F) << 8) | packet[cursor + 1]
            if pointer >= len(packet) or pointer in visited:
                raise ValueError("invalid DNS compression pointer")
            visited.add(pointer)
            if next_offset is None:
                next_offset = cursor + 2
            cursor = pointer
            continue
        if length & 0xC0:
            raise ValueError("unsupported DNS label encoding")
        cursor += 1
        if length == 0:
            if next_offset is None:
                next_offset = cursor
            break
        if length > 63 or cursor + length > len(packet):
            raise ValueError("invalid DNS label length")
        labels.append(packet[cursor:cursor + length].decode("utf-8", errors="replace"))
        cursor += length

    return ".".join(labels).lower(), next_offset


def build_mdns_query(questions: Iterable[tuple[str, int]]) -> bytes:
    questions = tuple(questions)
    if not questions or len(questions) > 32:
        raise ValueError("mDNS query must contain 1 to 32 questions")
    packet = bytearray(struct.pack("!HHHHHH", 0, 0, len(questions), 0, 0, 0))
    for name, record_type in questions:
        packet.extend(_encode_dns_name(name))
        # QU asks responders to return a unicast answer to this ephemeral port.
        packet.extend(struct.pack("!HH", record_type, 0x8001))
    return bytes(packet)


def parse_mdns_response(packet: bytes) -> MdnsRecords:
    """Parse relevant DNS-SD records without trusting compressed name offsets."""
    if len(packet) < 12:
        raise ValueError("truncated DNS header")
    _identifier, flags, questions, answers, authorities, additional = struct.unpack_from(
        "!HHHHHH", packet, 0
    )
    if not flags & 0x8000:
        return MdnsRecords()
    if flags & 0x0200:
        return MdnsRecords()
    record_count = answers + authorities + additional
    if questions > 128 or record_count > 512:
        raise ValueError("DNS response exceeds parser limits")

    offset = 12
    for _ in range(questions):
        _name, offset = decode_dns_name(packet, offset)
        if offset + 4 > len(packet):
            raise ValueError("truncated DNS question")
        offset += 4

    addresses: set[str] = set()
    service_types: set[str] = set()
    service_instances: set[str] = set()
    hostnames: set[str] = set()
    address_hostnames: dict[str, str] = {}

    for _ in range(record_count):
        owner, offset = decode_dns_name(packet, offset)
        if offset + 10 > len(packet):
            raise ValueError("truncated DNS resource record")
        record_type, _record_class, _ttl, data_length = struct.unpack_from(
            "!HHIH", packet, offset
        )
        data_offset = offset + 10
        data_end = data_offset + data_length
        if data_end > len(packet):
            raise ValueError("truncated DNS resource data")

        if record_type == 1 and data_length == 4:
            address = str(ipaddress.IPv4Address(packet[data_offset:data_end]))
            addresses.add(address)
            if owner.endswith(".local") and len(owner) <= 253:
                address_hostnames[address] = owner
        elif record_type == 28 and data_length == 16:
            address = str(ipaddress.IPv6Address(packet[data_offset:data_end]))
            addresses.add(address)
            if owner.endswith(".local") and len(owner) <= 253:
                address_hostnames[address] = owner
        elif record_type == 12:
            target, _ = decode_dns_name(packet, data_offset)
            if owner == MDNS_META_SERVICE:
                service_types.add(target)
            else:
                service_instances.add(target)
        elif record_type == 33 and data_length >= 7:
            target, _ = decode_dns_name(packet, data_offset + 6)
            hostnames.add(target)
        elif record_type == 5:
            target, _ = decode_dns_name(packet, data_offset)
            hostnames.add(target)

        offset = data_end

    sort_ip = lambda value: (
        ipaddress.ip_address(value).version,
        int(ipaddress.ip_address(value)),
    )
    return MdnsRecords(
        addresses=tuple(sorted(addresses, key=sort_ip)),
        service_types=tuple(sorted(service_types)),
        service_instances=tuple(sorted(service_instances)),
        hostnames=tuple(sorted(hostnames)),
        address_hostnames=tuple(sorted(address_hostnames.items())),
    )


def discover_mdns_ipv4(
    local_ip: str,
    prefix_length: int,
    *,
    timeout: float = 1.5,
    stop_event: threading.Event | None = None,
    hostname_callback: Callable[[tuple[tuple[str, str], ...]], None] | None = None,
    socket_factory: Callable = socket.socket,
    select_fn: Callable = select.select,
    monotonic: Callable[[], float] = time.monotonic,
) -> tuple[str, ...]:
    """Browse DNS-SD on the local IPv4 link using an ephemeral UDP source port."""
    if timeout <= 0:
        raise ValueError("mDNS timeout must be positive")
    local = ipaddress.IPv4Address(local_ip)
    network = ipaddress.ip_network(f"{local}/{prefix_length}", strict=False)
    cancelled = stop_event or threading.Event()
    udp_socket = socket_factory(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    found: set[str] = set()
    queried: set[tuple[str, int]] = set()

    initial_questions = [(MDNS_META_SERVICE, 12)] + [
        (name, 12) for name in COMMON_MDNS_SERVICES
    ]
    try:
        udp_socket.setblocking(False)
        udp_socket.setsockopt(
            socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(str(local))
        )
        udp_socket.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        udp_socket.bind((str(local), 0))
        udp_socket.sendto(
            build_mdns_query(initial_questions), (MDNS_MULTICAST, MDNS_PORT)
        )
        queried.update((name.lower(), kind) for name, kind in initial_questions)
        deadline = monotonic() + timeout
        packets = 0

        while not cancelled.is_set() and monotonic() < deadline and packets < 256:
            remaining = deadline - monotonic()
            readable, _writable, _errors = select_fn(
                [udp_socket], [], [], min(0.1, max(0.0, remaining))
            )
            if not readable:
                continue
            try:
                packet, sender = udp_socket.recvfrom(9000)
            except BlockingIOError:
                continue
            packets += 1
            if len(sender) < 2 or sender[1] != MDNS_PORT:
                continue
            try:
                sender_ip = ipaddress.ip_address(sender[0])
                if isinstance(sender_ip, ipaddress.IPv4Address) and sender_ip in network:
                    found.add(str(sender_ip))
                records = parse_mdns_response(packet)
            except (ValueError, ipaddress.AddressValueError):
                continue

            if hostname_callback is not None and records.address_hostnames:
                hostname_callback(records.address_hostnames)

            for address in records.addresses:
                parsed = ipaddress.ip_address(address)
                if isinstance(parsed, ipaddress.IPv4Address):
                    if parsed in network:
                        found.add(str(parsed))
                elif parsed.is_link_local and not parsed.is_multicast:
                    found.add(str(parsed))

            followups: list[tuple[str, int]] = []
            followups.extend(
                (name, 12) for name in records.service_types
                if (name, 12) not in queried
            )
            followups.extend(
                (name, 33) for name in records.service_instances
                if (name, 33) not in queried
            )
            for name in records.hostnames:
                for kind in (1, 28):
                    if (name, kind) not in queried:
                        followups.append((name, kind))
            if followups:
                unique = []
                for question in followups:
                    normalized = (question[0].lower(), question[1])
                    if normalized not in queried and normalized not in unique:
                        unique.append(normalized)
                for start in range(0, min(len(unique), 32), 16):
                    batch = unique[start:start + 16]
                    if batch:
                        udp_socket.sendto(
                            build_mdns_query(batch), (MDNS_MULTICAST, MDNS_PORT)
                        )
                        queried.update(batch)

        sort_ip = lambda value: (
            ipaddress.ip_address(value).version,
            int(ipaddress.ip_address(value)),
        )
        return tuple(sorted(found, key=sort_ip))
    finally:
        udp_socket.close()



def _packet_interface_index(ancillary: Iterable[tuple[int, int, bytes]]) -> int | None:
    packet_info_type = getattr(socket, "IPV6_PKTINFO", None)
    if packet_info_type is None:
        return None
    for level, kind, data in ancillary:
        if (
            level == socket.IPPROTO_IPV6
            and kind == packet_info_type
            and len(data) >= 20
        ):
            _destination, interface_index = struct.unpack("=16sI", data[:20])
            return interface_index
    return None


def discover_mdns_ipv6(
    local_ipv6: str,
    interface_index: int,
    *,
    timeout: float = 1.5,
    stop_event: threading.Event | None = None,
    hostname_callback: Callable[[tuple[tuple[str, str], ...]], None] | None = None,
    socket_factory: Callable = socket.socket,
    select_fn: Callable = select.select,
    monotonic: Callable[[], float] = time.monotonic,
) -> tuple[str, ...]:
    """Browse DNS-SD over the IPv6 link-local mDNS multicast group."""
    if timeout <= 0 or interface_index < 1:
        raise ValueError("IPv6 mDNS timeout and interface index must be positive")
    local = ipaddress.IPv6Address(local_ipv6.split("%", 1)[0])
    if not local.is_link_local:
        raise ValueError("IPv6 mDNS requires a link-local source address")
    if not hasattr(socket, "IPV6_RECVPKTINFO") or not hasattr(socket, "IPV6_PKTINFO"):
        raise OSError("IPv6 packet interface metadata is unavailable")

    cancelled = stop_event or threading.Event()
    udp_socket = socket_factory(socket.AF_INET6, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    found: set[str] = set()
    queried: set[tuple[str, int]] = set()
    initial_questions = [(MDNS_META_SERVICE, 12)] + [
        (name, 12) for name in COMMON_MDNS_SERVICES
    ]
    try:
        udp_socket.setblocking(False)
        udp_socket.setsockopt(
            socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_IF, interface_index
        )
        udp_socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_HOPS, 1)
        udp_socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_RECVPKTINFO, 1)
        udp_socket.bind((str(local), 0, 0, interface_index))
        udp_socket.sendto(
            build_mdns_query(initial_questions),
            ("ff02::fb", MDNS_PORT, 0, interface_index),
        )
        queried.update((name.lower(), kind) for name, kind in initial_questions)
        deadline = monotonic() + timeout
        packets = 0

        while not cancelled.is_set() and monotonic() < deadline and packets < 256:
            remaining = deadline - monotonic()
            readable, _writable, _errors = select_fn(
                [udp_socket], [], [], min(0.1, max(0.0, remaining))
            )
            if not readable:
                continue
            try:
                packet, ancillary, flags, sender = udp_socket.recvmsg(
                    9000, socket.CMSG_SPACE(20)
                )
            except BlockingIOError:
                continue
            packets += 1
            if flags & getattr(socket, "MSG_TRUNC", 0):
                continue
            if len(sender) < 2 or sender[1] != MDNS_PORT:
                continue
            if _packet_interface_index(ancillary) != interface_index:
                continue
            try:
                sender_ip = ipaddress.IPv6Address(sender[0].split("%", 1)[0])
                if not sender_ip.is_unspecified and not sender_ip.is_multicast:
                    found.add(str(sender_ip))
                records = parse_mdns_response(packet)
            except ValueError:
                continue

            if hostname_callback is not None and records.address_hostnames:
                hostname_callback(records.address_hostnames)

            for address in records.addresses:
                parsed = ipaddress.ip_address(address)
                if isinstance(parsed, ipaddress.IPv6Address):
                    if not parsed.is_unspecified and not parsed.is_multicast:
                        found.add(str(parsed))
                elif parsed.is_private or parsed.is_link_local:
                    found.add(str(parsed))

            followups: list[tuple[str, int]] = []
            followups.extend(
                (name, 12) for name in records.service_types
                if (name, 12) not in queried
            )
            followups.extend(
                (name, 33) for name in records.service_instances
                if (name, 33) not in queried
            )
            for name in records.hostnames:
                for kind in (1, 28):
                    if (name, kind) not in queried:
                        followups.append((name, kind))
            if followups:
                unique = []
                for question in followups:
                    normalized = (question[0].lower(), question[1])
                    if normalized not in queried and normalized not in unique:
                        unique.append(normalized)
                for start in range(0, min(len(unique), 32), 16):
                    batch = unique[start:start + 16]
                    if batch:
                        udp_socket.sendto(
                            build_mdns_query(batch),
                            ("ff02::fb", MDNS_PORT, 0, interface_index),
                        )
                        queried.update(batch)

        return tuple(sorted(
            found,
            key=lambda value: (
                ipaddress.ip_address(value).version,
                int(ipaddress.ip_address(value)),
            ),
        ))
    finally:
        udp_socket.close()


def discover_ipv6_services(
    local_ipv6: str,
    interface_index: int,
    *,
    stop_event: threading.Event | None = None,
    mdns_discover: Callable | None = None,
    ssdp_discover: Callable | None = None,
    ws_discover: Callable | None = None,
) -> ServiceDiscoverySummary:
    """Run IPv6 DNS-SD, UPnP and WS-Discovery independently."""
    cancelled = stop_event or threading.Event()
    runners = (
        ("mDNS", mdns_discover or discover_mdns_ipv6),
        ("SSDP", ssdp_discover or discover_ssdp_ipv6),
        ("WS-Discovery", ws_discover or discover_ws_discovery_ipv6),
    )
    found: set[str] = set()
    warnings: list[str] = []
    hostnames: dict[str, str] = {}

    def capture_hostnames(records: tuple[tuple[str, str], ...]) -> None:
        for address, hostname in records:
            hostnames.setdefault(address, hostname)

    for label, discover in runners:
        if cancelled.is_set():
            break
        try:
            if discover is discover_mdns_ipv6:
                found.update(discover(
                    local_ipv6, interface_index, stop_event=cancelled,
                    hostname_callback=capture_hostnames,
                ))
            else:
                found.update(discover(local_ipv6, interface_index, stop_event=cancelled))
        except (OSError, ValueError) as exc:
            warnings.append(f"IPv6 {label} discovery unavailable: {exc}")
    sort_ip = lambda value: (
        ipaddress.ip_address(value).version,
        int(ipaddress.ip_address(value)),
    )
    return ServiceDiscoverySummary(
        addresses=tuple(sorted(found, key=sort_ip)),
        warnings=tuple(warnings),
        hostnames=tuple(sorted(hostnames.items())),
    )

def build_ssdp_search(multicast: str = SSDP_MULTICAST) -> bytes:
    if multicast not in {SSDP_MULTICAST, SSDP_IPV6_MULTICAST}:
        raise ValueError("unsupported SSDP multicast destination")
    host = f"[{multicast}]:{SSDP_PORT}" if ":" in multicast else f"{multicast}:{SSDP_PORT}"
    return (
        "M-SEARCH * HTTP/1.1\r\n"
        f"HOST: {host}\r\n"
        'MAN: "ssdp:discover"\r\n'
        "MX: 1\r\n"
        "ST: ssdp:all\r\n"
        "USER-AGENT: NetFather/0.1 UPnP/1.1\r\n"
        "\r\n"
    ).encode("ascii")


def parse_ssdp_response(
    packet: bytes,
    source_ip: str,
    network: ipaddress.IPv4Network | ipaddress.IPv6Network,
) -> str | None:
    try:
        source = ipaddress.ip_address(source_ip.split("%", 1)[0])
    except ValueError:
        return None
    if source.version != network.version or source not in network:
        return None
    if isinstance(source, ipaddress.IPv6Address) and not source.is_link_local:
        return None
    lines = packet.decode("iso-8859-1", errors="replace").splitlines()
    if not lines or not lines[0].upper().startswith(("HTTP/1.1 200", "HTTP/1.0 200")):
        return None
    headers: dict[str, str] = {}
    for line in lines[1:]:
        name, separator, value = line.partition(":")
        if separator:
            headers[name.strip().lower()] = value.strip()
    if not headers.get("st") or not headers.get("usn"):
        return None
    return str(source)


def discover_ssdp(
    local_ip: str,
    prefix_length: int,
    *,
    timeout: float = 1.2,
    stop_event: threading.Event | None = None,
    socket_factory: Callable = socket.socket,
    select_fn: Callable = select.select,
    monotonic: Callable[[], float] = time.monotonic,
) -> tuple[str, ...]:
    """Send one bounded UPnP M-SEARCH on the local IPv4 multicast link."""
    if timeout <= 0:
        raise ValueError("SSDP timeout must be positive")
    local = ipaddress.IPv4Address(local_ip)
    network = ipaddress.ip_network(f"{local}/{prefix_length}", strict=False)
    cancelled = stop_event or threading.Event()
    udp_socket = socket_factory(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    found: set[str] = set()
    try:
        udp_socket.setblocking(False)
        udp_socket.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(str(local)))
        udp_socket.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        udp_socket.bind((str(local), 0))
        udp_socket.sendto(build_ssdp_search(), (SSDP_MULTICAST, SSDP_PORT))
        deadline = monotonic() + timeout
        packets = 0
        while not cancelled.is_set() and monotonic() < deadline and packets < 128:
            remaining = deadline - monotonic()
            readable, _writable, _errors = select_fn([udp_socket], [], [], min(0.1, max(0.0, remaining)))
            if not readable:
                continue
            try:
                packet, sender = udp_socket.recvfrom(8192)
            except BlockingIOError:
                continue
            packets += 1
            if len(sender) < 2 or sender[1] != SSDP_PORT:
                continue
            address = parse_ssdp_response(packet, sender[0], network)
            if address:
                found.add(address)
        return tuple(sorted(found, key=lambda value: int(ipaddress.IPv4Address(value))))
    finally:
        udp_socket.close()


def discover_ssdp_ipv6(
    local_ipv6: str,
    interface_index: int,
    *,
    timeout: float = 1.2,
    stop_event: threading.Event | None = None,
    socket_factory: Callable = socket.socket,
    select_fn: Callable = select.select,
    monotonic: Callable[[], float] = time.monotonic,
) -> tuple[str, ...]:
    """Send an IPv6 link-local UPnP M-SEARCH, validating the ingress interface."""
    if timeout <= 0 or interface_index < 1:
        raise ValueError("IPv6 SSDP timeout and interface index must be positive")
    local = ipaddress.IPv6Address(local_ipv6.split("%", 1)[0])
    if not local.is_link_local:
        raise ValueError("IPv6 SSDP requires a link-local source address")
    if not hasattr(socket, "IPV6_RECVPKTINFO") or not hasattr(socket, "IPV6_PKTINFO"):
        raise OSError("IPv6 packet interface metadata is unavailable")
    cancelled = stop_event or threading.Event()
    udp_socket = socket_factory(socket.AF_INET6, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    found: set[str] = set()
    network = ipaddress.ip_network("fe80::/10")
    try:
        udp_socket.setblocking(False)
        udp_socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_IF, interface_index)
        udp_socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_HOPS, 1)
        udp_socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_RECVPKTINFO, 1)
        udp_socket.bind((str(local), 0, 0, interface_index))
        udp_socket.sendto(build_ssdp_search(SSDP_IPV6_MULTICAST), (SSDP_IPV6_MULTICAST, SSDP_PORT, 0, interface_index))
        deadline = monotonic() + min(timeout, 2.0)
        packets = 0
        while not cancelled.is_set() and monotonic() < deadline and packets < 128:
            remaining = deadline - monotonic()
            readable, _writable, _errors = select_fn([udp_socket], [], [], min(0.1, max(0.0, remaining)))
            if not readable:
                continue
            try:
                packet, ancillary, flags, sender = udp_socket.recvmsg(8192, socket.CMSG_SPACE(20))
            except BlockingIOError:
                continue
            packets += 1
            if flags & getattr(socket, "MSG_TRUNC", 0) or len(sender) < 2 or sender[1] != SSDP_PORT:
                continue
            if _packet_interface_index(ancillary) != interface_index:
                continue
            address = parse_ssdp_response(packet, sender[0], network)
            if address:
                found.add(address)
        return tuple(sorted(found, key=lambda value: int(ipaddress.IPv6Address(value))))
    finally:
        udp_socket.close()


def build_ws_discovery_probe(message_id: str | None = None) -> tuple[bytes, str]:
    """Build a DPWS Device Probe using SOAP 1.2 and WS-Addressing."""
    message_id = message_id or f"urn:uuid:{uuid.uuid4()}"
    ET.register_namespace("soap", SOAP_NAMESPACE)
    ET.register_namespace("wsa", WSA_NAMESPACE)
    ET.register_namespace("wsd", WSD_NAMESPACE)
    ET.register_namespace("wsdp", WSDP_NAMESPACE)

    envelope = ET.Element(f"{{{SOAP_NAMESPACE}}}Envelope")
    header = ET.SubElement(envelope, f"{{{SOAP_NAMESPACE}}}Header")
    ET.SubElement(header, f"{{{WSA_NAMESPACE}}}To").text = (
        "urn:schemas-xmlsoap-org:ws:2005:04:discovery"
    )
    ET.SubElement(header, f"{{{WSA_NAMESPACE}}}Action").text = (
        "https://schemas.xmlsoap.org/ws/2005/04/discovery/Probe"
    )
    ET.SubElement(header, f"{{{WSA_NAMESPACE}}}MessageID").text = message_id
    body = ET.SubElement(envelope, f"{{{SOAP_NAMESPACE}}}Body")
    probe = ET.SubElement(body, f"{{{WSD_NAMESPACE}}}Probe")
    ET.SubElement(probe, f"{{{WSD_NAMESPACE}}}Types").text = "wsdp:Device"
    return ET.tostring(envelope, encoding="utf-8", xml_declaration=True), message_id


def parse_ws_discovery_response(
    packet: bytes,
    source_ip: str,
    network: ipaddress.IPv4Network | ipaddress.IPv6Network,
    expected_message_id: str,
) -> str | None:
    """Accept a correlated WS-Discovery ProbeMatches from the expected link."""
    try:
        source = ipaddress.ip_address(source_ip.split("%", 1)[0])
    except ValueError:
        return None
    if source.version != network.version or source not in network:
        return None
    if isinstance(source, ipaddress.IPv6Address) and not source.is_link_local:
        return None
    if not packet or len(packet) > 16_384:
        return None
    upper = packet.upper()
    if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
        return None
    try:
        root = ET.fromstring(packet)
    except ET.ParseError:
        return None

    root_namespace = root.tag[1:].split("}", 1)[0] if root.tag.startswith("{") else ""
    if root.tag.rsplit("}", 1)[-1] != "Envelope" or root_namespace not in {
        SOAP_NAMESPACE, "http://schemas.xmlsoap.org/soap/envelope/"
    }:
        return None

    related = False
    has_probe_match = False
    allowed_wsa = {
        WSA_NAMESPACE,
        "http://schemas.xmlsoap.org/ws/2004/08/addressing",
        "http://www.w3.org/2005/08/addressing",
    }
    allowed_wsd = {
        WSD_NAMESPACE,
        "http://schemas.xmlsoap.org/ws/2005/04/discovery",
        "http://docs.oasis-open.org/ws-dd/ns/discovery/2009/01",
    }
    for element in root.iter():
        if not isinstance(element.tag, str) or not element.tag.startswith("{"):
            continue
        namespace, local_name = element.tag[1:].split("}", 1)
        if local_name == "RelatesTo" and namespace in allowed_wsa:
            related = (element.text or "").strip() == expected_message_id
        elif local_name == "ProbeMatches" and namespace in allowed_wsd:
            has_probe_match = any(
                child.tag == f"{{{namespace}}}ProbeMatch"
                for child in element
            )
    return str(source) if related and has_probe_match else None


def discover_ws_discovery(
    local_ip: str,
    prefix_length: int,
    *,
    timeout: float = 3.0,
    stop_event: threading.Event | None = None,
    socket_factory: Callable = socket.socket,
    select_fn: Callable = select.select,
    monotonic: Callable[[], float] = time.monotonic,
) -> tuple[str, ...]:
    """Send a link-local WS-Discovery Probe and collect correlated unicast matches."""
    if timeout <= 0:
        raise ValueError("WS-Discovery timeout must be positive")
    local = ipaddress.IPv4Address(local_ip)
    network = ipaddress.ip_network(f"{local}/{prefix_length}", strict=False)
    cancelled = stop_event or threading.Event()
    udp_socket = socket_factory(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    found: set[str] = set()
    try:
        udp_socket.setblocking(False)
        udp_socket.setsockopt(
            socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(str(local))
        )
        udp_socket.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        udp_socket.bind((str(local), 0))
        request, message_id = build_ws_discovery_probe()
        udp_socket.sendto(request, (SSDP_MULTICAST, WSD_PORT))
        deadline = monotonic() + min(timeout, 4.0)
        packets = 0
        while not cancelled.is_set() and monotonic() < deadline and packets < 64:
            remaining = deadline - monotonic()
            readable, _writable, _errors = select_fn(
                [udp_socket], [], [], min(0.1, max(0.0, remaining))
            )
            if not readable:
                continue
            try:
                packet, sender = udp_socket.recvfrom(16_384)
            except BlockingIOError:
                continue
            packets += 1
            if len(sender) < 2 or sender[1] != WSD_PORT:
                continue
            address = parse_ws_discovery_response(
                packet, sender[0], network, message_id
            )
            if address:
                found.add(address)
        return tuple(sorted(found, key=lambda value: int(ipaddress.IPv4Address(value))))
    finally:
        udp_socket.close()

def discover_ipv4_services(
    local_ip: str,
    prefix_length: int,
    *,
    stop_event: threading.Event | None = None,
    mdns_discover: Callable = discover_mdns_ipv4,
    ssdp_discover: Callable = discover_ssdp,
    ws_discover: Callable = discover_ws_discovery,
) -> ServiceDiscoverySummary:
    """Run mDNS/DNS-SD and SSDP independently; one failure must not mask the other."""
    cancelled = stop_event or threading.Event()
    found: set[str] = set()
    warnings: list[str] = []
    hostnames: dict[str, str] = {}

    def capture_hostnames(records: tuple[tuple[str, str], ...]) -> None:
        for address, hostname in records:
            hostnames.setdefault(address, hostname)

    for label, discover in (
        ("mDNS", mdns_discover),
        ("SSDP", ssdp_discover),
        ("WS-Discovery", ws_discover),
    ):
        if cancelled.is_set():
            break
        try:
            if discover is discover_mdns_ipv4:
                found.update(discover(
                    local_ip, prefix_length, stop_event=cancelled,
                    hostname_callback=capture_hostnames,
                ))
            else:
                found.update(discover(local_ip, prefix_length, stop_event=cancelled))
        except (OSError, ValueError) as exc:
            warnings.append(f"{label} discovery unavailable: {exc}")
    sort_ip = lambda value: (
        ipaddress.ip_address(value).version,
        int(ipaddress.ip_address(value)),
    )
    return ServiceDiscoverySummary(
        addresses=tuple(sorted(found, key=sort_ip)),
        warnings=tuple(warnings),
        hostnames=tuple(sorted(hostnames.items())),
    )



def discover_ws_discovery_ipv6(
    local_ipv6: str,
    interface_index: int,
    *,
    timeout: float = 3.0,
    stop_event: threading.Event | None = None,
    socket_factory: Callable = socket.socket,
    select_fn: Callable = select.select,
    monotonic: Callable[[], float] = time.monotonic,
) -> tuple[str, ...]:
    """Send a WS-Discovery Probe to FF02::C and accept same-link replies only."""
    if timeout <= 0 or interface_index < 1:
        raise ValueError("IPv6 WS-Discovery timeout and interface index must be positive")
    local = ipaddress.IPv6Address(local_ipv6.split("%", 1)[0])
    if not local.is_link_local:
        raise ValueError("IPv6 WS-Discovery requires a link-local source address")
    if not hasattr(socket, "IPV6_RECVPKTINFO") or not hasattr(socket, "IPV6_PKTINFO"):
        raise OSError("IPv6 packet interface metadata is unavailable")
    cancelled = stop_event or threading.Event()
    udp_socket = socket_factory(socket.AF_INET6, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    found: set[str] = set()
    network = ipaddress.ip_network("fe80::/10")
    try:
        udp_socket.setblocking(False)
        udp_socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_IF, interface_index)
        udp_socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_HOPS, 1)
        udp_socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_RECVPKTINFO, 1)
        udp_socket.bind((str(local), 0, 0, interface_index))
        request, message_id = build_ws_discovery_probe()
        udp_socket.sendto(request, (SSDP_IPV6_MULTICAST, WSD_PORT, 0, interface_index))
        deadline = monotonic() + min(timeout, 4.0)
        packets = 0
        while not cancelled.is_set() and monotonic() < deadline and packets < 64:
            remaining = deadline - monotonic()
            readable, _writable, _errors = select_fn([udp_socket], [], [], min(0.1, max(0.0, remaining)))
            if not readable:
                continue
            try:
                packet, ancillary, flags, sender = udp_socket.recvmsg(16_384, socket.CMSG_SPACE(20))
            except BlockingIOError:
                continue
            packets += 1
            if flags & getattr(socket, "MSG_TRUNC", 0) or len(sender) < 2 or sender[1] != WSD_PORT:
                continue
            if _packet_interface_index(ancillary) != interface_index:
                continue
            address = parse_ws_discovery_response(packet, sender[0], network, message_id)
            if address:
                found.add(address)
        return tuple(sorted(found, key=lambda value: int(ipaddress.IPv6Address(value))))
    finally:
        udp_socket.close()
