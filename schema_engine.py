import logging

logger = logging.getLogger(__name__)

TABLE_THRESHOLDS = {
    "knowledge": 1,
    "personality_traits": 6,
    "emotional_memory": 16,
    "beliefs": 31,
    "relationships": 51,
}

TABLE_DESCRIPTIONS = {
    "knowledge": "Stores all learned drug/treatment facts with memory strength and retention scores.",
    "personality_traits": "Tracks how each cognitive trait evolves over time with deltas.",
    "emotional_memory": "Records emotional context and tone from each interaction.",
    "beliefs": "Stores formed beliefs about medical facts with supporting/contradicting evidence.",
    "relationships": "Maps relationships between drugs, treatments, and medical entities.",
}


class SchemaEngine:
    def __init__(self, birth_engine):
        self.birth = birth_engine

    def should_create_table(self, table_name, interaction_count):
        if self.birth.table_exists(table_name):
            return False
        threshold = TABLE_THRESHOLDS.get(table_name, 9999)
        return interaction_count >= threshold

    def create_knowledge_table(self):
        self.birth.execute_sql("""
            CREATE TABLE IF NOT EXISTS knowledge (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,
                content TEXT NOT NULL,
                knowledge_type TEXT DEFAULT 'general',
                importance REAL DEFAULT 0.5,
                memory_strength REAL DEFAULT 1.0,
                retention REAL DEFAULT 1.0,
                access_count INTEGER DEFAULT 0,
                first_learned TEXT,
                last_accessed TEXT,
                source_interaction INTEGER,
                tags TEXT DEFAULT '[]',
                verified BOOLEAN DEFAULT FALSE,
                drug_a TEXT,
                drug_b TEXT,
                severity TEXT
            )
        """)
        logger.info("Created table: knowledge")

    def create_personality_traits_table(self):
        self.birth.execute_sql("""
            CREATE TABLE IF NOT EXISTS personality_traits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trait_name TEXT NOT NULL,
                current_value REAL NOT NULL,
                previous_value REAL,
                delta REAL DEFAULT 0.0,
                updated_at TEXT,
                trigger_interaction INTEGER,
                reason TEXT
            )
        """)
        logger.info("Created table: personality_traits")

    def create_emotional_memory_table(self):
        self.birth.execute_sql("""
            CREATE TABLE IF NOT EXISTS emotional_memory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                interaction_id INTEGER,
                emotional_tone TEXT,
                intensity REAL DEFAULT 0.5,
                associated_topic TEXT,
                timestamp TEXT,
                influenced_traits TEXT DEFAULT '{}'
            )
        """)
        logger.info("Created table: emotional_memory")

    def create_beliefs_table(self):
        self.birth.execute_sql("""
            CREATE TABLE IF NOT EXISTS beliefs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                belief_statement TEXT NOT NULL,
                confidence REAL DEFAULT 0.5,
                supporting_evidence INTEGER DEFAULT 0,
                contradicting_evidence INTEGER DEFAULT 0,
                formed_at TEXT,
                last_tested TEXT,
                domain TEXT DEFAULT 'general'
            )
        """)
        logger.info("Created table: beliefs")

    def create_relationships_table(self):
        self.birth.execute_sql("""
            CREATE TABLE IF NOT EXISTS relationships (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entity_a TEXT NOT NULL,
                entity_b TEXT NOT NULL,
                relationship_type TEXT,
                strength REAL DEFAULT 0.5,
                first_observed TEXT,
                observation_count INTEGER DEFAULT 1,
                notes TEXT
            )
        """)
        logger.info("Created table: relationships")

    def check_and_evolve(self, interaction_count):
        newly_created = []
        creators = {
            "knowledge": self.create_knowledge_table,
            "personality_traits": self.create_personality_traits_table,
            "emotional_memory": self.create_emotional_memory_table,
            "beliefs": self.create_beliefs_table,
            "relationships": self.create_relationships_table,
        }
        for table_name, creator in creators.items():
            if self.should_create_table(table_name, interaction_count):
                creator()
                newly_created.append(table_name)
        return newly_created

    def get_evolution_timeline(self):
        import json
        timeline = []
        try:
            rows = self.birth.get_interaction_history(limit=1000)
            rows.reverse()
            seen = set()
            for row in rows:
                tables_created = json.loads(row.get("tables_created", "[]"))
                for table in tables_created:
                    if table not in seen:
                        seen.add(table)
                        timeline.append({
                            "table": table,
                            "created_at_interaction": row.get("id"),
                            "created_timestamp": row.get("timestamp"),
                        })
        except Exception as e:
            logger.error("Error building evolution timeline: %s", e)
        return timeline

    def get_table_descriptions(self):
        return TABLE_DESCRIPTIONS

    def get_table_thresholds(self):
        return TABLE_THRESHOLDS
