# db_manager.py
# This file manages all interactions with the database using a class-based approach.

from datetime import datetime
import ntpath
from mysql.connector import connect

class DatabaseManager:
    def __init__(self, host, user, password, database=None):
        """
        Initialize the DatabaseManager with connection parameters.
        
        Args:
            host: Database host address
            user: Database username
            password: Database password
            database: Optional database name to connect to
        """
        self.host = host
        self.user = user
        self.password = password
        self.database = database
        self.conn = None
        self._connect()
    
    def _connect(self):
        """Establish connection to the database"""
        if self.database:
            self.conn = connect(
                host=self.host,
                user=self.user,
                password=self.password,
                database=self.database
            )
        else:
            self.conn = connect(
                host=self.host,
                user=self.user,
                password=self.password
            )
    
    def reconnect(self, database=None):
        """
        Reconnect to the database, optionally with a different database name
        
        Args:
            database: Optional new database to connect to
        """
        if self.conn:
            self.conn.close()
        
        if database:
            self.database = database
        
        self._connect()
    
    def show_databases(self):
        """Return a list of all databases"""
        cursor = self.conn.cursor()
        cursor.execute("SHOW DATABASES")
        return [db[0] for db in cursor]
    
    def create_database(self, db_name):
        """Create a new database if it doesn't exist"""
        if db_name not in self.show_databases():
            cursor = self.conn.cursor()
            cursor.execute(f"CREATE DATABASE {db_name}")
            print(f"Database {db_name} created successfully.")
    
    def show_tables(self):
        """Return a list of all tables in the current database"""
        if not self.database:
            raise ValueError("No database selected.")
        
        cursor = self.conn.cursor()
        cursor.execute("SHOW TABLES")
        return [table[0] for table in cursor]
    
    def create_table(self, table_name, params):
        """
        Create a new table if it doesn't exist
        
        Args:
            table_name: Name of the table to create
            params: SQL parameters for table creation
        """
        if not self.database:
            raise ValueError("No database selected.")
            
        tables = self.show_tables()
        if table_name not in tables:
            cursor = self.conn.cursor()
            query = f"CREATE TABLE {table_name} {params}"
            cursor.execute(query)
            self.conn.commit()
            print(f"Table {table_name} created successfully.")

    def ensure_client_statistics_columns(self):
        """Add client statistics columns when upgrading an existing clients table."""
        cursor = self.conn.cursor()
        cursor.execute("SHOW COLUMNS FROM clients")
        columns = {column[0] for column in cursor.fetchall()}

        if "total_files_uploaded" not in columns:
            cursor.execute(
                "ALTER TABLE clients ADD COLUMN total_files_uploaded INT DEFAULT 0"
            )
        if "hidden_data_files" not in columns:
            cursor.execute(
                "ALTER TABLE clients ADD COLUMN hidden_data_files INT DEFAULT 0"
            )
        if "files_decoded" not in columns:
            cursor.execute(
                "ALTER TABLE clients ADD COLUMN files_decoded INT DEFAULT 0"
            )
        self.conn.commit()

    def ensure_authentication_columns(self):
        """Add authentication columns when upgrading an existing clients table."""
        cursor = self.conn.cursor()
        cursor.execute("SHOW COLUMNS FROM clients")
        columns = {column[0] for column in cursor.fetchall()}

        if "username" not in columns:
            cursor.execute(
                "ALTER TABLE clients ADD COLUMN username VARCHAR(255) UNIQUE"
            )
        if "password_hash" not in columns:
            cursor.execute(
                "ALTER TABLE clients ADD COLUMN password_hash VARCHAR(64)"
            )
        self.conn.commit()

    def ensure_user_hash_column(self):
        """Add the derived user identifier when upgrading an existing clients table."""
        cursor = self.conn.cursor()
        cursor.execute("SHOW COLUMNS FROM clients")
        columns = {column[0] for column in cursor.fetchall()}
        if "user_hash" not in columns:
            cursor.execute(
                "ALTER TABLE clients ADD COLUMN user_hash VARCHAR(64) UNIQUE"
            )
        self.conn.commit()
    
    def delete_table(self, table_name):
        """Drop a table if it exists"""
        if not self.database:
            raise ValueError("No database selected.")
            
        tables = self.show_tables()
        if table_name in tables:
            cursor = self.conn.cursor()
            cursor.execute(f"DROP TABLE {table_name}")
            self.conn.commit()
            print(f"Table {table_name} deleted successfully.")
        else:
            print(f"Table {table_name} does not exist.")
    
    def insert_row(self, table_name, column_names, column_types, column_values):
        """
        Insert a row into a table
        
        Args:
            table_name: Name of the target table
            column_names: Column names formatted as SQL string
            column_types: Column types formatted as SQL string
            column_values: Values to insert
        """
        if not self.database:
            raise ValueError("No database selected.")
            
        tables = self.show_tables()
        if table_name in tables:
            cursor = self.conn.cursor()
            query = f"INSERT INTO {table_name} {column_names} VALUES {column_types}"
            cursor.execute(query, column_values)
            self.conn.commit()
            print(f"Row inserted into table {table_name} successfully.")
        else:
            print(f"Table {table_name} does not exist.")
    
    def delete_row(self, table_name, column_name, column_value):
        """
        Delete a row from a table based on a column value
        
        Args:
            table_name: Name of the target table
            column_name: Column to filter on
            column_value: Value to match for deletion
        """
        if not self.database:
            raise ValueError("No database selected.")
            
        tables = self.show_tables()
        if table_name in tables:
            cursor = self.conn.cursor()
            query = f"DELETE FROM {table_name} WHERE {column_name} = '{column_value}'"
            cursor.execute(query)
            self.conn.commit()
            print(f"Row deleted from table {table_name} successfully.")
        else:
            print(f"Table {table_name} does not exist.")
    
    def get_all_rows(self, table_name):
        """
        Get all rows from a table
        
        Args:
            table_name: Name of the target table
            
        Returns:
            List of all rows in the table
        """
        if not self.database:
            raise ValueError("No database selected.")
            
        cursor = self.conn.cursor()
        cursor.execute(f"SELECT * FROM {table_name}")
        return cursor.fetchall()
    
    def get_rows_with_value(self, table_name, column_name, column_value):
        """
        Get rows from a table where a column matches a value
        
        Args:
            table_name: Name of the target table
            column_name: Column to filter on
            column_value: Value to match
            
        Returns:
            List of matching rows
        """
        if not self.database:
            raise ValueError("No database selected.")
            
        tables = self.show_tables()
        if table_name in tables:
            cursor = self.conn.cursor()
            query = f"SELECT * FROM {table_name} WHERE {column_name} = '{column_value}'"
            cursor.execute(query)
            return cursor.fetchall()
        else:
            print(f"Table {table_name} does not exist.")
            return []
    
    def update_row(self, table_name, primary_key_column, primary_key_value, column_names, column_values):
        """
        Update a row in a table
        
        Args:
            table_name: Name of the target table
            primary_key_column: Primary key column name
            primary_key_value: Primary key value to match
            column_names: List of column names to update
            column_values: List of new values
        """
        if not self.database:
            raise ValueError("No database selected.")
            
        tables = self.show_tables()
        if table_name in tables:
            cursor = self.conn.cursor()
            set_clause = ", ".join(f"{col} = %s" for col in column_names)
            query = f"UPDATE {table_name} SET {set_clause} WHERE {primary_key_column} = %s"
            values = column_values + [primary_key_value]
            cursor.execute(query, values)
            self.conn.commit()
            print(f"Row in table {table_name} updated successfully.")
        else:
            print(f"Table {table_name} does not exist.")
    
    def insert_decrypted_media(self, user_id, media_type_id, path):
        """
        Insert a record into the `decrypted_media` table.
        
        Args:
            user_id: ID of the user
            media_type_id: Type of media (e.g., 1 for image, 2 for video, 3 for audio)
            path: Path to the decrypted media
        """
        if not self.database:
            raise ValueError("No database selected.")
            
        tables = self.show_tables()
        if "decrypted_media" in tables:
            cursor = self.conn.cursor()
            query = """
                INSERT INTO decrypted_media (user_id, media_type_id, path_to_decrypted_media)
                VALUES (%s, %s, %s)
            """
            cursor.execute(query, (user_id, media_type_id, path))
            self.conn.commit()
            print(f"Media record inserted: User ID={user_id}, Media Type={media_type_id}, Path={path}")
        else:
            print("Table `decrypted_media` does not exist.")

    def fix_media_paths(self):
        """Convert legacy absolute media paths in the database to filenames."""
        cursor = self.conn.cursor()
        tables_and_columns = {
            "media_menu": ["image_path", "audio_path", "video_path"],
            "decrypted_media": ["path_to_decrypted_media"]
        }

        for table_name, columns in tables_and_columns.items():
            for column_name in columns:
                cursor.execute(
                    f"SELECT DISTINCT {column_name} FROM {table_name} "
                    f"WHERE {column_name} IS NOT NULL"
                )
                for (stored_path,) in cursor.fetchall():
                    if not ntpath.isabs(stored_path):
                        continue
                    relative_path = ntpath.basename(stored_path)
                    cursor.execute(
                        f"UPDATE {table_name} SET {column_name} = %s WHERE {column_name} = %s",
                        (relative_path, stored_path)
                    )
        self.conn.commit()

    def increment_client_statistics(self, user_hash, files_uploaded=0, hidden_data_files=0, files_decoded=0):
        """Increase the requested statistics counters for one client."""
        cursor = self.conn.cursor()
        cursor.execute(
            """
            UPDATE clients
            SET total_files_uploaded = total_files_uploaded + %s,
                hidden_data_files = hidden_data_files + %s,
                files_decoded = files_decoded + %s
            WHERE user_hash = %s
            """,
            (files_uploaded, hidden_data_files, files_decoded, user_hash)
        )
        self.conn.commit()

    def register_user(self, username, password_hash, user_hash, client_ip, client_port):
        """Create a new user and return its internal user hash."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT client_id FROM clients WHERE username = %s", (username,))
        if cursor.fetchone() is not None:
            return None

        cursor.execute("SELECT COALESCE(MAX(client_id), 0) + 1 FROM clients")
        client_id = cursor.fetchone()[0]
        cursor.execute(
            """
            INSERT INTO clients (
                client_id, username, password_hash, user_hash, client_ip, client_port,
                last_seen, ddos_status, total_sent_media,
                total_files_uploaded, hidden_data_files
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (client_id, username, password_hash, user_hash, client_ip, client_port,
             datetime.now(), False, 0, 0, 0)
        )
        self.conn.commit()
        return user_hash

    def authenticate_user(self, username, password_hash):
        """Return the internal user hash for matching credentials, or None."""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT user_hash FROM clients WHERE username = %s AND password_hash = %s",
            (username, password_hash)
        )
        row = cursor.fetchone()
        return row[0] if row else None

    def get_client_by_user_hash(self, user_hash):
        """Return one client row (as a dict) identified by its internal user hash."""
        cursor = self.conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM clients WHERE user_hash = %s", (user_hash,))
        return cursor.fetchone()

    def get_all_clients(self):
        """Return all client rows as dicts."""
        cursor = self.conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM clients")
        return cursor.fetchall()

    def close(self):
        """Close the database connection"""
        if self.conn:
            self.conn.close()
            self.conn = None
            print("Database connection closed.")