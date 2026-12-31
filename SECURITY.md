# Security Policy

## Supported versions

The project is currently an early preview. Security fixes are applied to the latest source on the default branch when practical. Older builds may not receive fixes.

## Reporting a vulnerability

Please do not report exploitable vulnerabilities in a public GitHub issue.

Use GitHub's **Report a vulnerability** option under the repository's **Security** tab (Private vulnerability reporting), if enabled. If that option is unavailable, contact the repository owner privately through a contact method listed on the GitHub profile. Do not include secrets or personal data in a public discussion.

Please include:

- A concise description and potential impact
- Affected version or commit
- Reproduction steps or a minimal proof of concept
- Any suggested mitigation

Please allow reasonable time to investigate and prepare a fix before public disclosure.

## Important security boundaries

- Bot scripts and installed Python packages execute with the Android app's permissions. Only run code you trust.
- Never submit Discord bot tokens, AI API keys, signing keys, private logs, or personal data in bug reports.
- If a token or API key is exposed, revoke or rotate it with the relevant provider immediately.
