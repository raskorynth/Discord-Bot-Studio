# Discord Bot Studio

Create, edit, run, and manage Discord bots directly from an Android phone.

> **Project status:** Early preview (version 1.0). The project includes automated tests that use mocked services. A successful CI build does not by itself prove that the APK works on every device or that every feature has been tested against Discord's live service. Please report device and Android-version results in Issues.

## Features

- Python code editor with syntax highlighting, completion, and error markers
- On-device Python 3.11 runtime with `discord.py`
- Start, stop, restart, and reload bot modules, with live logs
- Support for up to three bot instances, each in its own process
- 15 ready-made modules: welcome, moderation, auto-moderation, tickets, economy, daily rewards, leveling, AI chat, custom commands, reaction roles, logging, giveaways, embeds, server statistics, and auto responses
- Console with `pip`, `python`, and Android shell commands
- Project ZIP import and export
- Per-project secrets encrypted with Android Keystore
- Bot status and activity settings
- Personal Rich Presence designer with script export; **this version does not apply Personal Rich Presence to a Discord user profile**

A phone is not an always-on server. Android may stop background work, and bots may disconnect when the app or phone is stopped, background execution is restricted, or network access is interrupted.

## Platform and build information

| Item | Current configuration |
|---|---|
| Minimum Android version | Android 7.0 (API 24) |
| Compile / target SDK | API 35 / Android 15 |
| Supported ABIs | `arm64-v8a`, `x86_64` |
| Python | 3.11 (Chaquopy) |
| discord.py | 2.7.1 |
| Chaquopy | 17.2.0 |
| Android Gradle Plugin | 8.13.0 |
| Gradle | 8.13 |
| Java | 17 |

The ABI list is limited to 64-bit ARM and x86-64. Other processor architectures are not included in this build configuration.

## Build and install

### Requirements

- JDK 17
- Android SDK Platform 35 and Android build tools
- Gradle 8.13 (or use the Gradle wrapper if one is added to the project)

### Build locally

```bash
git clone https://github.com/<YOUR-GITHUB-USERNAME>/<YOUR-REPOSITORY>.git
cd <YOUR-REPOSITORY>
gradle :app:assembleDebug
```

The APK is generated at:

```text
app/build/outputs/apk/debug/app-debug.apk
```

Install it with Android Debug Bridge:

```bash
adb install app/build/outputs/apk/debug/app-debug.apk
```

You can also open the repository in Android Studio and build the `app` debug variant.

### Build with GitHub Actions

1. Open the repository on GitHub.
2. Select **Actions** and enable workflows if GitHub asks.
3. Open **Build APK** and select **Run workflow**.
4. When the workflow finishes, open its run and download the `BotStudio-debug-apk` artifact.

The workflow also runs for version tags matching `v*`. CI debug builds use temporary debug signing keys. They are intended for testing, not as stable upgrade-compatible releases. Uninstalling an earlier build may remove app data, so export your bot projects first.

## First bot setup

1. Create a Discord application in the [Discord Developer Portal](https://discord.com/developers/applications).
2. Add a bot to the application and copy its bot token. Keep the token private.
3. Enable only the privileged intents your bot actually needs in the Developer Portal.
4. Invite the bot with the required OAuth2 scopes and permissions. Do not grant Administrator unless it is genuinely necessary.
5. In Bot Studio, create a project and save the token in the project's secret settings. Do not paste tokens into source files or commit them to Git.
6. Add modules and start the bot.

## Add a Python module

Create `modules/hello.py` in a bot project:

```python
import discord
from discord import app_commands
from discord.ext import commands


class Hello(commands.Cog):
    @app_commands.command(description="Say hello")
    async def hello(self, interaction: discord.Interaction):
        await interaction.response.send_message(f"Hello, {interaction.user.mention}!")


async def setup(bot):
    await bot.add_cog(Hello())
```

Restart the bot to load the module and register its slash command.

## Security notes

- **Treat bot code as trusted code.** Python scripts and installed packages run with the app's Android permissions. Only run code and install packages from sources you trust.
- Bot tokens are stored per project encrypted with AES-GCM using a key held by Android Keystore. This is a protection for stored secrets, not a guarantee against a compromised or rooted device, malicious code running with app access, screenshots, or user disclosure.
- Never commit bot tokens, API keys, signing keys, local databases, exported projects containing secrets, or private logs.
- The in-app package installer downloads packages from PyPI. Installing a package gives its code the same app-level execution context as the bot.
- The bundled `aiohttp` version is currently 3.9.1. Review its security advisories and upgrade to a compatible patched version before using bots that expose HTTP services. This dependency is scheduled for review; do not treat this preview as a hardened production release.
- Android may restrict background execution. Do not rely on a phone-hosted bot for critical or guaranteed 24/7 availability.

## Privacy

See [PRIVACY.md](PRIVACY.md) for the current data-handling summary. Bot Studio communicates with Discord when bots connect, with PyPI when packages are installed, and with the AI endpoint configured by the user when the AI chat module is used. Network services have their own privacy policies and terms.

## Contributing

Issues and pull requests are welcome. Please include the app version, device model, Android version, steps to reproduce, and relevant redacted logs. Never include tokens, API keys, personal data, or private server information in an issue.

See [SECURITY.md](SECURITY.md) for responsible vulnerability reporting and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for dependency notices.

## License

The original Bot Studio code in this repository is made available under the [PolyForm Noncommercial License 1.0.0](LICENSE). Commercial use is not permitted under that license. Third-party components remain under their own respective licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

This project is independent and is not affiliated with, endorsed by, or sponsored by Discord Inc. Discord and its logos are trademarks of Discord Inc.
