"""Operator-only SMTP diagnostic; no credentials, codes or raw exceptions printed."""
import argparse
from email.message import EmailMessage
import smtplib
import socket
import ssl

from auth_service.email_verification import SMTPEmailSender, normalize_email
from auth_service.settings import AuthSettings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--to", help="optional authorized test inbox; sends a non-OTP test message")
    args = parser.parse_args()
    try:
        settings = AuthSettings()
    except Exception:
        print("FAIL: configuration invalid; inspect infra/.env without displaying secrets")
        return 1
    sender = SMTPEmailSender(
        host=settings.smtp_host, port=settings.smtp_port, username=settings.smtp_username,
        password=settings.smtp_password.get_secret_value() if settings.smtp_password else None,
        from_email=settings.smtp_from_email, security=settings.smtp_security,
    )
    if not settings.email_signup_required or not sender.configured:
        print("FAIL: require EMAIL_SIGNUP_REQUIRED=true, SMTP_HOST, SMTP_FROM_EMAIL, TLS mode and matching SMTP credentials if authentication is used")
        return 1
    recipient = normalize_email(args.to) if args.to else None
    if args.to and not recipient:
        print("FAIL: invalid test recipient")
        return 1
    print("PASS: mandatory email verification and SMTP configuration")
    try:
        with sender.connection() as smtp:
            status, _ = smtp.noop()
            if status != 250:
                print("FAIL: SMTP NOOP rejected")
                return 1
            print("PASS: SMTP connection, certificate validation and configured authentication")
            if recipient:
                message = EmailMessage()
                message["From"] = sender.from_email
                message["To"] = recipient
                message["Subject"] = "CJ Bank - SMTP diagnostic"
                message.set_content("CJ Bank: teste de entrega SMTP do laboratorio. Nenhum codigo de verificacao foi solicitado.")
                if smtp.send_message(message):
                    print("FAIL: test recipient refused")
                    return 1
                print("PASS: SMTP provider accepted test email; confirm inbox/spam manually")
    except smtplib.SMTPAuthenticationError as exc:
        print("FAIL: SMTP authentication rejected; verify provider username and SMTP-specific credential")
        print("SMTP CODE:", exc.smtp_code)
        return 1
    except ssl.SSLError:
        print("FAIL: TLS or certificate validation; check mode, port and CA trust")
        return 1
    except socket.gaierror:
        print("FAIL: SMTP DNS resolution")
        return 1
    except (TimeoutError, ConnectionError):
        print("FAIL: SMTP network connection; check outbound firewall and port")
        return 1
    except smtplib.SMTPException as exc:
        print("FAIL: SMTP provider rejected operation (" + type(exc).__name__ + ")")
        return 1
    except OSError as exc:
        print("FAIL: SMTP network error (" + type(exc).__name__ + ")")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
