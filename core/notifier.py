"""SMTP email notifications for price drops."""
from __future__ import annotations

import logging
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

logger = logging.getLogger(__name__)


def send_price_drop_email(
    product_name: str,
    old_price: float,
    new_price: float,
    url: str,
    site: str,
) -> None:
    smtp_host = os.environ["SMTP_HOST"]
    smtp_port = int(os.environ.get("SMTP_PORT", "587"))
    smtp_user = os.environ["SMTP_USER"]
    smtp_pass = os.environ["SMTP_PASS"]
    recipient = os.environ.get("NOTIFY_EMAIL", smtp_user)

    saving = old_price - new_price
    pct = (saving / old_price) * 100

    subject = f"[Price Drop] {product_name} — ${new_price:.2f} on {site.title()}"

    html = f"""
    <html><body style="font-family:Arial,sans-serif;color:#222;max-width:600px;margin:auto">
      <h2 style="color:#e63946">Price Drop Alert!</h2>
      <table cellpadding="8" style="border-collapse:collapse;width:100%">
        <tr><td><strong>Product</strong></td><td>{product_name}</td></tr>
        <tr style="background:#f8f8f8">
          <td><strong>Site</strong></td><td>{site.title()}</td>
        </tr>
        <tr>
          <td><strong>Old Price</strong></td>
          <td><s style="color:#888">${old_price:.2f}</s></td>
        </tr>
        <tr style="background:#f8f8f8">
          <td><strong>New Price</strong></td>
          <td><strong style="color:#2a9d8f;font-size:1.2em">${new_price:.2f}</strong></td>
        </tr>
        <tr>
          <td><strong>You Save</strong></td>
          <td style="color:#e63946">${saving:.2f} ({pct:.1f}% off)</td>
        </tr>
      </table>
      <p style="margin-top:24px">
        <a href="{url}"
           style="background:#e63946;color:#fff;padding:12px 24px;
                  text-decoration:none;border-radius:4px;font-weight:bold">
          Buy Now on {site.title()}
        </a>
      </p>
      <p style="color:#888;font-size:0.8em;margin-top:32px">
        Sent by Price Log System &mdash; price may have changed since last check.
      </p>
    </body></html>
    """

    plain = (
        f"Price Drop: {product_name}\n"
        f"Site: {site.title()}\n"
        f"Old: ${old_price:.2f}  →  New: ${new_price:.2f}\n"
        f"Savings: ${saving:.2f} ({pct:.1f}% off)\n"
        f"Link: {url}"
    )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = smtp_user
    msg["To"] = recipient
    msg.attach(MIMEText(plain, "plain"))
    msg.attach(MIMEText(html, "html"))

    with smtplib.SMTP(smtp_host, smtp_port) as server:
        server.ehlo()
        server.starttls()
        server.login(smtp_user, smtp_pass)
        server.sendmail(smtp_user, [recipient], msg.as_string())

    logger.info("email sent to %s for '%s'", recipient, product_name)
