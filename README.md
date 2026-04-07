# APEX — Automotive Intelligence AI

An end-to-end AI-powered car knowledge chatbot built from scratch.
APEX can answer anything about the world of cars — from how a clutch
works to the exact technical regulations of the 2026 Formula 1 season.

## What It Does

- Answers questions about cars, engines, drivetrains, and automotive technology
- Covers F1 and motorsport regulations using official FIA PDF documents
- Pulls live news from motorsport and automotive RSS feeds automatically
- Routes queries intelligently between knowledge base and live web search
- Streams responses token by token for a fluid chat experience

## Tech Stack

| Layer | Technology |
|---|---|
| LLM | LLaMA 3.1 8B via Ollama (fully local) |
| Backend | FastAPI + Python |
| Vector Database | ChromaDB |
| Embeddings | sentence-transformers (all-MiniLM-L6-v2) |
| RAG Pipeline | Custom built — no LangChain |
| Web Search | DuckDuckGo Search API |
| PDF Parsing | PyMuPDF |
| News Scraping | feedparser + BeautifulSoup |
| Frontend | Vanilla HTML/CSS/JS |

## Architecture

User Query
↓
Query Router (classifies intent)
↓              ↓
RAG Retrieval    Web Search
(ChromaDB)       (live results)
↓              ↓
Context Assembly
↓
LLaMA 3.1 8B (Ollama)
↓
Streamed Response

## Knowledge Base

- **General car knowledge** — hand-written expert documents
- **Wikipedia corpus** — automated scraping pipeline
- **FIA Regulations** — 2026 F1 Technical + Sporting Regulations (PDF ingestion)
- **Live news** — auto-updating RSS pipeline (F1, WEC, car news, EV news)

## Setup

### Prerequisites
- Python 3.10+
- [Ollama](https://ollama.com) installed
- 8GB+ RAM recommended

### Installation
```bash
# Clone the repo
git clone https://github.com/YOUR_USERNAME/apex-ai.git
cd apex-ai

# Install dependencies
pip install -r requirements.txt

# Pull the LLM
ollama pull llama3.1:8b

# Set up environment
cp .env.example .env

# Embed the knowledge base
cd backend
python3 embedder.py

# Start the server
python3 main.py
```

Then open `http://localhost:8000/app`

## Project Structure

apex/
├── backend/
│   ├── main.py          # FastAPI server
│   ├── chat.py          # LLM + streaming logic
│   ├── retriever.py     # RAG retrieval engine
│   ├── embedder.py      # Embedding pipeline
│   ├── router.py        # Query classification
│   ├── web_search.py    # Live web search
│   └── scrapers/
│       ├── wikipedia_scraper.py
│       ├── pdf_scraper.py
│       └── news_scraper.py
├── knowledge/
│   └── phase1_general/  # Hand-written knowledge docs
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── app.js
└── requirements.txt

## Roadmap

- [x] General car knowledge base
- [x] RAG pipeline with ChromaDB
- [x] Wikipedia scraper
- [x] PDF ingestion (FIA regulations)
- [x] Live news pipeline
- [x] Query routing
- [x] Web search integration
- [x] Streaming responses
- [ ] Source citations in answers
- [ ] WEC + WRC regulations
- [ ] Car history knowledge base
- [ ] Fine-tuning pipeline# Apex-AI
