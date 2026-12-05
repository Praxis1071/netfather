# Changelog

This changelog records the transition to the single-purpose live local-network monitor. Older 0.4.x functionality is historical and is not part of the current product scope.

## Unreleased — 0.5.x

### Product direction
- Define NetFather as a read-only Linux desktop application for live local-network device presence.
- Retire firewall/enforcement, parental control, profiles, rules, schedules, bandwidth control, deep scanning, traffic analysis and cross-platform CLI workflows from the product direction.
- Define a single landing-to-live-map user flow and a gateway-centered radial visualization.

### Engineering foundation
- Add a runtime dependency and Flatpak blocker audit.
- Add pure-Python rtnetlink message and attribute decoders for links, IPv4/IPv6 addresses, routes and neighbor observations.
- Add focused parser regression tests.
- Document the migration boundary between the legacy runtime and the target in-process monitoring architecture.

### Not yet complete
- Rtnetlink socket transport and live multicast event handling.
- Replacement of host ip command and legacy database/device-manager runtime dependencies.
- Removal of legacy management modules and unnecessary runtime dependencies.
- Flatpak manifest, metadata, icon and real sandbox verification.
- Full GTK visual/accessibility QA and real-network integration tests.

## Historical releases

The former 0.4.x application included broader discovery, management, policy and platform experiments. Those capabilities are retained in repository history for traceability, not promised as part of the current product.
