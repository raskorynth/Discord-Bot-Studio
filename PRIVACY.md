# Privacy Policy — Discord Bot Studio

_Last updated: 31 December 2026_

This document describes the data handling visible in the current public source snapshot of Discord Bot Studio. It is a project-level notice, not a promise that every third-party service follows the same practices. Update this document whenever the app's behavior, endpoints, or dependencies change.

## 1. Data stored on your device

- Bot project files, settings, logs, and imported/exported project data are stored locally by the app.
- Project secrets (such as Discord bot tokens and AI API keys entered through the secret settings) are encrypted using AES-GCM with a key stored in Android Keystore.
- Encryption protects stored secret values. It does not protect secrets from malicious code running with the app's permissions, a compromised device, someone who has access to an unlocked device, or secrets that you voluntarily share.

## 2. Network connections

Depending on which features you use, the app may connect to:

- **Discord:** bot connections and Discord API interactions are performed by the bot code and the Discord library. Discord receives the information necessary to provide its services, subject to Discord's policies.
- **PyPI:** the in-app package installer queries package metadata and downloads Python wheels from PyPI when you install packages.
- **AI provider:** the optional AI chat module sends prompts and related request data to the API endpoint and model configured by the user. Do not send sensitive or confidential information unless you have reviewed that provider's terms and privacy policy.
- **Other endpoints:** user-written bot code and installed packages can make network requests to any endpoint they are programmed to use.

Network providers may receive IP address, request metadata, and the content needed to process the request under their own policies.

## 3. Analytics and account services

The current source snapshot does not document a Bot Studio account system or cloud synchronization service. This statement should not be interpreted as a guarantee about modified builds, third-party libraries, or future versions. Review the source and release notes for changes before relying on this notice.

## 4. Sharing and exports

Project exports may contain source code, configuration, logs, and other project files. Check an export before sharing it. Do not share exports that contain bot tokens, API keys, personal data, or private server information. Secrets managed through the app's encrypted secret store should not be assumed to be included safely in every export format; verify the contents before distribution.

## 5. Permissions

The app requests network access, network-state access, foreground-service and notification permissions, wake-lock access, and battery-optimization exemption capability for bot operation and background execution behavior. Android may show permission prompts or restrict background operation depending on OS version and device settings.

## 6. Children's privacy

The app is a developer tool. Do not use it to collect personal information from other people, especially children, without the required permissions and a lawful basis. Developers are responsible for the bots and services they create.

## 7. Security

Keep your device updated, use only trusted bot projects and Python packages, and never publish tokens or API keys. Report suspected vulnerabilities using the process in [SECURITY.md](SECURITY.md).

## 8. Changes and contact

This policy may be updated when the app changes. For privacy questions, open a GitHub issue in the project repository without posting tokens, private data, or other sensitive information.
