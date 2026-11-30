
import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv
import os

load_dotenv()


def get_db_connection():

    try:

        config = {
            "host": os.getenv("DB_HOST", "localhost"),
            "user": os.getenv("DB_USER", "root"),
            "password": os.getenv("DB_PASSWORD"),
            "database": os.getenv("DB_NAME", "task_viewer_db"),
            "port": int(os.getenv("DB_PORT", "4000"))
        }

        # TiDB Cloud SSL Configuration
        ssl_ca = os.getenv("DB_SSL_CA")

        if ssl_ca:
            config["ssl_ca"] = ssl_ca
            config["ssl_verify_cert"] = True

        connection = mysql.connector.connect(**config)

        if connection.is_connected():
            print("Database Connected Successfully!")

        return connection

    except (Error, ValueError) as error:

        print("Database Connection Failed:", error)
        raise
