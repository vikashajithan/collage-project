import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(page_title="PrimordialDB", page_icon="🧬", layout="wide")

# ── Session State ──────────────────────────────────────────────────────────── #
if "engine" not in st.session_state:
    with st.spinner("🧬 Awakening PrimordialDB..."):
        from core_engine import CoreEngine
        st.session_state.engine = CoreEngine()

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

engine = st.session_state.engine

# ── Sidebar Navigation ─────────────────────────────────────────────────────── #
st.sidebar.title("🧬 PrimordialDB")
st.sidebar.markdown("---")
page = st.sidebar.radio(
    "Navigate",
    ["🧬 Birth Chamber", "💬 Interact", "🔬 Schema Evolution", "🧠 Personality", "👁 Self-Awareness"],
    label_visibility="collapsed",
)

model = engine.birth.get_self_model()
stage = model.get("cognitive_stage", "newborn")
interactions = model.get("total_interactions", 0)
st.sidebar.markdown("---")
st.sidebar.markdown(f"**Stage:** `{stage}`")
st.sidebar.markdown(f"**Interactions:** `{interactions}`")


# ══════════════════════════════════════════════════════════════════════════════ #
#  PAGE 1 — BIRTH CHAMBER                                                       #
# ══════════════════════════════════════════════════════════════════════════════ #
if page == "🧬 Birth Chamber":
    st.title("🧬 Birth Chamber")
    st.markdown("*The origin point of all knowledge.*")

    stats = engine.birth.get_database_stats()
    knowledge_count = stats["table_row_counts"].get("knowledge", 0)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Tables", stats["total_tables"])
    col2.metric("Total Interactions", stats["total_interactions"])
    col3.metric("Cognitive Stage", stats["cognitive_stage"].title())
    col4.metric("Knowledge Entries", knowledge_count)

    st.markdown("---")

    if interactions == 0:
        st.error(
            "🔴 **Tabula Rasa** — This database was born moments ago. "
            "It knows absolutely nothing. Begin interacting to watch it grow."
        )
    else:
        stage_order = ["newborn", "infant", "child", "adolescent", "mature"]
        stage_idx = stage_order.index(stage) if stage in stage_order else 0
        progress_val = (stage_idx + 1) / len(stage_order)
        st.success(f"🟢 **{stage.upper()}** — {interactions} interactions processed.")
        st.progress(progress_val, text=f"Cognitive stage: {stage}")

    st.markdown("### 📋 Live Database Tables")
    all_tables = engine.birth.get_all_tables()
    if all_tables:
        rows = []
        for t in all_tables:
            rows.append({"Table": t, "Rows": engine.birth.get_table_row_count(t), "Type": "System" if t in ("self_model", "interaction_log") else "Self-Created"})
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No tables found.")

    st.markdown("### 🧬 Database DNA")
    SYSTEM_TABLES = ["self_model", "interaction_log"]
    SELF_CREATED = ["knowledge", "personality_traits", "emotional_memory", "beliefs", "relationships"]
    from schema_engine import TABLE_THRESHOLDS

    for t in SYSTEM_TABLES:
        st.markdown(f"🔒 **{t}** — hardcoded system table")
    for t in SELF_CREATED:
        if engine.birth.table_exists(t):
            count = engine.birth.get_table_row_count(t)
            st.markdown(f"✨ **{t}** — self-created ({count} rows)")
        else:
            threshold = TABLE_THRESHOLDS.get(t, "?")
            st.markdown(f"<span style='color:gray'>🔒 **{t}** — pending (creates at interaction {threshold})</span>", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════ #
#  PAGE 2 — INTERACT                                                            #
# ══════════════════════════════════════════════════════════════════════════════ #
elif page == "💬 Interact":
    st.title("💬 Clinical Query Interface")

    user_role = st.selectbox("User Role", ["Senior Doctor", "Pharmacist", "Nurse"], key="user_role_select")

    # Suggested queries when chat is empty
    if not st.session_state.chat_history:
        st.markdown("**Suggested queries:**")
        suggestions = [
            "What happens if a patient takes warfarin with aspirin?",
            "What is the maximum safe dose of metformin?",
            "Are there any substitutes for lisinopril?",
            "What are the side effects of atorvastatin?",
            "Can amoxicillin and metronidazole be taken together?",
        ]
        cols = st.columns(len(suggestions))
        for i, suggestion in enumerate(suggestions):
            if cols[i].button(suggestion[:35] + "…", key=f"sug_{i}"):
                st.session_state._pending_message = suggestion
                st.rerun()

    # Render chat history
    for entry in st.session_state.chat_history:
        with st.chat_message("user"):
            st.write(entry["user"])
        with st.chat_message("assistant"):
            st.write(entry["response"])
        with st.expander("🔬 Interaction Metadata"):
            meta = entry.get("meta", {})
            c1, c2, c3 = st.columns(3)
            c1.metric("Memories Recalled", meta.get("memories_recalled", 0))
            c2.metric("Memories Formed", meta.get("memories_formed", 0))
            c3.metric("Processing Time", f"{meta.get('processing_time_ms', 0)} ms")
            if meta.get("newly_created_tables"):
                st.success(f"🆕 New tables created: {', '.join(meta['newly_created_tables'])}")
            pdelta = meta.get("personality_delta", {})
            if pdelta:
                delta_lines = []
                for trait, val in pdelta.items():
                    if val != 0:
                        arrow = "▲" if val > 0 else "▼"
                        delta_lines.append(f"{trait}: {arrow}{abs(val):.4f}")
                if delta_lines:
                    st.markdown("**Personality Δ:** " + " | ".join(delta_lines))
            st.markdown(f"**Emotional Tone:** `{meta.get('emotional_tone', 'neutral')}`")
            st.markdown(f"**Knowledge Type:** `{meta.get('knowledge_type', 'general')}`")
            st.markdown(f"**Cognitive Stage:** `{meta.get('cognitive_stage', 'newborn')}`")

    # Handle pending suggested query
    pending = st.session_state.pop("_pending_message", None)

    prompt = st.chat_input("Type a drug query...") or pending

    if prompt:
        with st.chat_message("user"):
            st.write(prompt)
        with st.spinner("⚙️ Processing through 10-step cognitive pipeline..."):
            result = engine.process_message(prompt, user_role)

        with st.chat_message("assistant"):
            st.write(result["response"])

        st.session_state.chat_history.append({
            "user": prompt,
            "response": result["response"],
            "meta": result,
        })

        with st.expander("🔬 Interaction Metadata", expanded=True):
            c1, c2, c3 = st.columns(3)
            c1.metric("Memories Recalled", result["memories_recalled"])
            c2.metric("Memories Formed", result["memories_formed"])
            c3.metric("Processing Time", f"{result['processing_time_ms']} ms")
            if result["newly_created_tables"]:
                st.success(f"🆕 New tables created: {', '.join(result['newly_created_tables'])}")
            pdelta = result.get("personality_delta", {})
            if pdelta:
                delta_lines = []
                for trait, val in pdelta.items():
                    if val != 0:
                        arrow = "▲" if val > 0 else "▼"
                        delta_lines.append(f"{trait}: {arrow}{abs(val):.4f}")
                if delta_lines:
                    st.markdown("**Personality Δ:** " + " | ".join(delta_lines))
            st.markdown(f"**Emotional Tone:** `{result['emotional_tone']}`")
            st.markdown(f"**Knowledge Type:** `{result['knowledge_type']}`")
            st.markdown(f"**Cognitive Stage:** `{result['cognitive_stage']}`")


# ══════════════════════════════════════════════════════════════════════════════ #
#  PAGE 3 — SCHEMA EVOLUTION                                                    #
# ══════════════════════════════════════════════════════════════════════════════ #
elif page == "🔬 Schema Evolution":
    st.title("🔬 Schema Evolution Timeline")

    from schema_engine import TABLE_THRESHOLDS, TABLE_DESCRIPTIONS

    SYSTEM_TABLES = {"self_model": "Core identity and personality values.", "interaction_log": "Full log of every interaction."}
    SELF_CREATED = list(TABLE_THRESHOLDS.keys())

    timeline = engine.schema.get_evolution_timeline()
    timeline_map = {t["table"]: t for t in timeline}

    st.markdown("### 🧬 System Tables (always present)")
    for tname, desc in SYSTEM_TABLES.items():
        col1, col2, col3 = st.columns([2, 1, 4])
        col1.markdown(f"**{tname}**")
        col2.markdown("✅ Created")
        col3.markdown(desc)

    st.markdown("### ✨ Self-Created Tables")
    for tname in SELF_CREATED:
        threshold = TABLE_THRESHOLDS[tname]
        desc = TABLE_DESCRIPTIONS.get(tname, "")
        col1, col2, col3, col4 = st.columns([2, 1, 1, 4])
        col1.markdown(f"**{tname}**")
        if engine.birth.table_exists(tname):
            col2.markdown("✅ Created")
            ev = timeline_map.get(tname)
            if ev:
                col3.markdown(f"Interaction #{ev['created_at_interaction']}")
            else:
                col3.markdown("—")
            col4.markdown(desc)
        else:
            col2.markdown(f"⏳ Pending")
            col3.markdown(f"at interaction {threshold}")
            col4.markdown(f"<span style='color:gray'>{desc}</span>", unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("### 📊 Row Counts per Table")
    all_tables = engine.birth.get_all_tables()
    if all_tables:
        table_data = {"Table": all_tables, "Rows": [engine.birth.get_table_row_count(t) for t in all_tables]}
        fig = px.bar(table_data, x="Table", y="Rows", color="Rows",
                     color_continuous_scale="Viridis", title="Rows per Table")
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("### 🔍 Live Schema Inspector")
    existing_tables = engine.birth.get_all_tables()
    if existing_tables:
        selected_table = st.selectbox("Select table", existing_tables)
        if selected_table:
            schema = engine.birth.get_table_schema(selected_table)
            st.markdown(f"**Columns in `{selected_table}`:**")
            st.dataframe(pd.DataFrame(schema), use_container_width=True, hide_index=True)
            try:
                cursor = engine.birth.conn.execute(f"SELECT * FROM {selected_table} ORDER BY rowid DESC LIMIT 10")
                rows = [dict(r) for r in cursor.fetchall()]
                if rows:
                    st.markdown("**Last 10 rows:**")
                    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
                else:
                    st.info("Table is empty.")
            except Exception as e:
                st.error(f"Error reading table: {e}")
    else:
        st.info("No tables yet.")


# ══════════════════════════════════════════════════════════════════════════════ #
#  PAGE 4 — PERSONALITY                                                         #
# ══════════════════════════════════════════════════════════════════════════════ #
elif page == "🧠 Personality":
    st.title("🧠 Cognitive Personality Engine")

    traits = engine.personality.get_current_traits()

    # Radar Chart
    fig = go.Figure(data=go.Scatterpolar(
        r=list(traits.values()),
        theta=[t.title() for t in traits.keys()],
        fill='toself',
        line_color='#7c3aed',
        fillcolor='rgba(124, 58, 237, 0.2)',
    ))
    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, 1])),
        showlegend=False,
        title="Personality Radar",
    )
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Trait Breakdown")
    from personality_engine import TRAIT_DESCRIPTIONS
    for trait, value in traits.items():
        col1, col2, col3 = st.columns([2, 5, 1])
        col1.write(f"**{trait.title()}**")
        col2.progress(float(value))
        col3.write(f"{value:.0%}")

    st.markdown("---")
    st.markdown("### 📝 Personality Narrative")
    st.info(engine.personality.get_personality_summary())

    st.markdown("### 🧠 Cognitive Stage")
    stage_order = ["newborn", "infant", "child", "adolescent", "mature"]
    stage_labels = {
        "newborn": "0–10 interactions",
        "infant": "11–25 interactions",
        "child": "26–60 interactions",
        "adolescent": "61–150 interactions",
        "mature": "151+ interactions",
    }
    current_stage = model.get("cognitive_stage", "newborn")
    for i, s in enumerate(stage_order):
        marker = "▶" if s == current_stage else "·"
        color = "green" if s == current_stage else "gray"
        st.markdown(
            f"<span style='color:{color}'>{marker} **{s.title()}** — {stage_labels[s]}</span>",
            unsafe_allow_html=True
        )

    if engine.birth.table_exists("personality_traits"):
        st.markdown("---")
        st.markdown("### 📈 Trait Evolution Over Time")
        try:
            cursor = engine.birth.conn.execute(
                "SELECT trait_name, current_value, updated_at FROM personality_traits ORDER BY id ASC"
            )
            rows = [dict(r) for r in cursor.fetchall()]
            if rows:
                df = pd.DataFrame(rows)
                fig2 = px.line(df, x="updated_at", y="current_value", color="trait_name",
                               title="Trait Values Over Time", labels={"current_value": "Value", "updated_at": "Time"})
                st.plotly_chart(fig2, use_container_width=True)
        except Exception as e:
            st.warning(f"Could not load trait history: {e}")


# ══════════════════════════════════════════════════════════════════════════════ #
#  PAGE 5 — SELF AWARENESS                                                      #
# ══════════════════════════════════════════════════════════════════════════════ #
elif page == "👁 Self-Awareness":
    st.title("👁 Self-Awareness Module")

    if st.button("🔍 Who are you?", type="primary"):
        with st.spinner("Generating self-awareness report..."):
            report = engine.get_self_awareness_report()
        sm = report["self_model"]
        st.markdown("### Identity")
        ic1, ic2, ic3 = st.columns(3)
        ic1.metric("Name", sm.get("name", "PrimordialDB"))
        ic2.metric("Total Interactions", sm.get("total_interactions", 0))
        ic3.metric("Cognitive Stage", sm.get("cognitive_stage", "newborn").title())
        st.markdown(f"**Born:** {sm.get('birth_timestamp', 'unknown')}")
        st.markdown(f"**Dominant Traits:** {', '.join(f'{t} ({v:.0%})' for t, v in report['dominant_traits'])}")
        st.info(report["personality_summary"])

    st.markdown("---")
    st.markdown("### 🧠 Identity Panel")
    sm = model
    col_a, col_b = st.columns(2)
    col_a.markdown(f"**Name:** {sm.get('name', 'PrimordialDB')}")
    col_a.markdown(f"**Birth:** {sm.get('birth_timestamp', '—')}")
    col_a.markdown(f"**Interactions:** {sm.get('total_interactions', 0)}")
    col_a.markdown(f"**Stage:** {sm.get('cognitive_stage', 'newborn').title()}")
    new_desc = col_b.text_area("Self Description", value=sm.get("self_description", ""), height=120, key="self_desc_edit")
    if col_b.button("Save Description"):
        engine.birth.conn.execute("UPDATE self_model SET self_description = ?", (new_desc,))
        engine.birth.conn.commit()
        st.success("Description saved.")
        st.rerun()

    st.markdown("---")
    st.markdown("### 🔍 Memory Browser")
    search_query = st.text_input("Search memories", placeholder="e.g. warfarin, metformin, aspirin...")
    if search_query:
        results = engine.search_knowledge(search_query)
        if results:
            for r in results:
                with st.expander(f"📖 {r.get('topic', r.get('content', '')[:60])}"):
                    st.markdown(f"**Content:** {r.get('content', '')[:500]}")
                    st.markdown(f"**Type:** `{r.get('knowledge_type', 'general')}` | **Importance:** `{r.get('importance', 0):.2f}`")
                    retention = r.get("retention", 1.0)
                    access = r.get("access_count", 0)
                    st.markdown(f"**Access Count:** {access}")
                    st.progress(float(retention), text=f"Retention: {retention:.0%}")
        else:
            st.info("No memories found for that query.")

    st.markdown("---")
    st.markdown("### ⚠️ Critical Warnings Panel")
    if engine.birth.table_exists("knowledge"):
        try:
            cursor = engine.birth.conn.execute(
                "SELECT * FROM knowledge WHERE importance = 1.0 ORDER BY id DESC"
            )
            critical = [dict(r) for r in cursor.fetchall()]
            if critical:
                with st.container():
                    st.markdown(
                        "<div style='border: 2px solid red; padding: 12px; border-radius: 8px;'>",
                        unsafe_allow_html=True
                    )
                    for warn in critical:
                        st.error(f"🚨 **{warn.get('topic', 'N/A')}** — {warn.get('content', '')[:300]}")
                    st.markdown("</div>", unsafe_allow_html=True)
            else:
                st.info("No critical warnings stored yet.")
        except Exception as e:
            st.warning(f"Error loading critical warnings: {e}")
    else:
        st.info("Knowledge table not created yet. Start interacting to build memory.")

    st.markdown("---")
    st.markdown("### 📊 Knowledge Stats")
    if engine.birth.table_exists("knowledge"):
        try:
            cursor = engine.birth.conn.execute(
                "SELECT knowledge_type, COUNT(*) as cnt FROM knowledge GROUP BY knowledge_type"
            )
            breakdown = [dict(r) for r in cursor.fetchall()]
            if breakdown:
                df_pie = pd.DataFrame(breakdown)
                fig_pie = px.pie(df_pie, names="knowledge_type", values="cnt",
                                 title="Knowledge by Type", color_discrete_sequence=px.colors.sequential.Viridis)
                st.plotly_chart(fig_pie, use_container_width=True)
            else:
                st.info("No knowledge entries yet.")
        except Exception as e:
            st.warning(f"Error loading knowledge stats: {e}")
    else:
        st.info("Knowledge table not yet created.")
