import sqlite3
import json
from datetime import datetime
from typing import List, Optional, Dict, Any

class StorageAdapter:
    def __init__(self, db_path: str = "history.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Transactions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transactions (
                id TEXT PRIMARY KEY,
                timestamp REAL,
                summary TEXT,
                status TEXT
            )
        ''')
        
        # Operations table for each file move in a transaction
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS operations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_id TEXT,
                src_path TEXT,
                dst_path TEXT,
                status TEXT,
                FOREIGN KEY(transaction_id) REFERENCES transactions(id)
            )
        ''')
        
        conn.commit()
        conn.close()

    def create_transaction(self, tx_id: str, summary: str):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO transactions (id, timestamp, summary, status) VALUES (?, ?, ?, ?)",
            (tx_id, datetime.now().timestamp(), summary, "PENDING")
        )
        conn.commit()
        conn.close()

    def add_operation(self, tx_id: str, src: str, dst: str, status: str = "DONE"):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO operations (transaction_id, src_path, dst_path, status) VALUES (?, ?, ?, ?)",
            (tx_id, src, dst, status)
        )
        conn.commit()
        conn.close()

    def complete_transaction(self, tx_id: str, status: str = "COMPLETED"):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE transactions SET status = ? WHERE id = ?",
            (status, tx_id)
        )
        conn.commit()
        conn.close()

    def get_last_transaction(self) -> Optional[str]:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM transactions WHERE status = 'COMPLETED' ORDER BY timestamp DESC LIMIT 1"
        )
        row = cursor.fetchone()
        conn.close()
        return row[0] if row else None

    def get_operations(self, tx_id: str) -> List[Dict[str, Any]]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            "SELECT src_path, dst_path FROM operations WHERE transaction_id = ?",
            (tx_id,)
        )
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    def delete_transaction(self, tx_id: str):
         conn = sqlite3.connect(self.db_path)
         cursor = conn.cursor()
         cursor.execute("DELETE FROM operations WHERE transaction_id = ?", (tx_id,))
         cursor.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
         conn.commit()
         conn.close()
