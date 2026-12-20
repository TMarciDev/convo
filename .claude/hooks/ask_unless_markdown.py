"""PreToolUse hook: ask before editing any file that is not Markdown.

Markdown edits are allowed by the `Edit(**/*.md)` rule in .claude/settings.json.
"""

import json
import sys

tool_input = json.load(sys.stdin).get("tool_input", {})
path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""

if not path.lower().endswith(".md"):
	print(json.dumps({
		"hookSpecificOutput": {
			"hookEventName": "PreToolUse",
			"permissionDecision": "ask",
			"permissionDecisionReason": "Only Markdown files are edited without approval.",
		}
	}))
