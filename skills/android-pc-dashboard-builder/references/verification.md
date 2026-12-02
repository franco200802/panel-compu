# Windows and Android verification

Use the smallest environment that can prove each behavior. Test network reachability before credentials, credentials before actions, and actions before adding more features.

## Locate the failing layer

| Symptom | Check | Evidence to capture |
|---|---|---|
| The server works on Windows and the phone times out | Confirm the listener is reachable on the intended private interface. Check the phone's Wi-Fi, guest-network isolation, and the inbound rule for the Windows private profile. | Local health response, intended host address, and a phone health response or timeout. |
| Chrome opens the panel and the Android wrapper stays blank | Test the identical URL through the wrapper. Inspect transport restrictions, WebView version, console errors, and asset responses. | The first failed resource or script and whether a basic page opens. |
| An action succeeds in the API and the slider jumps back | Compare the action acknowledgement with a fresh read of the Windows endpoint. Look for stale poll data and device changes. | Before, requested, and confirmed values, with the active device. |
| Metadata appears but play or pause does nothing | Identify the active Windows media session and check that the selected app supports the operation. | Active player, available operations, and playback state after the request. |
| The panel gets slow after leaving the screen tab | Check whether capture and stream requests stop when the last viewer leaves. Throttle the stream and test background and foreground transitions. | Requests and capture activity before and after leaving the tab. |
| An assistant request lands on the wrong project | Check the selected thread or session ID in the outgoing request and verify the provider's acknowledgement. | Provider, intended project, and the session ID used by both sides. |
| Two phones can answer one approval | Race two decisions against one request ID. The host should apply one decision and report the request as resolved to both clients. | One committed decision and a terminal state visible from both clients. |

## Check before handing over

- Open the panel on Windows, then on the Android device at the intended orientation. Test the largest controls with the keyboard open.
- Exercise a read and an actual requested action. Compare displayed state with the corresponding Windows state after a refresh and reconnect.
- Verify that an unpaired browser cannot read private state, open a stream, or change anything. Pair a test device and confirm access is scoped to that credential.
- Interrupt one slow operation or disconnect a provider. Check that the rest of the panel stays responsive and that stale state is clearly marked.
- For a widget board, add, remove and reorder widgets on the phone, reload the panel and confirm the layout came back from the host. Mix wide and narrow widgets and check for gaps.
- For process control, start a harmless process of your own (for example a long `ping`), close it from the phone, and confirm the host refuses a Windows component such as `explorer.exe`.
- For a calendar, serve a test `.ics` locally with a weekly recurring event, a skipped date, a moved instance, an all-day event and a UTC time. Check each one on the phone, then remove the link.
- For assistant controls, open two sessions and prove isolation. Test a streamed response and the approval path using a harmless operation or a simulated provider event. Identify the kind of test in the handoff.

## Worked scenario

**Request**  
“I have an old Android phone and a Windows PC on the same Wi-Fi. Build a landscape panel for volume and now playing. I want room for Codex controls later.”

**Implementation outline**

1. Serve a landscape dashboard from the Windows host. Put current song and playback status on one side and the master volume slider on the other. Show an explicit idle state when Windows has no active media session.
2. Give the host a health route and device pairing. Read audio and media through separate adapters. Publish one small authenticated snapshot and accept volume changes through a dedicated action with a numeric range. Return the confirmed Windows value and protect a slider drag from incoming polling data until it completes.
3. Open the same page in the phone browser first. Test on the host, then pair on the phone and confirm that moving the slider changes Windows master volume and that changing the volume on Windows updates the phone. Repeat after switching audio outputs, quitting the player, and resuming the phone.
4. Keep the adapter boundary ready for assistant status. When Codex is in scope, add a project and thread selector and a separate request flow for prompts and approvals, leaving media and audio independent.
