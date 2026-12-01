import secrets
from fastapi import Header
from email_service_api import send_task_reminder




from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from pydantic import BaseModel, EmailStr, Field
from pwdlib import PasswordHash
from jose import jwt, JWTError

from datetime import datetime, timedelta, timezone, date
from dotenv import load_dotenv

import os

from database import get_db_connection
from email_service_api import send_task_email

load_dotenv()



app = FastAPI(
    title="Tash Viewer API",
    description="Login, Signup and Task Management Backend",
    version="2.0.0"
)



app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)



password_hash = PasswordHash.recommended()

SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY missing in environment variables")

ALGORITHM = "HS256"

security = HTTPBearer()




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




def create_access_token(user_id: int):

    expire = datetime.now(timezone.utc) + timedelta(hours=24)

    payload = {
        "sub": str(user_id),
        "exp": expire
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )




def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):

    token = credentials.credentials

    connection = None
    cursor = None

    try:

        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        user_id = payload.get("sub")

        if not user_id:
            raise HTTPException(
                status_code=401,
                detail="Invalid token"
            )

        user_id = int(user_id)

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT id, email FROM users WHERE id = %s",
            (user_id,)
        )

        user = cursor.fetchone()

        if not user:
            raise HTTPException(
                status_code=401,
                detail="User not found"
            )

        return user

    except JWTError:

        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )

    except ValueError:

        raise HTTPException(
            status_code=401,
            detail="Invalid user ID in token"
        )

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()




@app.get("/")
def home():

    return {
        "message": "Tash Viewer API is running"
    }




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
            "database": result[0]
        }

    except Exception as error:

        print("DATABASE TEST ERROR:", repr(error))

        raise HTTPException(
            status_code=500,
            detail="Database connection failed"
        )

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()





@app.post("/signup")
def signup(user: SignupRequest):

    connection = None
    cursor = None

    try:

        email = str(user.email).strip().lower()

        password_hash_value = password_hash.hash(user.password)

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT id FROM users WHERE email = %s",
            (email,)
        )

        existing_user = cursor.fetchone()

        if existing_user:

            raise HTTPException(
                status_code=409,
                detail="Email already registered"
            )

        cursor.execute(
            """
            INSERT INTO users (email, password_hash)
            VALUES (%s, %s)
            """,
            (email, password_hash_value)
        )

        connection.commit()

        return {
            "message": "Signup successful",
            "email": email
        }

    except HTTPException:
        raise

    except Exception as error:

        if connection:
            connection.rollback()

        print("SIGNUP ERROR:", repr(error))

        raise HTTPException(
            status_code=500,
            detail="Signup failed. Check backend logs."
        )

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()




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
            (email,)
        )

        existing_user = cursor.fetchone()

        if not existing_user:

            raise HTTPException(
                status_code=401,
                detail="Invalid email or password"
            )

        if not password_hash.verify(
            user.password,
            existing_user["password_hash"]
        ):

            raise HTTPException(
                status_code=401,
                detail="Invalid email or password"
            )

        token = create_access_token(existing_user["id"])

        return {
            "message": "Login successful",
            "user_id": existing_user["id"],
            "email": existing_user["email"],
            "access_token": token,
            "token_type": "bearer"
        }

    except HTTPException:
        raise

    except Exception as error:

        print("LOGIN ERROR:", repr(error))

        raise HTTPException(
            status_code=500,
            detail="Login failed. Check backend logs."
        )

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()




@app.post("/tasks")
def add_task(
    task: TaskCreate,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user)
):

    connection = None
    cursor = None

    try:

        clean_title = task.title.strip()
        clean_description = task.description.strip()

        if not clean_title:

            raise HTTPException(
                status_code=400,
                detail="Task title cannot be empty"
            )

        if task.priority not in ["Low", "Medium", "High"]:

            raise HTTPException(
                status_code=400,
                detail="Invalid priority"
            )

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
                task.priority
            )
        )

        connection.commit()

        task_id = cursor.lastrowid

        # SEND EMAIL AFTER DATABASE COMMIT

        background_tasks.add_task(
            send_task_email,
            current_user["email"],
            clean_title,
            clean_description,
            str(task.due_date),
            task.priority
        )

        return {
            "message": "Task saved successfully. Email notification queued.",
            "task_id": task_id,
            "title": clean_title,
            "user_id": current_user["id"]
        }

    except HTTPException:
        raise

    except Exception as error:

        if connection:
            connection.rollback()

        print("ADD TASK ERROR:", repr(error))

        raise HTTPException(
            status_code=500,
            detail="Task could not be saved"
        )

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()




@app.get("/tasks")
def get_tasks(
    current_user: dict = Depends(get_current_user)
):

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
            (current_user["id"],)
        )

        tasks = cursor.fetchall()

        for task in tasks:

            task["due_date"] = str(task["due_date"])
            task["created_at"] = str(task["created_at"])

        return tasks

    except Exception as error:

        print("GET TASKS ERROR:", repr(error))

        raise HTTPException(
            status_code=500,
            detail="Could not fetch tasks"
        )

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

## THis code for mail remender send
@app.post("/send-due-reminders")
def send_due_reminders(
    x_reminder_secret: str = Header(...)
):
    reminder_secret = os.getenv("REMINDER_SECRET")

    if not reminder_secret:
        raise HTTPException(
            status_code=500,
            detail="Reminder secret is not configured"
        )

    if not secrets.compare_digest(
        x_reminder_secret,
        reminder_secret
    ):
        raise HTTPException(
            status_code=403,
            detail="Invalid reminder secret"
        )

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        tomorrow = date.today() + timedelta(days=1)

        cursor.execute(
            """
            SELECT
                t.id,
                t.title,
                t.description,
                t.due_date,
                t.priority,
                u.email
            FROM tasks t
            JOIN users u ON t.user_id = u.id
            WHERE DATE(t.due_date) = %s
              AND t.reminder_sent = 0
            """,
            (tomorrow,)
        )

        tasks = cursor.fetchall()

        sent_count = 0
        failed_count = 0

        for task in tasks:
            success = send_task_reminder(
                task["email"],
                task["title"],
                task["description"],
                task["due_date"],
                task["priority"]
            )

            if success:
                cursor.execute(
                    """
                    UPDATE tasks
                    SET reminder_sent = 1
                    WHERE id = %s
                    """,
                    (task["id"],)
                )
                sent_count += 1
            else:
                failed_count += 1

        connection.commit()

        return {
            "message": "Reminder process completed",
            "total_tasks": len(tasks),
            "emails_sent": sent_count,
            "emails_failed": failed_count
        }

    except Exception as error:
        if connection:
            connection.rollback()

        print("REMINDER ERROR:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Reminder process failed"
        )

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()
