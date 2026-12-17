#!/usr/bin/env bash
set -euo pipefail

ENDPOINT="${1:-http://127.0.0.1:11434/api/chat}"

curl -s "$ENDPOINT" -H "Content-Type: application/json" -d '{
  "model": "devsecops-triage",
  "stream": false,
  "format": {
    "type": "object",
    "properties": {
      "verdict": {
        "type": "string",
        "enum": ["TRUE_POSITIVE", "FALSE_POSITIVE", "NEEDS_REVIEW"]
      },
      "adjusted_severity": {
        "type": "string",
        "enum": ["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"]
      },
      "block_merge": {
        "type": "boolean"
      },
      "reasoning": {
        "type": "string"
      },
      "suggested_patch": {
        "type": "string"
      }
    },
    "required": ["verdict", "adjusted_severity", "block_merge", "reasoning", "suggested_patch"]
  },
  "messages": [
    {
      "role": "user",
      "content": "{\"tool\": \"Semgrep\", \"file\": \"src/main/java/com/app/AuthController.java\", \"line\": 87, \"severity\": \"HIGH\", \"description\": \"Unsanitized user input passed to ProcessBuilder: new ProcessBuilder(\\\"sh\\\", \\\"-c\\\", \\\"ping -c 1 \\\" + host).start();\"}"
    }
  ]
}'
