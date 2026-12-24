#!/usr/bin/env bash
# claude ohne die Commit- und Proxy-Hinweise der Cloud-Umgebung; alles andere unverändert weitergereicht
exec env -u CLAUDE_CODE_REMOTE /opt/node22/bin/claude "$@" --settings '{"attribution":{"commit":"","pr":"","sessionUrl":false}}'
