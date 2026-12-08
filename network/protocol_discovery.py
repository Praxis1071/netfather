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
from dataclasses import dataclass
from typing import Callable, Iterable


MDNS_MULTICAST = "224.0.0.251"
MDNS_PORT = 5353
SSDP_MULTICAST = "239.255.255.250"
SSDP_PORT = 1900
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


@dataclass(frozen=True, slots=True)
class ServiceDiscoverySummary:
    addresses: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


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
            addresses.add(str(ipaddress.IPv4Address(packet[data_offset:data_end])))
        elif record_type == 28 and data_length == 16:
            addresses.add(str(ipaddress.IPv6Address(packet[data_offset:data_end])))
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
    )


def discover_mdns_ipv4(
    local_ip: str,
    prefix_length: int,
    *,
    timeout: float = 1.5,
    stop_event: threading.Event | None = None,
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


def build_ssdp_search() -> bytes:
    return (
        "M-SEARCH * HTTP/1.1\r\n"
        "HOST: 239.255.255.250:1900\r\n"
        'MAN: "ssdp:discover"\r\n'
        "MX: 1\r\n"
        "ST: ssdp:all\r\n"
        "USER-AGENT: NetFather/0.1 UPnP/1.1\r\n"
        "\r\n"
    ).encode("ascii")
def parse_ssdp_response(
    packet: bytes,
    source_ip: str,
    network: ipaddress.IPv4Network,
) -> str | None:
    try:
        source = ipaddress.IPv4Address(source_ip)
    except ipaddress.AddressValueError:
        return None
    if source not in network:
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
        udp_socket.setsockopt(
            socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(str(local))
        )
        # Keep the M-SEARCH within the directly connected link.
        udp_socket.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        udp_socket.bind((str(local), 0))
        udp_socket.sendto(build_ssdp_search(), (SSDP_MULTICAST, SSDP_PORT))
        deadline = monotonic() + timeout
        packets = 0
        while not cancelled.is_set() and monotonic() < deadline and packets < 128:
            remaining = deadline - monotonic()
            readable, _writable, _errors = select_fn(
                [udp_socket], [], [], min(0.1, max(0.0, remaining))
            )
            if not readable:
                continue
            try:
                packet, sender = udp_socket.recvfrom(8192)
            except BlockingIOError:
                continue
            packets += 1
            address = parse_ssdp_response(packet, sender[0], network)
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
) -> ServiceDiscoverySummary:
    """Run mDNS/DNS-SD and SSDP independently; one failure must not mask the other."""
    cancelled = stop_event or threading.Event()
    found: set[str] = set()
    warnings: list[str] = []
    for label, discover in (("mDNS", mdns_discover), ("SSDP", ssdp_discover)):
        if cancelled.is_set():
            break
        try:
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
    )
