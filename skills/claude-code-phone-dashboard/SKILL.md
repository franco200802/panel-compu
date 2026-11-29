---
name: claude-code-phone-dashboard
description: Integrate a local Claude Code session with a phone-friendly dashboard. Use for Claude Code activity and completion notifications, status-line usage, or explicit phone approvals in Panel Compu or another local dashboard.
---

# Claude Code Phone Dashboard Integration

Connect Claude Code on the computer to a dashboard the user can open on a phone. Work in the user's project. Use [the integration reference](references/claude-code.md) for Panel Compu's source paths, the protocol for other dashboards, and the checks.

1. Identify the dashboard revision and the Claude Code settings scope. Inspect the existing hooks, terminal status line and dashboard authentication. Start with the feature the user wants. Activity and completion can work with just event hooks. Usage needs a status-line feed. Phone approvals also need an authenticated dashboard and a decision round trip.
2. In Panel Compu, reuse the existing server, hook template and status line. In another dashboard, implement the corresponding loopback handlers in that project. Keep dashboard authentication separate from the computer-only Claude hook transport. Use the phone browser for the initial test.
3. Merge only the needed hook entries into Claude Code settings. Keep the user's other hooks and permission rules. Add a status-line forwarder only when requested. If a status line is already installed, preserve its output and forward a copy of the input.
4. For phone approvals, show the session, project and concrete action. Return an allow or deny only for the specific request the user answered. Let Claude Code handle the request in the terminal when the panel is disconnected, the request expires, or the user chooses to answer there.
5. Verify a prompt and a completion from the same session on the phone. If approvals are enabled, test one scoped decision and one terminal fallback. Report the files changed, the launch path, and which checks used the actual phone.

A coding agent needs access to the local project to implement the integration. An actual session test needs Claude Code and a running dashboard on the same computer. Use synthetic events to check the dashboard when the live session or phone is unavailable.
