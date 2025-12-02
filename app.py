"""
Smart Study Mentor Agent - Main Streamlit Application
A multi-agent learning platform for intelligent study assistance.
"""

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
from datetime import datetime, timedelta
import json
import os

from agents import (
    PDFParserAgent,
    ConceptExtractorAgent,
    QuizGeneratorAgent,
    StudyPlannerAgent,
    ProgressEvaluatorAgent
)
from utils import PDFTool, QuizEvaluator, FlashcardGenerator
from memory import InMemorySessionService, MemoryBank

st.set_page_config(
    page_title="Smart Study Mentor",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1E88E5;
        text-align: center;
        margin-bottom: 1rem;
    }
    .sub-header {
        font-size: 1.2rem;
        color: #666;
        text-align: center;
        margin-bottom: 2rem;
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1rem;
        border-radius: 10px;
        color: white;
        text-align: center;
    }
    .concept-card {
        background: #f8f9fa;
        padding: 1rem;
        border-radius: 8px;
        margin: 0.5rem 0;
        border-left: 4px solid #1E88E5;
    }
    .quiz-card {
        background: #fff;
        padding: 1.5rem;
        border-radius: 10px;
        box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        margin: 1rem 0;
    }
    .success-msg {
        background: #d4edda;
        color: #155724;
        padding: 1rem;
        border-radius: 8px;
        margin: 0.5rem 0;
    }
    .error-msg {
        background: #f8d7da;
        color: #721c24;
        padding: 1rem;
        border-radius: 8px;
        margin: 0.5rem 0;
    }
    .stProgress > div > div > div > div {
        background: linear-gradient(90deg, #667eea, #764ba2);
    }
</style>
""", unsafe_allow_html=True)

@st.cache_resource
def get_session_service():
    return InMemorySessionService()

@st.cache_resource
def get_memory_bank():
    return MemoryBank()

@st.cache_resource
def get_agents():
    return {
        "pdf_parser": PDFParserAgent(),
        "concept_extractor": ConceptExtractorAgent(),
        "quiz_generator": QuizGeneratorAgent(),
        "study_planner": StudyPlannerAgent(),
        "progress_evaluator": ProgressEvaluatorAgent()
    }

session_service = get_session_service()
memory_bank = get_memory_bank()
agents = get_agents()

if "session" not in st.session_state:
    st.session_state.session = session_service.create_session()
if "processed_docs" not in st.session_state:
    st.session_state.processed_docs = {}
if "current_quiz" not in st.session_state:
    st.session_state.current_quiz = None
if "quiz_answers" not in st.session_state:
    st.session_state.quiz_answers = {}
if "quiz_submitted" not in st.session_state:
    st.session_state.quiz_submitted = False
if "study_plan" not in st.session_state:
    st.session_state.study_plan = None

def check_api_key():
    """Check if Gemini API key is available"""
    return bool(os.environ.get("GEMINI_API_KEY"))

def process_pdf(uploaded_file):
    """Process uploaded PDF through the agent pipeline"""
    with st.spinner("Parsing PDF..."):
        pdf_result = agents["pdf_parser"].run({"pdf_file": uploaded_file})
        
        if pdf_result.get("status") != "success":
            st.error("Failed to parse PDF")
            return None
    
    with st.spinner("Extracting concepts..."):
        concept_result = agents["concept_extractor"].run({
            "cleaned_text": pdf_result.get("cleaned_text", ""),
            "sections": pdf_result.get("sections", []),
            "formulas": pdf_result.get("formulas", [])
        })
    
    doc_id = uploaded_file.name
    doc_data = {
        "pdf_data": pdf_result,
        "concepts": concept_result,
        "processed_at": datetime.now().isoformat()
    }
    
    st.session_state.processed_docs[doc_id] = doc_data
    memory_bank.store_document(doc_id, doc_data)
    
    if concept_result.get("key_concepts"):
        memory_bank.store_concepts(doc_id, concept_result["key_concepts"])
    
    return doc_data

def generate_quiz(doc_data, quiz_types=None):
    """Generate quiz from processed document"""
    with st.spinner("Generating quiz questions..."):
        quiz_result = agents["quiz_generator"].run({
            "cleaned_text": doc_data["pdf_data"].get("cleaned_text", ""),
            "key_concepts": doc_data["concepts"].get("key_concepts", [])
        })
        
        return quiz_result

def evaluate_quiz_answers(quiz, answers):
    """Evaluate submitted quiz answers"""
    evaluator = QuizEvaluator()
    results = []
    
    all_questions = []
    quiz_bank = quiz.get("quiz_bank", {})
    for q_type in ["mcqs", "fill_blanks", "short_answers", "analytical"]:
        all_questions.extend(quiz_bank.get(q_type, []))
    
    for i, question in enumerate(all_questions):
        user_answer = answers.get(f"q_{i}", "")
        result = evaluator.evaluate_answer(question, user_answer)
        result["question"] = question
        result["question_index"] = i
        results.append(result)
        
        memory_bank.record_quiz_result(
            st.session_state.session.user_id,
            {
                "topic": question.get("concept", "General"),
                "score": result["score"],
                "type": question.get("type", "unknown"),
                "is_correct": result["is_correct"]
            }
        )
    
    return results

def render_sidebar():
    """Render sidebar navigation and status"""
    with st.sidebar:
        st.markdown("### Smart Study Mentor")
        st.markdown("---")
        
        api_status = check_api_key()
        if api_status:
            st.success("AI Connected")
        else:
            st.warning("Add GEMINI_API_KEY for full features")
        
        st.markdown("### Navigation")
        page = st.radio(
            "Go to",
            ["Upload & Learn", "Take Quiz", "Study Planner", "Progress Dashboard", "Flashcards"],
            label_visibility="collapsed"
        )
        
        st.markdown("---")
        st.markdown("### Session Stats")
        
        stats = st.session_state.session.get_session_stats()
        st.metric("Questions Answered", stats["total_questions"])
        st.metric("Accuracy", f"{stats['accuracy']*100:.1f}%")
        st.metric("Documents", len(st.session_state.processed_docs))
        
        st.markdown("---")
        
        performance = memory_bank.get_student_performance(st.session_state.session.user_id)
        if performance["weak_topics"]:
            st.markdown("### Focus Areas")
            for topic in performance["weak_topics"][:3]:
                st.markdown(f"- {topic}")
        
        return page

def render_upload_page():
    """Render the PDF upload and concept extraction page"""
    st.markdown('<div class="main-header">Upload Study Material</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Upload your PDF and let AI extract key concepts</div>', unsafe_allow_html=True)
    
    col1, col2 = st.columns([1, 1])
    
    with col1:
        st.markdown("### Upload PDF")
        uploaded_file = st.file_uploader(
            "Choose a PDF file",
            type=["pdf"],
            help="Upload your study material in PDF format"
        )
        
        if uploaded_file:
            if st.button("Process Document", type="primary", use_container_width=True):
                doc_data = process_pdf(uploaded_file)
                if doc_data:
                    st.success("Document processed successfully!")
                    st.rerun()
    
    with col2:
        if st.session_state.processed_docs:
            st.markdown("### Processed Documents")
            for doc_name, doc_data in st.session_state.processed_docs.items():
                with st.expander(f"📄 {doc_name}", expanded=True):
                    pdf_data = doc_data.get("pdf_data", {})
                    st.markdown(f"**Pages:** {pdf_data.get('page_count', 'N/A')}")
                    st.markdown(f"**Words:** {pdf_data.get('word_count', 'N/A')}")
    
    if st.session_state.processed_docs:
        st.markdown("---")
        st.markdown("### Extracted Concepts")
        
        selected_doc = st.selectbox(
            "Select document",
            list(st.session_state.processed_docs.keys())
        )
        
        if selected_doc:
            doc_data = st.session_state.processed_docs[selected_doc]
            concepts = doc_data.get("concepts", {})
            
            tabs = st.tabs(["Summary", "Key Concepts", "Bullet Points", "Formulas", "Topic Map"])
            
            with tabs[0]:
                st.markdown("#### Chapter Summary")
                st.markdown(concepts.get("chapter_summary", "No summary available"))
                
                if concepts.get("section_summaries"):
                    st.markdown("#### Section Summaries")
                    for section in concepts["section_summaries"]:
                        with st.expander(f"Section: {section.get('main_topic', 'Unknown')}"):
                            st.markdown(section.get("summary", ""))
                            st.caption(f"Difficulty: {section.get('difficulty', 'N/A')}")
            
            with tabs[1]:
                st.markdown("#### Key Concepts")
                key_concepts = concepts.get("key_concepts", [])
                
                for concept in key_concepts:
                    importance = concept.get("importance", "important")
                    color = {"critical": "#dc3545", "important": "#007bff", "supplementary": "#6c757d"}.get(importance, "#6c757d")
                    
                    st.markdown(f"""
                    <div class="concept-card" style="border-left-color: {color};">
                        <strong>{concept.get('name', 'Concept')}</strong>
                        <span style="color: {color}; font-size: 0.8rem;"> ({importance})</span>
                        <p>{concept.get('definition', '')}</p>
                    </div>
                    """, unsafe_allow_html=True)
            
            with tabs[2]:
                st.markdown("#### Key Points")
                bullet_points = concepts.get("bullet_points", [])
                for point in bullet_points:
                    st.markdown(f"- {point}")
            
            with tabs[3]:
                st.markdown("#### Formulas & Equations")
                formulas = concepts.get("formulas", [])
                if formulas:
                    for formula in formulas:
                        st.code(formula, language=None)
                else:
                    st.info("No formulas detected in this document")
            
            with tabs[4]:
                st.markdown("#### Topic Map")
                topic_map = concepts.get("topic_map", {})
                
                if topic_map:
                    for topic, data in topic_map.items():
                        with st.expander(f"**{topic}** - {data.get('difficulty', 'N/A')}"):
                            st.markdown(data.get("summary", ""))
                            if data.get("concepts"):
                                st.markdown("**Related concepts:**")
                                for c in data["concepts"]:
                                    st.markdown(f"- {c}")
                else:
                    st.info("Topic map will be generated after processing")
            
            st.markdown("---")
            col1, col2 = st.columns(2)
            with col1:
                if st.button("Generate Quiz", type="primary", use_container_width=True):
                    quiz = generate_quiz(doc_data)
                    st.session_state.current_quiz = quiz
                    st.session_state.quiz_answers = {}
                    st.session_state.quiz_submitted = False
                    st.success(f"Generated {quiz.get('total_questions', 0)} questions!")
            
            with col2:
                if st.button("Create Study Plan", use_container_width=True):
                    topics = [c.get("name", "") for c in key_concepts]
                    performance = memory_bank.get_student_performance(st.session_state.session.user_id)
                    
                    plan = agents["study_planner"].run({
                        "topics": topics,
                        "performance_data": performance,
                        "last_reviewed": {},
                        "study_hours_per_day": 2.0
                    })
                    st.session_state.study_plan = plan
                    st.success("Study plan created!")

def render_quiz_page():
    """Render the quiz taking page"""
    st.markdown('<div class="main-header">Take a Quiz</div>', unsafe_allow_html=True)
    
    if not st.session_state.current_quiz:
        st.info("No quiz available. Please process a document first and generate a quiz.")
        
        if st.session_state.processed_docs:
            st.markdown("### Generate Quiz from Document")
            selected_doc = st.selectbox(
                "Select document",
                list(st.session_state.processed_docs.keys())
            )
            
            if st.button("Generate Quiz", type="primary"):
                doc_data = st.session_state.processed_docs[selected_doc]
                quiz = generate_quiz(doc_data)
                st.session_state.current_quiz = quiz
                st.session_state.quiz_answers = {}
                st.session_state.quiz_submitted = False
                st.rerun()
        return
    
    quiz = st.session_state.current_quiz
    quiz_bank = quiz.get("quiz_bank", {})
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("MCQs", len(quiz_bank.get("mcqs", [])))
    with col2:
        st.metric("Fill Blanks", len(quiz_bank.get("fill_blanks", [])))
    with col3:
        st.metric("Short Answer", len(quiz_bank.get("short_answers", [])))
    with col4:
        st.metric("Analytical", len(quiz_bank.get("analytical", [])))
    
    st.markdown("---")
    
    if st.session_state.quiz_submitted:
        render_quiz_results()
        return
    
    question_idx = 0
    
    tabs = st.tabs(["Multiple Choice", "Fill in Blanks", "Short Answer", "Analytical"])
    
    with tabs[0]:
        for i, q in enumerate(quiz_bank.get("mcqs", [])):
            st.markdown(f"""
            <div class="quiz-card">
                <strong>Question {i+1}</strong> 
                <span style="color: #666;">({q.get('difficulty', 'medium')})</span>
            </div>
            """, unsafe_allow_html=True)
            
            st.markdown(q.get("question", ""))
            
            options = q.get("options", [])
            answer_key = f"q_{question_idx}"
            
            st.session_state.quiz_answers[answer_key] = st.radio(
                "Select your answer:",
                options,
                key=f"mcq_{i}",
                index=None,
                label_visibility="collapsed"
            )
            
            if st.session_state.quiz_answers[answer_key]:
                st.session_state.quiz_answers[answer_key] = st.session_state.quiz_answers[answer_key][0]
            
            question_idx += 1
            st.markdown("---")
    
    with tabs[1]:
        for i, q in enumerate(quiz_bank.get("fill_blanks", [])):
            st.markdown(f"""
            <div class="quiz-card">
                <strong>Question {i+1}</strong>
            </div>
            """, unsafe_allow_html=True)
            
            st.markdown(q.get("question", ""))
            if q.get("hint"):
                st.caption(f"Hint: {q.get('hint')}")
            
            answer_key = f"q_{question_idx}"
            st.session_state.quiz_answers[answer_key] = st.text_input(
                "Your answer:",
                key=f"fill_{i}",
                label_visibility="collapsed"
            )
            
            question_idx += 1
            st.markdown("---")
    
    with tabs[2]:
        for i, q in enumerate(quiz_bank.get("short_answers", [])):
            st.markdown(f"""
            <div class="quiz-card">
                <strong>Question {i+1}</strong>
                <span style="color: #666;">({q.get('difficulty', 'medium')})</span>
            </div>
            """, unsafe_allow_html=True)
            
            st.markdown(q.get("question", ""))
            
            answer_key = f"q_{question_idx}"
            st.session_state.quiz_answers[answer_key] = st.text_area(
                "Your answer (2-3 sentences):",
                key=f"short_{i}",
                height=100,
                label_visibility="collapsed"
            )
            
            question_idx += 1
            st.markdown("---")
    
    with tabs[3]:
        for i, q in enumerate(quiz_bank.get("analytical", [])):
            st.markdown(f"""
            <div class="quiz-card">
                <strong>Analytical Question {i+1}</strong>
                <span style="color: #dc3545;">(Advanced)</span>
            </div>
            """, unsafe_allow_html=True)
            
            if q.get("context"):
                st.info(q.get("context"))
            
            st.markdown(q.get("question", ""))
            
            answer_key = f"q_{question_idx}"
            st.session_state.quiz_answers[answer_key] = st.text_area(
                "Your analysis:",
                key=f"analytical_{i}",
                height=150,
                label_visibility="collapsed"
            )
            
            question_idx += 1
            st.markdown("---")
    
    st.markdown("---")
    col1, col2 = st.columns([3, 1])
    with col2:
        if st.button("Submit Quiz", type="primary", use_container_width=True):
            st.session_state.quiz_submitted = True
            st.rerun()

def render_quiz_results():
    """Render quiz results after submission"""
    quiz = st.session_state.current_quiz
    results = evaluate_quiz_answers(quiz, st.session_state.quiz_answers)
    
    total_score = sum(r["score"] for r in results)
    max_score = len(results)
    percentage = (total_score / max_score * 100) if max_score > 0 else 0
    
    st.markdown("## Quiz Results")
    
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Score", f"{total_score:.1f}/{max_score}")
    with col2:
        st.metric("Percentage", f"{percentage:.1f}%")
    with col3:
        correct_count = sum(1 for r in results if r["is_correct"])
        st.metric("Correct Answers", f"{correct_count}/{len(results)}")
    
    if percentage >= 80:
        st.success("Excellent work! You've mastered this material!")
    elif percentage >= 60:
        st.info("Good job! Keep practicing to improve further.")
    else:
        st.warning("Keep studying! Review the concepts and try again.")
    
    st.markdown("---")
    st.markdown("### Detailed Results")
    
    for i, result in enumerate(results):
        question = result.get("question", {})
        is_correct = result["is_correct"]
        
        with st.expander(
            f"{'✅' if is_correct else '❌'} Question {i+1} - {question.get('type', 'Unknown').upper()}"
        ):
            st.markdown(f"**Question:** {question.get('question', '')}")
            st.markdown(f"**Your Answer:** {result.get('user_answer', 'No answer')}")
            st.markdown(f"**Correct Answer:** {result.get('correct_answer', result.get('sample_answer', 'N/A'))}")
            st.markdown(f"**Score:** {result['score']:.2f}")
            st.markdown(f"**Feedback:** {result.get('feedback', '')}")
    
    st.markdown("---")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Try Again", use_container_width=True):
            st.session_state.quiz_answers = {}
            st.session_state.quiz_submitted = False
            st.rerun()
    with col2:
        if st.button("New Quiz", type="primary", use_container_width=True):
            st.session_state.current_quiz = None
            st.session_state.quiz_answers = {}
            st.session_state.quiz_submitted = False
            st.rerun()

def render_study_planner():
    """Render the study planner page"""
    st.markdown('<div class="main-header">Study Planner</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Personalized study schedule with spaced repetition</div>', unsafe_allow_html=True)
    
    if not st.session_state.study_plan:
        st.info("No study plan yet. Process a document and create a study plan.")
        
        col1, col2 = st.columns(2)
        with col1:
            study_hours = st.slider("Study hours per day", 0.5, 8.0, 2.0, 0.5)
        
        if st.session_state.processed_docs:
            if st.button("Create Study Plan", type="primary"):
                all_concepts = memory_bank.get_all_concepts()
                topics = [c.get("name", "") for c in all_concepts]
                performance = memory_bank.get_student_performance(st.session_state.session.user_id)
                
                plan = agents["study_planner"].run({
                    "topics": topics if topics else ["General Review"],
                    "performance_data": performance,
                    "last_reviewed": {},
                    "study_hours_per_day": study_hours
                })
                st.session_state.study_plan = plan
                st.rerun()
        return
    
    plan = st.session_state.study_plan
    
    st.markdown("### Recommendations")
    recommendations = plan.get("recommendations", [])
    for rec in recommendations:
        st.markdown(f"- {rec}")
    
    st.markdown("---")
    st.markdown("### Today's Schedule")
    
    daily_schedule = plan.get("daily_schedule", [])
    
    if daily_schedule:
        for session in daily_schedule:
            col1, col2, col3 = st.columns([2, 1, 3])
            with col1:
                st.markdown(f"**{session.get('topic', 'Topic')}**")
            with col2:
                st.markdown(f"{session.get('duration_minutes', 30)} min")
            with col3:
                st.caption(session.get("activity", "Study"))
    else:
        st.info("No sessions scheduled for today")
    
    st.markdown("---")
    st.markdown("### Weekly Overview")
    
    weekly_plan = plan.get("weekly_plan", {})
    
    if weekly_plan:
        week_data = []
        for date, day_data in weekly_plan.items():
            week_data.append({
                "Date": date,
                "Day": day_data.get("day_name", ""),
                "Topics": day_data.get("topics_count", 0),
                "Minutes": day_data.get("total_minutes", 0)
            })
        
        if week_data:
            df = pd.DataFrame(week_data)
            
            fig = px.bar(
                df,
                x="Day",
                y="Minutes",
                title="Weekly Study Plan",
                color="Minutes",
                color_continuous_scale="Blues"
            )
            st.plotly_chart(fig, use_container_width=True)
    
    st.markdown("---")
    st.markdown("### Topics Due for Review")
    
    scheduled_topics = plan.get("scheduled_topics", [])
    due_today = [t for t in scheduled_topics if t.get("days_until_review", 0) <= 0]
    
    if due_today:
        for topic in due_today[:5]:
            col1, col2, col3 = st.columns([3, 1, 1])
            with col1:
                st.markdown(f"**{topic.get('topic', 'Topic')}**")
            with col2:
                mastery = topic.get("mastery_level", 0)
                st.progress(mastery / 5, text=f"Mastery: {mastery}/5")
            with col3:
                if st.button("Mark Reviewed", key=f"review_{topic.get('topic', '')}"):
                    memory_bank.get_or_create_student(
                        st.session_state.session.user_id
                    ).record_review(topic.get("topic", ""))
                    st.success("Marked as reviewed!")
    else:
        st.success("All topics are up to date! Great job!")
    
    st.markdown("---")
    if st.button("Regenerate Plan", type="primary"):
        st.session_state.study_plan = None
        st.rerun()

def render_progress_dashboard():
    """Render the progress tracking dashboard"""
    st.markdown('<div class="main-header">Progress Dashboard</div>', unsafe_allow_html=True)
    
    performance = memory_bank.get_student_performance(st.session_state.session.user_id)
    student = memory_bank.get_or_create_student(st.session_state.session.user_id)
    
    eval_result = agents["progress_evaluator"].run({
        "quiz_results": student.quiz_history,
        "topic_scores": performance["topic_scores"],
        "current_difficulty": st.session_state.session.current_difficulty
    })
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            "Overall Score",
            f"{performance['average_score']*100:.1f}%",
            delta=None
        )
    with col2:
        st.metric("Topics Studied", len(performance["topic_scores"]))
    with col3:
        st.metric("Quizzes Taken", performance["total_quizzes"])
    with col4:
        streak = memory_bank.get_learning_streak(st.session_state.session.user_id)
        st.metric("Learning Streak", f"{streak} days")
    
    st.markdown("---")
    
    st.markdown("### Progress Report")
    st.info(eval_result.get("progress_report", "Start taking quizzes to see your progress report!"))
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### Performance by Topic")
        
        topic_scores = performance["topic_scores"]
        if topic_scores:
            chart_data = []
            for topic, scores in topic_scores.items():
                avg = sum(scores) / len(scores) if scores else 0
                chart_data.append({
                    "Topic": topic[:20] + "..." if len(topic) > 20 else topic,
                    "Score": avg * 100
                })
            
            if chart_data:
                df = pd.DataFrame(chart_data)
                fig = px.bar(
                    df,
                    x="Topic",
                    y="Score",
                    title="Average Score by Topic",
                    color="Score",
                    color_continuous_scale="RdYlGn"
                )
                fig.update_layout(yaxis_range=[0, 100])
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Take some quizzes to see topic performance")
    
    with col2:
        st.markdown("### Mastery Levels")
        
        mastery_levels = performance.get("mastery_levels", {})
        if mastery_levels:
            mastery_data = [
                {"Topic": topic, "Mastery": level}
                for topic, level in mastery_levels.items()
            ]
            df = pd.DataFrame(mastery_data)
            
            fig = px.bar(
                df,
                y="Topic",
                x="Mastery",
                orientation="h",
                title="Topic Mastery (0-5 scale)",
                color="Mastery",
                color_continuous_scale="Viridis"
            )
            fig.update_layout(xaxis_range=[0, 5])
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Complete quizzes to track mastery levels")
    
    st.markdown("---")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### Weak Areas (Need Focus)")
        weak_topics = eval_result.get("weak_topics", [])
        if weak_topics:
            for topic in weak_topics:
                st.markdown(f"- {topic}")
        else:
            st.success("No weak areas identified! Keep up the great work!")
    
    with col2:
        st.markdown("### Strong Areas")
        strong_topics = eval_result.get("strong_topics", [])
        if strong_topics:
            for topic in strong_topics:
                st.markdown(f"- {topic}")
        else:
            st.info("Keep practicing to identify your strengths")
    
    st.markdown("---")
    st.markdown("### Recommendations")
    recommendations = memory_bank.get_study_recommendations(st.session_state.session.user_id)
    for rec in recommendations:
        st.markdown(f"- {rec}")
    
    st.markdown("---")
    st.markdown(f"**Recommended Difficulty:** {eval_result.get('recommended_difficulty', 'medium').title()}")

def render_flashcards():
    """Render the flashcard study page"""
    st.markdown('<div class="main-header">Flashcards</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Active recall practice with spaced repetition</div>', unsafe_allow_html=True)
    
    all_concepts = memory_bank.get_all_concepts()
    
    if not all_concepts:
        st.info("No concepts available. Process a document first to generate flashcards.")
        return
    
    generator = FlashcardGenerator()
    flashcards = generator.generate_from_concepts(all_concepts)
    
    if "flashcard_index" not in st.session_state:
        st.session_state.flashcard_index = 0
    if "show_answer" not in st.session_state:
        st.session_state.show_answer = False
    
    st.markdown(f"### Card {st.session_state.flashcard_index + 1} of {len(flashcards)}")
    
    st.progress((st.session_state.flashcard_index + 1) / len(flashcards))
    
    if st.session_state.flashcard_index < len(flashcards):
        card = flashcards[st.session_state.flashcard_index]
        
        st.markdown(f"""
        <div style="
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 2rem;
            border-radius: 15px;
            color: white;
            text-align: center;
            min-height: 200px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.2rem;
        ">
            {card["front"] if not st.session_state.show_answer else card["back"]}
        </div>
        """, unsafe_allow_html=True)
        
        col1, col2, col3 = st.columns([1, 2, 1])
        
        with col2:
            if st.button(
                "Show Answer" if not st.session_state.show_answer else "Hide Answer",
                use_container_width=True
            ):
                st.session_state.show_answer = not st.session_state.show_answer
                st.rerun()
        
        st.markdown("---")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.button("Previous", use_container_width=True, disabled=st.session_state.flashcard_index == 0):
                st.session_state.flashcard_index -= 1
                st.session_state.show_answer = False
                st.rerun()
        
        with col2:
            if st.button("I Know This!", type="primary", use_container_width=True):
                st.session_state.flashcard_index += 1
                st.session_state.show_answer = False
                if st.session_state.flashcard_index >= len(flashcards):
                    st.session_state.flashcard_index = 0
                st.rerun()
        
        with col3:
            if st.button("Next", use_container_width=True):
                st.session_state.flashcard_index += 1
                st.session_state.show_answer = False
                if st.session_state.flashcard_index >= len(flashcards):
                    st.session_state.flashcard_index = 0
                st.rerun()
    
    st.markdown("---")
    if st.button("Shuffle Cards"):
        import random
        random.shuffle(flashcards)
        st.session_state.flashcard_index = 0
        st.session_state.show_answer = False
        st.rerun()

def main():
    """Main application entry point"""
    page = render_sidebar()
    
    if page == "Upload & Learn":
        render_upload_page()
    elif page == "Take Quiz":
        render_quiz_page()
    elif page == "Study Planner":
        render_study_planner()
    elif page == "Progress Dashboard":
        render_progress_dashboard()
    elif page == "Flashcards":
        render_flashcards()


if __name__ == "__main__":
    main()
