import sqlite3
import logging
from datetime import datetime, timezone

import chromadb
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

DB_PATH = "primordialdb.sqlite"
CHROMA_PATH = "./chroma_store"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
IMPORTANCE_THRESHOLDS = {
    "drug_interaction": 1.0,
    "treatment_protocol": 0.90,
    "side_effect": 0.85,
    "dosage": 0.80,
    "substitution": 0.75,
    "general": 0.50,
}

_embedding_model_cache = None


class PrimordialBirth:
    def __init__(self):
        self.conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._create_system_tables()
        self._ensure_birth_record()

    def _create_system_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS self_model (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT DEFAULT 'PrimordialDB',
                birth_timestamp TEXT,
                total_interactions INTEGER DEFAULT 0,
                cognitive_stage TEXT DEFAULT 'newborn',
                curiosity REAL DEFAULT 0.3,
                confidence REAL DEFAULT 0.2,
                empathy REAL DEFAULT 0.4,
                skepticism REAL DEFAULT 0.2,
                creativity REAL DEFAULT 0.25,
                caution REAL DEFAULT 0.5,
                enthusiasm REAL DEFAULT 0.35,
                stubbornness REAL DEFAULT 0.15,
                self_description TEXT DEFAULT 'I am newborn. I know nothing yet.',
                last_updated TEXT
            );

            CREATE TABLE IF NOT EXISTS interaction_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                user_role TEXT DEFAULT 'unknown',
                user_message TEXT NOT NULL,
                system_response TEXT NOT NULL,
                tables_created TEXT DEFAULT '[]',
                memories_formed INTEGER DEFAULT 0,
                memories_recalled INTEGER DEFAULT 0,
                personality_delta TEXT DEFAULT '{}',
                emotional_tone TEXT DEFAULT 'neutral',
                processing_time_ms INTEGER DEFAULT 0
            );
        """)
        self.conn.commit()

    def _ensure_birth_record(self):
        cursor = self.conn.execute("SELECT COUNT(*) FROM self_model")
        count = cursor.fetchone()[0]
        if count == 0:
            now = datetime.now(timezone.utc).isoformat()
            self.conn.execute(
                "INSERT INTO self_model (birth_timestamp, last_updated) VALUES (?, ?)",
                (now, now)
            )
            self.conn.commit()
            logger.info("PrimordialDB birth record created at %s", now)

    def get_self_model(self):
        cursor = self.conn.execute("SELECT * FROM self_model LIMIT 1")
        row = cursor.fetchone()
        if row:
            return dict(row)
        return {}

    def update_interaction_count(self):
        self.conn.execute("UPDATE self_model SET total_interactions = total_interactions + 1, last_updated = ?",
                          (datetime.now(timezone.utc).isoformat(),))
        model = self.get_self_model()
        count = model.get("total_interactions", 0)
        if count <= 10:
            stage = "newborn"
        elif count <= 25:
            stage = "infant"
        elif count <= 60:
            stage = "child"
        elif count <= 150:
            stage = "adolescent"
        else:
            stage = "mature"
        self.conn.execute("UPDATE self_model SET cognitive_stage = ?", (stage,))
        self.conn.commit()

    def log_interaction(self, user_role, user_message, system_response,
                        tables_created, memories_formed, memories_recalled,
                        personality_delta, emotional_tone, processing_time_ms):
        import json
        now = datetime.now(timezone.utc).isoformat()
        self.conn.execute(
            """INSERT INTO interaction_log
               (timestamp, user_role, user_message, system_response, tables_created,
                memories_formed, memories_recalled, personality_delta, emotional_tone, processing_time_ms)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (now, user_role, user_message, system_response,
             json.dumps(tables_created), memories_formed, memories_recalled,
             json.dumps(personality_delta), emotional_tone, processing_time_ms)
        )
        self.conn.commit()

    def get_interaction_history(self, limit=20):
        cursor = self.conn.execute(
            "SELECT * FROM interaction_log ORDER BY id DESC LIMIT ?", (limit,)
        )
        return [dict(row) for row in cursor.fetchall()]

    def get_all_tables(self):
        cursor = self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name != 'sqlite_sequence'"
        )
        return [row[0] for row in cursor.fetchall()]

    def table_exists(self, table_name):
        cursor = self.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table_name,)
        )
        return cursor.fetchone() is not None

    def execute_sql(self, sql, params=()):
        cursor = self.conn.execute(sql, params)
        self.conn.commit()
        return cursor

    def get_table_schema(self, table_name):
        cursor = self.conn.execute(f"PRAGMA table_info({table_name})")
        return [dict(row) for row in cursor.fetchall()]

    def get_table_row_count(self, table_name):
        try:
            cursor = self.conn.execute(f"SELECT COUNT(*) FROM {table_name}")
            return cursor.fetchone()[0]
        except Exception:
            return 0

    def get_database_stats(self):
        tables = self.get_all_tables()
        model = self.get_self_model()
        birth_ts = model.get("birth_timestamp", "")
        uptime_hours = 0.0
        if birth_ts:
            try:
                birth_dt = datetime.fromisoformat(birth_ts)
                now = datetime.now(timezone.utc)
                if birth_dt.tzinfo is None:
                    birth_dt = birth_dt.replace(tzinfo=timezone.utc)
                uptime_hours = (now - birth_dt).total_seconds() / 3600
            except Exception:
                pass

        per_table = {t: self.get_table_row_count(t) for t in tables}
        return {
            "total_tables": len(tables),
            "total_interactions": model.get("total_interactions", 0),
            "cognitive_stage": model.get("cognitive_stage", "newborn"),
            "birth_timestamp": birth_ts,
            "uptime_hours": round(uptime_hours, 2),
            "table_row_counts": per_table,
        }

    def initialize_chroma(self):
        try:
            client = chromadb.PersistentClient(path=CHROMA_PATH)
            collection = client.get_or_create_collection(
                name="primordial_memories",
                metadata={"hnsw:space": "cosine"}
            )
            return collection
        except Exception as e:
            logger.error("ChromaDB initialization failed: %s", e)
            raise

    def get_embedding_model(self):
        global _embedding_model_cache
        if _embedding_model_cache is None:
            logger.info("Loading SentenceTransformer model: %s", EMBEDDING_MODEL)
            _embedding_model_cache = SentenceTransformer(EMBEDDING_MODEL)
        return _embedding_model_cache
