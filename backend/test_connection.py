
import mysql.connector

try:
    db = mysql.connector.connect(
        host="127.0.0.1",
        port=3306,
        user="root",
        password="6398",
        database="task_viewer_db"
    )

    if db.is_connected():
        print("MySQL Database Connected Successfully!")

        cursor = db.cursor()
        cursor.execute("SELECT DATABASE()")
        result = cursor.fetchone()

        print("Connected Database:", result[0])

        cursor.close()
        db.close()

except mysql.connector.Error as e:
    print("Database Connection Failed:", e)
