from html import escape

from django.conf import settings
from django.core.mail import EmailMultiAlternatives


def send_pylearn_email(subject, name, heading, message, button_text, button_url, recipient, footer):
    safe_name = escape(name or "there")
    safe_heading = escape(heading)
    safe_message = escape(message)
    safe_button = escape(button_text)
    safe_url = escape(button_url, quote=True)
    safe_footer = escape(footer)

    html = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="UTF-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
    </head>
    <body style="margin:0;padding:40px 16px;background:#f1f5f9;font-family:Arial,Helvetica,sans-serif;color:#0f172a;">
      <table role="presentation" cellpadding="0" cellspacing="0" style="width:100%;max-width:560px;margin:0 auto;background:#ffffff;border:1px solid #e2e8f0;border-radius:12px;">
        <tr>
          <td style="padding:32px;">
            <div style="font-size:26px;font-weight:800;letter-spacing:-1px;color:#2563eb;">PyLearn</div>
            <div style="height:1px;background:#e2e8f0;margin:24px 0;"></div>
            <h1 style="font-size:24px;line-height:1.3;margin:0 0 24px;">{safe_heading}</h1>
            <p style="font-size:15px;line-height:1.7;color:#334155;">Hi {safe_name},</p>
            <p style="font-size:15px;line-height:1.7;color:#475569;">{safe_message}</p>
            <table role="presentation" cellpadding="0" cellspacing="0" style="margin:28px 0;">
              <tr>
                <td style="background:#2563eb;border-radius:7px;">
                  <a href="{safe_url}" style="display:inline-block;padding:14px 22px;color:#ffffff;text-decoration:none;font-size:14px;font-weight:700;">{safe_button}</a>
                </td>
              </tr>
            </table>
            <p style="font-size:13px;line-height:1.7;color:#64748b;">{safe_footer}</p>
            <p style="font-size:12px;line-height:1.6;color:#64748b;overflow-wrap:anywhere;">
              If the button doesn't work, copy this link:<br>
              <a href="{safe_url}" style="color:#2563eb;word-break:break-all;">{safe_url}</a>
            </p>
            <div style="height:1px;background:#e2e8f0;margin:28px 0 18px;"></div>
            <p style="font-size:12px;color:#94a3b8;margin:0;">PyLearn · Learn Python, one step at a time.</p>
          </td>
        </tr>
      </table>
    </body>
    </html>
    """

    text = (
        f"Hi {name or 'there'},\n\n"
        f"{message}\n\n"
        f"{button_text}: {button_url}\n\n"
        f"{footer}\n\n"
        "PyLearn Team"
    )

    email = EmailMultiAlternatives(
        subject=subject,
        body=text,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[recipient],
    )
    email.attach_alternative(html, "text/html")
    email.send()


def send_welcome_email(user):
    send_pylearn_email(
        subject="Welcome to PyLearn!",
        name=user.first_name,
        heading="Welcome to PyLearn!",
        message=(
            "Your account is ready. Start exploring Python lessons, "
            "practice coding, and track your learning progress in one place."
        ),
        button_text="Start learning",
        button_url=f"{settings.FRONTEND_URL.rstrip('/')}/login",
        recipient=user.email,
        footer="We're happy to have you learning with us.",
    )
