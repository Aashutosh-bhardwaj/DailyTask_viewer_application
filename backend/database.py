
import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv
import os

load_dotenv()


def get_db_connection():

    try:
        connection = mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", "Your Database Password"),
            database=os.getenv("DB_NAME", "tash_viewer_db"),
            port=int(os.getenv("DB_PORT", "your Database port"))
        )

        if connection.is_connected():
            print("MySQL Database Connected Successfully!")

        return connection

    except Error as e:
        print("MySQL Connection Failed:", e)
        raise
