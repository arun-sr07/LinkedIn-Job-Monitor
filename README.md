# LinkedIn Job Monitor Bot 🔍

A production-ready Python bot that monitors LinkedIn for new job postings matching specific keywords and sends real-time alerts via Telegram.

![Python](https://img.shields.io/badge/Python-3.9%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)

## Features ✨

- **Automated Monitoring**: Polls LinkedIn every 30 minutes for new job postings
- **Multiple Keywords**: Tracks "Software Engineer 1", "AI Engineer 1", "SDE 1", "Machine Learning Engineer 1"
- **Location Filtering**: Filters jobs by location (default: India)
- **Telegram Alerts**: Sends rich, formatted alerts for new jobs
- **Status Updates**: Hourly health check notifications
- **Persistent Storage**: SQLite database prevents duplicate alerts
- **Error Recovery**: Automatic retry with exponential backoff
- **Docker Ready**: Easy deployment with Docker Compose

## Quick Start 🚀

### Prerequisites

- Python 3.9 or higher
- A Telegram Bot Token (from [@BotFather](https://t.me/BotFather))
- A Telegram Chat/Group ID

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/linkedin-job-monitor.git
   cd linkedin-job-monitor
   ```

2. **Create a virtual environment**
   ```bash
   python -m venv venv
   
   # Windows
   venv\Scripts\activate
   
   # Linux/Mac
   source venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**
   ```bash
   cp .env.example .env
   ```
   
   Edit `.env` with your credentials:
   ```env
   TELEGRAM_BOT_TOKEN=your_bot_token_here
   TELEGRAM_CHAT_ID=your_chat_id_here
   ```

5. **Test Telegram connection**
   ```bash
   python main.py test-telegram
   ```

6. **Start monitoring**
   ```bash
   python main.py start
   ```

## Usage 📖

### Available Commands

| Command | Description |
|---------|-------------|
| `python main.py start` | Start the monitoring service |
| `python main.py status` | Show current monitoring status |
| `python main.py test-telegram` | Test Telegram bot connection |
| `python main.py list-jobs` | List recent tracked jobs |
| `python main.py reset-db` | Clear all jobs from database |

### Example Output

**New Job Alert:**
```
🔔 New Job Alert!

💼 Position: Software Engineer 1
🏢 Company: Google
📍 Location: Bangalore, India
📊 Seniority Level: Entry Level
📋 Employment Type: Full-time

📅 Posted: January 15, 2024 at 10:30 AM

🔗 Apply on LinkedIn
```

**Status Update:**
```
🤖 LinkedIn Job Monitor Status

✅ Script is running normally
🔍 Continuously monitoring for new jobs
📊 Keywords: Software Engineer 1, AI Engineer 1, SDE 1, ML Engineer 1
📍 Location: India

🕐 Status check: January 15, 2024 at 11:00 AM
⏰ Next check in: 30 minutes
📋 Total jobs tracked: 42

Current status: No new jobs detected
```

## Configuration ⚙️

All configuration is done via environment variables in `.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| `TELEGRAM_BOT_TOKEN` | - | Your Telegram bot token |
| `TELEGRAM_CHAT_ID` | - | Target chat/group ID |
| `POLL_INTERVAL_MINUTES` | 30 | Job polling interval |
| `STATUS_UPDATE_INTERVAL_MINUTES` | 60 | Status update interval |
| `MONITOR_LOCATION` | India | Location to filter jobs |
| `DATABASE_PATH` | ./jobs.db | SQLite database path |
| `LOG_LEVEL` | INFO | Logging level |

### Customizing Job Keywords

Edit `config.py` to modify the job keywords:

```python
JOB_KEYWORDS: List[str] = [
    "Software Engineer 1",
    "AI Engineer 1",
    "SDE 1",
    "Machine Learning Engineer 1",
    "GenAI Developer 1"
]
```

## Docker Deployment 🐳

### Using Docker Compose (Recommended)

```bash
# Build and start
docker-compose up -d

# View logs
docker-compose logs -f

# Stop
docker-compose down
```

### Using Docker directly

```bash
# Build image
docker build -t linkedin-job-monitor .

# Run container
docker run -d \
  --name linkedin-monitor \
  -e TELEGRAM_BOT_TOKEN=your_token \
  -e TELEGRAM_CHAT_ID=your_chat_id \
  -v $(pwd)/data:/app/data \
  linkedin-job-monitor
```

## Production Deployment 🖥️

### Using systemd (Linux)

1. Create service file `/etc/systemd/system/linkedin-monitor.service`:
   ```ini
   [Unit]
   Description=LinkedIn Job Monitor
   After=network.target

   [Service]
   Type=simple
   User=your_user
   WorkingDirectory=/path/to/linkedin-job-monitor
   Environment=PATH=/path/to/linkedin-job-monitor/venv/bin
   ExecStart=/path/to/linkedin-job-monitor/venv/bin/python main.py start
   Restart=always
   RestartSec=10

   [Install]
   WantedBy=multi-user.target
   ```

2. Enable and start:
   ```bash
   sudo systemctl enable linkedin-monitor
   sudo systemctl start linkedin-monitor
   ```

## Testing 🧪

Run the test suite:

```bash
# Run all tests
python -m pytest tests/ -v

# Run with coverage
python -m pytest tests/ --cov=. --cov-report=html
```

## Project Structure 📁

```
linkedin-job-monitor/
├── main.py                 # CLI entry point
├── config.py               # Configuration & constants
├── linkedin_monitor.py     # Core monitoring logic
├── database.py             # SQLite database handler
├── telegram_client.py      # Telegram API wrapper
├── job_parser.py           # Job parsing utilities
├── requirements.txt        # Dependencies
├── .env.example            # Environment template
├── .gitignore              # Git ignore rules
├── Dockerfile              # Docker image
├── docker-compose.yml      # Docker Compose config
├── tests/
│   ├── test_parser.py
│   ├── test_telegram.py
│   └── test_monitor.py
└── logs/                   # Application logs
```

## Troubleshooting 🔧

### Common Issues

1. **"Configuration validation failed"**
   - Ensure `.env` file exists with valid `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`

2. **"Rate limited by LinkedIn"**
   - The bot automatically handles rate limits with exponential backoff
   - Increase `POLL_INTERVAL_MINUTES` if issues persist

3. **"Telegram message not sending"**
   - Verify bot token with `python main.py test-telegram`
   - Ensure bot is added to the target group with admin rights

### Logs

View logs at `./logs/monitor.log` or use:
```bash
tail -f logs/monitor.log
```

## Contributing 🤝

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License 📄

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Disclaimer ⚠️

This bot is for educational purposes. LinkedIn's terms of service may restrict automated access. Use responsibly and at your own risk.

---

**Made with ❤️ for job seekers**
