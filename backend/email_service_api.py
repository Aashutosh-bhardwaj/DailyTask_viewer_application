
import os
import html
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


def send_task_email(to_email, title, description, due_date, priority):

    api_key = os.getenv("BREVO_API_KEY")
    sender_email = os.getenv("BREVO_SENDER_EMAIL")

    if not api_key or not sender_email:
        print("ERROR: Brevo environment variables are missing.")
        return

    safe_title = html.escape(title)
    safe_description = html.escape(description or "")
    safe_due_date = html.escape(str(due_date))
    safe_priority = html.escape(priority)

    payload = {
        "sender": {
            "name": "Task Viewer",
            "email": sender_email
        },
        "to": [
            {
                "email": to_email
            }
        ],
        "subject": f"New Task Added: {title}",
        "htmlContent": f"""
            <h2>Task Viewer - New Task</h2>
            <p>Your task has been added successfully.</p>
            <p><b>Task:</b> {safe_title}</p>
            <p><b>Description:</b> {safe_description}</p>
            <p><b>Due Date:</b> {safe_due_date}</p>
            <p><b>Priority:</b> {safe_priority}</p>
        """
    }

    try:
        data = json.dumps(payload).encode("utf-8")

        request = Request(
            "https://api.brevo.com/v3/smtp/email",
            data=data,
            headers={
                "accept": "application/json",
                "api-key": api_key,
                "content-type": "application/json"
            },
            method="POST"
        )

        with urlopen(request, timeout=15) as response:
            response_body = response.read().decode("utf-8")

            print("BREVO STATUS:", response.status)
            print("BREVO RESPONSE:", response_body)
            print("Task email sent successfully!")

    except HTTPError as error:
        error_body = error.read().decode("utf-8", errors="replace")
        print("BREVO HTTP ERROR:", error.code)
        print("BREVO ERROR RESPONSE:", error_body)

    except URLError as error:
        print("BREVO CONNECTION ERROR:", error.reason)

    except Exception as error:
        print("TASK EMAIL ERROR:", str(error))
        
        
## this is for email remender
def send_task_reminder(to_email, title, description, due_date, priority):

    api_key = os.getenv("BREVO_API_KEY")
    sender_email = os.getenv("BREVO_SENDER_EMAIL")

    if not api_key or not sender_email:
        print("Brevo environment variables are missing.")
        return False

    payload = {
        "sender": {
            "name": "Task Viewer",
            "email": sender_email
        },
        "to": [{"email": to_email}],
        "subject": f"Reminder: Your task is due tomorrow - {title}",
        "htmlContent": f"""
            <h2>Task Viewer - Due Date Reminder</h2>
            <p>This is a reminder that your task is due tomorrow.</p>
            <p><b>Task:</b> {html.escape(title)}</p>
            <p><b>Description:</b> {html.escape(description or "")}</p>
            <p><b>Due Date:</b> {html.escape(str(due_date))}</p>
            <p><b>Priority:</b> {html.escape(priority)}</p>
        """
    }

    try:
        data = json.dumps(payload).encode("utf-8")

        request = Request(
            "https://api.brevo.com/v3/smtp/email",
            data=data,
            headers={
                "accept": "application/json",
                "api-key": api_key,
                "content-type": "application/json"
            },
            method="POST"
        )

        with urlopen(request, timeout=15) as response:
            print("REMINDER EMAIL STATUS:", response.status)
            print("Task reminder email sent successfully!")
            return response.status == 201

    except HTTPError as error:
        print("REMINDER EMAIL HTTP ERROR:", error.code)
        print(error.read().decode("utf-8", errors="replace"))
        return False

    except URLError as error:
        print("REMINDER EMAIL CONNECTION ERROR:", error.reason)
        return False

    except Exception as error:
        print("REMINDER EMAIL ERROR:", str(error))
        return False

def send_password_reset_otp(to_email, otp):

    api_key = os.getenv("BREVO_API_KEY")
    sender_email = os.getenv("BREVO_SENDER_EMAIL")

    if not api_key or not sender_email:
        print("Brevo environment variables are missing.")
        return False

    payload = {
        "sender": {
            "name": "Task Viewer",
            "email": sender_email
        },
        "to": [
            {
                "email": to_email
            }
        ],
        "subject": "Task Viewer - Password Reset OTP",
        "htmlContent": f"""
            <div style="font-family: Arial; padding: 20px;">
                <h2>Task Viewer</h2>
                <h3>Password Reset Verification</h3>
                <p>Your password reset OTP is:</p>
                <h1 style="color: #2563eb;">{html.escape(str(otp))}</h1>
                <p>This OTP is valid for 10 minutes.</p>
                <p>If you did not request a password reset,
                please ignore this email.</p>
            </div>
        """
    }

    try:
        data = json.dumps(payload).encode("utf-8")

        request = Request(
            "https://api.brevo.com/v3/smtp/email",
            data=data,
            headers={
                "accept": "application/json",
                "api-key": api_key,
                "content-type": "application/json"
            },
            method="POST"
        )

        with urlopen(request, timeout=15) as response:
            print("OTP EMAIL STATUS:", response.status)
            return response.status in (200, 201, 202)

    except HTTPError as error:
        print("OTP EMAIL HTTP ERROR:", error.code)
        print(error.read().decode("utf-8", errors="replace"))
        return False

    except URLError as error:
        print("OTP EMAIL CONNECTION ERROR:", error.reason)
        return False

    except Exception as error:
        print("OTP EMAIL ERROR:", str(error))
        return False
