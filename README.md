# ExplainIt AI

**ExplainIt AI – An Intelligent Conversational Explanation and Learning Assistant (with AI PDF Upload, Summarization & Grounded Document Q&A).**

> *"Understand Anything. Learn Everything. In Simple Words."*

ExplainIt AI is a full-stack conversational AI web application built with **React + TypeScript + Tailwind CSS**, **FastAPI + SQLAlchemy + SQLite**, and the official **`google-genai` Python SDK (`Interactions API`)**. It helps learners understand complex topics and study PDF documents using six explanation modes, structured PDF summaries, multilingual output, and grounded page-cited Q&A.

---

## Key Features

- **Real-Time Streaming AI Chat**: Powered by `google-genai` (`client.interactions.create(..., stream=True)`) with configurable `GEMINI_MODEL` (`gemini-3.5-flash-lite` default).
- **Six Working Explanation Modes**:
  1. **Simple Mode** – Easy language, short sentences, familiar words, simple examples.
  2. **Detailed Mode** – Definitions, background, core mechanics, technical details, and applications.
  3. **Examples Mode** – Practical real-world scenarios and concrete examples.
  4. **Analogy Mode** – Comparisons with familiar everyday situations.
  5. **Step-by-Step Mode** – Numbered sequential walkthroughs.
  6. **Summary Mode** – Main idea, key points, important information, and final takeaway.
- **AI PDF Upload, Summarization & Document Q&A**:
  - **Upload & Validation**: Drag-and-drop or file picker upload (`.pdf` extension, `%PDF-` signature check, configurable 20 MB limit, safe UUID filenames, scanned-PDF OCR detection).
  - **Page & Chapter Extraction**: Pure-Python `pypdf` extraction preserving page numbers, PDF bookmarks, and detected section headings with overlapping chunking for large PDFs.
  - **Six PDF Study Outputs**:
    - Simple Summary
    - Detailed Summary
    - Key Points
    - Chapter-wise Summary
    - Important Questions & Answers
    - Important Terms Glossary
  - **Multilingual PDF Summaries & Q&A**: Supported in **English, Kannada, Hindi, Tamil, and Telugu**.
  - **Ask This PDF**: Grounded retrieval across page-tagged document chunks (including explicit page and chapter queries) with page citations, Copy Summary, and Download `.md`.
- **Advanced AI Capabilities & Memory**:
  - Text Summarizer, Text Simplifier, Key Points Extractor, Example Generator, 3 clickable Follow-up Questions, Response Actions (Copy, Regenerate, Explain further, Another example, Helpful/Not helpful feedback), Voice Input, and SQLite persistence across sessions.

---

## Project Structure

```text
ExplainIt-AI/
├── backend/
│   ├── app/
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   └── chat.py
│   │   ├── routes/
│   │   │   ├── __init__.py
│   │   │   ├── chat.py
│   │   │   └── documents.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── conversation_service.py
│   │   │   ├── gemini_service.py
│   │   │   ├── pdf_service.py
│   │   │   └── prompts.py
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── main.py
│   │   └── schemas.py
│   ├── tests/
│   │   ├── test_api.py
│   │   └── test_pdf.py
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── ChatInput.tsx
│   │   │   ├── ChatWindow.tsx
│   │   │   ├── ConversationList.tsx
│   │   │   ├── FeedbackButtons.tsx
│   │   │   ├── LanguageSelector.tsx
│   │   │   ├── LoadingIndicator.tsx
│   │   │   ├── MessageBubble.tsx
│   │   │   ├── ModeSelector.tsx
│   │   │   ├── PdfAttachmentBar.tsx
│   │   │   ├── PdfSummaryPanel.tsx
│   │   │   ├── ResponseActions.tsx
│   │   │   ├── SettingsPanel.tsx
│   │   │   ├── Sidebar.tsx
│   │   │   ├── SuggestedPrompts.tsx
│   │   │   ├── ThemeToggle.tsx
│   │   │   ├── ToastContainer.tsx
│   │   │   └── WelcomeScreen.tsx
│   │   ├── hooks/
│   │   │   ├── useSpeechRecognition.ts
│   │   │   └── useTheme.ts
│   │   ├── pages/
│   │   │   └── ChatPage.tsx
│   │   ├── services/
│   │   │   └── api.ts
│   │   ├── types/
│   │   │   └── chat.ts
│   │   └── utils/
│   │       └── constants.ts
│   ├── package.json
│   └── vite.config.ts
├── .gitignore
└── README.md
```

---

## Setup & Installation

### 1. Environment Variables (`backend/.env`)

Copy `backend/.env.example` to `backend/.env` and set your API key and model:

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
DATABASE_URL=sqlite:///./explainit.db
MAX_PDF_BYTES=20971520
```

> **Security Note:** Never commit `backend/.env` or expose API credentials in the frontend.

### 2. Backend Setup

```powershell
cd C:\Users\ADMIN\Downloads\ExplainIt-AI\backend
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Frontend Setup

```powershell
cd C:\Users\ADMIN\Downloads\ExplainIt-AI\frontend
npm.cmd install
```

---

## Running the Application

### Start the FastAPI Backend

```powershell
cd C:\Users\ADMIN\Downloads\ExplainIt-AI\backend
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- API Docs (Swagger UI): `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/health`

### Start the React Frontend

```powershell
cd C:\Users\ADMIN\Downloads\ExplainIt-AI\frontend
npm.cmd run dev
```

- Web App URL: `http://127.0.0.1:5173/` (Vite proxies `/api/*` requests to `http://127.0.0.1:8000`).

---

## Database Schema (SQLite)

1. **`conversations`**: `id`, `title`, `created_at`, `updated_at`
2. **`messages`**: `id`, `conversation_id` (FK -> `conversations.id` ON DELETE CASCADE), `role`, `content`, `mode`, `language`, `follow_ups`, `created_at`
3. **`feedback`**: `id`, `message_id` (FK -> `messages.id` ON DELETE CASCADE), `rating`, `comment`, `created_at`
4. **`documents`**: `id`, `conversation_id` (FK -> `conversations.id` ON DELETE CASCADE), `original_filename`, `stored_filename`, `file_size`, `page_count`, `status`, `is_scanned`, `error_message`, `extracted_text`, `chapters_json`, `summaries_json`, `created_at`
5. **`document_chunks`**: `id`, `document_id` (FK -> `documents.id` ON DELETE CASCADE), `chunk_index`, `page_start`, `page_end`, `section_title`, `content`, `token_estimate`

---

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Service, SQLite DB, and Gemini configuration status |
| `POST` | `/api/chat` | Send a question or utility action (non-streaming) |
| `POST` | `/api/chat/stream` | Stream a chat response via SSE |
| `POST` | `/api/conversations` | Create a new conversation |
| `GET` | `/api/conversations` | List conversations (supports `?q=` search) |
| `GET` | `/api/conversations/{id}/messages` | Get conversation metadata and message history |
| `GET` | `/api/conversations/{id}/documents` | List PDFs attached to a conversation |
| `DELETE` | `/api/conversations/{id}` | Delete conversation, messages, PDFs, and disk files |
| `POST` | `/api/feedback` | Submit `helpful` or `not_helpful` feedback |
| `POST` | `/api/documents/upload` | Upload & extract a PDF (`multipart/form-data`) |
| `POST` | `/api/documents/{id}/summarize` | Generate & cache Simple/Detailed/Key Points/Chapter-wise/Q&A/Terms summary |
| `POST` | `/api/documents/{id}/ask` | Answer grounded questions about the uploaded PDF with page citations |
| `GET` | `/api/documents/{id}` | Get PDF metadata, detected chapters, and cached summaries |
| `DELETE` | `/api/documents/{id}` | Remove a PDF from database and disk |

---

## Running Tests

```powershell
cd C:\Users\ADMIN\Downloads\ExplainIt-AI\backend
$env:PYTHONPATH="."
.\venv\Scripts\python.exe -m pytest tests -v
```
