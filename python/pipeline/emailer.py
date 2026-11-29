"""
emailer.py — Email delivery system for subscriber distribution.

Features:
- Full SMTP support (Hostinger, SendGrid, Amazon SES, Mailgun, Postmark, custom VPS postfix).
- STARTTLS / SSL security, authentication, sender identity customization.
- Dry-run / Local preview mode: Automatically outputs rendered HTML emails to `output/` directory
  for headless verification and offline VPS runs.
- Webhook notifications (Discord / Slack / Telegram) upon successful weekly dispatch.
"""

import os
import smtplib
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime
import json
import urllib.request

logger = logging.getLogger("emailer")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

class EmailDeliveryResult:
    def __init__(self, success: bool, message: str, preview_path: Optional[str] = None):
        self.success = success
        self.message = message
        self.preview_path = preview_path

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "message": self.message,
            "preview_path": self.preview_path
        }

class Emailer:
    """Delivers generated instructions via SMTP or dry-run local preview."""

    def __init__(self):
        self.smtp_host = os.getenv("SMTP_HOST", "")
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_user = os.getenv("SMTP_USER", "")
        self.smtp_pass = os.getenv("SMTP_PASS", "")
        self.sender_email = os.getenv("SMTP_FROM", os.getenv("SMTP_USER", "deals@discounts-tan.com"))
        self.sender_name = os.getenv("SMTP_FROM_NAME", "Discounts-TAN Weekly Deal Dispatch")
        self.webhook_url = os.getenv("WEBHOOK_NOTIFICATION_URL", "")

    def is_smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_user and self.smtp_pass)

    def send_email(
        self,
        recipient: str,
        subject: str,
        html_content: str,
        text_content: Optional[str] = None,
        dry_run: bool = False
    ) -> EmailDeliveryResult:
        """
        Sends email via SMTP or writes to local preview file if dry_run or SMTP not configured.
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_recipient = recipient.replace("@", "_at_").replace(".", "_")
        preview_filename = f"email_{safe_recipient}_{timestamp}.html"
        preview_filepath = OUTPUT_DIR / preview_filename

        # Always save local copy for inspection and VPS audit trail
        preview_filepath.write_text(html_content, encoding="utf-8")
        logger.info(f"Local email preview saved: {preview_filepath}")

        if dry_run or not self.is_smtp_configured():
            reason = "Dry-run mode requested" if dry_run else "SMTP credentials not configured"
            msg = f"{reason}. Rendered email saved locally to {preview_filepath}"
            logger.info(msg)
            return EmailDeliveryResult(success=True, message=msg, preview_path=str(preview_filepath))

        # Perform live SMTP delivery
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = f"{self.sender_name} <{self.sender_email}>"
            msg["To"] = recipient

            if text_content:
                part1 = MIMEText(text_content, "plain", "utf-8")
                msg.attach(part1)

            part2 = MIMEText(html_content, "html", "utf-8")
            msg.attach(part2)

            logger.info(f"Connecting to SMTP server {self.smtp_host}:{self.smtp_port}...")
            if self.smtp_port == 465:
                server = smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, timeout=15)
            else:
                server = smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=15)
                server.starttls()

            server.login(self.smtp_user, self.smtp_pass)
            server.sendmail(self.sender_email, [recipient], msg.as_string())
            server.quit()

            success_msg = f"Email successfully delivered to {recipient} via {self.smtp_host}."
            logger.info(success_msg)

            # Fire webhook if configured
            self._notify_webhook(recipient, subject)

            return EmailDeliveryResult(success=True, message=success_msg, preview_path=str(preview_filepath))

        except Exception as e:
            err_msg = f"Failed to send email to {recipient} via SMTP: {str(e)}"
            logger.error(err_msg)
            return EmailDeliveryResult(success=False, message=err_msg, preview_path=str(preview_filepath))

    def _notify_webhook(self, recipient: str, subject: str) -> None:
        """Sends notification payload to Slack/Discord webhook."""
        if not self.webhook_url:
            return
        payload = {
            "text": f"🚀 **Weekly Discount Run Dispatched!**\n**Recipient:** `{recipient}`\n**Subject:** {subject}\n**Time:** {datetime.now().isoformat()}"
        }
        try:
            req = urllib.request.Request(
                self.webhook_url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            urllib.request.urlopen(req, timeout=5)
            logger.info("Webhook notification sent.")
        except Exception as e:
            logger.warning(f"Could not deliver webhook notification: {e}")
