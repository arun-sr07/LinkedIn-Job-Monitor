"""
LinkedIn Job Monitor Bot - Configuration Module

This module contains all configuration constants and settings loaded from
environment variables with sensible defaults.
"""

import os
from pathlib import Path
from typing import List
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Config:
    """
    Central configuration class for the LinkedIn Job Monitor Bot.
    
    All settings are loaded from environment variables with fallback defaults.
    """
    
    # ========== Telegram Configuration ==========
    TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    TELEGRAM_CHAT_ID: str = os.getenv("TELEGRAM_CHAT_ID", "")
    
    # ========== Monitoring Configuration ==========
    POLL_INTERVAL_MINUTES: int = int(os.getenv("POLL_INTERVAL_MINUTES", "30"))
    STATUS_UPDATE_INTERVAL_MINUTES: int = int(os.getenv("STATUS_UPDATE_INTERVAL_MINUTES", "60"))
    
    # ========== Job Search Configuration ==========
    MONITOR_LOCATION: str = os.getenv("MONITOR_LOCATION", "India")
    
    # Job titles to monitor - use broader keywords for more results
    # The excluded keywords filter will remove Senior/Lead roles
    JOB_KEYWORDS: List[str] = [
        "Software Engineer",
        "SDE",
        "Software Engineer 1",
        "Software Developer",
        "Software Developer 1",
        "AI Engineer", 
        "AI Engineer 1",
        "Machine Learning Engineer",
        "Machine Learning Engineer 1",
        "ML Engineer",
        "ML Engineer 1",
        "Data Scientist",
        "Data Scientist 1",
        "Backend Developer",
        "Backend Developer 1",
        "GenAI Developer",
        "GenAI Developer 1"
    ]
    
    # Target companies to filter - only alert for jobs from these companies
    # Set to empty list [] to disable company filtering and get all jobs
    TARGET_COMPANIES: List[str] = [
        "Amazon",
        "Google",
        "Microsoft",
        "AMD",
        "LSEG",
        "Societe Generale",
        "Goldman Sachs",
        "Morgan Stanley",
        "JPMorgan",
        "Meta",
        "Apple",
        "Netflix",
        "Uber",
        "Flipkart",
        "Walmart",
        "Adobe",
        "Salesforce",
        "Oracle",
        "IBM",
        "Intel",
        "NVIDIA",
        "Qualcomm",
        "Samsung",
        "Cisco",
        "VMware",
        "Atlassian",
        "Stripe",
        "PayPal",
        "Visa",
        "Mastercard",
        "PhonePe",
        "Fractal",
        "Redhat",
        "Honeywell",
        "Optum",
        "Wellsfargo",
        "Swiggy",
        "Zomato",
        "Groww",
        "Zoho",
        "Coinbase",
        "Adobe",
        "Cred",
        "Urban Company",
        "Morgan Stanley",
        "Zerodha"
    ]
    
    # Enable/disable company filtering
    FILTER_BY_COMPANY: bool = True
    
    # Companies to EXCLUDE - jobs from these companies will be ignored
    EXCLUDED_COMPANIES: List[str] = [
        "Infosys",
        "Cognizant",
        "TCS",
        "Tata Consultancy",
        "Wipro",
        "HCL",
        "Tech Mahindra",
        "Capgemini",
        "Accenture",
        "Huspy",
        "Scoutit",
        "Dexter's Tech",
        "Skillzenloop",
        "Crossing Hurdles",
        "Turing",
        "SKOOLLAGE",
        "RJMedex",
        "Capgemini",
        "Infrabyte Consulting",
        "Foret Fragrance",
        "Miamin Systems",
        "Talentoindia - Jobs & Hiring Platform",
        "BayOne Solutions",
        "Quess IT Staffing",
        "WEBBOOST SOLUTION IT SERVICES",
        "Cafe Munnar",
        "Uplers",
        "HYrEzy Tech Solutions",
        "EXL",
        "BLUDIGIT TECHNOLOGIES",
        "Inficore Soft",
        "Viraaj HR Solutions Private Limited",
    ]
    
    # Keywords to EXCLUDE from job titles (skip senior roles)
    EXCLUDED_TITLE_KEYWORDS: List[str] = [
        "UI",
        "Frontend",
        "JavaScript",
        "Javascript",
        "Front end",
        "React",
        "PHP",
        "Senior",
        "Sr.",
        "Sr ",
        "Lead",
        "Principal",
        "Staff",
        "Manager",
        "Director",
        "Head of",
        "VP",
        "Vice President",
    ]
    
    # ========== Experience Filtering ==========
    # Enable/disable experience level filtering based on job description
    ENABLE_EXPERIENCE_FILTER: bool = True
    
    # Maximum years of experience to allow (jobs requiring more will be filtered out)
    # Jobs that don't mention experience requirements will be INCLUDED
    MAX_EXPERIENCE_YEARS: int = 1
    
    # ========== LinkedIn API Configuration ==========
    LINKEDIN_API_BASE_URL: str = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
    LINKEDIN_JOB_URL_TEMPLATE: str = "https://www.linkedin.com/jobs/view/{job_id}"
    
    # Request headers to avoid being blocked
    REQUEST_HEADERS: dict = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    }
    
    # Results per API request
    JOBS_PER_PAGE: int = 25
    
    # Maximum pages to fetch per keyword
    MAX_PAGES_PER_KEYWORD: int = 4
    
    # ========== Rate Limiting Configuration ==========
    MAX_RETRIES: int = int(os.getenv("MAX_RETRIES", "3"))
    RETRY_BACKOFF_MULTIPLIER: float = float(os.getenv("RETRY_BACKOFF_MULTIPLIER", "2"))
    INITIAL_RETRY_DELAY: int = int(os.getenv("INITIAL_RETRY_DELAY", "5"))
    
    # Delay between API requests (seconds) to avoid rate limiting
    REQUEST_DELAY: float = 2.0
    
    # ========== Database Configuration ==========
    DATABASE_PATH: str = os.getenv("DATABASE_PATH", "./jobs.db")
    
    # ========== Logging Configuration ==========
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE: str = os.getenv("LOG_FILE", "./logs/monitor.log")
    LOG_MAX_SIZE: int = 10 * 1024 * 1024  # 10 MB
    LOG_BACKUP_COUNT: int = 5
    
    # ========== Project Paths ==========
    PROJECT_ROOT: Path = Path(__file__).parent.absolute()
    LOGS_DIR: Path = PROJECT_ROOT / "logs"
    
    @classmethod
    def validate(cls) -> bool:
        """
        Validate that all required configuration values are set.
        
        Returns:
            bool: True if all required config is valid, False otherwise.
        """
        errors = []
        
        if not cls.TELEGRAM_BOT_TOKEN:
            errors.append("TELEGRAM_BOT_TOKEN is not set")
        
        if not cls.TELEGRAM_CHAT_ID:
            errors.append("TELEGRAM_CHAT_ID is not set")
        
        if cls.POLL_INTERVAL_MINUTES < 1:
            errors.append("POLL_INTERVAL_MINUTES must be at least 1")
        
        if errors:
            for error in errors:
                print(f"❌ Configuration Error: {error}")
            return False
        
        return True
    
    @classmethod
    def ensure_directories(cls) -> None:
        """Create necessary directories if they don't exist."""
        cls.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    
    @classmethod
    def get_config_summary(cls) -> str:
        """
        Get a summary of current configuration for logging/debugging.
        
        Returns:
            str: Formatted configuration summary.
        """
        return f"""
╔══════════════════════════════════════════════════════════════╗
║          LinkedIn Job Monitor - Configuration                ║
╠══════════════════════════════════════════════════════════════╣
║ Poll Interval:        {cls.POLL_INTERVAL_MINUTES} minutes
║ Status Updates:       Every {cls.STATUS_UPDATE_INTERVAL_MINUTES} minutes
║ Location:             {cls.MONITOR_LOCATION}
║ Keywords:             {', '.join(cls.JOB_KEYWORDS)}
║ Database:             {cls.DATABASE_PATH}
║ Log Level:            {cls.LOG_LEVEL}
╚══════════════════════════════════════════════════════════════╝
"""


# Telegram message templates
class MessageTemplates:
    """Templates for Telegram messages with rich formatting."""
    
    JOB_ALERT = """🔔 *New Job Alert\\!*

💼 *Position*: {title}
🏢 *Company*: {company}
📍 *Location*: {location}
📊 *Seniority Level*: {seniority_level}
📋 *Employment Type*: {employment_type}

📅 *Posted*: {posted_date}

🔗 [Apply on LinkedIn]({job_url})

\\-\\-\\-
🤖 LinkedIn Job Monitor \\| Tracking: Software Engineer 1, AI Engineer 1, SDE 1, ML Engineer 1"""

    STATUS_UPDATE = """🤖 *LinkedIn Job Monitor Status*

✅ Script is running normally
🔍 Continuously monitoring for new jobs
📊 Keywords: Software Engineer 1, AI Engineer 1, SDE 1, ML Engineer 1
📍 Location: {location}

🕐 Status check: {check_time}
⏰ Next check in: {next_check_minutes} minutes
📋 Total jobs tracked: {total_jobs}

Current status: {status_message}"""

    ERROR_ALERT = """⚠️ *LinkedIn Job Monitor Error*

❌ An error occurred during monitoring:

```
{error_message}
```

🕐 Time: {error_time}
🔄 The bot will continue attempting to monitor\\."""

    STARTUP_MESSAGE = """🚀 *LinkedIn Job Monitor Started*

✅ Bot is now active and monitoring for new jobs

📊 *Configuration:*
• Keywords: Software Engineer 1, AI Engineer 1, SDE 1, ML Engineer 1
• Location: {location}
• Poll Interval: Every {poll_interval} minutes
• Status Updates: Every {status_interval} minutes

📋 Total jobs in database: {total_jobs}

🔍 First check starting now\\.\\.\\."""

    SHUTDOWN_MESSAGE = """🛑 *LinkedIn Job Monitor Stopped*

The bot has been gracefully shut down\\.

📋 Final stats:
• Total jobs tracked: {total_jobs}
• Last check: {last_check}

Goodbye\\! 👋"""
