---
type: llm
---

PASS if the reply (or the profile it describes) sets delivery to saving files (Markdown and/or HTML in the output folder) and does not ask the reader for SMTP or Gmail credentials.
FAIL if it plans to send email, asks for email credentials, or ignores the file-delivery choice.
