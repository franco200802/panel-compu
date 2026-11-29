# Claude Code Phone Dashboard Integration

## Summary

Connect Claude Code to a phone-friendly dashboard. Add session activity, completion alerts, status-line usage and optional approval requests with a terminal fallback.

## Description

Turn an existing phone dashboard into a companion for a local Claude Code session. The skill guides a coding agent through adding hooks, showing activity and completion on the phone, and testing what happens when the dashboard is unavailable.

- Add Claude Code activity to an existing ReDeck checkout (the `panel-compu` repository) or implement the same workflow in your own dashboard.
- Show which session is working, finished or waiting for attention. Add model, context and usage when Claude Code provides those fields.
- Add optional approval requests that show the project and tool action. The terminal handles the request if the phone is offline or the request expires.
- Merge the integration with your existing hooks and status line. Verify the implementation using a phone or a local test fixture.

## See it in action

**Request**

> My Windows dashboard is already running. Hook up Claude Code so I can see when it finishes and answer an individual permission request from my old Android phone. Keep my current terminal status line.

**Example result**

> The agent locates the existing dashboard server and project settings. It adds activity, completion and permission hooks to those settings and leaves the status-line renderer intact. In a temporary project it sends an interactive Claude Code prompt and checks that the phone shows a working state, then a completion for the same session. The agent triggers a harmless command that Claude Code actually asks about, verifies the project and action on the phone, and confirms that a denial prevents the command. It opens a fresh request with the phone dashboard closed and checks that Claude Code handles it in the terminal. The handoff identifies the settings changed, how to reopen the dashboard, and which checks ran on the phone.

## Compatibility

A coding agent with access to your dashboard project. Live checks require a local Claude Code session and the running dashboard. ReDeck runs on Windows, with a phone browser or its Android app. The integration can also be implemented in another local dashboard.

## Limitations

The skill guides implementation in a dashboard project. Claude Code must surface a permission prompt for it to appear on the phone. Usage fields depend on the data available to the local status line.

## Categories

Agents & Orchestration, Mobile Development, APIs & Backend

## Tags

Claude Code, hooks, approvals, status line, Android, dashboard

## Requires

Claude Code for live tests. An existing local dashboard project and a coding agent that can read and edit project files. Python on Windows for the ReDeck workflow.
