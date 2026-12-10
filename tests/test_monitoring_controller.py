import errno
import queue
import threading
from datetime import datetime, timezone

from network.discovery import ProbeSummary
from network.interface import NetworkStatus
from network.monitoring import MonitoringController
from network.rtnetlink import (
    AF_INET,
    AF_INET6,
    AddressInfo,
    LinkInfo,
    RouteInfo,
    NUD_REACHABLE,
    NUD_STALE,
    NeighborInfo,
    NetlinkSnapshot,
)


def _neighbor(ip, state, *, mac="aa:bb:cc:dd:ee:01", interface="wlan0"):
    return NeighborInfo(
        family=AF_INET,
        interface_index=3,
        interface=interface,
        address=ip,
        mac=mac,
        state=state,
        state_name="REACHABLE" if state == NUD_REACHABLE else "STALE",
        deleted=False,
    )


def test_controller_exposes_scan_confirmed_reachable_and_unknown_records():
    controller = MonitoringController()
    controller._context = ("wlan0", "192.168.1.0/24", "192.168.1.1")
    controller._apply_neighbor(_neighbor("192.168.1.20", NUD_REACHABLE), now=10.0, from_scan=True)
    controller._apply_neighbor(_neighbor("192.168.1.21", NUD_STALE, mac="aa:bb:cc:dd:ee:02"), now=10.0, from_scan=True)

    snapshot = controller._make_snapshot(NetworkStatus(interface="wlan0"))

    assert snapshot.online_count == 1
    assert snapshot.unknown_count == 1
    assert snapshot.devices[0].ip == "192.168.1.20"
    assert snapshot.devices[0].status == "online"
    assert snapshot.devices[1].status == "unknown"


def test_controller_requires_failed_neighbor_evidence_before_offline():
    from network.rtnetlink import NUD_FAILED

    controller = MonitoringController(offline_after_seconds=45)
    controller._apply_neighbor(_neighbor("192.168.1.20", NUD_REACHABLE), now=10.0, from_scan=True)
    failed = NeighborInfo(
        AF_INET, 3, "wlan0", "192.168.1.20", "aa:bb:cc:dd:ee:01",
        NUD_FAILED, "FAILED", False,
    )

    # A stale/missing cache entry becomes unknown, not falsely offline.
    controller._age_records(now=56.0)
    assert next(iter(controller._records.values())).status == "unknown"

    controller._apply_neighbor(failed, now=57.0, from_scan=True)
    controller._age_records(now=57.0)
    assert next(iter(controller._records.values())).status == "offline"


def test_controller_keeps_existing_state_when_snapshot_source_fails(monkeypatch):
    controller = MonitoringController()
    controller._apply_neighbor(_neighbor("192.168.1.20", NUD_REACHABLE), now=10.0, from_scan=True)

    class BrokenClient:
        def get_snapshot(self):
            raise OSError("kernel source unavailable")

    controller.client_factory = BrokenClient
    controller._reconcile()

    assert controller.snapshot is not None
    assert controller.snapshot.error == "kernel source unavailable"
    assert controller.snapshot.devices[0].status == "online"


def test_controller_does_not_mix_records_across_network_contexts():
    controller = MonitoringController()
    first = NetlinkSnapshot()
    controller._context = controller._context_for(
        NetworkStatus(interface="wlan0", local_ip="192.168.1.10",
                      gateway="192.168.1.1", prefix_length=24)
    )
    controller._apply_neighbor(_neighbor("192.168.1.20", NUD_REACHABLE), now=10.0, from_scan=True)

    changed = controller._context_for(
        NetworkStatus(interface="wlan0", local_ip="10.0.0.10",
                      gateway="10.0.0.1", prefix_length=24)
    )
    if changed != controller._context:
        controller._records.clear()
    controller._context = changed

    assert controller._records == {}


def test_controller_preserves_presence_across_dhcp_change_in_same_subnet():
    first = NetlinkSnapshot(
        links=(LinkInfo(3, "wlan0", 1, 1, True),),
        addresses=(AddressInfo(AF_INET, 3, "wlan0", "192.168.1.10", 24, 0),),
        routes=(RouteInfo(
            AF_INET, 3, "wlan0", "0.0.0.0/0", "192.168.1.1",
            None, 0, 254, 10, True,
        ),),
        neighbors=(NeighborInfo(
            AF_INET, 3, "wlan0", "192.168.1.20",
            "aa:bb:cc:dd:ee:01", NUD_REACHABLE, "REACHABLE", False,
        ),),
    )
    # A DHCP address renewal changes the host address but leaves the
    # interface, subnet and gateway unchanged. The next dump need not contain
    # every neighbor that was present in the preceding dump.
    second = NetlinkSnapshot(
        links=(LinkInfo(3, "wlan0", 1, 1, True),),
        addresses=(AddressInfo(AF_INET, 3, "wlan0", "192.168.1.99", 24, 0),),
        routes=(RouteInfo(
            AF_INET, 3, "wlan0", "0.0.0.0/0", "192.168.1.1",
            None, 0, 254, 10, True,
        ),),
    )
    snapshots = iter((first, second))

    class FakeClient:
        def get_snapshot(self):
            return next(snapshots)

    controller = MonitoringController(client_factory=FakeClient)
    controller._apply_neighbor(_neighbor("192.168.1.20", NUD_REACHABLE), now=10.0, from_scan=True)
    controller._reconcile()
    previous_record = next(iter(controller._records.values()))

    controller._reconcile()

    assert controller.snapshot.network.local_ip == "192.168.1.99"
    assert len(controller._records) == 1
    record = next(iter(controller._records.values()))
    assert record is previous_record
    assert record.addresses == {"192.168.1.20"}
    assert record.status == "online"


def test_reconcile_resets_device_records_when_interface_index_changes():
    first = NetlinkSnapshot(
        links=(LinkInfo(3, "wlan0", 1, 1, True),),
        addresses=(AddressInfo(AF_INET, 3, "wlan0", "192.168.1.10", 24, 0),),
        routes=(RouteInfo(
            AF_INET, 3, "wlan0", "0.0.0.0/0", "192.168.1.1",
            None, 0, 254, 10, True,
        ),),
        neighbors=(NeighborInfo(
            AF_INET, 3, "wlan0", "192.168.1.20",
            "aa:bb:cc:dd:ee:01", NUD_REACHABLE, "REACHABLE", False,
        ),),
    )
    second = NetlinkSnapshot(
        links=(LinkInfo(7, "wlan0", 1, 1, True),),
        addresses=(AddressInfo(AF_INET, 7, "wlan0", "192.168.1.10", 24, 0),),
        routes=(RouteInfo(
            AF_INET, 7, "wlan0", "0.0.0.0/0", "192.168.1.1",
            None, 0, 254, 10, True,
        ),),
        neighbors=(NeighborInfo(
            AF_INET, 7, "wlan0", "192.168.1.20",
            "aa:bb:cc:dd:ee:01", NUD_REACHABLE, "REACHABLE", False,
        ),),
    )
    snapshots = iter((first, second))

    class FakeClient:
        def get_snapshot(self):
            return next(snapshots)

    controller = MonitoringController(client_factory=FakeClient)
    controller._apply_neighbor(_neighbor("192.168.1.20", NUD_REACHABLE), now=10.0, from_scan=True)
    controller._reconcile()
    assert len(controller._records) == 1
    assert next(iter(controller._records.values())).interface_index == 3

    controller._reconcile()

    assert controller._active_interface_index == 7
    assert controller._records == {}  # A new interface requires a fresh active scan.


def test_controller_start_stop_owns_event_socket_and_publishes_snapshot():
    opened = threading.Event()
    closed = threading.Event()
    published = threading.Event()

    class FakeEventSocket:
        def open(self):
            opened.set()

        def receive(self, timeout=None):
            threading.Event().wait(timeout or 0)
            return ()

        def close(self):
            closed.set()

    class FakeClient:
        def get_snapshot(self):
            return NetlinkSnapshot()

    controller = MonitoringController(
        interval_seconds=30,
        client_factory=FakeClient,
        event_socket_factory=FakeEventSocket,
        on_snapshot=lambda _snapshot: published.set(),
    )
    controller.start()
    assert opened.wait(timeout=2)
    assert published.wait(timeout=2)
    controller.stop()

    assert closed.is_set()
    assert not controller.running
    assert controller.snapshot is None
    assert controller._records == {}


def test_deletion_hint_does_not_create_a_phantom_device():
    controller = MonitoringController()
    deleted = _neighbor("192.168.1.90", NUD_REACHABLE)
    object.__setattr__(deleted, "deleted", True)

    controller._apply_neighbor(deleted, now=10.0, from_scan=True)

    assert controller._records == {}


def test_failed_neighbor_updates_existing_state_without_resetting_grace():
    from network.rtnetlink import NUD_FAILED

    controller = MonitoringController(offline_after_seconds=45)
    controller._apply_neighbor(_neighbor("192.168.1.20", NUD_REACHABLE), now=10.0, from_scan=True)
    failed = NeighborInfo(
        family=AF_INET,
        interface_index=3,
        interface="wlan0",
        address="192.168.1.20",
        mac="aa:bb:cc:dd:ee:01",
        state=NUD_FAILED,
        state_name="FAILED",
        deleted=False,
    )

    controller._apply_neighbor(failed, now=20.0, from_scan=True)

    record = next(iter(controller._records.values()))
    assert record.state == "FAILED"
    assert record.status == "online"
    assert record.last_seen_monotonic == 10.0


def test_reconcile_does_not_show_cached_neighbors_before_active_discovery():
    snapshot = NetlinkSnapshot(
        links=(
            LinkInfo(2, "wlan0", 1, 1, True),
            LinkInfo(3, "eth0", 1, 1, True),
        ),
        addresses=(
            AddressInfo(AF_INET, 2, "wlan0", "192.168.1.10", 24, 0),
            AddressInfo(AF_INET, 3, "eth0", "10.0.0.10", 24, 0),
        ),
        routes=(
            RouteInfo(AF_INET, 2, "wlan0", "0.0.0.0/0", "192.168.1.1", None, 0, 254, 10, True),
            RouteInfo(AF_INET, 3, "eth0", "0.0.0.0/0", "10.0.0.1", None, 0, 254, 100, True),
        ),
        neighbors=(
            NeighborInfo(AF_INET, 2, "wlan0", "192.168.1.20", "aa:bb:cc:dd:ee:20",
                         NUD_REACHABLE, "REACHABLE", False),
            NeighborInfo(AF_INET, 3, "eth0", "10.0.0.20", "aa:bb:cc:dd:ee:30",
                         NUD_REACHABLE, "REACHABLE", False),
        ),
    )

    class FakeClient:
        def get_snapshot(self):
            return snapshot

    controller = MonitoringController(client_factory=FakeClient)
    controller._reconcile()

    assert controller.snapshot.network.interface == "wlan0"
    assert controller.snapshot.devices == ()
    assert controller._records == {}


def test_event_stream_failure_falls_back_and_reconciles_immediately():
    reconciled_twice = threading.Event()
    closed = threading.Event()
    calls = []

    class BrokenEventSocket:
        def open(self):
            pass

        def receive(self, timeout=None):
            raise ValueError("malformed event datagram")

        def close(self):
            closed.set()

    class CountingClient:
        def get_snapshot(self):
            calls.append(1)
            if len(calls) >= 2:
                reconciled_twice.set()
            return NetlinkSnapshot()

    controller = MonitoringController(
        interval_seconds=60,
        client_factory=CountingClient,
        event_socket_factory=BrokenEventSocket,
    )
    controller.start()
    try:
        assert reconciled_twice.wait(timeout=2)
        assert closed.is_set()
        assert controller.snapshot is not None
    finally:
        controller.stop()


def test_reconciliation_does_not_import_cached_devices_from_any_interface():
    from network.rtnetlink import AddressInfo, LinkInfo, RouteInfo

    snapshot = NetlinkSnapshot(
        links=(
            LinkInfo(2, "eth0", 1, 1, True),
            LinkInfo(3, "wlan0", 1, 1, True),
        ),
        addresses=(
            AddressInfo(AF_INET, 2, "eth0", "10.10.0.2", 24, 0),
            AddressInfo(AF_INET, 3, "wlan0", "192.168.1.2", 24, 0),
        ),
        routes=(
            RouteInfo(AF_INET, 3, "wlan0", "0.0.0.0/0", "192.168.1.1",
                      "192.168.1.2", 0, 254, 10, True),
        ),
        neighbors=(
            _neighbor("192.168.1.20", NUD_REACHABLE),
            NeighborInfo(AF_INET, 2, "eth0", "10.10.0.20",
                         "aa:bb:cc:dd:ee:20", NUD_REACHABLE, "REACHABLE", False),
        ),
    )

    class FakeClient:
        def get_snapshot(self):
            return snapshot

    controller = MonitoringController(client_factory=FakeClient)
    controller._reconcile()

    assert controller.snapshot.network.interface == "wlan0"
    assert controller.snapshot.devices == ()
    assert controller._records == {}


def test_neighbor_event_resolves_interface_name_before_filtering():
    from network.rtnetlink import NetlinkMessage, RTM_NEWNEIGH

    controller = MonitoringController()
    controller._active_interface = "wlan0"
    controller._active_interface_index = 3
    controller._interface_names = {3: "wlan0"}
    fixed = __import__("struct").pack("=BBHiHBB", AF_INET, 0, 0, 3,
                                       NUD_REACHABLE, 0, 0)
    attr_value = __import__("socket").inet_pton(AF_INET, "192.168.1.25")
    attr = __import__("struct").pack("=HH", 4 + len(attr_value), 1) + attr_value
    attr += b"\\0" * ((-len(attr)) % 4)
    payload = fixed + attr
    message = NetlinkMessage(16 + len(payload), RTM_NEWNEIGH, 0, 0, 0, payload)

    controller._handle_event(message)
    assert controller._records == {}

    controller._active_interface_index = 4
    controller._handle_event(message)
    assert controller._records == {}


def test_deleted_neighbor_becomes_unknown_not_offline_after_grace():
    controller = MonitoringController(offline_after_seconds=45)
    controller._apply_neighbor(_neighbor("192.168.1.20", NUD_REACHABLE), now=10.0, from_scan=True)
    deleted = NeighborInfo(
        AF_INET, 3, "wlan0", "192.168.1.20", "aa:bb:cc:dd:ee:01",
        NUD_REACHABLE, "REACHABLE", True,
    )

    controller._apply_neighbor(deleted, now=60.0, from_scan=True)
    controller._age_records(now=60.0)

    record = next(iter(controller._records.values()))
    assert record.status == "unknown"
    assert record.addresses == set()


def test_deleted_neighbor_without_lladdr_removes_unique_address_owner():
    controller = MonitoringController()
    controller._apply_neighbor(_neighbor("192.168.1.20", NUD_REACHABLE), now=10.0, from_scan=True)
    deleted = NeighborInfo(
        AF_INET, 3, "wlan0", "192.168.1.20", None,
        NUD_REACHABLE, "REACHABLE", True,
    )

    controller._apply_neighbor(deleted, now=20.0, from_scan=True)

    assert len(controller._records) == 1
    record = next(iter(controller._records.values()))
    assert record.mac == "aa:bb:cc:dd:ee:01"
    assert record.addresses == set()
    assert record.status == "online"


def test_failed_neighbor_with_new_mac_does_not_steal_current_ip_mapping():
    from network.rtnetlink import NUD_FAILED

    controller = MonitoringController()
    controller._apply_neighbor(
        _neighbor("192.168.1.20", NUD_REACHABLE, mac="aa:bb:cc:dd:ee:01"),
        now=10.0,
        from_scan=True,
    )
    failed = NeighborInfo(
        AF_INET, 3, "wlan0", "192.168.1.20", "aa:bb:cc:dd:ee:02",
        NUD_FAILED, "FAILED", False,
    )

    controller._apply_neighbor(failed, now=20.0, from_scan=True)

    assert len(controller._records) == 1
    record = next(iter(controller._records.values()))
    assert record.mac == "aa:bb:cc:dd:ee:01"
    assert record.addresses == {"192.168.1.20"}
    assert record.status == "online"


def test_controller_ignores_proxy_neighbor_entries():
    from network.rtnetlink import NTF_PROXY

    proxy = NeighborInfo(
        AF_INET, 3, "wlan0", "192.168.1.99", "aa:bb:cc:dd:ee:99",
        NUD_REACHABLE, "REACHABLE", False, flags=NTF_PROXY,
    )
    controller = MonitoringController()

    controller._apply_neighbor(proxy, now=10.0, from_scan=True)

    assert controller._records == {}



def test_controller_self_stop_cleans_session_before_restart():
    first_snapshot = threading.Event()
    second_snapshot = threading.Event()

    class FakeEventSocket:
        def open(self):
            pass

        def receive(self, timeout=None):
            threading.Event().wait(timeout or 0)
            return ()

        def close(self):
            pass

    class FakeClient:
        def get_snapshot(self):
            return NetlinkSnapshot()

    controller = MonitoringController(
        interval_seconds=30,
        client_factory=FakeClient,
        event_socket_factory=FakeEventSocket,
    )

    def stop_from_worker(snapshot):
        if not first_snapshot.is_set():
            controller.stop()
            first_snapshot.set()
        else:
            second_snapshot.set()

    controller.subscribe(stop_from_worker)
    controller._apply_neighbor(
        _neighbor("192.168.1.44", NUD_REACHABLE), now=10.0,
        from_scan=True,
    )

    controller.start()
    assert first_snapshot.wait(timeout=2)
    first_thread = controller._thread
    assert first_thread is not None
    first_thread.join(timeout=2)
    assert not first_thread.is_alive()
    assert controller.snapshot is None
    assert controller._records == {}

    controller.start()
    try:
        assert second_snapshot.wait(timeout=2)
        assert controller.snapshot is not None
        assert controller.snapshot.devices == ()
    finally:
        controller.stop()



def test_controller_requests_reconciliation_after_nlmsg_overrun():
    from network.rtnetlink import NLMSG_OVERRUN, NetlinkMessage

    controller = MonitoringController()
    controller._refresh.clear()

    controller._handle_event(
        NetlinkMessage(16, NLMSG_OVERRUN, 0, 0, 0, b"")
    )

    assert controller._refresh.is_set()


def test_event_stream_enobufs_falls_back_and_reconciles_immediately():
    reconciled_twice = threading.Event()
    closed = threading.Event()
    calls = []

    class OverflowEventSocket:
        def open(self):
            pass

        def receive(self, timeout=None):
            raise OSError(errno.ENOBUFS, "netlink receive queue overflow")

        def close(self):
            closed.set()

    class CountingClient:
        def get_snapshot(self):
            calls.append(1)
            if len(calls) >= 2:
                reconciled_twice.set()
            return NetlinkSnapshot()

    controller = MonitoringController(
        interval_seconds=60,
        client_factory=CountingClient,
        event_socket_factory=OverflowEventSocket,
    )
    controller.start()
    try:
        assert reconciled_twice.wait(timeout=2)
        assert closed.is_set()
        assert controller.snapshot is not None
        assert "Kernel event stream interrupted" in controller.snapshot.warnings[0]
    finally:
        controller.stop()



def test_controller_start_stop_is_idempotent_and_restartable():
    snapshots = queue.Queue()
    sockets = []

    class FakeEventSocket:
        def __init__(self):
            self.closed = False

        def open(self):
            pass

        def receive(self, timeout=None):
            threading.Event().wait(timeout or 0)
            return ()

        def close(self):
            self.closed = True

    class FakeClient:
        def get_snapshot(self):
            return NetlinkSnapshot()

    def make_event_socket():
        event_socket = FakeEventSocket()
        sockets.append(event_socket)
        return event_socket

    controller = MonitoringController(
        interval_seconds=60,
        client_factory=FakeClient,
        event_socket_factory=make_event_socket,
        on_snapshot=snapshots.put,
    )

    controller.start()
    assert snapshots.get(timeout=2) is not None
    first_thread = controller._thread
    controller.start()
    assert controller._thread is first_thread
    assert len(sockets) == 1

    controller.stop()
    assert sockets[0].closed
    assert not controller.running
    assert controller.snapshot is None
    controller.stop()

    controller.start()
    try:
        assert snapshots.get(timeout=2) is not None
        assert len(sockets) == 2
        assert controller.running
    finally:
        controller.stop()

    assert sockets[1].closed
    assert not controller.running
    assert controller.snapshot is None


def test_controller_promotes_ip_only_record_when_mac_becomes_available():
    controller = MonitoringController()
    controller._apply_neighbor(
        _neighbor("192.168.1.20", NUD_REACHABLE, mac=None), now=10.0,
        from_scan=True,
    )

    controller._apply_neighbor(
        _neighbor("192.168.1.20", NUD_REACHABLE), now=11.0,
        from_scan=True,
    )

    snapshot = controller._make_snapshot(NetworkStatus(interface="wlan0"))
    assert len(snapshot.devices) == 1
    assert snapshot.devices[0].mac == "aa:bb:cc:dd:ee:01"
    assert snapshot.devices[0].addresses == ("192.168.1.20",)
    assert snapshot.devices[0].status == "online"


def test_controller_merges_ip_only_record_into_existing_mac_identity():
    controller = MonitoringController()
    controller._apply_neighbor(
        _neighbor("192.168.1.20", NUD_STALE, mac=None), now=10.0,
        from_scan=True,
    )
    controller._apply_neighbor(
        _neighbor("192.168.1.21", NUD_REACHABLE), now=11.0,
        from_scan=True,
    )

    controller._apply_neighbor(
        _neighbor("192.168.1.20", NUD_REACHABLE), now=12.0,
        from_scan=True,
    )

    snapshot = controller._make_snapshot(NetworkStatus(interface="wlan0"))
    assert len(snapshot.devices) == 1
    assert snapshot.devices[0].mac == "aa:bb:cc:dd:ee:01"
    assert set(snapshot.devices[0].addresses) == {
        "192.168.1.20", "192.168.1.21"
    }


def test_controller_keeps_known_mac_when_neighbor_update_omits_lladdr():
    controller = MonitoringController()
    controller._apply_neighbor(
        _neighbor("192.168.1.20", NUD_REACHABLE), now=10.0,
        from_scan=True,
    )

    controller._apply_neighbor(
        _neighbor("192.168.1.20", NUD_STALE, mac=None), now=11.0,
        from_scan=True,
    )

    snapshot = controller._make_snapshot(NetworkStatus(interface="wlan0"))
    assert len(snapshot.devices) == 1
    assert snapshot.devices[0].mac == "aa:bb:cc:dd:ee:01"
    assert snapshot.devices[0].addresses == ("192.168.1.20",)


def test_controller_moves_address_when_neighbor_mac_changes_without_merging_devices():
    controller = MonitoringController()
    controller._apply_neighbor(
        _neighbor("192.168.1.20", NUD_REACHABLE, mac="aa:bb:cc:dd:ee:01"),
        now=10.0,
        from_scan=True,
    )
    controller._apply_neighbor(
        _neighbor("192.168.1.21", NUD_REACHABLE, mac="aa:bb:cc:dd:ee:01"),
        now=11.0,
        from_scan=True,
    )

    controller._apply_neighbor(
        _neighbor("192.168.1.20", NUD_REACHABLE, mac="aa:bb:cc:dd:ee:02"),
        now=12.0,
        from_scan=True,
    )

    snapshot = controller._make_snapshot(NetworkStatus(interface="wlan0"))
    devices_by_mac = {device.mac: set(device.addresses) for device in snapshot.devices}
    assert devices_by_mac == {
        "aa:bb:cc:dd:ee:01": {"192.168.1.21"},
        "aa:bb:cc:dd:ee:02": {"192.168.1.20"},
    }


def test_controller_ignores_lladdr_missing_update_with_ambiguous_identity():
    controller = MonitoringController()
    controller._apply_neighbor(
        _neighbor("192.168.1.20", NUD_REACHABLE, mac="aa:bb:cc:dd:ee:01"),
        now=10.0,
        from_scan=True,
    )
    controller._apply_neighbor(
        _neighbor("192.168.1.21", NUD_REACHABLE, mac="aa:bb:cc:dd:ee:02"),
        now=11.0,
        from_scan=True,
    )
    # Simulate conflicting historical ownership for the same IP.
    controller._records["3:aa:bb:cc:dd:ee:02"].addresses.add("192.168.1.20")
    before = {
        key: set(record.addresses)
        for key, record in controller._records.items()
    }

    controller._apply_neighbor(
        _neighbor("192.168.1.20", NUD_STALE, mac=None),
        now=12.0,
        from_scan=True,
    )

    after = {
        key: set(record.addresses)
        for key, record in controller._records.items()
    }
    assert after == before



def test_link_address_and_route_events_request_network_reconciliation():
    from network.rtnetlink import (
        NetlinkMessage,
        RTM_NEWLINK, RTM_DELLINK,
        RTM_NEWADDR, RTM_DELADDR,
        RTM_NEWROUTE, RTM_DELROUTE,
    )

    controller = MonitoringController()

    for message_type in (
        RTM_NEWLINK, RTM_DELLINK,
        RTM_NEWADDR, RTM_DELADDR,
        RTM_NEWROUTE, RTM_DELROUTE,
    ):
        controller._refresh.clear()
        controller._handle_event(
            NetlinkMessage(16, message_type, 0, 0, 0, b"")
        )
        assert controller._refresh.is_set()

def test_event_socket_factory_failure_keeps_periodic_monitoring_active():
    snapshots = queue.Queue()
    calls = []

    class FakeClient:
        def get_snapshot(self):
            calls.append(1)
            return NetlinkSnapshot()

    def broken_event_socket_factory():
        raise OSError(errno.EMFILE, "too many open files")

    controller = MonitoringController(
        interval_seconds=0.01,
        client_factory=FakeClient,
        event_socket_factory=broken_event_socket_factory,
        on_snapshot=snapshots.put,
    )
    controller.start()
    try:
        first = snapshots.get(timeout=2)
        second = snapshots.get(timeout=2)

        assert len(calls) >= 2
        assert first.event_monitoring is False
        assert second.event_monitoring is False
        assert "Kernel event subscription unavailable" in second.warnings[0]
        assert "too many open files" in second.warnings[0]
        assert controller.running
    finally:
        controller.stop()

def test_controller_stop_completes_when_event_socket_close_raises(caplog):
    published = threading.Event()

    class BrokenCloseEventSocket:
        def open(self):
            pass

        def receive(self, timeout=None):
            threading.Event().wait(timeout or 0)
            return ()

        def close(self):
            raise OSError(errno.EBADF, "socket already closed")

    class FakeClient:
        def get_snapshot(self):
            return NetlinkSnapshot()

    controller = MonitoringController(
        interval_seconds=60,
        client_factory=FakeClient,
        event_socket_factory=BrokenCloseEventSocket,
        on_snapshot=lambda _snapshot: published.set(),
    )
    controller.start()
    assert published.wait(timeout=2)

    controller.stop()

    assert not controller.running
    assert controller.snapshot is None
    assert "Unable to close rtnetlink event socket" in caplog.text

def test_controller_tracks_reachable_ipv6_neighbor():
    neighbor = NeighborInfo(
        AF_INET6, 3, "wlan0", "fe80::20", "aa:bb:cc:dd:ee:20",
        NUD_REACHABLE, "REACHABLE", False,
    )
    controller = MonitoringController()

    controller._apply_neighbor(neighbor, now=10.0, from_scan=True)

    snapshot = controller._make_snapshot(NetworkStatus(interface="wlan0"))
    assert len(snapshot.devices) == 1
    assert snapshot.devices[0].addresses == ("fe80::20",)
    assert snapshot.devices[0].mac == "aa:bb:cc:dd:ee:20"
    assert snapshot.devices[0].status == "online"


def test_controller_groups_ipv4_and_ipv6_neighbors_with_same_mac():
    ipv4 = NeighborInfo(
        AF_INET, 3, "wlan0", "192.168.1.20", "aa:bb:cc:dd:ee:20",
        NUD_REACHABLE, "REACHABLE", False,
    )
    ipv6 = NeighborInfo(
        AF_INET6, 3, "wlan0", "fe80::20", "aa:bb:cc:dd:ee:20",
        NUD_REACHABLE, "REACHABLE", False,
    )
    controller = MonitoringController()

    controller._apply_neighbor(ipv4, now=10.0, from_scan=True)
    controller._apply_neighbor(ipv6, now=11.0, from_scan=True)

    snapshot = controller._make_snapshot(NetworkStatus(interface="wlan0"))
    assert len(snapshot.devices) == 1
    assert set(snapshot.devices[0].addresses) == {
        "192.168.1.20", "fe80::20"
    }
    assert snapshot.devices[0].status == "online"


def test_ipv6_neighbor_deletion_removes_only_ipv6_address_from_dual_stack_device():
    ipv4 = NeighborInfo(
        AF_INET, 3, "wlan0", "192.168.1.20", "aa:bb:cc:dd:ee:20",
        NUD_REACHABLE, "REACHABLE", False,
    )
    ipv6 = NeighborInfo(
        AF_INET6, 3, "wlan0", "fe80::20", "aa:bb:cc:dd:ee:20",
        NUD_REACHABLE, "REACHABLE", False,
    )
    deleted_ipv6 = NeighborInfo(
        AF_INET6, 3, "wlan0", "fe80::20", "aa:bb:cc:dd:ee:20",
        NUD_REACHABLE, "REACHABLE", True,
    )
    controller = MonitoringController()

    controller._apply_neighbor(ipv4, now=10.0, from_scan=True)
    controller._apply_neighbor(ipv6, now=11.0, from_scan=True)
    controller._apply_neighbor(deleted_ipv6, now=12.0, from_scan=True)

    snapshot = controller._make_snapshot(NetworkStatus(interface="wlan0"))
    assert len(snapshot.devices) == 1
    assert snapshot.devices[0].addresses == ("192.168.1.20",)
    assert snapshot.devices[0].status == "online"


def test_active_probe_result_enters_inventory_and_is_promoted_to_mac_identity():
    controller = MonitoringController(offline_after_seconds=45)
    network = NetworkStatus(
        interface="wlan0", local_ip="192.168.1.10",
        gateway="192.168.1.1", prefix_length=24,
    )
    context = controller._context_for(network, 3)
    token = (
        context, network.local_ip, network.prefix_length, network.gateway, None, 3
    )
    controller._context = context
    controller._discovery_context_token = token
    controller._active_interface = "wlan0"
    controller._active_interface_index = 3

    controller._queue_discovery_result(
        token,
        ProbeSummary(("192.168.1.20",), attempted=1),
        None,
    )
    controller._drain_discovery_results()

    snapshot = controller.snapshot
    assert snapshot is not None
    assert snapshot.online_count == 1
    assert snapshot.devices[0].ip == "192.168.1.20"
    assert snapshot.devices[0].mac is None
    assert snapshot.devices[0].state == "ICMP_ECHO_REPLY"

    controller._apply_neighbor(
        _neighbor("192.168.1.20", NUD_REACHABLE), now=20.0,
        from_scan=True,
    )
    snapshot = controller._make_snapshot(network)
    assert len(snapshot.devices) == 1
    assert snapshot.devices[0].mac == "aa:bb:cc:dd:ee:01"
    assert snapshot.devices[0].addresses == ("192.168.1.20",)


def test_active_probe_timeout_never_marks_device_offline():
    controller = MonitoringController(offline_after_seconds=45)
    controller._active_interface = "wlan0"
    controller._active_interface_index = 3
    controller._apply_probe_result("192.168.1.20", now=10.0)

    controller._age_records(now=56.0)

    record = next(iter(controller._records.values()))
    assert record.status == "unknown"
    assert record.status != "offline"


def test_discovery_results_from_previous_network_context_are_ignored():
    controller = MonitoringController()
    old_network = NetworkStatus(
        interface="wlan0", local_ip="192.168.1.10",
        gateway="192.168.1.1", prefix_length=24,
    )
    new_network = NetworkStatus(
        interface="wlan0", local_ip="192.168.1.99",
        gateway="192.168.1.1", prefix_length=24,
    )
    controller._context = controller._context_for(new_network, 3)
    assert controller._context == controller._context_for(old_network, 3)
    controller._discovery_context_token = (
        controller._context, new_network.local_ip, new_network.prefix_length,
        new_network.gateway, None, 3
    )
    controller._active_interface = "wlan0"
    controller._active_interface_index = 3
    controller._queue_discovery_result(
        (
            controller._context, old_network.local_ip, old_network.prefix_length,
            old_network.gateway, None, 3
        ),
        ProbeSummary(("192.168.1.20",), attempted=1),
        None,
    )

    controller._drain_discovery_results()

    assert controller._records == {}


def test_successful_active_probe_overrides_stale_failed_neighbor_evidence():
    controller = MonitoringController(offline_after_seconds=45)
    controller._active_interface = "wlan0"
    controller._active_interface_index = 3
    controller._apply_neighbor(
        _neighbor("192.168.1.20", NUD_REACHABLE), now=10.0,
        from_scan=True,
    )
    record = next(iter(controller._records.values()))
    # A previous NUD failure is stale once a fresh positive probe arrives.
    record.state = "FAILED"
    record.status = "offline"

    controller._apply_probe_result("192.168.1.20", now=11.0)
    controller._age_records(now=57.0)

    assert record.status == "unknown"
    assert record.state == "ICMP_ECHO_REPLY"


def test_queued_discovery_result_does_not_force_unrelated_kernel_snapshot():
    from network.discovery import ProbeSummary

    controller = MonitoringController()
    controller._refresh.clear()

    controller._queue_discovery_result(
        ("context",), ProbeSummary(("192.0.2.2",), attempted=1), None
    )

    assert not controller._refresh.is_set()


def test_discovery_address_selection_prefers_usable_link_local_ipv6():
    from network.monitoring import _discovery_interface_addresses
    from network.rtnetlink import (
        AF_INET,
        AF_INET6,
        IFA_F_TENTATIVE,
        AddressInfo,
        NetlinkSnapshot,
    )

    network = NetworkStatus(
        interface="wlan0", local_ip="2001:db8::10",
        gateway="fe80::1", prefix_length=64,
    )
    snapshot = NetlinkSnapshot(addresses=(
        AddressInfo(AF_INET, 7, "wlan0", "192.168.1.10", 24, 0, 0),
        AddressInfo(AF_INET6, 7, "wlan0", "fe80::10", 64, 0, 0),
        AddressInfo(AF_INET6, 7, "wlan0", "fe80::20", 64, 0, IFA_F_TENTATIVE),
    ))

    assert _discovery_interface_addresses(snapshot, network, 7) == (
        "192.168.1.10", 24, None, "fe80::10"
    )


def test_controller_adds_arp_discovered_host_even_without_icmp_echo_reply():
    controller = MonitoringController()
    controller._active_interface = "wlan0"
    controller._active_interface_index = 7
    neighbor = NeighborInfo(
        AF_INET, 7, "wlan0", "192.168.1.40", "aa:bb:cc:dd:ee:40",
        NUD_REACHABLE, "REACHABLE", False,
    )

    controller._discovery_context_token = "active-scan"
    controller._queue_discovery_result(
        "active-scan",
        ProbeSummary((), attempted=1, neighbors=(neighbor,)),
        None,
    )
    controller._drain_discovery_results()

    assert len(controller.snapshot.devices) == 1
    device = controller.snapshot.devices[0]
    assert device.ip == "192.168.1.40"
    assert device.mac == "aa:bb:cc:dd:ee:40"
    assert device.status == "online"
    assert device.discovery_method == "ARP"


def test_cached_neighbor_is_not_added_until_active_scan_confirms_it():
    controller = MonitoringController()
    controller._active_interface = "wlan0"
    controller._active_interface_index = 3
    cached = _neighbor("192.168.1.77", NUD_REACHABLE)
    controller._apply_neighbor(cached, now=10.0, from_scan=False)
    assert controller._make_snapshot(NetworkStatus(interface="wlan0")).devices == ()
    assert controller._records == {}
    controller._apply_neighbor(cached, now=11.0, from_scan=True)
    snapshot = controller._make_snapshot(NetworkStatus(interface="wlan0"))
    assert len(snapshot.devices) == 1
    assert snapshot.devices[0].discovery_method == "ARP"
