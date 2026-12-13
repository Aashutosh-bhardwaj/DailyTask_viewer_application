
import os
import secrets
import hashlib

from datetime import datetime, timedelta, timezone, date
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    BackgroundTasks,
    Header,
)

from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from pydantic import BaseModel, EmailStr, Field
from pwdlib import PasswordHash
from jose import jwt, JWTError

try:
    import firebase_admin  # type: ignore[import-not-found]
    from firebase_admin import credentials, messaging  # type: ignore[import-not-found]
except ImportError:
    firebase_admin = None
    credentials = None
    messaging = None

from database import get_db_connection

from email_service_api import (
    send_task_email,
    send_task_reminder,
    send_password_reset_otp,
)


# =========================================================
# ENVIRONMENT
# =========================================================

load_dotenv()

SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY missing in environment variables")

ALGORITHM = "HS256"
INDIA_TZ = ZoneInfo("Asia/Kolkata")

password_hash = PasswordHash.recommended()
security = HTTPBearer()


# =========================================================
# FIREBASE INITIALIZATION
# =========================================================

FIREBASE_SERVICE_ACCOUNT_PATH = os.getenv(
    "FIREBASE_SERVICE_ACCOUNT_PATH",
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "firebase-service-account.json",
    ),
)

firebase_app = None

try:
    if firebase_admin is None:
        print("WARNING: firebase-admin package is not installed")

    elif firebase_admin._apps:
        firebase_app = firebase_admin.get_app()

    elif os.path.isfile(FIREBASE_SERVICE_ACCOUNT_PATH):
        firebase_credentials = credentials.Certificate(
            FIREBASE_SERVICE_ACCOUNT_PATH
        )

        firebase_app = firebase_admin.initialize_app(
            firebase_credentials
        )

        print("Firebase Admin SDK initialized successfully")

    else:
        print("WARNING: Firebase service account file not found")

except Exception as error:
    firebase_app = None
    print("FIREBASE INITIALIZATION ERROR:", repr(error))


# =========================================================
# FASTAPI APPLICATION
# =========================================================

app = FastAPI(
    title="Task Viewer API",
    description="Task Management, Authentication and Notifications",
    version="2.3.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =========================================================
# REQUEST MODELS
# =========================================================

class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = ""
    due_date: date
    priority: str = "Medium"


class DeviceTokenRequest(BaseModel):
    fcm_token: str = Field(min_length=1)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class VerifyResetOtpRequest(BaseModel):
    email: EmailStr
    otp: str = Field(pattern=r"^[0-9]{6}$")


class ResetPasswordRequest(BaseModel):
    new_password: str = Field(min_length=8, max_length=128)


# =========================================================
# TOKEN FUNCTIONS
# =========================================================

def create_access_token(user_id: int):
    expire = datetime.now(timezone.utc) + timedelta(hours=24)

    payload = {
        "sub": str(user_id),
        "exp": expire,
    }

    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def create_password_reset_token(email: str):
    expire = datetime.now(timezone.utc) + timedelta(minutes=10)

    payload = {
        "sub": email,
        "purpose": "password_reset",
        "exp": expire,
    }

    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


# =========================================================
# AUTHENTICATION
# =========================================================

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    connection = None
    cursor = None

    try:
        payload = jwt.decode(
            credentials.credentials,
            SECRET_KEY,
            algorithms=[ALGORITHM],
        )

        if payload.get("purpose") == "password_reset":
            raise HTTPException(status_code=401, detail="Invalid access token")

        user_id = payload.get("sub")

        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")

        user_id = int(user_id)

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT id, email FROM users WHERE id = %s",
            (user_id,),
        )

        user = cursor.fetchone()

        if not user:
            raise HTTPException(status_code=401, detail="User not found")

        return user

    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid user ID in token")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# =========================================================
# HOME
# =========================================================

@app.get("/")
def home():
    return {
        "message": "Task Viewer API is running",
        "firebase": "initialized" if firebase_app else "not initialized",
    }


# =========================================================
# DATABASE TEST
# =========================================================

@app.get("/test-db")
def test_database():
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT DATABASE()")
        result = cursor.fetchone()

        return {
            "status": "Connected successfully",
            "database": result[0],
        }

    except Exception as error:
        print("DATABASE TEST ERROR:", repr(error))
        raise HTTPException(status_code=500, detail="Database connection failed")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# =========================================================
# SIGNUP
# =========================================================

@app.post("/signup")
def signup(user: SignupRequest):
    connection = None
    cursor = None

    try:
        email = str(user.email).strip().lower()
        hashed_password = password_hash.hash(user.password)

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT id FROM users WHERE email = %s", (email,))

        if cursor.fetchone():
            raise HTTPException(status_code=409, detail="Email already registered")

        cursor.execute(
            """
            INSERT INTO users (email, password_hash)
            VALUES (%s, %s)
            """,
            (email, hashed_password),
        )

        connection.commit()

        return {"message": "Signup successful", "email": email}

    except HTTPException:
        raise

    except Exception as error:
        if connection:
            connection.rollback()

        print("SIGNUP ERROR:", repr(error))
        raise HTTPException(status_code=500, detail="Signup failed")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# =========================================================
# LOGIN
# =========================================================

@app.post("/login")
def login(user: LoginRequest):
    connection = None
    cursor = None

    try:
        email = str(user.email).strip().lower()

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT id, email, password_hash
            FROM users
            WHERE email = %s
            """,
            (email,),
        )

        existing_user = cursor.fetchone()

        if not existing_user:
            raise HTTPException(status_code=401, detail="Invalid email or password")

        if not password_hash.verify(user.password, existing_user["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid email or password")

        token = create_access_token(existing_user["id"])

        return {
            "message": "Login successful",
            "user_id": existing_user["id"],
            "email": existing_user["email"],
            "access_token": token,
            "token_type": "bearer",
        }

    except HTTPException:
        raise

    except Exception as error:
        print("LOGIN ERROR:", repr(error))
        raise HTTPException(status_code=500, detail="Login failed")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# =========================================================
# FORGOT PASSWORD
# =========================================================

@app.post("/forgot-password")
def forgot_password(
    request: ForgotPasswordRequest,
    background_tasks: BackgroundTasks,
):
    connection = None
    cursor = None

    try:
        email = str(request.email).strip().lower()

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()

        if not user:
            return {
                "message": "If this email is registered, an OTP will be sent."
            }

        otp = str(secrets.randbelow(900000) + 100000)

        otp_hash = hashlib.sha256(
            (otp + SECRET_KEY).encode()
        ).hexdigest()

        expires_at = (
            datetime.now(timezone.utc).replace(tzinfo=None)
            + timedelta(minutes=10)
        )

        cursor.execute(
            """
            INSERT INTO password_reset_otps
                (email, otp_hash, expires_at, attempts, verified_at)
            VALUES (%s, %s, %s, 0, NULL)
            ON DUPLICATE KEY UPDATE
                otp_hash = VALUES(otp_hash),
                expires_at = VALUES(expires_at),
                attempts = 0,
                verified_at = NULL
            """,
            (email, otp_hash, expires_at),
        )

        connection.commit()

        background_tasks.add_task(send_password_reset_otp, email, otp)

        return {
            "message": "If this email is registered, an OTP will be sent."
        }

    except Exception as error:
        if connection:
            connection.rollback()

        print("FORGOT PASSWORD ERROR:", repr(error))
        raise HTTPException(status_code=500, detail="Unable to process password reset")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# =========================================================
# VERIFY RESET OTP
# =========================================================

@app.post("/verify-reset-otp")
def verify_reset_otp(request: VerifyResetOtpRequest):
    connection = None
    cursor = None

    try:
        email = str(request.email).strip().lower()

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT otp_hash, expires_at, attempts, verified_at
            FROM password_reset_otps
            WHERE email = %s
            """,
            (email,),
        )

        record = cursor.fetchone()

        if not record or record["verified_at"] is not None:
            raise HTTPException(status_code=400, detail="Invalid or used OTP")

        if record["attempts"] >= 5:
            raise HTTPException(status_code=429, detail="Too many incorrect attempts")

        now = datetime.now(timezone.utc).replace(tzinfo=None)

        if record["expires_at"] <= now:
            raise HTTPException(status_code=400, detail="OTP has expired")

        submitted_hash = hashlib.sha256(
            (request.otp + SECRET_KEY).encode()
        ).hexdigest()

        if not secrets.compare_digest(submitted_hash, record["otp_hash"]):
            cursor.execute(
                """
                UPDATE password_reset_otps
                SET attempts = attempts + 1
                WHERE email = %s
                """,
                (email,),
            )
            connection.commit()
            raise HTTPException(status_code=400, detail="Incorrect OTP")

        cursor.execute(
            """
            UPDATE password_reset_otps
            SET verified_at = %s
            WHERE email = %s
            """,
            (now, email),
        )

        connection.commit()

        return {
            "message": "OTP verified successfully",
            "reset_token": create_password_reset_token(email),
        }

    except HTTPException:
        raise

    except Exception as error:
        if connection:
            connection.rollback()

        print("OTP VERIFICATION ERROR:", repr(error))
        raise HTTPException(status_code=500, detail="OTP verification failed")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# =========================================================
# RESET PASSWORD
# =========================================================

@app.post("/reset-password")
def reset_password(
    request: ResetPasswordRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    connection = None
    cursor = None

    try:
        payload = jwt.decode(
            credentials.credentials,
            SECRET_KEY,
            algorithms=[ALGORITHM],
        )

        if payload.get("purpose") != "password_reset":
            raise HTTPException(status_code=401, detail="Invalid reset token")

        email = payload.get("sub")

        if not email:
            raise HTTPException(status_code=401, detail="Invalid reset token")

        email = str(email).strip().lower()

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT verified_at, expires_at
            FROM password_reset_otps
            WHERE email = %s
            """,
            (email,),
        )

        record = cursor.fetchone()

        if not record or record["verified_at"] is None:
            raise HTTPException(status_code=400, detail="Please verify OTP first")

        now = datetime.now(timezone.utc).replace(tzinfo=None)

        if record["expires_at"] <= now:
            raise HTTPException(status_code=400, detail="Reset session expired")

        new_password_hash = password_hash.hash(request.new_password)

        cursor.execute(
            """
            UPDATE users
            SET password_hash = %s
            WHERE email = %s
            """,
            (new_password_hash, email),
        )

        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="User not found")

        cursor.execute(
            "DELETE FROM password_reset_otps WHERE email = %s",
            (email,),
        )

        connection.commit()

        return {"message": "Password reset successfully"}

    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired reset token")

    except HTTPException:
        raise

    except Exception as error:
        if connection:
            connection.rollback()

        print("RESET PASSWORD ERROR:", repr(error))
        raise HTTPException(status_code=500, detail="Password reset failed")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# =========================================================
# REGISTER FCM DEVICE
# =========================================================

@app.post("/register-device")
def register_device(
    device: DeviceTokenRequest,
    current_user: dict = Depends(get_current_user),
):
    connection = None
    cursor = None

    try:
        fcm_token = device.fcm_token.strip()

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO user_devices (user_id, fcm_token)
            VALUES (%s, %s)
            ON DUPLICATE KEY UPDATE
                user_id = VALUES(user_id),
                updated_at = CURRENT_TIMESTAMP
            """,
            (current_user["id"], fcm_token),
        )

        connection.commit()

        return {"message": "Device registered successfully"}

    except Exception as error:
        if connection:
            connection.rollback()

        print("DEVICE REGISTRATION ERROR:", repr(error))
        raise HTTPException(status_code=500, detail="Device registration failed")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# =========================================================
# GENERIC FCM SENDER
# =========================================================

def send_push_to_user(user_id: int, title: str, body: str, data: dict):
    if firebase_app is None:
        print("PUSH SKIPPED: Firebase is not initialized")
        return False

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT fcm_token
            FROM user_devices
            WHERE user_id = %s
            """,
            (user_id,),
        )

        records = cursor.fetchall()

        tokens = list(dict.fromkeys(
            record["fcm_token"]
            for record in records
            if record.get("fcm_token")
        ))

        if not tokens:
            print(f"No registered FCM devices for user_id={user_id}")
            return False

        success_count = 0
        failure_count = 0

        for start in range(0, len(tokens), 500):
            token_batch = tokens[start:start + 500]

            message = messaging.MulticastMessage(
                notification=messaging.Notification(
                    title=title,
                    body=body,
                ),
                data={str(k): str(v) for k, v in data.items()},
                android=messaging.AndroidConfig(
                    priority="high",
                    notification=messaging.AndroidNotification(
                        channel_id="task_viewer_channel",
                        sound="default",
                    ),
                ),
                tokens=token_batch,
            )

            response = messaging.send_each_for_multicast(
                message,
                app=firebase_app,
            )

            success_count += response.success_count
            failure_count += response.failure_count

            for item in response.responses:
                if not item.success:
                    print("FCM SEND ERROR:", repr(item.exception))

        print(
            "FCM RESULT:",
            {
                "user_id": user_id,
                "success": success_count,
                "failed": failure_count,
            },
        )

        return success_count > 0

    except Exception as error:
        print("FCM ERROR:", repr(error))
        return False

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# =========================================================
# NEW TASK PUSH NOTIFICATION
# =========================================================

def send_task_push_notification(
    user_id: int,
    title: str,
    description: str,
    task_id: int,
):
    body = (
        description.strip()
        if description and description.strip()
        else "Your new task has been added successfully."
    )

    return send_push_to_user(
        user_id=user_id,
        title=f"New Task: {title}",
        body=body[:200],
        data={
            "type": "new_task",
            "taskId": task_id,
            "title": title,
            "priority": "default",
        },
    )


# =========================================================
# DUE DATE PUSH NOTIFICATION
# =========================================================

def send_due_task_push_notification(
    user_id: int,
    task_id: int,
    title: str,
    due_date,
    priority: str,
):
    return send_push_to_user(
        user_id=user_id,
        title="Task Due Tomorrow!",
        body=f"{title} is due on {due_date}. Don't forget to complete it!",
        data={
            "type": "due_reminder",
            "taskId": task_id,
            "title": title,
            "priority": priority,
            "dueDate": due_date,
        },
    )


# =========================================================
# ADD TASK
# =========================================================

@app.post("/tasks")
def add_task(
    task: TaskCreate,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user),
):
    connection = None
    cursor = None

    try:
        clean_title = task.title.strip()
        clean_description = task.description.strip()

        if not clean_title:
            raise HTTPException(status_code=400, detail="Task title cannot be empty")

        if task.priority not in ["Low", "Medium", "High"]:
            raise HTTPException(status_code=400, detail="Invalid priority")

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO tasks
                (user_id, title, description, due_date, priority)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                current_user["id"],
                clean_title,
                clean_description,
                task.due_date,
                task.priority,
            ),
        )

        connection.commit()
        task_id = cursor.lastrowid

        background_tasks.add_task(
            send_task_email,
            current_user["email"],
            clean_title,
            clean_description,
            str(task.due_date),
            task.priority,
        )

        background_tasks.add_task(
            send_task_push_notification,
            current_user["id"],
            clean_title,
            clean_description,
            task_id,
        )

        return {
            "message": "Task saved successfully. Email and push notifications queued.",
            "task_id": task_id,
            "title": clean_title,
            "user_id": current_user["id"],
        }

    except HTTPException:
        raise

    except Exception as error:
        if connection:
            connection.rollback()

        print("ADD TASK ERROR:", repr(error))
        raise HTTPException(status_code=500, detail="Task could not be saved")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# =========================================================
# GET TASKS
# =========================================================

@app.get("/tasks")
def get_tasks(current_user: dict = Depends(get_current_user)):
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                id,
                title,
                description,
                due_date,
                priority,
                is_completed,
                created_at
            FROM tasks
            WHERE user_id = %s
            ORDER BY id DESC
            """,
            (current_user["id"],),
        )

        tasks = cursor.fetchall()

        for task in tasks:
            task["due_date"] = str(task["due_date"])
            task["created_at"] = str(task["created_at"])

        return tasks

    except Exception as error:
        print("GET TASKS ERROR:", repr(error))
        raise HTTPException(status_code=500, detail="Could not fetch tasks")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# =========================================================
# DAILY EMAIL + PHONE DUE REMINDERS
# =========================================================

@app.post("/send-due-reminders")
def send_due_reminders(
    x_reminder_secret: str = Header(...),
):
    reminder_secret = os.getenv("REMINDER_SECRET")

    if not reminder_secret:
        raise HTTPException(
            status_code=500,
            detail="Reminder secret is not configured",
        )

    if not secrets.compare_digest(x_reminder_secret, reminder_secret):
        raise HTTPException(
            status_code=403,
            detail="Invalid reminder secret",
        )

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Use India date instead of server's local date.
        tomorrow = datetime.now(INDIA_TZ).date() + timedelta(days=1)

        cursor.execute(
            """
            SELECT
                t.id,
                t.user_id,
                t.title,
                t.description,
                t.due_date,
                t.priority,
                t.reminder_sent,
                t.push_reminder_sent,
                u.email
            FROM tasks t
            JOIN users u ON t.user_id = u.id
            WHERE DATE(t.due_date) = %s
              AND (
                  t.reminder_sent = 0
                  OR t.push_reminder_sent = 0
              )
            """,
            (tomorrow,),
        )

        tasks = cursor.fetchall()

        emails_sent = 0
        emails_failed = 0
        pushes_sent = 0
        pushes_failed = 0

        for task in tasks:

            # EMAIL REMINDER
            if not task["reminder_sent"]:
                try:
                    email_success = send_task_reminder(
                        task["email"],
                        task["title"],
                        task["description"],
                        task["due_date"],
                        task["priority"],
                    )

                    if email_success:
                        cursor.execute(
                            """
                            UPDATE tasks
                            SET reminder_sent = 1
                            WHERE id = %s
                            """,
                            (task["id"],),
                        )
                        emails_sent += 1

                    else:
                        emails_failed += 1

                except Exception as email_error:
                    emails_failed += 1
                    print(
                        "REMINDER EMAIL ERROR:",
                        task["id"],
                        repr(email_error),
                    )

            # PHONE PUSH REMINDER
            if not task["push_reminder_sent"]:
                push_success = send_due_task_push_notification(
                    task["user_id"],
                    task["id"],
                    task["title"],
                    task["due_date"],
                    task["priority"],
                )

                if push_success:
                    cursor.execute(
                        """
                        UPDATE tasks
                        SET push_reminder_sent = 1
                        WHERE id = %s
                        """,
                        (task["id"],),
                    )
                    pushes_sent += 1

                else:
                    pushes_failed += 1

        connection.commit()

        result = {
            "message": "Email and phone reminder process completed",
            "reminder_date_checked": str(tomorrow),
            "total_tasks": len(tasks),
            "emails_sent": emails_sent,
            "emails_failed": emails_failed,
            "pushes_sent": pushes_sent,
            "pushes_failed": pushes_failed,
        }

        print("DAILY REMINDER RESULT:", result)

        return result

    except Exception as error:
        if connection:
            connection.rollback()

        print("REMINDER ERROR:", repr(error))
        raise HTTPException(status_code=500, detail="Reminder process failed")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()
