#!/usr/bin/env python3
"""
LinkedIn Job Monitor Bot - Main Entry Point

This module provides the command-line interface and main execution loop
for the LinkedIn Job Monitor.

Usage:
    python main.py start          # Start monitoring
    python main.py status         # Show current status
    python main.py reset-db       # Clear job database
    python main.py test-telegram  # Test Telegram connection
"""

import sys
import signal
import logging
import argparse
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger

from config import Config
from database import JobDatabase
from linkedin_monitor import LinkedInJobMonitor


# Global variables for graceful shutdown
scheduler: BlockingScheduler = None
monitor: LinkedInJobMonitor = None


def setup_logging() -> None:
    """Configure logging with file and console handlers."""
    # Ensure logs directory exists
    Config.ensure_directories()
    
    # Create formatter
    log_format = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    date_format = "%Y-%m-%d %H:%M:%S"
    formatter = logging.Formatter(log_format, datefmt=date_format)
    
    # Root logger configuration
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, Config.LOG_LEVEL.upper(), logging.INFO))
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.INFO)
    root_logger.addHandler(console_handler)
    
    # File handler with rotation
    log_path = Path(Config.LOG_FILE)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    
    file_handler = RotatingFileHandler(
        str(log_path),
        maxBytes=Config.LOG_MAX_SIZE,
        backupCount=Config.LOG_BACKUP_COUNT,
        encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.DEBUG)
    root_logger.addHandler(file_handler)
    
    # Suppress noisy loggers
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("telegram").setLevel(logging.WARNING)
    logging.getLogger("apscheduler").setLevel(logging.WARNING)


def signal_handler(signum, frame):
    """Handle shutdown signals gracefully."""
    logger = logging.getLogger(__name__)
    logger.info(f"Received signal {signum}. Shutting down gracefully...")
    
    global scheduler, monitor
    
    if monitor:
        try:
            # Send shutdown message
            stats = monitor.database.get_stats()
            monitor.telegram.send_shutdown_message(
                total_jobs=stats.get("total_jobs", 0),
                last_check=stats.get("last_check", "Unknown")
            )
        except Exception as e:
            logger.error(f"Error sending shutdown message: {e}")
        
        monitor.cleanup()
    
    if scheduler and scheduler.running:
        scheduler.shutdown(wait=False)
    
    logger.info("Shutdown complete. Goodbye!")
    sys.exit(0)


def monitoring_job():
    """Job function called by the scheduler."""
    global monitor
    
    if monitor:
        try:
            monitor.monitor_jobs()
        except Exception as e:
            logging.getLogger(__name__).error(f"Error in monitoring job: {e}")


def status_update_job():
    """Job function for periodic status updates."""
    global monitor
    
    if monitor:
        try:
            monitor.send_status_update(force=True)
        except Exception as e:
            logging.getLogger(__name__).error(f"Error sending status update: {e}")


def start_monitoring():
    """Start the job monitoring service."""
    global scheduler, monitor
    
    logger = logging.getLogger(__name__)
    
    # Validate configuration
    if not Config.validate():
        logger.error("Configuration validation failed. Please check your .env file.")
        sys.exit(1)
    
    logger.info(Config.get_config_summary())
    
    try:
        # Initialize monitor
        monitor = LinkedInJobMonitor()
        
        # Send startup message
        stats = monitor.database.get_stats()
        monitor.telegram.send_startup_message(
            location=Config.MONITOR_LOCATION,
            poll_interval=Config.POLL_INTERVAL_MINUTES,
            status_interval=Config.STATUS_UPDATE_INTERVAL_MINUTES,
            total_jobs=stats.get("total_jobs", 0)
        )
        
        # Initialize scheduler
        scheduler = BlockingScheduler()
        
        # Add monitoring job
        scheduler.add_job(
            monitoring_job,
            trigger=IntervalTrigger(minutes=Config.POLL_INTERVAL_MINUTES),
            id="linkedin_monitor",
            name="LinkedIn Job Monitor",
            replace_existing=True,
            max_instances=1
        )
        
        # Add status update job
        scheduler.add_job(
            status_update_job,
            trigger=IntervalTrigger(minutes=Config.STATUS_UPDATE_INTERVAL_MINUTES),
            id="status_update",
            name="Status Update",
            replace_existing=True,
            max_instances=1
        )
        
        # Register signal handlers
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        logger.info("Starting LinkedIn Job Monitor...")
        logger.info(f"Poll interval: {Config.POLL_INTERVAL_MINUTES} minutes")
        logger.info(f"Status updates: Every {Config.STATUS_UPDATE_INTERVAL_MINUTES} minutes")
        
        # Run initial check immediately
        logger.info("Running initial job check...")
        monitoring_job()
        
        # Start the scheduler
        logger.info("Scheduler started. Press Ctrl+C to stop.")
        scheduler.start()
    
    except KeyboardInterrupt:
        signal_handler(signal.SIGINT, None)
    
    except Exception as e:
        logger.exception(f"Fatal error: {e}")
        sys.exit(1)


def show_status():
    """Display current monitoring status."""
    logger = logging.getLogger(__name__)
    
    try:
        db = JobDatabase(Config.DATABASE_PATH)
        stats = db.get_stats()
        
        print("\n" + "=" * 60)
        print("       LinkedIn Job Monitor - Status")
        print("=" * 60)
        print(f"\n📋 Total jobs tracked:     {stats.get('total_jobs', 0)}")
        print(f"📅 Jobs in last 24 hours:  {stats.get('jobs_last_24h', 0)}")
        print(f"🔍 Total checks performed: {stats.get('total_checks', 0)}")
        print(f"🕐 Last check:             {stats.get('last_check', 'Never')}")
        print(f"\n📍 Location:               {Config.MONITOR_LOCATION}")
        print(f"⏰ Poll interval:          {Config.POLL_INTERVAL_MINUTES} minutes")
        print(f"📊 Keywords:               {', '.join(Config.JOB_KEYWORDS)}")
        print("\n" + "=" * 60)
        
        # Show recent logs
        recent_logs = db.get_recent_logs(5)
        if recent_logs:
            print("\n📜 Recent monitoring logs:")
            print("-" * 60)
            for log in recent_logs:
                status_icon = "✅" if log.get("status") == "success" else "❌"
                print(f"  {status_icon} {log.get('check_timestamp')} - "
                      f"Found: {log.get('jobs_found')}, New: {log.get('new_jobs_found')}")
        
        print()
    
    except Exception as e:
        logger.error(f"Error getting status: {e}")
        sys.exit(1)


def reset_database():
    """Clear the job database."""
    logger = logging.getLogger(__name__)
    
    try:
        confirm = input("⚠️  This will delete all tracked jobs. Are you sure? (yes/no): ")
        
        if confirm.lower() != "yes":
            print("Database reset cancelled.")
            return
        
        db = JobDatabase(Config.DATABASE_PATH)
        count = db.clear_all_jobs()
        
        print(f"✅ Database cleared. Deleted {count} jobs.")
        logger.info(f"Database reset: cleared {count} jobs")
    
    except Exception as e:
        logger.error(f"Error resetting database: {e}")
        sys.exit(1)


def test_telegram():
    """Test Telegram bot connection."""
    logger = logging.getLogger(__name__)
    
    if not Config.validate():
        print("❌ Configuration validation failed. Please check your .env file.")
        sys.exit(1)
    
    print("\n🧪 Testing Telegram connection...")
    
    try:
        from telegram_client import TelegramClient
        
        client = TelegramClient(Config.TELEGRAM_BOT_TOKEN, Config.TELEGRAM_CHAT_ID)
        result = client.test_connection()
        
        if result.get("success"):
            print(f"\n✅ Connection successful!")
            print(f"   Bot: @{result.get('bot_username')}")
            print(f"   Name: {result.get('bot_name')}")
            print(f"   Chat ID: {result.get('chat_id')}")
            print(f"   Test message sent: {'✅' if result.get('message_sent') else '❌'}")
        else:
            print(f"\n❌ Connection failed: {result.get('error')}")
            sys.exit(1)
    
    except Exception as e:
        logger.error(f"Telegram test failed: {e}")
        print(f"\n❌ Test failed: {e}")
        sys.exit(1)


def list_jobs():
    """List recent jobs from the database."""
    try:
        db = JobDatabase(Config.DATABASE_PATH)
        jobs = db.get_all_jobs(limit=20)
        
        if not jobs:
            print("\n📭 No jobs in database yet.")
            return
        
        print(f"\n📋 Recent Jobs ({len(jobs)} shown)")
        print("=" * 80)
        
        for job in jobs:
            print(f"\n💼 {job.get('title')}")
            print(f"   🏢 {job.get('company')}")
            print(f"   📍 {job.get('location')}")
            print(f"   📅 Detected: {job.get('detected_date')}")
            print(f"   🔗 {job.get('job_url')}")
        
        print("\n" + "=" * 80)
    
    except Exception as e:
        print(f"❌ Error listing jobs: {e}")
        sys.exit(1)


def main():
    """Main entry point with argument parsing."""
    setup_logging()
    
    parser = argparse.ArgumentParser(
        description="LinkedIn Job Monitor Bot - Track and get alerts for new job postings",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Start command
    subparsers.add_parser("start", help="Start the job monitoring service")
    
    # Status command
    subparsers.add_parser("status", help="Show current monitoring status")
    
    # Reset database command
    subparsers.add_parser("reset-db", help="Clear all jobs from the database")
    
    # Test Telegram command
    subparsers.add_parser("test-telegram", help="Test Telegram bot connection")
    
    # List jobs command
    subparsers.add_parser("list-jobs", help="List recent tracked jobs")
    
    args = parser.parse_args()
    
    if args.command == "start":
        start_monitoring()
    elif args.command == "status":
        show_status()
    elif args.command == "reset-db":
        reset_database()
    elif args.command == "test-telegram":
        test_telegram()
    elif args.command == "list-jobs":
        list_jobs()
    else:
        parser.print_help()
        print("\nExamples:")
        print("  python main.py start          # Start monitoring")
        print("  python main.py status         # Show status")
        print("  python main.py test-telegram  # Test Telegram")
        print("  python main.py list-jobs      # List tracked jobs")


if __name__ == "__main__":
    main()
