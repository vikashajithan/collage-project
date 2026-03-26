import os
import math
import time
import logging
from datetime import datetime, timezone
from uuid import uuid4

from dotenv import load_dotenv
from groq import Groq
from apscheduler.schedulers.background import BackgroundScheduler

from birth_engine import PrimordialBirth
from schema_engine import SchemaEngine
from personality_engine import PersonalityEngine

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _ts_ms():
    return int(time.time() * 1000)


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _extract_keywords(text):
    stop = {"the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
            "have", "has", "had", "do", "does", "did", "will", "would", "shall",
            "should", "may", "might", "can", "could", "i", "you", "he", "she",
            "it", "we", "they", "this", "that", "and", "or", "but", "in", "on",
            "at", "to", "for", "of", "with", "by"}
    words = text.lower().split()
    return [w.strip("?.,!") for w in words if w.strip("?.,!") not in stop and len(w) > 2]


def _classify_knowledge(message):
    msg = message.lower()
    if "interaction" in msg or ("and" in msg and any(
            w in msg for w in ["drug", "medication", "medicine", "pill", "tablet"])):
        words = msg.split()
        if len(words) >= 3:
            return "drug_interaction", 1.0
    if "side effect" in msg or "adverse" in msg:
        return "side_effect", 0.85
    if "dose" in msg or "dosage" in msg or "mg" in msg:
        return "dosage", 0.80
    if "substitute" in msg or "alternative" in msg or "replace" in msg:
        return "substitution", 0.75
    return "general", 0.50


class CoreEngine:
    def __init__(self):
        self.birth = PrimordialBirth()
        self.schema = SchemaEngine(self.birth)
        self.personality = PersonalityEngine(self.birth)
        self.collection = self.birth.initialize_chroma()
        self.embedder = self.birth.get_embedding_model()
        self.groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        self._session_interaction_count = 0

        self.scheduler = BackgroundScheduler()
        self.scheduler.add_job(self._run_memory_decay, 'interval', hours=6, id='memory_decay')
        if not self.scheduler.running:
            self.scheduler.start()
        logger.info("CoreEngine initialized.")

    # ------------------------------------------------------------------ #
    #  MAIN PIPELINE                                                        #
    # ------------------------------------------------------------------ #
    def process_message(self, user_message, user_role='unknown'):
        start_ms = _ts_ms()

        # Step 1 — Schema Check
        model = self.birth.get_self_model()
        interaction_count = model.get("total_interactions", 0) + 1
        newly_created_tables = self.schema.check_and_evolve(interaction_count)

        # Step 2 — Memory Search
        memories = self._search_memories(user_message)
        memories_recalled = len(memories)
        memory_context = self._format_memory_context(memories)

        # Step 3 — Personality / System Prompt
        traits = self.personality.get_current_traits()
        stage = model.get("cognitive_stage", "newborn")
        system_prompt = (
            f"You are PrimordialDB, a healthcare drug knowledge assistant.\n"
            f"Current personality: caution={traits['caution']:.0%}, "
            f"empathy={traits['empathy']:.0%}, confidence={traits['confidence']:.0%}\n"
            f"Cognitive stage: {stage}\n"
            f"Total interactions: {interaction_count}\n"
            f"Provide accurate, evidence-based medical information. Be precise and safety-focused."
        )

        # Step 4 — LLM Response
        response_text = self._call_llm(system_prompt, memory_context, user_message)

        # Step 5 — Store Memory
        knowledge_type, importance = _classify_knowledge(user_message)
        memories_formed = 0
        last_insert_id = None
        if self.birth.table_exists("knowledge"):
            try:
                now = _now_iso()
                topic = " ".join(user_message.split()[:8])
                severity = None
                drug_a, drug_b = None, None
                if knowledge_type == "drug_interaction":
                    severity = "high" if any(w in user_message.lower()
                                             for w in ["dangerous", "severe", "fatal", "toxic", "contraindicated"]) else "moderate"
                cursor = self.birth.execute_sql(
                    """INSERT INTO knowledge
                       (topic, content, knowledge_type, importance, memory_strength, retention,
                        access_count, first_learned, last_accessed, source_interaction,
                        tags, verified, drug_a, drug_b, severity)
                       VALUES (?, ?, ?, ?, 1.0, 1.0, 0, ?, ?, ?, '[]', FALSE, ?, ?, ?)""",
                    (topic, response_text, knowledge_type, importance,
                     now, now, interaction_count, drug_a, drug_b, severity)
                )
                last_insert_id = cursor.lastrowid
                memories_formed = 1
            except Exception as e:
                logger.error("Failed to store knowledge: %s", e)

        # Step 6 — Vector Embed
        embedding = self.embedder.encode(user_message + " " + response_text)
        try:
            ts_ms = _ts_ms()
            uid = f"mem_{uuid4().hex[:8]}_{ts_ms}"
            self.collection.add(
                documents=[user_message + " " + response_text],
                embeddings=[embedding.tolist()],
                metadatas=[{
                    "knowledge_type": knowledge_type,
                    "importance": importance,
                    "timestamp": _now_iso(),
                    "user_role": user_role,
                }],
                ids=[uid]
            )
        except Exception as e:
            logger.error("ChromaDB add failed: %s", e)

        # Step 7 — Reinforce recalled memories
        self._reinforce_memories(memories)

        # Step 8 — Update Personality
        urgency_words = {"emergency", "allergic", "reaction", "critical", "urgent", "overdose"}
        urgency_present = any(w in user_message.lower() for w in urgency_words)
        access_count = max((m.get("access_count", 0) for m in memories), default=0)
        is_first = self._session_interaction_count == 0
        interaction_context = {
            "message": user_message,
            "user_role": user_role,
            "message_length": len(user_message),
            "has_question": "?" in user_message,
            "memories_recalled": memories_recalled,
            "newly_created_tables": newly_created_tables,
            "knowledge_type": knowledge_type,
            "urgency_words_present": urgency_present,
            "access_count": access_count,
            "is_first_of_session": is_first,
            "is_repetitive": memories_recalled > 2,
            "severity": "high" if knowledge_type == "drug_interaction" else None,
        }
        personality_delta = self.personality.update_all_traits(interaction_context)
        self._session_interaction_count += 1

        # Step 9 — Emotional Memory
        emotional_tone = self._classify_emotional_tone(knowledge_type, urgency_present, user_role, memories_formed)
        if self.birth.table_exists("emotional_memory"):
            try:
                import json
                self.birth.execute_sql(
                    """INSERT INTO emotional_memory
                       (interaction_id, emotional_tone, intensity, associated_topic, timestamp, influenced_traits)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (interaction_count, emotional_tone, importance,
                     " ".join(user_message.split()[:5]), _now_iso(),
                     json.dumps({k: v for k, v in personality_delta.items() if v != 0}))
                )
            except Exception as e:
                logger.error("Emotional memory insert failed: %s", e)

        # Apply personality filter
        updated_traits = self.personality.get_current_traits()
        response_text = self.personality.filter_response_through_personality(response_text, updated_traits)

        # Step 10 — Log Everything
        self.birth.update_interaction_count()
        self.birth.log_interaction(
            user_role=user_role,
            user_message=user_message,
            system_response=response_text,
            tables_created=newly_created_tables,
            memories_formed=memories_formed,
            memories_recalled=memories_recalled,
            personality_delta=personality_delta,
            emotional_tone=emotional_tone,
            processing_time_ms=_ts_ms() - start_ms,
        )

        final_model = self.birth.get_self_model()
        return {
            "response": response_text,
            "memories_recalled": memories_recalled,
            "memories_formed": memories_formed,
            "newly_created_tables": newly_created_tables,
            "personality_delta": personality_delta,
            "emotional_tone": emotional_tone,
            "knowledge_type": knowledge_type,
            "processing_time_ms": _ts_ms() - start_ms,
            "cognitive_stage": final_model.get("cognitive_stage", "newborn"),
            "interaction_number": final_model.get("total_interactions", 0),
        }

    # ------------------------------------------------------------------ #
    #  MEMORY HELPERS                                                       #
    # ------------------------------------------------------------------ #
    def _search_memories(self, query):
        results = []
        # ChromaDB search
        try:
            embedding = self.embedder.encode(query)
            chroma_results = self.collection.query(
                query_embeddings=[embedding.tolist()],
                n_results=5
            )
            if chroma_results and chroma_results.get("documents"):
                for i, doc in enumerate(chroma_results["documents"][0]):
                    meta = chroma_results["metadatas"][0][i] if chroma_results.get("metadatas") else {}
                    results.append({
                        "content": doc,
                        "knowledge_type": meta.get("knowledge_type", "general"),
                        "importance": meta.get("importance", 0.5),
                        "source": "chroma",
                        "access_count": 0,
                        "id": chroma_results["ids"][0][i] if chroma_results.get("ids") else None,
                    })
        except Exception as e:
            logger.warning("ChromaDB search failed: %s", e)

        # SQLite knowledge search
        if self.birth.table_exists("knowledge"):
            try:
                keywords = _extract_keywords(query)[:3]
                for kw in keywords:
                    cursor = self.birth.conn.execute(
                        "SELECT * FROM knowledge WHERE topic LIKE ? OR content LIKE ? ORDER BY importance DESC LIMIT 3",
                        (f"%{kw}%", f"%{kw}%")
                    )
                    for row in cursor.fetchall():
                        results.append(dict(row) | {"source": "sqlite"})
            except Exception as e:
                logger.warning("SQLite knowledge search failed: %s", e)

        # Deduplicate by content prefix
        seen = set()
        deduped = []
        for r in results:
            key = r.get("content", "")[:80]
            if key not in seen:
                seen.add(key)
                deduped.append(r)
        return deduped[:5]

    def _format_memory_context(self, memories):
        if not memories:
            return "No prior memories found for this query."
        lines = ["Relevant memories:"]
        for m in memories:
            ktype = m.get("knowledge_type", "general")
            imp = m.get("importance", 0.5)
            content = m.get("content", "")[:300]
            lines.append(f"[{ktype.upper()} | importance={imp:.2f}] {content}")
        return "\n".join(lines)

    def _reinforce_memories(self, memories):
        if not self.birth.table_exists("knowledge"):
            return
        now = datetime.now(timezone.utc)
        for m in memories:
            if m.get("source") != "sqlite":
                continue
            mem_id = m.get("id")
            if not mem_id:
                continue
            try:
                last_ts = m.get("last_accessed", _now_iso())
                try:
                    last_dt = datetime.fromisoformat(last_ts)
                    if last_dt.tzinfo is None:
                        last_dt = last_dt.replace(tzinfo=timezone.utc)
                except Exception:
                    last_dt = now
                days_elapsed = max((now - last_dt).days, 0)
                new_strength = min(m.get("memory_strength", 1.0) + 0.1, 10.0)
                new_retention = math.exp(-days_elapsed / new_strength)
                self.birth.execute_sql(
                    """UPDATE knowledge SET access_count = access_count + 1,
                       last_accessed = ?, memory_strength = ?, retention = ?
                       WHERE id = ?""",
                    (_now_iso(), new_strength, new_retention, mem_id)
                )
            except Exception as e:
                logger.warning("Memory reinforcement failed for id %s: %s", mem_id, e)

    def _classify_emotional_tone(self, knowledge_type, urgency_present, user_role, memories_formed):
        if knowledge_type == "drug_interaction":
            return "concerned"
        if memories_formed > 0:
            return "curious"
        if "nurse" in user_role.lower() and urgency_present:
            return "focused"
        return "neutral"

    # ------------------------------------------------------------------ #
    #  LLM                                                                  #
    # ------------------------------------------------------------------ #
    def _call_llm(self, system_prompt, memory_context, user_message):
        try:
            completion = self.groq_client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Context from memory:\n{memory_context}\n\nUser query: {user_message}"}
                ],
                max_tokens=800,
                temperature=0.3,
            )
            return completion.choices[0].message.content.strip()
        except Exception as e:
            logger.error("Groq API call failed: %s", e)
            return (
                "I encountered an error retrieving information from my language model. "
                "Please check your GROQ_API_KEY and try again. "
                f"Error: {str(e)[:200]}"
            )

    # ------------------------------------------------------------------ #
    #  MEMORY DECAY                                                         #
    # ------------------------------------------------------------------ #
    def _run_memory_decay(self):
        if not self.birth.table_exists("knowledge"):
            return
        now = datetime.now(timezone.utc)
        try:
            cursor = self.birth.conn.execute(
                "SELECT id, importance, memory_strength, last_accessed, retention FROM knowledge WHERE importance < 1.0"
            )
            rows = cursor.fetchall()
            deleted = 0
            updated = 0
            for row in rows:
                row = dict(row)
                try:
                    last_ts = row.get("last_accessed", _now_iso())
                    last_dt = datetime.fromisoformat(last_ts)
                    if last_dt.tzinfo is None:
                        last_dt = last_dt.replace(tzinfo=timezone.utc)
                    days_elapsed = max((now - last_dt).days, 0)
                    new_retention = math.exp(-days_elapsed / max(row["memory_strength"], 0.1))
                    if new_retention < 0.1 and row["importance"] < 0.7:
                        self.birth.execute_sql("DELETE FROM knowledge WHERE id = ?", (row["id"],))
                        deleted += 1
                    else:
                        self.birth.execute_sql(
                            "UPDATE knowledge SET retention = ? WHERE id = ?",
                            (new_retention, row["id"])
                        )
                        updated += 1
                except Exception as e:
                    logger.warning("Decay error for knowledge id %s: %s", row.get("id"), e)

            summary = f"[MEMORY DECAY] Updated={updated}, Deleted={deleted}"
            self.birth.log_interaction(
                user_role="system",
                user_message="[scheduled memory decay]",
                system_response=summary,
                tables_created=[],
                memories_formed=0,
                memories_recalled=0,
                personality_delta={},
                emotional_tone="neutral",
                processing_time_ms=0,
            )
            logger.info(summary)
        except Exception as e:
            logger.error("Memory decay job failed: %s", e)

    # ------------------------------------------------------------------ #
    #  SELF AWARENESS                                                       #
    # ------------------------------------------------------------------ #
    def get_self_awareness_report(self):
        model = self.birth.get_self_model()
        total_knowledge = 0
        knowledge_breakdown = {}
        memory_health = 0.0
        total_drug_interactions = 0
        critical_warnings = []

        if self.birth.table_exists("knowledge"):
            try:
                total_knowledge = self.birth.get_table_row_count("knowledge")
                cursor = self.birth.conn.execute(
                    "SELECT knowledge_type, COUNT(*) as cnt FROM knowledge GROUP BY knowledge_type"
                )
                knowledge_breakdown = {row[0]: row[1] for row in cursor.fetchall()}
                cursor = self.birth.conn.execute("SELECT AVG(retention) FROM knowledge")
                result = cursor.fetchone()
                memory_health = result[0] if result and result[0] else 0.0
                cursor = self.birth.conn.execute(
                    "SELECT COUNT(*) FROM knowledge WHERE knowledge_type='drug_interaction'"
                )
                total_drug_interactions = cursor.fetchone()[0]
                cursor = self.birth.conn.execute(
                    "SELECT * FROM knowledge WHERE importance = 1.0 ORDER BY id DESC"
                )
                critical_warnings = [dict(row) for row in cursor.fetchall()]
            except Exception as e:
                logger.error("Self-awareness report error: %s", e)

        return {
            "self_model": model,
            "personality_summary": self.personality.get_personality_summary(),
            "dominant_traits": self.personality.get_dominant_traits(3),
            "total_knowledge": total_knowledge,
            "knowledge_breakdown": knowledge_breakdown,
            "memory_health": memory_health,
            "total_drug_interactions": total_drug_interactions,
            "critical_warnings": critical_warnings,
        }

    def search_knowledge(self, query, n_results=5):
        return self._search_memories(query)[:n_results]
