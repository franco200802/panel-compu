---
name: android-pc-dashboard-builder
description: Build, extend, or troubleshoot a local dashboard that lets a spare Android phone monitor and control a Windows PC. Use for Windows-hosted phone panels, media and volume controls, LAN pairing, and optional Claude Code or Codex activity and approvals.
---

# Android PC Dashboard Builder

Help the user turn an Android browser into a dedicated Windows control panel. For an implementation request, work in the user's repository and verify the smallest complete flow on the Windows host and the target Android client. For a design request, give a concrete build sequence with device constraints and acceptance checks.

## Choose the first working slice

1. Identify the Windows host, Android version or WebView when known, intended portrait or landscape orientation, and which controls the user needs. Inspect the current host routes, authentication, capture and media adapters, and mobile UI before changing an existing panel.
2. Serve the first screen and its API from the Windows host on the same origin. Start in the phone's browser. Add an Android wrapper when the requirements call for native dictation, kiosk behavior, gamepad input, or other Android APIs.
3. Prove one complete flow on the host, then on the phone. For example, show the current volume, issue a volume change, and render the confirmed value from Windows. Use a simulated adapter for development when the hardware is unavailable and label the results accordingly.
4. Add an adapter per requested feature. Keep the page responsive while Windows APIs, capture, or assistant calls wait. Reuse existing UI and configuration paths, including saved settings from older releases.

## Build the host and phone together

- **Windows state.** Keep slow or blocking Windows calls off the HTTP request path. Read volume through the active audio endpoint and re-resolve it after an output device change. Treat media metadata and playback control as distinct capabilities. Return the last confirmed state with an age or a disconnected status when the source is unavailable.
- **Phone client.** Use a small same-origin state snapshot and separate requests for actions. Keep one poll in flight, slow it down while the page is hidden, and refresh on resume. Preserve active input and scroll position across state updates. Verify the actual WebView or provide a basic layout and request fallback for older versions. Match touch target size to fingers and test with the keyboard open.
- **Permissions and pairing.** Keep a minimal health check separate from authenticated state, streams, and actions. Authorize each request on the host, including media art and screen streams. Use exact action identifiers and validated arguments. If a short pairing code is needed, expire and throttle pairing attempts and issue a per-device credential. Keep credentials out of URLs and logs. Check the origin of browser mutations and favor an encrypted connection or a trusted private overlay for access outside the home LAN.
- **Optional screen and input.** Start capture only while the screen view has a viewer. Bound its resolution and rate, release it after the last viewer disconnects, and test normalized pointer coordinates with Windows display scaling. Keep screen visibility and remote input distinct so a user can enable just the capability they need.

## Add assistant controls when requested

Keep provider state separate behind a common view for sessions, live activity, settings, and requests. Detect the installed version and use its documented local interface. Claude Code can report events through local hooks and usage through its status line. Codex can run panel-owned sessions through its app-server protocol. Identify the project and session explicitly when sending a prompt or decision.

Mark unsupported features as unavailable for that provider. Derive model choices, reasoning options, quota windows, and approval actions from the provider's own data. A request should show the assistant, project, operation, and scope. Tie each response to its original request ID, handle expiry or cancellation, and require a fresh user decision for a new request. Keep plan review separate from execution.

## Verify the handoff

Use [the verification playbook](references/verification.md) for host and phone checks, failure isolation, and a worked scenario. Leave the user with the URL or entry point they can use, the features verified on their device, and any behavior exercised with a fixture.
