"""
LinkedIn Job Monitor Bot - Database Module

This module handles all SQLite database operations for storing job data
and monitoring logs. Thread-safe operations with proper connection management.
"""

import sqlite3
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional, Any
from contextlib import contextmanager

logger = logging.getLogger(__name__)


class JobDatabase:
    """
    SQLite database handler for the LinkedIn Job Monitor.
    
    Manages job storage, duplicate detection, and monitoring logs.
    Thread-safe with proper connection management.
    
    Attributes:
        db_path: Path to the SQLite database file.
    """
    
    def __init__(self, db_path: str = "./jobs.db"):
        """
        Initialize the database handler.
        
        Args:
            db_path: Path to the SQLite database file.
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._create_tables()
        logger.info(f"Database initialized at {self.db_path}")
    
    @contextmanager
    def _get_connection(self):
        """
        Context manager for database connections.
        
        Yields:
            sqlite3.Connection: Database connection object.
        """
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            conn.close()
    
    def _create_tables(self) -> None:
        """Create database tables if they don't exist."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Jobs table - stores all tracked job postings
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    linkedin_job_id TEXT UNIQUE NOT NULL,
                    title TEXT NOT NULL,
                    company TEXT,
                    location TEXT,
                    seniority_level TEXT,
                    employment_type TEXT,
                    job_url TEXT,
                    description TEXT,
                    posted_date TEXT,
                    detected_date TEXT NOT NULL,
                    alert_sent INTEGER DEFAULT 0,
                    search_keyword TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create index for faster lookups
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_linkedin_job_id 
                ON jobs(linkedin_job_id)
            """)
            
            # Monitoring log table - tracks each check cycle
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS monitoring_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    check_timestamp TEXT NOT NULL,
                    jobs_found INTEGER DEFAULT 0,
                    new_jobs_found INTEGER DEFAULT 0,
                    status TEXT,
                    error_message TEXT,
                    duration_seconds REAL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            logger.debug("Database tables created/verified successfully")
    
    def add_job(self, job_data: Dict[str, Any]) -> bool:
        """
        Add a new job to the database.
        
        Args:
            job_data: Dictionary containing job information with keys:
                - linkedin_job_id: Unique job ID from LinkedIn
                - title: Job title
                - company: Company name
                - location: Job location
                - seniority_level: Experience level required
                - employment_type: Full-time, Contract, etc.
                - job_url: URL to the job posting
                - description: Job description text
                - posted_date: When the job was posted
                - search_keyword: The keyword used to find this job
        
        Returns:
            bool: True if job was added, False if it already exists.
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                # Use INSERT OR IGNORE to silently skip duplicates
                cursor.execute("""
                    INSERT OR IGNORE INTO jobs (
                        linkedin_job_id, title, company, location,
                        seniority_level, employment_type, job_url,
                        description, posted_date, detected_date, search_keyword
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    job_data.get("linkedin_job_id"),
                    job_data.get("title"),
                    job_data.get("company"),
                    job_data.get("location"),
                    job_data.get("seniority_level"),
                    job_data.get("employment_type"),
                    job_data.get("job_url"),
                    job_data.get("description"),
                    job_data.get("posted_date"),
                    datetime.now().isoformat(),
                    job_data.get("search_keyword")
                ))
                
                # Check if row was actually inserted
                if cursor.rowcount > 0:
                    logger.info(f"Added new job: {job_data.get('title')} at {job_data.get('company')}")
                    return True
                else:
                    logger.debug(f"Job already exists: {job_data.get('linkedin_job_id')}")
                    return False
        except Exception as e:
            logger.error(f"Error adding job: {e}")
            raise
    
    def job_exists(self, linkedin_job_id: str) -> bool:
        """
        Check if a job already exists in the database.
        
        Args:
            linkedin_job_id: The LinkedIn job ID to check.
        
        Returns:
            bool: True if job exists, False otherwise.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT 1 FROM jobs WHERE linkedin_job_id = ?",
                (linkedin_job_id,)
            )
            return cursor.fetchone() is not None
    
    def get_all_jobs(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Retrieve all jobs from the database.
        
        Args:
            limit: Maximum number of jobs to return (None for all).
        
        Returns:
            List of job dictionaries.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            query = "SELECT * FROM jobs ORDER BY detected_date DESC"
            if limit:
                query += f" LIMIT {limit}"
            cursor.execute(query)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def get_job_count(self) -> int:
        """
        Get the total number of jobs in the database.
        
        Returns:
            int: Total job count.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM jobs")
            return cursor.fetchone()[0]
    
    def get_existing_job_ids(self) -> set:
        """
        Get all existing LinkedIn job IDs for fast lookup.
        
        Returns:
            set: Set of all stored LinkedIn job IDs.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT linkedin_job_id FROM jobs")
            return {row[0] for row in cursor.fetchall()}
    
    def update_job(self, job_id: int, data: Dict[str, Any]) -> bool:
        """
        Update an existing job record.
        
        Args:
            job_id: The database ID of the job to update.
            data: Dictionary of fields to update.
        
        Returns:
            bool: True if update was successful.
        """
        if not data:
            return False
        
        # Build UPDATE query dynamically
        set_clause = ", ".join([f"{key} = ?" for key in data.keys()])
        values = list(data.values()) + [job_id]
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                f"UPDATE jobs SET {set_clause} WHERE id = ?",
                values
            )
            return cursor.rowcount > 0
    
    def mark_alert_sent(self, linkedin_job_id: str) -> bool:
        """
        Mark a job's alert as sent.
        
        Args:
            linkedin_job_id: The LinkedIn job ID.
        
        Returns:
            bool: True if update was successful.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE jobs SET alert_sent = 1 WHERE linkedin_job_id = ?",
                (linkedin_job_id,)
            )
            return cursor.rowcount > 0
    
    def delete_job(self, job_id: int) -> bool:
        """
        Delete a job from the database.
        
        Args:
            job_id: The database ID of the job to delete.
        
        Returns:
            bool: True if deletion was successful.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
            deleted = cursor.rowcount > 0
            if deleted:
                logger.info(f"Deleted job with ID: {job_id}")
            return deleted
    
    def clear_all_jobs(self) -> int:
        """
        Delete all jobs from the database.
        
        Returns:
            int: Number of jobs deleted.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM jobs")
            count = cursor.fetchone()[0]
            cursor.execute("DELETE FROM jobs")
            logger.warning(f"Cleared all {count} jobs from database")
            return count
    
    def log_check(self, check_data: Dict[str, Any]) -> None:
        """
        Log a monitoring check cycle.
        
        Args:
            check_data: Dictionary containing:
                - jobs_found: Total jobs found in this check
                - new_jobs_found: Number of new jobs
                - status: 'success' or 'error'
                - error_message: Error details if status is 'error'
                - duration_seconds: How long the check took
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO monitoring_log (
                    check_timestamp, jobs_found, new_jobs_found,
                    status, error_message, duration_seconds
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                datetime.now().isoformat(),
                check_data.get("jobs_found", 0),
                check_data.get("new_jobs_found", 0),
                check_data.get("status", "unknown"),
                check_data.get("error_message"),
                check_data.get("duration_seconds")
            ))
    
    def get_recent_logs(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get recent monitoring logs.
        
        Args:
            limit: Maximum number of logs to return.
        
        Returns:
            List of log entry dictionaries.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """SELECT * FROM monitoring_log 
                   ORDER BY check_timestamp DESC 
                   LIMIT ?""",
                (limit,)
            )
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get database statistics.
        
        Returns:
            Dictionary with stats like total_jobs, recent_jobs, etc.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Total jobs
            cursor.execute("SELECT COUNT(*) FROM jobs")
            total_jobs = cursor.fetchone()[0]
            
            # Jobs in last 24 hours
            cursor.execute("""
                SELECT COUNT(*) FROM jobs 
                WHERE detected_date >= datetime('now', '-1 day')
            """)
            jobs_last_24h = cursor.fetchone()[0]
            
            # Total checks
            cursor.execute("SELECT COUNT(*) FROM monitoring_log")
            total_checks = cursor.fetchone()[0]
            
            # Last check time
            cursor.execute("""
                SELECT check_timestamp FROM monitoring_log 
                ORDER BY check_timestamp DESC LIMIT 1
            """)
            last_check_row = cursor.fetchone()
            last_check = last_check_row[0] if last_check_row else None
            
            return {
                "total_jobs": total_jobs,
                "jobs_last_24h": jobs_last_24h,
                "total_checks": total_checks,
                "last_check": last_check
            }
