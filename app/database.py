import os
import pyodbc
from dotenv import load_dotenv

load_dotenv()

CONN_STR = (
    f"DRIVER={{{os.getenv('DB_DRIVER')}}};"
    f"SERVER={os.getenv('DB_SERVER')};"
    f"DATABASE={os.getenv('DB_DATABASE')};"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

def get_db_connection():
    
    return pyodbc.connect(CONN_STR)