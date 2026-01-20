"""
LinkedIn Job Monitor Bot - Telegram Client Module

This module provides a wrapper around the Telegram Bot API
for sending job alerts and status updates.
"""

import logging
import asyncio
from typing import Dict, Any, Optional
from datetime import datetime

from telegram import Bot
from telegram.error import TelegramError, NetworkError, TimedOut
from telegram.constants import ParseMode

logger = logging.getLogger(__name__)


class TelegramClient:
    """
    Telegram Bot API wrapper for sending notifications.
    
    Handles message sending with proper formatting and error handling.
    
    Attributes:
        bot_token: Telegram bot authentication token.
        chat_id: Target chat/group/channel ID for messages.
    """
    
    def __init__(self, bot_token: str, chat_id: str):
        """
        Initialize the Telegram client.
        
        Args:
            bot_token: Bot token from @BotFather.
            chat_id: Target chat ID for messages.
        """
        self.bot_token = bot_token
        self.chat_id = chat_id
        self._bot: Optional[Bot] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        
        if not bot_token:
            raise ValueError("Telegram bot token is required")
        if not chat_id:
            raise ValueError("Telegram chat ID is required")
        
        logger.info(f"TelegramClient initialized for chat ID: {chat_id}")
    
    def _get_bot(self) -> Bot:
        """Get or create the Bot instance."""
        if self._bot is None:
            self._bot = Bot(token=self.bot_token)
        return self._bot
    
    def _get_event_loop(self) -> asyncio.AbstractEventLoop:
        """Get or create an event loop for async operations."""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_closed():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        return loop
    
    def _run_async(self, coro):
        """Run an async coroutine synchronously."""
        loop = self._get_event_loop()
        return loop.run_until_complete(coro)
    
    async def _send_message_async(
        self,
        text: str,
        parse_mode: str = ParseMode.MARKDOWN_V2,
        disable_preview: bool = False
    ) -> bool:
        """
        Send a message asynchronously.
        
        Args:
            text: Message text to send.
            parse_mode: Telegram parse mode (MarkdownV2, HTML, etc.)
            disable_preview: Whether to disable link previews.
        
        Returns:
            True if message was sent successfully.
        """
        try:
            bot = self._get_bot()
            await bot.send_message(
                chat_id=self.chat_id,
                text=text,
                parse_mode=parse_mode,
                disable_web_page_preview=disable_preview
            )
            return True
        except Exception as e:
            logger.error(f"Failed to send Telegram message: {e}")
            raise
    
    def send_message(
        self,
        text: str,
        parse_mode: str = ParseMode.MARKDOWN_V2,
        disable_preview: bool = False,
        retries: int = 3
    ) -> bool:
        """
        Send a message to the configured Telegram chat.
        
        Args:
            text: Message text to send.
            parse_mode: Telegram parse mode (MarkdownV2, HTML, etc.)
            disable_preview: Whether to disable link previews.
            retries: Number of retry attempts on failure.
        
        Returns:
            True if message was sent successfully.
        """
        for attempt in range(retries):
            try:
                self._run_async(
                    self._send_message_async(text, parse_mode, disable_preview)
                )
                logger.debug("Message sent successfully")
                return True
            
            except (NetworkError, TimedOut) as e:
                logger.warning(f"Network error on attempt {attempt + 1}: {e}")
                if attempt < retries - 1:
                    asyncio.sleep(2 ** attempt)  # Exponential backoff
                continue
            
            except TelegramError as e:
                logger.error(f"Telegram API error: {e}")
                # If it's a formatting error, try to send as plain text
                if "can't parse" in str(e).lower() and parse_mode:
                    logger.info("Retrying message without formatting...")
                    try:
                        self._run_async(
                            self._send_message_async(text, parse_mode=None, disable_preview=disable_preview)
                        )
                        return True
                    except Exception:
                        pass
                return False
            
            except Exception as e:
                logger.error(f"Unexpected error sending message: {e}")
                return False
        
        return False
    
    def send_job_alert(self, job_data: Dict[str, Any], next_check_minutes: int = 30) -> bool:
        """
        Send a formatted job alert message.
        
        Args:
            job_data: Dictionary containing job information.
            next_check_minutes: Minutes until next check.
        
        Returns:
            True if alert was sent successfully.
        """
        from job_parser import format_job_for_telegram
        
        try:
            message = format_job_for_telegram(job_data, next_check_minutes)
            success = self.send_message(message, disable_preview=True)
            
            if success:
                logger.info(f"Job alert sent: {job_data.get('title')} at {job_data.get('company')}")
            
            return success
        
        except Exception as e:
            logger.error(f"Failed to send job alert: {e}")
            return False
    
    def send_status_message(
        self,
        total_jobs: int,
        location: str = "India",
        status_message: str = "No new jobs detected",
        next_check_minutes: int = 30
    ) -> bool:
        """
        Send a status update message.
        
        Args:
            total_jobs: Total number of jobs tracked.
            location: Monitored location.
            status_message: Current status description.
            next_check_minutes: Minutes until next check.
        
        Returns:
            True if status was sent successfully.
        """
        from job_parser import format_status_for_telegram
        
        try:
            message = format_status_for_telegram(
                total_jobs=total_jobs,
                location=location,
                status_message=status_message,
                next_check_minutes=next_check_minutes
            )
            success = self.send_message(message)
            
            if success:
                logger.info("Status update sent to Telegram")
            
            return success
        
        except Exception as e:
            logger.error(f"Failed to send status message: {e}")
            return False
    
    def send_error_alert(self, error_message: str) -> bool:
        """
        Send an error notification message.
        
        Args:
            error_message: Description of the error.
        
        Returns:
            True if error alert was sent successfully.
        """
        from job_parser import escape_markdown_v2
        
        try:
            error_time = datetime.now().strftime("%B %d, %Y at %I:%M %p")
            error_time = escape_markdown_v2(error_time)
            
            # Escape the error message for MarkdownV2
            # But keep it somewhat readable
            safe_error = error_message.replace("\\", "\\\\")
            for char in ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']:
                safe_error = safe_error.replace(char, f"\\{char}")
            
            message = f"""⚠️ *LinkedIn Job Monitor Error*

❌ An error occurred during monitoring:

```
{safe_error}
```

🕐 Time: {error_time}
🔄 The bot will continue attempting to monitor\\."""
            
            return self.send_message(message)
        
        except Exception as e:
            logger.error(f"Failed to send error alert: {e}")
            return False
    
    def send_startup_message(
        self,
        location: str,
        poll_interval: int,
        status_interval: int,
        total_jobs: int
    ) -> bool:
        """
        Send a startup notification message.
        
        Args:
            location: Monitored location.
            poll_interval: Poll interval in minutes.
            status_interval: Status update interval in minutes.
            total_jobs: Total jobs in database.
        
        Returns:
            True if message was sent successfully.
        """
        from job_parser import escape_markdown_v2
        
        try:
            location = escape_markdown_v2(location)
            
            message = f"""🚀 *LinkedIn Job Monitor Started*

✅ Bot is now active and monitoring for new jobs

📊 *Configuration:*
• Keywords: Software Engineer 1, AI Engineer 1, SDE 1, ML Engineer 1
• Location: {location}
• Poll Interval: Every {poll_interval} minutes
• Status Updates: Every {status_interval} minutes

📋 Total jobs in database: {total_jobs}

🔍 First check starting now\\.\\.\\."""
            
            return self.send_message(message)
        
        except Exception as e:
            logger.error(f"Failed to send startup message: {e}")
            return False
    
    def send_shutdown_message(self, total_jobs: int, last_check: str = "Unknown") -> bool:
        """
        Send a shutdown notification message.
        
        Args:
            total_jobs: Total jobs tracked.
            last_check: Time of last check.
        
        Returns:
            True if message was sent successfully.
        """
        from job_parser import escape_markdown_v2
        
        try:
            last_check = escape_markdown_v2(last_check)
            
            message = f"""🛑 *LinkedIn Job Monitor Stopped*

The bot has been gracefully shut down\\.

📋 Final stats:
• Total jobs tracked: {total_jobs}
• Last check: {last_check}

Goodbye\\! 👋"""
            
            return self.send_message(message)
        
        except Exception as e:
            logger.error(f"Failed to send shutdown message: {e}")
            return False
    
    def test_connection(self) -> Dict[str, Any]:
        """
        Test the Telegram bot connection.
        
        Returns:
            Dictionary with connection status and bot info.
        """
        try:
            bot = self._get_bot()
            
            async def get_info():
                return await bot.get_me()
            
            bot_info = self._run_async(get_info())
            
            # Send a test message
            test_message = """🧪 *LinkedIn Job Monitor \\- Connection Test*

✅ Bot connection successful\\!
🤖 This is a test message to verify Telegram integration\\.

If you see this message, the bot is configured correctly\\."""
            
            message_sent = self.send_message(test_message)
            
            result = {
                "success": True,
                "bot_username": bot_info.username,
                "bot_name": bot_info.first_name,
                "message_sent": message_sent,
                "chat_id": self.chat_id
            }
            
            logger.info(f"Telegram connection test successful: @{bot_info.username}")
            return result
        
        except Exception as e:
            logger.error(f"Telegram connection test failed: {e}")
            return {
                "success": False,
                "error": str(e)
            }
