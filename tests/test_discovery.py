import pytest

from network.discovery import DEFAULT_MAX_TARGETS, plan_ipv4_discovery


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
