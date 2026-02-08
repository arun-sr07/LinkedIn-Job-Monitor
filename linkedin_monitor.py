"""
LinkedIn Job Monitor Bot - Main Monitor Module

This module contains the core LinkedInJobMonitor class that orchestrates
job fetching, change detection, and alert sending.
"""

import time
import logging
import requests
from datetime import datetime
from typing import List, Dict, Any, Optional, Set
from urllib.parse import urlencode

from config import Config
from database import JobDatabase
from telegram_client import TelegramClient
from job_parser import parse_jobs_response, validate_job_data, filter_jobs_by_location, filter_jobs_by_company, prioritize_jobs_by_company, filter_jobs_by_excluded_keywords, filter_easy_apply_jobs, filter_jobs_by_experience, parse_job_description, filter_jobs_by_excluded_companies

logger = logging.getLogger(__name__)


class LinkedInMonitorError(Exception):
    """Custom exception for LinkedIn monitoring errors."""
    pass


class LinkedInJobMonitor:
    """
    Main class for monitoring LinkedIn job postings.
    
    This class handles:
    - Fetching jobs from LinkedIn's guest API
    - Detecting new job postings
    - Sending Telegram alerts for new jobs
    - Periodic status updates
    
    Attributes:
        config: Configuration instance.
        database: Job database handler.
        telegram: Telegram client for notifications.
        is_first_run: Flag to skip alerts on first run.
        last_status_update: Timestamp of last status update.
    """
    
    def __init__(
        self,
        telegram_token: Optional[str] = None,
        chat_id: Optional[str] = None,
        db_path: Optional[str] = None
    ):
        """
        Initialize the LinkedIn Job Monitor.
        
        Args:
            telegram_token: Telegram bot token (uses config if not provided).
            chat_id: Telegram chat ID (uses config if not provided).
            db_path: Database path (uses config if not provided).
        """
        self.config = Config
        
        # Initialize database
        self.database = JobDatabase(db_path or Config.DATABASE_PATH)
        
        # Initialize Telegram client
        token = telegram_token or Config.TELEGRAM_BOT_TOKEN
        chat = chat_id or Config.TELEGRAM_CHAT_ID
        self.telegram = TelegramClient(token, chat)
        
        # Internal state
        self.is_first_run = True
        self.last_status_update = datetime.now()
        self._session = requests.Session()
        self._session.headers.update(Config.REQUEST_HEADERS)
        
        # Tracking
        self._jobs_found_this_cycle = 0
        self._new_jobs_this_cycle = 0
        self._errors_this_cycle = 0
        
        logger.info("LinkedInJobMonitor initialized")
    
    def fetch_linkedin_jobs(
        self,
        keyword: str,
        location: str = "India",
        page: int = 0,
        time_period_seconds: int = 3600
    ) -> List[Dict[str, Any]]:
        """
        Fetch job listings from LinkedIn's guest API.
        
        Args:
            keyword: Job title keyword to search.
            location: Geographic location filter.
            page: Page number for pagination (0-indexed).
            time_period_seconds: Time filter in seconds (3600=1hr, 86400=24hr).
        
        Returns:
            List of parsed job dictionaries.
        
        Raises:
            LinkedInMonitorError: If fetching fails after all retries.
        """
        start = page * Config.JOBS_PER_PAGE
        
        params = {
            "keywords": keyword,
            "location": location,
            "start": start,
            "sortBy": "DD",  # Date descending (newest first)
            "f_TPR": f"r{time_period_seconds}",  # Dynamic time filter
        }
        
        url = f"{Config.LINKEDIN_API_BASE_URL}?{urlencode(params)}"
        
        # Retry logic with exponential backoff
        delay = Config.INITIAL_RETRY_DELAY
        last_error = None
        
        for attempt in range(Config.MAX_RETRIES):
            try:
                logger.debug(f"Fetching jobs: keyword='{keyword}', page={page}, attempt={attempt + 1}")
                
                response = self._session.get(url, timeout=30)
                
                # Handle rate limiting
                if response.status_code == 429:
                    retry_after = int(response.headers.get("Retry-After", delay * 2))
                    logger.warning(f"Rate limited. Waiting {retry_after} seconds...")
                    time.sleep(retry_after)
                    continue
                
                # Handle server errors
                if response.status_code >= 500:
                    logger.warning(f"Server error {response.status_code}. Retrying...")
                    time.sleep(delay)
                    delay *= Config.RETRY_BACKOFF_MULTIPLIER
                    continue
                
                response.raise_for_status()
                
                # Parse the response
                jobs = parse_jobs_response(response.text, keyword)
                logger.info(f"Fetched {len(jobs)} jobs for keyword '{keyword}' (page {page})")
                
                # Add delay between requests
                time.sleep(Config.REQUEST_DELAY)
                
                return jobs
            
            except requests.exceptions.Timeout:
                logger.warning(f"Request timeout for '{keyword}' (attempt {attempt + 1})")
                last_error = "Request timeout"
            
            except requests.exceptions.ConnectionError as e:
                logger.warning(f"Connection error: {e} (attempt {attempt + 1})")
                last_error = str(e)
            
            except requests.exceptions.RequestException as e:
                logger.error(f"Request failed: {e}")
                last_error = str(e)
            
            except Exception as e:
                logger.error(f"Unexpected error: {e}")
                last_error = str(e)
            
            # Wait before retry
            time.sleep(delay)
            delay *= Config.RETRY_BACKOFF_MULTIPLIER
        
        logger.error(f"Failed to fetch jobs after {Config.MAX_RETRIES} attempts")
        raise LinkedInMonitorError(f"Failed to fetch jobs for '{keyword}': {last_error}")
    
    def fetch_all_jobs(self) -> List[Dict[str, Any]]:
        """
        Fetch jobs for all configured keywords.
        
        Returns:
            Combined list of all jobs from all keywords.
        """
        all_jobs = []
        seen_ids: Set[str] = set()
        
        # Use 24 hours on first run, 1 hour on subsequent runs
        if self.is_first_run:
            time_period = 86400  # 24 hours in seconds
            logger.info("First run: Searching jobs from last 24 hours")
        else:
            time_period = 7200  # 2 hours in seconds
            logger.info("Subsequent run: Searching jobs from last 2 hours")
        
        for keyword in Config.JOB_KEYWORDS:
            try:
                logger.info(f"Searching for: {keyword}")
                
                # Fetch multiple pages per keyword
                for page in range(Config.MAX_PAGES_PER_KEYWORD):
                    jobs = self.fetch_linkedin_jobs(
                        keyword=keyword,
                        location=Config.MONITOR_LOCATION,
                        page=page,
                        time_period_seconds=time_period
                    )
                    
                    if not jobs:
                        break  # No more results for this keyword
                    
                    # De-duplicate across keywords
                    for job in jobs:
                        job_id = job.get("linkedin_job_id")
                        if job_id and job_id not in seen_ids:
                            seen_ids.add(job_id)
                            all_jobs.append(job)
                    
                    # Stop if we got less than a full page
                    if len(jobs) < Config.JOBS_PER_PAGE:
                        break
            
            except LinkedInMonitorError as e:
                logger.error(f"Error fetching jobs for '{keyword}': {e}")
                self._errors_this_cycle += 1
                continue
            
            except Exception as e:
                logger.error(f"Unexpected error for '{keyword}': {e}")
                self._errors_this_cycle += 1
                continue
        
        # Filter by location
        filtered_jobs = filter_jobs_by_location(all_jobs, Config.MONITOR_LOCATION)
        logger.info(f"Total jobs fetched: {len(all_jobs)}, after location filter: {len(filtered_jobs)}")
        
        # Filter out senior/lead roles based on excluded keywords
        if Config.EXCLUDED_TITLE_KEYWORDS:
            filtered_jobs = filter_jobs_by_excluded_keywords(filtered_jobs, Config.EXCLUDED_TITLE_KEYWORDS)
        
        # Filter out Easy Apply jobs
        filtered_jobs = filter_easy_apply_jobs(filtered_jobs)
        
        # Filter out excluded companies (Infosys, Cognizant, TCS, etc.)
        if Config.EXCLUDED_COMPANIES:
            filtered_jobs = filter_jobs_by_excluded_companies(filtered_jobs, Config.EXCLUDED_COMPANIES)
        
        # Filter by experience level (requires fetching job descriptions)
        if Config.ENABLE_EXPERIENCE_FILTER and filtered_jobs:
            logger.info(f"Checking experience requirements for {len(filtered_jobs)} jobs...")
            filtered_jobs = self._filter_by_experience(filtered_jobs)
        
        # Prioritize big companies (they appear first, but ALL jobs are still included)
        if Config.FILTER_BY_COMPANY and Config.TARGET_COMPANIES:
            prioritized_jobs = prioritize_jobs_by_company(filtered_jobs, Config.TARGET_COMPANIES)
            return prioritized_jobs
        
        return filtered_jobs
    
    def fetch_job_description(self, job_id: str) -> Optional[str]:
        """
        Fetch the job description from LinkedIn job detail page.
        
        Args:
            job_id: LinkedIn job ID.
        
        Returns:
            Job description text or None if failed.
        """
        url = Config.LINKEDIN_JOB_URL_TEMPLATE.format(job_id=job_id)
        
        try:
            response = self._session.get(url, timeout=30)
            if response.status_code == 200:
                description = parse_job_description(response.text)
                time.sleep(0.5)  # Small delay to avoid rate limiting
                return description
            else:
                logger.warning(f"Failed to fetch job {job_id}: HTTP {response.status_code}")
                return None
        except Exception as e:
            logger.error(f"Error fetching job description for {job_id}: {e}")
            return None
    
    def _filter_by_experience(self, jobs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Filter jobs by experience requirement.
        
        Fetches job descriptions and filters out jobs requiring more than
        MAX_EXPERIENCE_YEARS. Jobs without experience requirements are included.
        
        Args:
            jobs: List of job dictionaries.
        
        Returns:
            Filtered list of jobs.
        """
        # Fetch descriptions for jobs that don't have one
        for job in jobs:
            if not job.get("description"):
                job_id = job.get("linkedin_job_id")
                if job_id:
                    description = self.fetch_job_description(job_id)
                    if description:
                        job["description"] = description
        
        # Apply experience filter
        return filter_jobs_by_experience(jobs, Config.MAX_EXPERIENCE_YEARS)
    
    def _is_target_company(self, company_name: str) -> bool:
        """
        Check if a company is in the TARGET_COMPANIES list.
        
        Args:
            company_name: Name of the company to check.
        
        Returns:
            True if company is a target company.
        """
        if not Config.TARGET_COMPANIES:
            return False
        
        company_lower = company_name.lower()
        for target in Config.TARGET_COMPANIES:
            if target.lower() in company_lower or company_lower in target.lower():
                return True
        return False
    
    def detect_new_jobs(self, current_jobs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Detect which jobs are new (not in database).
        
        For TARGET_COMPANIES, jobs are included even if already in database
        to ensure re-alerting for top company opportunities.
        
        Args:
            current_jobs: List of currently fetched jobs.
        
        Returns:
            List of new jobs not previously seen (plus target company jobs for re-alerting).
        """
        new_jobs = []
        existing_ids = self.database.get_existing_job_ids()
        seen_in_this_batch: set = set()  # Prevent duplicates in current batch
        
        for job in current_jobs:
            if not validate_job_data(job):
                continue
            
            job_id = job.get("linkedin_job_id")
            if not job_id or job_id in seen_in_this_batch:
                continue
            
            seen_in_this_batch.add(job_id)
            company = job.get("company", "")
            is_target = self._is_target_company(company)
            
            # Always include jobs from TARGET_COMPANIES (re-alert even if in DB)
            if is_target:
                new_jobs.append(job)
                logger.debug(f"⭐ Target company job: {job.get('title')} at {company}")
            elif job_id not in existing_ids:
                new_jobs.append(job)
                logger.debug(f"New job detected: {job.get('title')} at {company}")
        
        logger.info(f"Detected {len(new_jobs)} jobs to alert (includes target company re-alerts)")
        return new_jobs
    
    def process_new_jobs(self, new_jobs: List[Dict[str, Any]]) -> int:
        """
        Process and store new jobs, sending alerts.
        
        For target company jobs, alerts are sent even if the job already exists
        in the database (re-alerting feature).
        
        Args:
            new_jobs: List of new job dictionaries.
        
        Returns:
            Number of jobs successfully processed.
        """
        processed_count = 0
        
        for job in new_jobs:
            try:
                company = job.get("company", "")
                is_target = self._is_target_company(company)
                
                # Try to add to database (will fail silently if already exists)
                added = self.database.add_job(job)
                
                # Send alert if:
                # 1. Job was newly added to database, OR
                # 2. Job is from a target company (re-alert even if exists)
                should_alert = added or is_target
                
                if should_alert:
                    # Send Telegram alert with next check time
                    alert_sent = self.telegram.send_job_alert(job, Config.POLL_INTERVAL_MINUTES)
                    
                    if alert_sent:
                        if added:
                            self.database.mark_alert_sent(job.get("linkedin_job_id"))
                        if is_target:
                            logger.info(f"⭐ Alert sent for TARGET company: {job.get('title')} at {company}")
                        else:
                            logger.info(f"Alert sent for: {job.get('title')}")
                    else:
                        logger.warning(f"Failed to send alert for: {job.get('title')}")
                    
                    # Small delay between alerts to avoid Telegram rate limits
                    time.sleep(1)
                
                processed_count += 1
            
            except Exception as e:
                logger.error(f"Error processing job {job.get('linkedin_job_id')}: {e}")
        
        return processed_count
    
    def monitor_jobs(self) -> Dict[str, Any]:
        """
        Run a single monitoring cycle.
        
        This method:
        1. Fetches all jobs for configured keywords
        2. Detects new jobs
        3. Stores new jobs and sends alerts
        4. Logs the check result
        
        Returns:
            Dictionary with cycle results.
        """
        start_time = time.time()
        self._jobs_found_this_cycle = 0
        self._new_jobs_this_cycle = 0
        self._errors_this_cycle = 0
        
        result = {
            "status": "success",
            "jobs_found": 0,
            "new_jobs_found": 0,
            "alerts_sent": 0,
            "duration_seconds": 0,
            "error_message": None
        }
        
        try:
            logger.info("=" * 50)
            logger.info("Starting job monitoring cycle...")
            
            # Fetch all jobs
            current_jobs = self.fetch_all_jobs()
            result["jobs_found"] = len(current_jobs)
            self._jobs_found_this_cycle = len(current_jobs)
            
            # Detect new jobs
            new_jobs = self.detect_new_jobs(current_jobs)
            result["new_jobs_found"] = len(new_jobs)
            self._new_jobs_this_cycle = len(new_jobs)
            
            # Process new jobs
            if new_jobs:
                processed = self.process_new_jobs(new_jobs)
                result["alerts_sent"] = processed if not self.is_first_run else 0
                
                if self.is_first_run:
                    logger.info(f"First run: Added {processed} jobs to database (no alerts sent)")
            else:
                logger.info("No new jobs found")
            
            # Mark first run complete
            if self.is_first_run:
                self.is_first_run = False
                logger.info("First run complete. Future new jobs will trigger alerts.")
            
            result["status"] = "success"
        
        except Exception as e:
            logger.error(f"Error during monitoring cycle: {e}")
            result["status"] = "error"
            result["error_message"] = str(e)
            
            # Send error notification
            try:
                self.telegram.send_error_alert(str(e))
            except Exception:
                pass
        
        finally:
            # Calculate duration
            result["duration_seconds"] = round(time.time() - start_time, 2)
            
            # Log the check
            self.database.log_check({
                "jobs_found": result["jobs_found"],
                "new_jobs_found": result["new_jobs_found"],
                "status": result["status"],
                "error_message": result["error_message"],
                "duration_seconds": result["duration_seconds"]
            })
            
            logger.info(f"Monitoring cycle complete: {result}")
            logger.info("=" * 50)
        
        return result
    
    def send_status_update(self, force: bool = False) -> bool:
        """
        Send a status update to Telegram.
        
        Args:
            force: Send even if not due for status update.
        
        Returns:
            True if status was sent.
        """
        now = datetime.now()
        minutes_since_last = (now - self.last_status_update).total_seconds() / 60
        
        # Only send if enough time has passed or forced
        if not force and minutes_since_last < Config.STATUS_UPDATE_INTERVAL_MINUTES:
            return False
        
        try:
            total_jobs = self.database.get_job_count()
            
            status_message = "No new jobs detected"
            if self._new_jobs_this_cycle > 0:
                status_message = f"{self._new_jobs_this_cycle} new job(s) found and alerted"
            elif self._errors_this_cycle > 0:
                status_message = f"Completed with {self._errors_this_cycle} error(s)"
            
            success = self.telegram.send_status_message(
                total_jobs=total_jobs,
                location=Config.MONITOR_LOCATION,
                status_message=status_message,
                next_check_minutes=Config.POLL_INTERVAL_MINUTES
            )
            
            if success:
                self.last_status_update = now
                logger.info("Status update sent")
            
            return success
        
        except Exception as e:
            logger.error(f"Error sending status update: {e}")
            return False
    
    def get_monitor_status(self) -> Dict[str, Any]:
        """
        Get current monitoring status information.
        
        Returns:
            Dictionary with status information.
        """
        stats = self.database.get_stats()
        
        return {
            "is_first_run": self.is_first_run,
            "last_status_update": self.last_status_update.isoformat(),
            "database_stats": stats,
            "config": {
                "poll_interval": Config.POLL_INTERVAL_MINUTES,
                "status_interval": Config.STATUS_UPDATE_INTERVAL_MINUTES,
                "location": Config.MONITOR_LOCATION,
                "keywords": Config.JOB_KEYWORDS
            }
        }
    
    def cleanup(self) -> None:
        """Clean up resources (close sessions, etc.)."""
        try:
            self._session.close()
            logger.info("Monitor cleanup complete")
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")
