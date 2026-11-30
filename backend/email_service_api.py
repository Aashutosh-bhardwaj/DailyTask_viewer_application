
import os
import html
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


def send_task_email(
    to_email,
    title,
    description,
    due_date,
    priority
):

    api_key = os.getenv("BREVO_API_KEY")
    sender_email = os.getenv("BREVO_SENDER_EMAIL")

    if not api_key or not sender_email:

        print("Brevo environment variables are missing.")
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

        response = requests.post(
            "https://api.brevo.com/v3/smtp/email",

            headers={
                "accept": "application/json",
                "api-key": api_key,
                "content-type": "application/json"
            },

            json=payload,
            timeout=15
        )

        response.raise_for_status()

        print("Task email sent successfully!")

    except requests.RequestException as error:

        print("Task email failed:", str(error))
