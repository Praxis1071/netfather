import time

import pytest

from network.discovery import (
    DEFAULT_MAX_TARGETS,
    IPv4DiscoveryWorker,
    ProbeSummary,
    plan_ipv4_discovery,
)


def test_ipv4_plan_excludes_local_gateway_network_and_broadcast():
    plan = plan_ipv4_discovery(
        "192.168.10.25", 29, "192.168.10.1"
    )

    assert plan.enabled
    assert str(plan.network) == "192.168.10.24/29"
    assert plan.targets == (
        "192.168.10.26",
        "192.168.10.27",
        "192.168.10.28",
        "192.168.10.29",
        "192.168.10.30",
    )


def test_ipv4_plan_handles_point_to_point_prefix_without_broadcast_assumption():
    plan = plan_ipv4_discovery("192.0.2.10", 31, "192.0.2.11")

    assert plan.enabled
    assert plan.targets == ()


def test_ipv4_plan_skips_local_address_for_host_prefix():
    plan = plan_ipv4_discovery("192.0.2.10", 32)

    assert plan.enabled
    assert plan.targets == ()


def test_ipv4_plan_rejects_subnets_over_safety_limit_without_partial_sweep():
    plan = plan_ipv4_discovery("10.0.0.10", 16)

    assert not plan.enabled
    assert plan.targets == ()
    assert plan.skipped_reason == "subnet-exceeds-target-limit"


def test_ipv4_plan_allows_subnet_at_configured_limit():
    plan = plan_ipv4_discovery(
        "192.0.0.1", 20, max_targets=DEFAULT_MAX_TARGETS
    )

    assert plan.enabled
    assert plan.target_count == 4093


@pytest.mark.parametrize(
    ("local_ip", "prefix"),
    [("not-an-ip", 24), ("2001:db8::1", 64), ("192.0.2.1", 33)],
)
def test_ipv4_plan_rejects_invalid_or_non_ipv4_interface(local_ip, prefix):
    with pytest.raises(ValueError):
        plan_ipv4_discovery(local_ip, prefix)


def test_ipv4_plan_rejects_invalid_or_wrong_family_gateway():
    with pytest.raises(ValueError):
        plan_ipv4_discovery("192.0.2.10", 24, "not-an-ip")
    with pytest.raises(ValueError):
        plan_ipv4_discovery("192.0.2.10", 24, "2001:db8::1")


def test_ipv4_plan_requires_positive_target_limit():
    with pytest.raises(ValueError):
        plan_ipv4_discovery("192.0.2.10", 24, max_targets=0)


from network.discovery import (
    build_echo_request,
    parse_echo_reply,
    probe_ipv4_targets,
)


def test_echo_request_contains_supported_type_and_sequence():
    import struct

    packet = build_echo_request(513)
    assert struct.unpack("!BBHHH", packet) == (8, 0, 0, 0, 513)


def test_echo_reply_requires_type_code_sequence_and_source_match():
    import struct

    reply = struct.pack("!BBHHH", 0, 0, 0, 123, 7)
    outstanding = {7: "192.0.2.7"}
    assert parse_echo_reply(reply, "192.0.2.7", outstanding) == "192.0.2.7"
    assert parse_echo_reply(reply, "192.0.2.8", outstanding) is None
    assert parse_echo_reply(struct.pack("!BBHHH", 3, 1, 0, 123, 7), "192.0.2.7", outstanding) is None
    assert parse_echo_reply(reply[:5], "192.0.2.7", outstanding) is None
    assert parse_echo_reply(reply, "not-an-ip", outstanding) is None


def test_probe_engine_correlates_echo_reply_without_raw_socket():
    import struct
    import threading

    class FakeSocket:
        def __init__(self):
            self.replies = []
            self.closed = False

        def sendto(self, packet, address):
            _kind, _code, _checksum, _identifier, sequence = struct.unpack("!BBHHH", packet)
            reply = struct.pack("!BBHHH", 0, 0, 0, 99, sequence)
            self.replies.append((reply, (address[0], 0)))

        def recvfrom(self, _size):
            if not self.replies:
                raise BlockingIOError
            return self.replies.pop(0)

        def close(self):
            self.closed = True

    fake_socket = FakeSocket()
    def fake_select(readers, _writers, _errors, _timeout):
        return (readers if fake_socket.replies else [], [], [])

    result = probe_ipv4_targets(
        "192.0.2.1",
        ["192.0.2.2", "192.0.2.3"],
        timeout=0.2,
        max_in_flight=2,
        probes_per_second=1000,
        socket_factory=lambda _local: fake_socket,
        select_fn=fake_select,
    )

    assert result == ProbeSummary(
        responsive=("192.0.2.2", "192.0.2.3"),
        attempted=2,
    )
    assert fake_socket.closed


def test_probe_engine_rejects_invalid_limits_before_opening_socket():
    import pytest

    with pytest.raises(ValueError):
        probe_ipv4_targets("192.0.2.1", ["192.0.2.2"], timeout=0)


def test_periodic_worker_runs_plan_off_caller_thread_and_stops_cleanly():
    import threading

    finished = threading.Event()
    results = []
    caller_thread = threading.current_thread()

    def fake_probe(local_ip, targets, *, stop_event):
        assert local_ip == "192.0.2.1"
        assert targets == (
            "192.0.2.2", "192.0.2.3", "192.0.2.4",
            "192.0.2.5", "192.0.2.6",
        )
        assert threading.current_thread() is not caller_thread
        return ProbeSummary(("192.0.2.2",), attempted=5)

    def on_result(token, summary, error):
        results.append((token, summary, error))
        finished.set()

    worker = IPv4DiscoveryWorker(
        on_result, interval_seconds=60, probe_runner=fake_probe,
    )
    worker.set_context("192.0.2.1", 29, None, token=("wlan0", 4))
    worker.start()
    assert finished.wait(2)
    worker.stop()

    assert worker._context is None
    assert results == [
        (("wlan0", 4), ProbeSummary(("192.0.2.2",), attempted=5), None)
    ]
    assert not worker.running


def test_periodic_worker_cancels_old_context_and_ignores_its_results():
    import threading

    started = threading.Event()
    cancelled = threading.Event()
    delivered = []

    def fake_probe(local_ip, targets, *, stop_event):
        if local_ip == "192.0.2.1":
            started.set()
            stop_event.wait(2)
            cancelled.set()
            return ProbeSummary(("192.0.2.2",), attempted=1, cancelled=True)
        return ProbeSummary(("198.51.100.2",), attempted=1)

    worker = IPv4DiscoveryWorker(
        lambda token, summary, error: delivered.append((token, summary, error)),
        interval_seconds=60,
        probe_runner=fake_probe,
    )
    worker.set_context("192.0.2.1", 29, None, token="old")
    worker.start()
    assert started.wait(2)
    worker.set_context("198.51.100.1", 29, None, token="new")
    assert cancelled.wait(2)
    # The new context is woken immediately after the cancelled sweep.
    deadline = time.monotonic() + 2
    while not delivered and time.monotonic() < deadline:
        time.sleep(0.01)
    worker.stop()

    assert delivered == [
        ("new", ProbeSummary(("198.51.100.2",), attempted=1), None)
    ]


def test_discovery_worker_stop_wakeup_is_race_safe_without_network_context():
    for _ in range(30):
        worker = IPv4DiscoveryWorker(
            lambda *_args: None,
            interval_seconds=60,
        )
        worker.start()
        worker.stop()
        assert not worker.running
        assert worker._context is None


def test_ipv6_echo_request_and_reply_correlation():
    import socket
    import struct
    from network.discovery import build_ipv6_echo_request, parse_ipv6_echo_reply

    request = build_ipv6_echo_request(1234)
    assert struct.unpack("!BBHHH", request) == (128, 0, 0, 0, 1234)
    reply = struct.pack("!BBHHH", 129, 0, 0, 99, 1234)
    packet_info = struct.pack("=16sI", b"\0" * 16, 7)
    ancillary = [(socket.IPPROTO_IPV6, socket.IPV6_PKTINFO, packet_info)]

    assert parse_ipv6_echo_reply(
        reply, "fe80::20", ancillary, 1234, 7, local_ip="fe80::10"
    ) == "fe80::20"
    assert parse_ipv6_echo_reply(
        reply, "fe80::20", ancillary, 1235, 7
    ) is None
    assert parse_ipv6_echo_reply(
        reply, "fe80::20", ancillary, 1234, 8
    ) is None
    assert parse_ipv6_echo_reply(
        struct.pack("!BBHHH", 128, 0, 0, 99, 1234),
        "fe80::20", ancillary, 1234, 7,
    ) is None


def test_ipv6_all_nodes_probe_uses_link_local_multicast_and_selected_interface():
    import socket
    import struct
    import time
    from network.discovery import ProbeSummary, probe_ipv6_all_nodes

    class FakeSocket:
        def __init__(self):
            self.options = []
            self.replies = []
            self.destination = None
            self.closed = False

        def setblocking(self, enabled):
            assert enabled is False

        def setsockopt(self, level, option, value):
            self.options.append((level, option, value))

        def bind(self, address):
            self.bound = address

        def sendto(self, packet, destination):
            _kind, _code, _checksum, _identifier, sequence = struct.unpack(
                "!BBHHH", packet
            )
            self.destination = destination
            reply = struct.pack("!BBHHH", 129, 0, 0, 88, sequence)
            packet_info = struct.pack("=16sI", b"\0" * 16, 7)
            ancillary = [(socket.IPPROTO_IPV6, socket.IPV6_PKTINFO, packet_info)]
            self.replies.append((reply, ancillary, 0, ("fe80::20", 0, 0, 7)))

        def recvmsg(self, _size, _ancillary_size):
            if not self.replies:
                raise BlockingIOError
            return self.replies.pop(0)

        def close(self):
            self.closed = True

    fake = FakeSocket()

    def fake_select(readers, _writers, _errors, wait):
        if fake.replies:
            return readers, [], []
        time.sleep(wait)
        return [], [], []

    result = probe_ipv6_all_nodes(
        "fe80::10",
        7,
        timeout=0.02,
        socket_factory=lambda *_args: fake,
        select_fn=fake_select,
    )

    assert result == ("fe80::20",)
    assert fake.destination == ("ff02::1", 0, 0, 7)
    assert (socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_HOPS, 1) in fake.options
    assert fake.closed


def test_ipv6_all_nodes_probe_rejects_non_link_local_source_before_socket_creation():
    from network.discovery import probe_ipv6_all_nodes

    def forbidden_socket(*_args):
        raise AssertionError("socket must not be opened")

    with pytest.raises(ValueError):
        probe_ipv6_all_nodes(
            "2001:db8::10", 7, socket_factory=forbidden_socket
        )


def test_ipv6_only_discovery_worker_publishes_multicast_results():
    import threading

    finished = threading.Event()
    delivered = []

    worker = IPv4DiscoveryWorker(
        lambda token, summary, error: (delivered.append((token, summary, error)), finished.set()),
        interval_seconds=60,
        ipv6_probe_runner=lambda local, index, *, stop_event: ("fe80::20",),
    )
    worker.set_context(
        None, None, None, "ipv6-only",
        ipv6_local_ip="fe80::10", interface_index=7,
    )
    worker.start()
    assert finished.wait(2)
    worker.stop()

    assert delivered == [
        ("ipv6-only", ProbeSummary(("fe80::20",), attempted=0), None)
    ]


def test_arp_neighbor_collection_uses_only_reachable_targets_on_selected_interface():
    from network.discovery import collect_ipv4_neighbors
    from network.rtnetlink import AF_INET, NUD_REACHABLE, NUD_STALE, NeighborInfo

    class FakeClient:
        def get_snapshot(self):
            neighbors = (
                NeighborInfo(AF_INET, 7, "wlan0", "192.168.1.20",
                             "aa:bb:cc:dd:ee:20", NUD_REACHABLE, "REACHABLE", False),
                NeighborInfo(AF_INET, 7, "wlan0", "192.168.1.21",
                             "aa:bb:cc:dd:ee:21", NUD_STALE, "STALE", False),
                NeighborInfo(AF_INET, 8, "eth0", "192.168.1.22",
                             "aa:bb:cc:dd:ee:22", NUD_REACHABLE, "REACHABLE", False),
                NeighborInfo(AF_INET, 7, "wlan0", "192.168.1.23",
                             "aa:bb:cc:dd:ee:23", NUD_REACHABLE, "REACHABLE", False,
                             flags=0x08),
                NeighborInfo(AF_INET, 7, "wlan0", "192.168.1.99",
                             "aa:bb:cc:dd:ee:99", NUD_REACHABLE, "REACHABLE", False),
            )
            return type("Snapshot", (), {"neighbors": neighbors})()

    result = collect_ipv4_neighbors(
        7, ["192.168.1.20", "192.168.1.21", "192.168.1.22", "192.168.1.23"],
        client_factory=FakeClient,
    )

    assert [item.address for item in result] == ["192.168.1.20"]


def test_discovery_worker_publishes_arp_neighbors_after_active_ipv4_sweep():
    import threading
    from network.rtnetlink import AF_INET, NUD_REACHABLE, NeighborInfo

    finished = threading.Event()
    delivered = []
    neighbor = NeighborInfo(
        AF_INET, 7, "wlan0", "192.168.1.40", "aa:bb:cc:dd:ee:40",
        NUD_REACHABLE, "REACHABLE", False,
    )

    neighbor_reads = iter(((), (neighbor,)))
    worker = IPv4DiscoveryWorker(
        lambda token, summary, error: (delivered.append((token, summary, error)), finished.set()),
        interval_seconds=60,
        probe_runner=lambda *_args, **_kwargs: ProbeSummary((), attempted=1),
        neighbor_runner=lambda index, targets: next(neighbor_reads),
    )
    worker.set_context(
        "192.168.1.10", 24, "192.168.1.1", "arp-test",
        interface_index=7,
    )
    worker.start()
    assert finished.wait(2)
    worker.stop()

    final_summary = delivered[-1][1]
    assert final_summary.neighbors == (neighbor,)
    assert final_summary.attempted == 1


def test_discovery_worker_ignores_reachable_neighbor_already_in_kernel_cache():
    import threading
    from network.rtnetlink import AF_INET, NUD_REACHABLE, NeighborInfo

    finished = threading.Event()
    delivered = []
    neighbor = NeighborInfo(
        AF_INET, 7, "wlan0", "192.168.1.41", "aa:bb:cc:dd:ee:41",
        NUD_REACHABLE, "REACHABLE", False,
    )
    worker = IPv4DiscoveryWorker(
        lambda token, summary, error: (delivered.append((token, summary, error)), finished.set()),
        interval_seconds=60,
        probe_runner=lambda *_args, **_kwargs: ProbeSummary((), attempted=1),
        neighbor_runner=lambda *_args: (neighbor,),
    )
    worker.set_context("192.168.1.10", 24, "192.168.1.1", "cached-neighbor", interface_index=7)
    worker.start()
    assert finished.wait(2)
    worker.stop()

    assert delivered[-1][1].neighbors == ()
