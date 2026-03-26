"""
Day 1 test suite for PrimordialDB.
Run: python test_day1.py
"""
import os
import sys
import shutil

# Ensure we run from the script's directory
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# Clean up any previous test state
for _f in ["primordialdb.sqlite"]:
    if os.path.exists(_f):
        os.remove(_f)
if os.path.exists("./chroma_store"):
    shutil.rmtree("./chroma_store")

# ── 1. Import all engines ──────────────────────────────────────────────────── #
print("Testing imports... ", end="")
from birth_engine import PrimordialBirth
from schema_engine import SchemaEngine
from personality_engine import PersonalityEngine, TRAITS
print("✅")

# ── 2. PrimordialBirth ─────────────────────────────────────────────────────── #
print("Testing PrimordialBirth... ", end="")
birth = PrimordialBirth()

assert birth.table_exists("self_model"), "self_model table missing"
assert birth.table_exists("interaction_log"), "interaction_log table missing"

all_tables = birth.get_all_tables()
assert len(all_tables) == 2, f"Expected 2 tables at birth, got {len(all_tables)}: {all_tables}"

stats = birth.get_database_stats()
assert isinstance(stats, dict), "get_database_stats() must return dict"
assert "total_tables" in stats
assert "total_interactions" in stats
assert "cognitive_stage" in stats
assert "birth_timestamp" in stats
assert "uptime_hours" in stats
print("✅")

# ── 3. SchemaEngine ────────────────────────────────────────────────────────── #
print("Testing SchemaEngine... ", end="")
schema = SchemaEngine(birth)

assert schema.should_create_table("knowledge", 0) is False, "knowledge should NOT create at 0 interactions"
assert schema.should_create_table("knowledge", 1) is True, "knowledge SHOULD create at 1 interaction"

newly = schema.check_and_evolve(1)
assert "knowledge" in newly, f"check_and_evolve(1) should create knowledge, got: {newly}"
assert birth.table_exists("knowledge"), "knowledge table should exist after check_and_evolve(1)"

newly2 = schema.check_and_evolve(6)
assert "personality_traits" in newly2, f"check_and_evolve(6) should create personality_traits, got: {newly2}"
assert birth.table_exists("personality_traits"), "personality_traits table should exist after check_and_evolve(6)"
print("✅")

# ── 4. PersonalityEngine ───────────────────────────────────────────────────── #
print("Testing PersonalityEngine... ", end="")
personality = PersonalityEngine(birth)
traits = personality.get_current_traits()

assert len(traits) == 8, f"Expected 8 traits, got {len(traits)}"
for trait_name, value in traits.items():
    assert 0.05 <= value <= 0.99, f"Trait {trait_name}={value} out of bounds [0.05, 0.99]"

summary = personality.get_personality_summary()
assert isinstance(summary, str) and len(summary) > 10, "get_personality_summary() must return non-empty string"
print("✅")

# ── 5. CoreEngine — full pipeline ─────────────────────────────────────────── #
print("Testing CoreEngine (this may take a moment for model loading)... ", end="")
from core_engine import CoreEngine

core = CoreEngine()
result = core.process_message("What happens if a patient takes warfarin with aspirin?", user_role="Senior Doctor")

assert isinstance(result, dict), "process_message must return dict"
assert "response" in result and len(result["response"]) > 0, "response must be non-empty"
assert result["memories_formed"] >= 0, "memories_formed must be >= 0"
assert result["interaction_number"] == 1, f"Expected interaction_number=1, got {result['interaction_number']}"
print("✅")

# Shutdown scheduler
try:
    core.scheduler.shutdown(wait=False)
except Exception:
    pass

# ── Summary ────────────────────────────────────────────────────────────────── #
print()
print("=" * 55)
print("✅ All Day 1 tests passed. PrimordialDB is alive.")
print("=" * 55)
