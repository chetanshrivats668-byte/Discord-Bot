# AI Discord Bot

A production-ready, feature-rich Discord bot powered by Python, `discord.py` 2.x, and the **Groq LLM API**. It provides a premium user experience comparable to ChatGPT inside Discord, coupled with administrative tools, auto-moderation filters, event logging, and custom configurations.

## Features

- 🤖 **AI Chat (Groq API):** Responds when mentioned using the openai/gpt-oss-20b model (isolated in `services/ai_service.py`).
- 🧠 **Persistent Conversation Memory:** Maintains a rolling window of recent channel/thread messages using SQLite and an in-memory cache.
- ⚙️ **Custom Prefix & Settings:** Guild-specific settings stored in SQLite. Toggles for Auto-Mod filters.
- 🛡️ **Comprehensive Moderation:** Tools for warnings history, kick, ban, timeout (mute), locks, slowmode, and role management.
- 🚨 **Auto-Moderation:** Filters out spam, repeated messages, excessive user mentions, and suspicious links.
- 📥 **Event & Audit Logging:** Detailed logging of joins, leaves, edited/deleted messages, nickname/role updates, and moderation actions.
- 🎨 **Visual Aesthetics:** Uses clean, unified, premium Discord Embeds with colors matching action context.
- 🧩 **Modular Design:** Built with cogs and isolated service layers.

---

## Folder Structure

```
AI-Discord-Bot/
├── database/            # Contains sqlite database file (bot.db)
├── logs/                # Local rotating logs file (bot.log)
├── cogs/                # Discord.py modules for command groupings
│   ├── admin.py         # Bot administration settings
│   ├── chat.py          # AI interaction listener and memory clearance
│   ├── events.py        # Event listeners (join/leave, logs, auto-mod)
│   ├── help.py          # Help manuals and embeds
│   ├── moderation.py    # Moderator slash commands
│   └── utility.py       # General stats, information, and utilities
├── services/            # Core business logic layer
│   ├── ai_service.py    # Groq LLM API client wrapper
│   ├── database_service.py # SQLite database interactions
│   └── memory_service.py   # Rolling context memory management
├── utils/               # Formatting, check, and log helper modules
│   ├── embeds.py        # Design standardized Discord embeds
│   ├── helpers.py       # Message chunk splitting and duration formatters
│   ├── logger.py        # Stream and file logger configurations
│   └── permissions.py   # Owner and administrator check decorators
├── .env.example         # Template for environment configuration
├── .gitignore           # File and folder patterns to ignore in Git
├── bot.py               # Main bot orchestrator and entry point
├── config.py            # Environment validation and configurations loader
└── requirements.txt     # Production dependencies
```

---

## Dependencies

- **Python 3.12+**
- **discord.py** (v2.x) - Main Discord API connection
- **python-dotenv** - Load configuration environments
- **groq** - Official Groq SDK client
- **aiohttp** - Asynchronous HTTP calls
- **aiosqlite** - Asynchronous SQLite driver
- **orjson** - Fast JSON serialization

---

## Installation & Setup

### 1. Clone the repository
```bash
git clone https://github.com/your-username/AI-Discord-Bot.git
cd AI-Discord-Bot
```

### 2. Configure Environment Variables
Copy `.env.example` to a new file named `.env`:
```bash
cp .env.example .env
```
Fill in the values in your `.env` file:
```env
# Discord Token obtained from Developer Portal
DISCORD_TOKEN=your_discord_bot_token_here
# The Discord User ID of the bot developer (owner). 
# Note: You do NOT need to be the owner/admin of the servers where the bot is installed.
OWNER_ID=your_discord_user_id_here
# Prefix for text commands (Defaults to !)
BOT_PREFIX=!
# Server Whitelist (comma-separated list of Discord Server IDs). If empty, the bot will allow commands in any server.
ALLOWED_GUILDS=your_discord_server_ids_here

# Groq API Secret Key
GROQ_API_KEY=your_groq_api_key_here

# Logger Level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
LOG_LEVEL=INFO
```

### 3. Initialize Virtual Environment and Install Dependencies
```bash
# Create virtual environment
python -m venv .venv

# Activate virtual environment
# On Linux/macOS:
source .venv/bin/activate
# On Windows (PowerShell):
.venv\Scripts\Activate.ps1
# On Windows (CMD):
.venv\Scripts\activate.bat

# Install libraries
pip install -r requirements.txt
```

---

## Running the Bot

To start the bot, make sure your virtual environment is active and run:
```bash
python bot.py
```

---

## Command Reference

### AI Chat Commands
- **Pinging the Bot:** Mention `@Bot` followed by your message in any text channel. The bot will load recent context and answer.
- `/clear_memory` - Erase the rolling message logs and conversation history for the current channel.

### Utility Commands
- `/ping` - Check connection speed and websocket latency.
- `/about` - Shows details, dependencies, and configuration statistics.
- `/stats` - Displays bot performance (uptime, server count, memory usage).
- `/serverinfo` - Display detailed metrics about the guild.
- `/userinfo [user]` - View profile metadata and roles for a server member.
- `/avatar [user]` - Shows the profile avatar of the target user.
- `/invite` - Generates the administrator invitation link for the bot.

### Moderation Commands (Moderators Only)
- `/warn <user> <reason>` - Warn a member (logged in SQLite database).
- `/warnings <user>` - View warning history for a user.
- `/clearwarnings <user>` - Clear all warnings logged against a member.
- `/purge <amount>` - Safely delete up to 100 recent messages.
- `/kick <user> <reason>` - Kick a member from the server.
- `/ban <user> <reason>` - Ban a member from the server.
- `/timeout <user> <duration_minutes> <reason>` - Set a timeout / mute duration (max 28 days).
- `/lock [channel]` - Disables message sending for `@everyone` in the channel.
- `/unlock [channel]` - Resets sending permissions in the channel.
- `/slowmode <seconds>` - Modifies channel slowmode delay.
- `/role add <user> <role>` - Grants a role to a member.
- `/role remove <user> <role>` - Revokes a role from a member.

### Administration Commands (Admins Only)
- `/settings view` - Display the current server prefix, auto-mod toggles, and limits.
- `/settings prefix <prefix>` - Update text command prefix.
- `/settings automod <true/false>` - Toggle the auto-moderation pipeline.
- `/settings limits spam <limit>` - Set number of messages in 5s allowed before timeout.
- `/settings limits repeated <limit>` - Set duplication trigger.
- `/settings limits mentions <limit>` - Set max mentions per message.
- `/settings limits links <true/false>` - Toggle suspicious link removal.

---

## Logging System

All bot processes write to:
1. **Stdout/Terminal console**: For real-time monitoring.
2. **Rotating File (`logs/bot.log`)**: Rotates at 5MB, keeps up to 5 backups.

---

## Deployment (Production)

For deploying the bot to a virtual private server (VPS) or cloud hosting:

1. Setup environment variables securely.
2. Run it under a process manager like **PM2** or a systemd service file:
   
   Example systemd unit file (`/etc/systemd/system/discordbot.service`):
   ```ini
   [Unit]
   Description=Discord AI Bot Service
   After=network.target

   [Service]
   Type=simple
   User=root
   WorkingDirectory=/home/ubuntu/AI-Discord-Bot
   ExecStart=/home/ubuntu/AI-Discord-Bot/.venv/bin/python bot.py
   Restart=on-failure
   RestartSec=5

   [Install]
   WantedBy=multi-user.target
   ```
3. Enable and start:
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable discordbot.service
   sudo systemctl start discordbot.service
   ```
