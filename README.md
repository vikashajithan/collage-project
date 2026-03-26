# 🧬 PrimordialDB

A self-evolving intelligent database for a healthcare drug & treatment knowledge base.
It starts completely empty and learns everything from real user interactions — creating its own database tables, developing a cognitive personality, and applying the Ebbinghaus forgetting curve to memory retention.

---

## 🚀 Getting Started (Step by Step)

### Step 1 — Clone the Repository

```bash
git clone https://github.com/vikashajithan/collage-project.git
cd collage-project
```

---

### Step 2 — Make sure Python is installed

You need **Python 3.10 or higher**.

Check your version:
```bash
python --version
```

---

### Step 3 — Get a Free Groq API Key

1. Go to [https://console.groq.com](https://console.groq.com)
2. Sign up for a free account
3. Navigate to **API Keys** → click **Create API Key**
4. Copy the key (starts with `gsk_...`)

---

### Step 4 — Create the `.env` file

In the project folder, create a file named `.env` and add your API key:

```
GROQ_API_KEY=your_groq_api_key_here
```

> ⚠️ Replace `your_groq_api_key_here` with the key you copied from Groq.

---

### Step 5 — Install Dependencies

```bash
pip install -r requirements.txt
```

> This installs Streamlit, ChromaDB, Groq, sentence-transformers, and all other required packages.
> The first run will also download the `all-MiniLM-L6-v2` embedding model (~80MB). This is normal.

---

### Step 6 — Run the App

```bash
streamlit run app.py
```

Then open your browser and go to:

```
http://localhost:8501
```

---

## 🖥️ Application Pages

| Page | Description |
|------|-------------|
| 🧬 Birth Chamber | View the database from birth — empty at first, evolving over time |
| 💬 Interact | Ask drug/treatment queries and watch the AI learn |
| 🔬 Schema Evolution | See tables auto-created as interactions increase |
| 🧠 Personality | Radar chart of the 8 cognitive traits evolving in real time |
| 👁 Self-Awareness | Memory browser, critical warnings, and identity report |

---

## 🧪 Run Tests

To verify everything is working before launching the app:

```bash
python test_day1.py
```

Expected output:
```
Testing imports... ✅
Testing PrimordialBirth... ✅
Testing SchemaEngine... ✅
Testing PersonalityEngine... ✅
Testing CoreEngine... ✅

=======================================================
✅ All Day 1 tests passed. PrimordialDB is alive.
=======================================================
```

---

## 📁 Project Structure

```
collage-project/
├── .env                  ← Your Groq API key (create this yourself)
├── requirements.txt      ← All dependencies
├── birth_engine.py       ← SQLite + ChromaDB foundation
├── schema_engine.py      ← Autonomous table creation engine
├── personality_engine.py ← 8-trait cognitive personality system
├── core_engine.py        ← 10-step AI processing pipeline
├── app.py                ← 5-page Streamlit web UI
└── test_day1.py          ← Test suite
```

---

## ⚙️ Tech Stack

- **Python** — Core language
- **SQLite** — Self-evolving relational database
- **ChromaDB** — Vector semantic search
- **Groq (LLaMA 3.1 8B)** — LLM for responses
- **Sentence Transformers** — Text embeddings (offline)
- **Streamlit** — Web UI
- **APScheduler** — Background memory decay
- **Plotly** — Personality radar charts

---

## ❗ Troubleshooting

| Problem | Fix |
|--------|-----|
| `GROQ_API_KEY` error | Make sure `.env` file exists with your key |
| App won't start | Run `pip install -r requirements.txt` again |
| Slow first load | Normal — embedding model downloads on first run |
| Port 8501 in use | Run `streamlit run app.py --server.port 8502` |

---

## 📄 License

This project is for educational purposes.
