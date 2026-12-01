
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
