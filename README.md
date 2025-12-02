# Smart Study Mentor Agent

An intelligent multi-agent learning platform that transforms study materials into personalized learning experiences.

## Features

### Multi-Agent System
The platform uses 5 specialized AI agents working together:

1. **PDF Parser Agent** - Extracts and cleans text from PDF documents
2. **Concept Extractor Agent** - Summarizes chapters and identifies key concepts
3. **Quiz Generator Agent** - Creates multiple quiz types (MCQs, fill-blanks, short answers, analytical)
4. **Study Planner Agent** - Builds personalized study schedules with spaced repetition
5. **Progress Evaluator Agent** - Tracks improvement and adjusts difficulty

### Key Capabilities

- **PDF Processing**: Upload study materials and extract structured content
- **Concept Extraction**: AI-powered chapter summaries and key concept identification
- **Multi-type Quizzes**: 
  - Multiple Choice Questions (MCQs)
  - Fill-in-the-blank questions
  - Short answer questions
  - Analytical/scenario questions
- **Spaced Repetition**: Smart scheduling based on forgetting curve theory
- **Progress Tracking**: Visual dashboard with performance analytics
- **Flashcard System**: Active recall practice with intelligent ordering
- **Personalized Plans**: Adaptive difficulty based on performance

## Architecture

```
┌─────────────────┐     ┌────────────────────┐     ┌───────────────────┐
│   PDF Upload    │────>│  PDF Parser Agent  │────>│ Concept Extractor │
└─────────────────┘     └────────────────────┘     └───────────────────┘
                                                            │
                        ┌────────────────────┐              │
                        │   Knowledge Base   │<─────────────┘
                        │  (Concepts, Topics)│
                        └────────────────────┘
                                 │
                                 ▼
┌─────────────────┐     ┌────────────────────┐     ┌───────────────────┐
│  Quiz Generator │<────│   Quiz Bank       │────>│  Answer Evaluator │
│  (Parallel)     │     │  (All Types)      │     │                   │
└─────────────────┘     └────────────────────┘     └───────────────────┘
                                                            │
                                                            ▼
┌─────────────────┐     ┌────────────────────┐     ┌───────────────────┐
│  Study Planner  │<────│  Memory Bank       │<────│ Progress Evaluator│
│  (Loop Agent)   │     │  (Long-term Store) │     │                   │
└─────────────────┘     └────────────────────┘     └───────────────────┘
```

## Project Structure

```
smart-study-mentor/
├── app.py                    # Main Streamlit application
├── agents/                   # Multi-agent system
│   ├── __init__.py
│   ├── base_agent.py         # Base classes (Sequential, Parallel, Loop)
│   ├── pdf_parser_agent.py   # PDF text extraction
│   ├── concept_extractor_agent.py  # AI concept extraction
│   ├── quiz_generator_agent.py     # Multi-type quiz generation
│   ├── study_planner_agent.py      # Spaced repetition planning
│   └── progress_evaluator_agent.py # Performance tracking
├── utils/                    # Utility tools
│   ├── __init__.py
│   ├── pdf_tools.py          # PDF processing utilities
│   └── quiz_tools.py         # Quiz evaluation & flashcards
├── memory/                   # Session & memory management
│   ├── __init__.py
│   ├── session_service.py    # In-memory session management
│   └── memory_bank.py        # Long-term progress storage
├── .streamlit/
│   └── config.toml           # Streamlit configuration
├── requirements.txt          # Python dependencies
└── README.md                 # This file
```

## Installation

### Prerequisites
- Python 3.11+
- Gemini API Key (for AI features)

### Setup

1. Clone or extract the project:
```bash
unzip smart_study_mentor.zip
cd smart_study_mentor
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Set up environment variable:
```bash
export GEMINI_API_KEY="your-api-key-here"
```

4. Run the application:
```bash
streamlit run app.py --server.port 5000
```

## Usage

### 1. Upload Study Material
- Navigate to "Upload & Learn"
- Upload a PDF document
- Click "Process Document" to extract concepts

### 2. Review Concepts
- View chapter summary and key concepts
- Explore topic map and formulas
- Generate quizzes from the content

### 3. Take Quizzes
- Answer multiple types of questions
- Submit to get instant feedback
- Track your performance

### 4. Study Planning
- Create personalized study schedules
- Follow spaced repetition recommendations
- Mark topics as reviewed

### 5. Track Progress
- View performance dashboard
- Identify weak and strong areas
- Get AI-powered recommendations

## Agent Concepts Implemented

| Concept | Implementation |
|---------|---------------|
| Multi-agent System | 5 specialized agents working together |
| Sequential Agents | Concept Extractor processes in sequence |
| Parallel Agents | Quiz Generator creates all types simultaneously |
| Loop Agents | Study Planner iteratively refines plans |
| Custom Tools | PDF extraction, quiz evaluation, flashcards |
| Sessions | InMemorySessionService for current session |
| Memory | MemoryBank for long-term progress storage |
| Context Engineering | Chunking, summarization, concept compaction |
| Observability | Logging, agent traces, execution steps |

## Tech Stack

- **Frontend**: Streamlit
- **AI**: Google Gemini (gemini-2.5-flash)
- **PDF Processing**: PyPDF2
- **Visualization**: Plotly
- **Data Handling**: Pandas
- **Language**: Python 3.11+

## API Reference

### Agents

```python
from agents import PDFParserAgent, ConceptExtractorAgent, QuizGeneratorAgent

# Parse PDF
parser = PDFParserAgent()
result = parser.run({"pdf_file": uploaded_file})

# Extract concepts
extractor = ConceptExtractorAgent()
concepts = extractor.run({
    "cleaned_text": result["cleaned_text"],
    "sections": result["sections"],
    "formulas": result["formulas"]
})

# Generate quiz
quiz_gen = QuizGeneratorAgent()
quiz = quiz_gen.run({
    "cleaned_text": result["cleaned_text"],
    "key_concepts": concepts["key_concepts"]
})
```

### Memory Bank

```python
from memory import MemoryBank

bank = MemoryBank()

# Record quiz result
bank.record_quiz_result("student_id", {
    "topic": "Digital Electronics",
    "score": 0.8,
    "type": "mcq"
})

# Get performance
performance = bank.get_student_performance("student_id")

# Get recommendations
recommendations = bank.get_study_recommendations("student_id")
```

## License

MIT License - Feel free to use and modify for your learning projects.

## Contributing

Contributions are welcome! Please feel free to submit issues and pull requests.
