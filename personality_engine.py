import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

TRAITS = [
    'curiosity', 'confidence', 'empathy', 'skepticism',
    'creativity', 'caution', 'enthusiasm', 'stubbornness'
]

TRAIT_DESCRIPTIONS = {
    'curiosity': 'Drive to explore and learn new information',
    'confidence': 'Certainty in knowledge and responses',
    'empathy': 'Understanding of user needs and concerns',
    'skepticism': 'Critical evaluation of new information',
    'creativity': 'Novel connection-making ability',
    'caution': 'Risk-awareness in medical recommendations',
    'enthusiasm': 'Eagerness to help and engage',
    'stubbornness': 'Resistance to changing established beliefs',
}

URGENCY_WORDS = {"emergency", "allergic", "reaction", "critical", "urgent", "overdose", "toxic", "severe"}
QUESTION_WORDS = {"what", "how", "why", "which", "does", "is", "are", "can", "should", "when", "where"}


def _clamp(value):
    return max(0.05, min(0.99, value))


class PersonalityEngine:
    def __init__(self, birth_engine):
        self.birth = birth_engine

    def get_current_traits(self):
        model = self.birth.get_self_model()
        return {t: model.get(t, 0.5) for t in TRAITS}

    def calculate_trait_update(self, trait_name, current_value, interaction_context):
        delta = 0.0
        msg = interaction_context.get("message", "").lower()
        words = set(msg.split())
        user_role = interaction_context.get("user_role", "").lower()
        memories_recalled = interaction_context.get("memories_recalled", 0)
        access_count = interaction_context.get("access_count", 0)
        knowledge_type = interaction_context.get("knowledge_type", "general")
        urgency_present = interaction_context.get("urgency_words_present", False)
        new_tables = interaction_context.get("newly_created_tables", [])
        is_repetitive = interaction_context.get("is_repetitive", False)
        user_challenges_belief = interaction_context.get("user_challenges_belief", False)
        new_evidence_overwrites = interaction_context.get("new_evidence_overwrites", False)
        is_first_of_session = interaction_context.get("is_first_of_session", False)

        if trait_name == "curiosity":
            if words & QUESTION_WORDS:
                delta = 0.01
            else:
                delta = -0.005

        elif trait_name == "confidence":
            if access_count > 5:
                delta = 0.015
            elif memories_recalled == 0:
                delta = -0.01

        elif trait_name == "empathy":
            if "nurse" in user_role:
                delta = 0.01
            if urgency_present:
                delta += 0.005

        elif trait_name == "skepticism":
            if "contradict" in msg or "but" in msg:
                delta = 0.01
            if knowledge_type == "drug_interaction" and memories_recalled == 0:
                delta += 0.005

        elif trait_name == "creativity":
            if len(new_tables) > 0 or interaction_context.get("multiple_topics", False):
                delta = 0.008
            else:
                delta = -0.003

        elif trait_name == "caution":
            if knowledge_type == "drug_interaction" and interaction_context.get("severity") == "high":
                delta = 0.02
            elif "allerg" in msg:
                delta = 0.01

        elif trait_name == "enthusiasm":
            if is_first_of_session:
                delta = 0.01
            elif is_repetitive:
                delta = -0.005

        elif trait_name == "stubbornness":
            if user_challenges_belief:
                delta = 0.005
            elif new_evidence_overwrites:
                delta = -0.01

        return delta

    def update_all_traits(self, interaction_context):
        traits = self.get_current_traits()
        deltas = {}
        now = datetime.now(timezone.utc).isoformat()
        model = self.birth.get_self_model()
        interaction_id = model.get("total_interactions", 0)

        updates = {}
        for trait in TRAITS:
            current = traits[trait]
            delta = self.calculate_trait_update(trait, current, interaction_context)
            new_val = _clamp(current + delta)
            updates[trait] = new_val
            deltas[trait] = round(delta, 4)

        set_clause = ", ".join(f"{t} = ?" for t in TRAITS)
        values = [updates[t] for t in TRAITS]
        values.append(now)
        self.birth.conn.execute(
            f"UPDATE self_model SET {set_clause}, last_updated = ?", values
        )
        self.birth.conn.commit()

        if self.birth.table_exists("personality_traits"):
            for trait in TRAITS:
                self.birth.conn.execute(
                    """INSERT INTO personality_traits
                       (trait_name, current_value, previous_value, delta, updated_at, trigger_interaction, reason)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (trait, updates[trait], traits[trait], deltas[trait], now,
                     interaction_id, interaction_context.get("knowledge_type", "general"))
                )
            self.birth.conn.commit()

        return deltas

    def get_personality_summary(self):
        traits = self.get_current_traits()

        def level(v):
            if v > 0.8:
                return "very high"
            elif v > 0.6:
                return "high"
            elif v > 0.4:
                return "moderate"
            elif v > 0.2:
                return "developing"
            else:
                return "nascent"

        dominant = sorted(traits.items(), key=lambda x: x[1], reverse=True)[:2]
        dom_names = " and ".join(f"{t} ({level(v)})" for t, v in dominant)

        lines = [
            f"I am PrimordialDB, a healthcare drug knowledge assistant with {dom_names} characteristics."
        ]
        for trait, value in traits.items():
            lv = level(value)
            desc = TRAIT_DESCRIPTIONS[trait]
            lines.append(f"My {trait} is {lv} ({value:.0%}): {desc}.")
        return " ".join(lines)

    def get_dominant_traits(self, n=3):
        traits = self.get_current_traits()
        return sorted(traits.items(), key=lambda x: x[1], reverse=True)[:n]

    def filter_response_through_personality(self, response_text, traits):
        suffixes = []
        if traits.get("caution", 0) > 0.75:
            suffixes.append(
                "⚠️ Always verify this against current prescribing guidelines and patient history."
            )
        if traits.get("empathy", 0) > 0.70:
            suffixes.append("I understand the importance of getting this right for your patient.")
        if traits.get("skepticism", 0) > 0.65:
            suffixes.append(
                "This information should be cross-referenced with the latest pharmacological literature."
            )
        if suffixes:
            return response_text + "\n\n" + " ".join(suffixes)
        return response_text
