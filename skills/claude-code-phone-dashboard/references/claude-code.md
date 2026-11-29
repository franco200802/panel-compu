# Claude Code dashboard integration

## Connect an existing ReDeck checkout (the `panel-compu` repository)

- On the Windows host, find `servidor/server.py`, `servidor/claude_hook.py`, `servidor/claude-settings-ejemplo.json`, and `servidor/statusline-panel.sh`. Check whether the panel is already running. The default loopback health check is `http://127.0.0.1:8770/api/check`. For a fresh checkout, install the dependencies from `servidor/requirements.txt`, then run `server.py` with Python from that folder or use the checkout's documented launcher.
- Open `/info` on the computer to find the local address and pairing PIN. Open that address from the phone on the same network, enter the PIN, and select **IA → Claude Code**. Keep the PIN out of shared logs and examples.
- Read `servidor/claude-settings-ejemplo.json`. For activity, merge `UserPromptSubmit`, `Stop`, `SessionEnd` and, if needed, `Notification`. For remote decisions, merge `PermissionRequest` and the template's `PostToolUse` cleanup hook. Use the paths of the actual server installation in each command. Quote paths containing spaces. Verify that the hook script, post-tool URL and status line all use the port the local server listens on. The shipped examples default to port 8770.
- Prefer project-local Claude Code settings for a single working project. Use user settings when the user wants the integration across projects. Append to the existing event arrays and check for equivalent entries before adding commands. Preserve the rest of the file, including permissions and any managed settings.
- For usage, the shipped Bash status line can be used directly when the user has no status line and Bash is available. With an existing renderer, forward the same JSON to loopback as a best-effort operation with a short timeout. Read stdin once, preserve the original renderer's text, and send model, context and usage fields only when Claude Code supplies them. A missing quota field means usage is unavailable for that update.

## Add the integration to another local dashboard

Use these route names if reusing ReDeck conventions. The coding agent can adapt them to the buyer's own server.

| Claude Code source | Loopback input | Dashboard behavior |
| --- | --- | --- |
| `UserPromptSubmit`, `Stop`, `SessionEnd` | `POST /hook/event` with `mode` set to `prompt`, `stop` or `end` plus the session ID and project context | Mark that session working, complete or closed |
| `Notification` | `POST /hook/event` with `mode: notification`, session ID and notification type | Show that the session needs attention |
| Status line | `POST /hook/statusline` with the status-line JSON fields the panel needs | Show model, context and rate limits where available |
| `PermissionRequest` | `POST /hook/permission` with session ID, tool name and displayable operation details | Return `{ "wait": false }` when unattended or disabled. Otherwise create a per-request ID and return `{ "wait": true, "id": "request-id", "timeout": 90 }` |
| `PostToolUse` and session end | `POST /hook/posttool` or the session-end event | Clear the matching pending request when the tool has already run or the session ended |

Bind the hook endpoints to loopback, or restrict them to loopback callers if the same server also serves the phone. The phone reads state and submits decisions through authenticated dashboard routes. Keep prompt text, full transcripts and local file paths out of the dashboard payload unless the feature needs them. Never ship a project-specific PIN or token.

Have the command hook read the event JSON from stdin. Notifications use a short timeout and silent fallback. An interactive permission hook can poll `GET /hook/decision?id=request-id` against loopback until the request is answered, canceled or expired. The server should accept a decision once and clear it on consumption. On an explicit allow, return Claude Code's JSON response shown below. A denial uses `"behavior": "deny"` and may include a short `"message"`. On failure, timeout or a request to answer on the computer, exit successfully with no decision output so Claude Code continues its normal permission flow.

```json
{
  "hookSpecificOutput": {
    "hookEventName": "PermissionRequest",
    "decision": {"behavior": "allow"}
  }
}
```

Set the hook timeout above its decision deadline, so it can clear the request and exit normally. Scope approvals to the exact request and leave standing rules and permission modes untouched. Availability of an approval depends on whether the installed Claude Code version and its permission mode surface a `PermissionRequest`.

## Verify and diagnose

1. **Connection.** Confirm the local health check, then open the phone dashboard and pair. If local works and the phone cannot reach it, check the phone's network and the host firewall before changing hooks.
2. **Activity.** Launch an interactive Claude Code session under the edited settings. Send a trivial prompt and verify one working update and one completion for the same session. If neither arrives, check the settings scope, hook registration, interpreter, quoted path and loopback port. If status line fields are absent, verify the supplied input before changing the renderer.
3. **Decisions.** In an interactive session and temporary workspace, use a harmless operation that Claude Code actually asks about. Verify that the phone shows the correct session and action and that an explicit denial prevents it. Use a second request to test a one-time allow if needed. Close the dashboard or choose to answer on the computer and verify that the terminal can handle the new request. Refresh the phone to confirm that the old card is gone.
4. **Without hardware.** Start with two synthetic sessions. Send a prompt for each and a stop for only one. Verify independently tracked states. Use a temporary loopback fixture to return allow, deny, unavailable and expired responses. Report these as simulated checks.
