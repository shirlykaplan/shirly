# constants.py
import os
import ntpath

# This file contains constants used across the application.

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))

def resource_path(filename):
    """Return an absolute path for a file stored beside the Python modules."""
    if os.path.isabs(filename) or ntpath.isabs(filename):
        return filename
    return os.path.join(PROJECT_DIR, filename)

CHUNK_SIZE = 4096
IP = "127.0.0.1"
PORT = 9921
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "mysql123",
    "database": "mysql"
}
