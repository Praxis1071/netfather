import ipaddress
import struct

import pytest

from network.protocol_discovery import (
    MDNS_META_SERVICE,
    ServiceDiscoverySummary,
    build_mdns_query,
    build_ssdp_search,
    build_ws_discovery_probe,
    decode_dns_name,
    discover_ipv4_services,
    discover_mdns_ipv6,
    discover_ssdp_ipv6,
    discover_ws_discovery_ipv6,
    parse_mdns_response,
    parse_ssdp_response,
    parse_ws_discovery_response,
)


def _dns_name(name):
    labels = name.split(".")
    return b"".join(bytes((len(label),)) + label.encode("ascii") for label in labels) + b"\0"


def test_mdns_query_uses_unicast_response_bit_and_dns_sd_meta_query():
    query = build_mdns_query([(MDNS_META_SERVICE, 12)])

    _identifier, flags, questions, _answers, _authority, _additional = struct.unpack(
        "!HHHHHH", query[:12]
    )
    name, offset = decode_dns_name(query, 12)
    record_type, record_class = struct.unpack_from("!HH", query, offset)

    assert flags == 0
    assert questions == 1
    assert name == MDNS_META_SERVICE
    assert record_type == 12
    assert record_class == 0x8001


def test_mdns_parser_extracts_a_and_aaaa_records():
    name = _dns_name("host.local")
    question = name + struct.pack("!HH", 255, 1)
    a_record = (
        b"\xc0\x0c" + struct.pack("!HHIH", 1, 1, 120, 4)
        + bytes((192, 0, 2, 50))
    )
    ipv6 = ipaddress.IPv6Address("fe80::50").packed
    aaaa_record = (
        b"\xc0\x0c" + struct.pack("!HHIH", 28, 1, 120, 16) + ipv6
    )
    packet = (
        struct.pack("!HHHHHH", 0, 0x8400, 1, 2, 0, 0)
        + question + a_record + aaaa_record
    )

    result = parse_mdns_response(packet)

    assert result.addresses == ("192.0.2.50", "fe80::50")
    assert result.address_hostnames == (
        ("192.0.2.50", "host.local"),
        ("fe80::50", "host.local"),
    )


def test_mdns_parser_extracts_dns_sd_service_type_ptr():
    name = _dns_name(MDNS_META_SERVICE)
    target = _dns_name("_ipp._tcp.local")
    question = name + struct.pack("!HH", 12, 1)
    ptr_record = (
        b"\xc0\x0c" + struct.pack("!HHIH", 12, 1, 120, len(target)) + target
    )
    packet = struct.pack("!HHHHHH", 0, 0x8400, 1, 1, 0, 0) + question + ptr_record

    result = parse_mdns_response(packet)

    assert result.service_types == ("_ipp._tcp.local",)


def test_dns_name_decoder_handles_compression_and_rejects_pointer_loops():
    encoded = _dns_name("printer.local")
    packet = encoded + b"\xc0\x00"

    name, next_offset = decode_dns_name(packet, len(encoded))

    assert name == "printer.local"
    assert next_offset == len(packet)
    with pytest.raises(ValueError):
        decode_dns_name(b"\xc0\x00", 0)


def test_ssdp_search_is_a_well_formed_msearch_request():
    request = build_ssdp_search()

    assert request.startswith(b"M-SEARCH * HTTP/1.1\r\n")
    assert b'MAN: "ssdp:discover"\r\n' in request
    assert b"ST: ssdp:all\r\n" in request
    assert request.endswith(b"\r\n\r\n")


def test_ssdp_parser_accepts_only_valid_responses_from_local_subnet():
    network = ipaddress.ip_network("192.168.1.0/24")
    response = (
        b"HTTP/1.1 200 OK\r\n"
        b"ST: upnp:rootdevice\r\n"
        b"USN: uuid:device-1::upnp:rootdevice\r\n"
        b"LOCATION: http://192.168.1.20:80/device.xml\r\n\r\n"
    )

    assert parse_ssdp_response(response, "192.168.1.20", network) == "192.168.1.20"
    assert parse_ssdp_response(response, "192.168.2.20", network) is None
    assert parse_ssdp_response(b"HTTP/1.1 404 Not Found\r\n\r\n", "192.168.1.20", network) is None


def test_mdns_and_ssdp_discovery_are_isolated_when_one_protocol_fails():
    def mdns(_local, _prefix, *, stop_event):
        return ("192.168.1.20",)

    def ssdp(_local, _prefix, *, stop_event):
        raise OSError("multicast blocked")

    result = discover_ipv4_services(
        "192.168.1.10",
        24,
        mdns_discover=mdns,
        ssdp_discover=ssdp,
        ws_discover=lambda *_local, **_kwargs: (),
    )

    assert result == ServiceDiscoverySummary(
        addresses=("192.168.1.20",),
        warnings=("SSDP discovery unavailable: multicast blocked",),
    )


def test_ws_discovery_probe_contains_dpws_device_type_and_unique_message_id():
    import xml.etree.ElementTree as ET

    payload, message_id = build_ws_discovery_probe("urn:uuid:netfather-test")
    root = ET.fromstring(payload)
    tags = {element.tag.rsplit("}", 1)[-1]: (element.text or "").strip() for element in root.iter()}

    assert message_id == "urn:uuid:netfather-test"
    assert tags["To"] == "urn:schemas-xmlsoap-org:ws:2005:04:discovery"
    assert tags["Action"].endswith("/Probe")
    assert tags["MessageID"] == message_id
    assert tags["Types"] == "wsdp:Device"


def test_ws_discovery_parser_requires_correlated_probe_match_from_local_subnet():
    message_id = "urn:uuid:netfather-test"
    response = (
        b'<s:Envelope xmlns:s="https://www.w3.org/2003/05/soap-envelope" '
        b'xmlns:a="https://schemas.xmlsoap.org/ws/2004/08/addressing" '
        b'xmlns:d="https://schemas.xmlsoap.org/ws/2005/04/discovery">'
        b'<s:Header><a:RelatesTo>urn:uuid:netfather-test</a:RelatesTo></s:Header>'
        b'<s:Body><d:ProbeMatches><d:ProbeMatch><d:XAddrs>'
        b'http://192.168.1.20/device</d:XAddrs></d:ProbeMatch></d:ProbeMatches></s:Body>'
        b'</s:Envelope>'
    )
    network = ipaddress.ip_network("192.168.1.0/24")

    assert parse_ws_discovery_response(response, "192.168.1.20", network, message_id) == "192.168.1.20"
    assert parse_ws_discovery_response(response, "192.168.2.20", network, message_id) is None
    assert parse_ws_discovery_response(response, "192.168.1.20", network, "urn:uuid:other") is None
    assert parse_ws_discovery_response(b"<not-xml", "192.168.1.20", network, message_id) is None


def test_ipv6_service_discovery_reports_addresses_and_isolates_errors():
    from network.protocol_discovery import discover_ipv6_services

    result = discover_ipv6_services(
        "fe80::10",
        7,
        mdns_discover=lambda _local, _index, *, stop_event: ("fe80::20", "192.168.1.20"),
        ssdp_discover=lambda *_args, **_kwargs: (),
        ws_discover=lambda *_args, **_kwargs: (),
    )
    assert result == ServiceDiscoverySummary(
        addresses=("192.168.1.20", "fe80::20")
    )

    unavailable = discover_ipv6_services(
        "fe80::10",
        7,
        mdns_discover=lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError("blocked")),
        ssdp_discover=lambda *_args, **_kwargs: (),
        ws_discover=lambda *_args, **_kwargs: (),
    )
    assert unavailable.warnings == ("IPv6 mDNS discovery unavailable: blocked",)


@pytest.mark.parametrize(
    ("ingress_index", "expected"),
    [(7, ("fe80::20",)), (8, ())],
)
def test_ipv6_mdns_uses_multicast_scope_and_rejects_other_interfaces(
    ingress_index, expected
):
    import socket
    import time

    name = _dns_name(MDNS_META_SERVICE)
    target = _dns_name("_http._tcp.local")
    question = name + struct.pack("!HH", 12, 1)
    ptr_record = (
        b"\xc0\x0c" + struct.pack("!HHIH", 12, 1, 120, len(target)) + target
    )
    address_name = _dns_name("printer.local")
    address_record = (
        address_name + struct.pack("!HHIH", 28, 1, 120, 16)
        + ipaddress.IPv6Address("fe80::20").packed
    )
    packet = (
        struct.pack("!HHHHHH", 0, 0x8400, 1, 2, 0, 0)
        + question + ptr_record + address_record
    )

    class FakeSocket:
        def __init__(self):
            packet_info = struct.pack("=16sI", b"\0" * 16, ingress_index)
            ancillary = [(socket.IPPROTO_IPV6, socket.IPV6_PKTINFO, packet_info)]
            self.queue = [(packet, ancillary, 0, ("fe80::20", 5353, 0, ingress_index))]
            self.sent = []
            self.options = []
            self.closed = False

        def setblocking(self, enabled):
            assert enabled is False

        def setsockopt(self, level, option, value):
            self.options.append((level, option, value))

        def bind(self, address):
            self.bound = address

        def sendto(self, data, destination):
            self.sent.append((data, destination))

        def recvmsg(self, _size, _ancillary_size):
            return self.queue.pop(0)

        def close(self):
            self.closed = True

    fake = FakeSocket()
    def fake_select(readers, _writers, _errors, wait):
        if readers[0].queue:
            return readers, [], []
        time.sleep(wait)
        return [], [], []

    discovered_hostnames = []
    result = discover_mdns_ipv6(
        "fe80::10",
        7,
        timeout=0.02,
        hostname_callback=discovered_hostnames.extend,
        socket_factory=lambda *_args: fake,
        select_fn=fake_select,
    )

    assert result == expected
    assert discovered_hostnames == (
        [("fe80::20", "printer.local")] if ingress_index == 7 else []
    )
    assert fake.bound == ("fe80::10", 0, 0, 7)
    assert fake.sent[0][1] == ("ff02::fb", 5353, 0, 7)
    assert (socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_HOPS, 1) in fake.options
    assert fake.closed



@pytest.mark.parametrize(
    ("discovery", "port", "destination"),
    [
        (discover_ssdp_ipv6, 1900, ("ff02::c", 1900, 0, 7)),
        (discover_ws_discovery_ipv6, 3702, ("ff02::c", 3702, 0, 7)),
    ],
)
@pytest.mark.parametrize(("ingress_index", "expected"), [(7, True), (8, False)])


def test_ipv6_multicast_discovery_is_scoped_to_selected_interface(
    discovery, port, destination, ingress_index, expected, monkeypatch
):
    import socket
    import time

    if discovery is discover_ssdp_ipv6:
        packet = (
            b"HTTP/1.1 200 OK\r\n"
            b"ST: upnp:rootdevice\r\n"
            b"USN: uuid:device::upnp:rootdevice\r\n\r\n"
        )
    else:
        packet = (
            b'<s:Envelope xmlns:s="https://www.w3.org/2003/05/soap-envelope" '
            b'xmlns:a="https://schemas.xmlsoap.org/ws/2004/08/addressing" '
            b'xmlns:d="https://schemas.xmlsoap.org/ws/2005/04/discovery">'
            b'<s:Header><a:RelatesTo>urn:uuid:netfather-test</a:RelatesTo></s:Header>'
            b'<s:Body><d:ProbeMatches><d:ProbeMatch/></d:ProbeMatches></s:Body>'
            b'</s:Envelope>'
        )

    class FakeSocket:
        def __init__(self):
            packet_info = struct.pack("=16sI", b"\0" * 16, ingress_index)
            ancillary = [(socket.IPPROTO_IPV6, socket.IPV6_PKTINFO, packet_info)]
            self.queue = [(packet, ancillary, 0, ("fe80::20", port, 0, ingress_index))]
            self.sent = []
            self.options = []
            self.closed = False

        def setblocking(self, enabled):
            assert enabled is False

        def setsockopt(self, level, option, value):
            self.options.append((level, option, value))

        def bind(self, address):
            self.bound = address

        def sendto(self, data, target):
            self.sent.append((data, target))

        def recvmsg(self, _size, _ancillary_size):
            return self.queue.pop(0)

        def close(self):
            self.closed = True

    fake = FakeSocket()
    if discovery is discover_ws_discovery_ipv6:
        from network import protocol_discovery
        monkeypatch.setattr(
            protocol_discovery,
            "build_ws_discovery_probe",
            lambda: (b"probe", "urn:uuid:netfather-test"),
        )


    def fake_select(readers, _writers, _errors, wait):
        if readers[0].queue:
            return readers, [], []
        time.sleep(wait)
        return [], [], []

    result = discovery(
        "fe80::10", 7, timeout=0.02,
        socket_factory=lambda *_args: fake,
        select_fn=fake_select,
    )
    assert (result == ("fe80::20",)) is expected
    assert fake.bound == ("fe80::10", 0, 0, 7)
    assert fake.sent[0][1] == destination
    assert (socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_HOPS, 1) in fake.options
    assert fake.closed


def test_ipv6_ssdp_parser_rejects_global_and_other_link_addresses():
    from network.protocol_discovery import parse_ssdp_response

    packet = b"HTTP/1.1 200 OK\r\nST: upnp:rootdevice\r\nUSN: uuid:test\r\n\r\n"
    link = ipaddress.ip_network("fe80::/10")
    assert parse_ssdp_response(packet, "fe80::20", link) == "fe80::20"
    assert parse_ssdp_response(packet, "2001:db8::20", link) is None
    assert parse_ssdp_response(packet, "fe80::20", ipaddress.ip_network("192.168.1.0/24")) is None


def test_ipv6_service_discovery_runs_all_methods_and_keeps_partial_results():
    from network.protocol_discovery import discover_ipv6_services

    result = discover_ipv6_services(
        "fe80::10",
        7,
        mdns_discover=lambda *_args, **_kwargs: ("fe80::30",),
        ssdp_discover=lambda *_args, **_kwargs: ("fe80::20",),
        ws_discover=lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError("blocked")),
    )
    assert result.addresses == ("fe80::20", "fe80::30")
    assert result.warnings == ("IPv6 WS-Discovery discovery unavailable: blocked",)


def test_ipv6_service_summary_carries_hostname_metadata(monkeypatch):
    from network import protocol_discovery

    def fake_mdns(local, index, *, stop_event, hostname_callback):
        hostname_callback((("fe80::20", "printer.local"),))
        return ("fe80::20",)

    monkeypatch.setattr(protocol_discovery, "discover_mdns_ipv6", fake_mdns)
    result = protocol_discovery.discover_ipv6_services(
        "fe80::10",
        7,
        ssdp_discover=lambda *_args, **_kwargs: (),
        ws_discover=lambda *_args, **_kwargs: (),
    )

    assert result.addresses == ("fe80::20",)
    assert result.hostnames == (("fe80::20", "printer.local"),)
