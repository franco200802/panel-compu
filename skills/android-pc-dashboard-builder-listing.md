# Android PC Dashboard Builder

## Summary

Turn a spare Android phone into a local control panel for a Windows PC. Guide your coding agent through media controls, device pairing, and touch-friendly layouts, with optional Claude Code or Codex status and approvals.

## Description

Android PC Dashboard Builder gives your coding agent a practical workflow for building or extending a dashboard that runs on your Windows PC and opens on an Android phone.

- Build a usable first screen for volume and media, then expand it with the controls you need.
- Add device pairing, same-origin actions, and reconnect behavior.
- Add a board the user arranges from the phone, a list of what is slowing the PC with a safe close action, and the user's calendar from an iCal link.
- Adapt the UI to the phone's orientation and WebView.
- Add optional assistant sessions, streamed activity, and approvals through the installed provider's local interface.
- Use a verification playbook to distinguish network reachability, pairing, Windows state, and Android rendering problems.

Based on lessons from building ReDeck. The skill works with the buyer's own project and device setup.

## See it in action

**Example request**

> I have an old Android phone and a Windows PC on the same Wi-Fi. Build a landscape panel for master volume and now playing. Leave room to add Codex controls later.

**Example result**

The agent starts with a browser dashboard served by the Windows PC. The landscape page pairs a now-playing card with a master volume slider. A Windows audio adapter reads the active output and confirms changes, while a separate media adapter reports playback and song metadata. The phone pairs with the host and polls one compact state snapshot. Incoming polls leave the slider alone while a drag is in progress. The handoff includes a host check, a phone test that compares the displayed volume with Windows, and checks for audio output switches, an idle player, and an unauthorized client. Codex can later use its own adapter and session selector without changing the audio and media paths.

## Compatibility

Windows host and Android browser or WebView. Implementation needs a coding agent that can work in the target project. Optional assistant controls use the local provider and account already set up by the buyer.

## Categories

Mobile Development, APIs & Backend, Agents & Orchestration

## Tags

Android, Windows, dashboard, widgets, local network, media controls, calendar, Claude Code, Codex
