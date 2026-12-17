import streamlit as st
from datetime import datetime
from pypdf import PdfReader
from ai_helper import ask_labmate, check_ai_status, get_api_key

st.set_page_config(
    page_title="LabMate AI",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -------------------------
# SESSION STATE INITIALIZATION
# -------------------------
defaults = {
    "nav_page": "Dashboard",
    "uploads": [],
    "experiments": 0,
    "chats": 0,
    "vivas": 0,
    "analysis_text": "",
    "analysis_pages": 0,
    "analysis_filename": "",
    "analysis_topic": "",
    "chat_history": [],
    "lab_steps": [],
    "current_step_idx": 0,
    "viva_question": "",
    "viva_feedback": "",
    "ai_status": None,
}
for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val


def go_to(destination: str):
    st.session_state.nav_page = destination


# -------------------------
# PDF HELPERS
# -------------------------
def extract_pdf_text(uploaded_file):
    try:
        reader = PdfReader(uploaded_file)
        pages = [p.extract_text() or "" for p in reader.pages]
        return "\n".join(pages), len(reader.pages), None
    except Exception as error:
        return "", 0, str(error)


def analyse_practical(text: str) -> dict:
    headings = {
        "Objective": ["aim", "objective", "purpose"],
        "Principle": ["principle", "theory", "background"],
        "Materials Required": [
            "materials required", "apparatus", "requirements", "reagents"
        ],
        "Procedure": ["procedure", "methodology", "method", "steps"],
        "Observations": ["observation", "observations", "result", "results"],
        "Conclusion": ["conclusion", "inference"],
    }
    all_keywords = {kw for kws in headings.values() for kw in kws}
    extracted = {section: [] for section in headings}
    current_section = None

    for line in text.splitlines():
        clean_line = line.strip()
        if not clean_line:
            continue
        normalized = clean_line.lower().strip(" :.-")

        matched = None
        if normalized in all_keywords:
            for section, keywords in headings.items():
                if normalized in keywords:
                    matched = section
                    break

        if matched:
            current_section = matched
            continue

        if current_section:
            extracted[current_section].append(clean_line)

    return {k: "\n".join(v) for k, v in extracted.items()}


# -------------------------
# CUSTOM STYLING
# -------------------------
st.markdown("""
<style>
.stApp {
    background: #F4F7F5;
    color: #143D32;
}

/* Force dark, readable text on the light main workspace */
[data-testid="stAppViewContainer"] h1,
[data-testid="stAppViewContainer"] h2,
[data-testid="stAppViewContainer"] h3,
[data-testid="stAppViewContainer"] h4,
[data-testid="stAppViewContainer"] p,
[data-testid="stAppViewContainer"] label,
[data-testid="stAppViewContainer"] .stCaption,
[data-testid="stAppViewContainer"] li {
    color: #143D32;
}

/* Keep hero banner text white */
.hero-box h1, .hero-box h2, .hero-box p, .hero-title, .hero-sub {
    color: #FFFFFF !important;
}

/* Make inputs, file uploader & expanders white with dark text */
[data-testid="stAppViewContainer"] input,
[data-testid="stAppViewContainer"] textarea {
    background-color: #FFFFFF !important;
    color: #143D32 !important;
    border: 1px solid #CFDAD3 !important;
}

[data-testid="stFileUploader"] section {
    background-color: #FFFFFF !important;
    border: 1px dashed #9EB5A9 !important;
    color: #143D32 !important;
}

[data-testid="stExpander"] {
    background-color: #FFFFFF !important;
    border: 1px solid #DDE7E1 !important;
    border-radius: 10px;
}

[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary p {
    color: #143D32 !important;
    font-weight: 600 !important;
}

[data-testid="stSidebar"] {
    background: #0B1F1A;
    border-right: 1px solid #1C3A32;
}

[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] .stCaption {
    color: #E8F1EE;
}

[data-testid="stSidebar"] hr {
    border-color: rgba(255, 255, 255, 0.08);
    margin: 18px 0;
}

/* Hide radio circles and style as minimalist nav pills */
[data-testid="stSidebar"] [role="radiogroup"] {
    gap: 4px;
}

[data-testid="stSidebar"] [role="radiogroup"] label {
    display: flex;
    align-items: center;
    padding: 10px 14px;
    border-radius: 10px;
    cursor: pointer;
    transition: background 0.18s ease, color 0.18s ease;
    border: 1px solid transparent;
}

[data-testid="stSidebar"] [role="radiogroup"] label > div:first-child {
    display: none !important;
}

[data-testid="stSidebar"] [role="radiogroup"] label p {
    font-size: 14px !important;
    font-weight: 500 !important;
    color: #A9BEB7 !important;
    margin: 0 !important;
}

[data-testid="stSidebar"] [role="radiogroup"] label:hover {
    background: rgba(255, 255, 255, 0.06);
}

[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
    background: rgba(46, 204, 143, 0.14);
    border: 1px solid rgba(46, 204, 143, 0.30);
}

[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p {
    color: #FFFFFF !important;
    font-weight: 600 !important;
}

/* Minimalist sidebar button */
[data-testid="stSidebar"] div.stButton > button {
    background: rgba(255, 255, 255, 0.06);
    color: #E8F1EE;
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 9px;
    font-size: 13px;
    padding: 7px 12px;
    transition: background 0.18s ease;
}

[data-testid="stSidebar"] div.stButton > button:hover {
    background: rgba(255, 255, 255, 0.12);
    border-color: rgba(255, 255, 255, 0.25);
    color: #FFFFFF;
}

/* Compact status pill */
.status-pill {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 6px 12px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 500;
    width: 100%;
    box-sizing: border-box;
    margin-top: 8px;
}
.status-ok {
    background: rgba(46, 204, 143, 0.14);
    color: #6EE7B7;
    border: 1px solid rgba(46, 204, 143, 0.28);
}
.status-err {
    background: rgba(239, 68, 68, 0.14);
    color: #FCA5A5;
    border: 1px solid rgba(239, 68, 68, 0.28);
}
.status-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: currentColor;
    flex-shrink: 0;
}

/* Main workspace cards & buttons */
.hero-box {
    background: linear-gradient(135deg, #123C31 0%, #1E6B52 100%);
    padding: 28px 32px;
    border-radius: 16px;
    color: #FFFFFF;
    margin-bottom: 22px;
}
.hero-title {
    font-size: 30px;
    font-weight: 800;
    margin: 0 0 6px 0;
}
.hero-sub {
    font-size: 15px;
    color: #D7EBE3;
    margin: 0;
}
.metric-card {
    background: #FFFFFF;
    padding: 20px;
    border-radius: 14px;
    border: 1px solid #DDE7E1;
    text-align: center;
}
.metric-num {
    font-size: 30px;
    font-weight: 800;
    color: #143D32;
}
.metric-label {
    font-size: 13px;
    color: #65766E;
    margin-top: 4px;
}
.card {
    background: #FFFFFF;
    padding: 22px;
    border-radius: 14px;
    border: 1px solid #DDE7E1;
    margin-bottom: 14px;
}
div.stButton > button {
    border-radius: 9px;
    font-weight: 600;
}
div.stButton > button[kind="primary"] {
    background: #1B6E52;
    border: none;
    color: #FFFFFF;
}
</style>
""", unsafe_allow_html=True)

# -------------------------
# SIDEBAR
# -------------------------
PAGES = [
    "Dashboard",
    "My Practicals",
    "Upload Practical",
    "AI Instructor",
    "Virtual Lab",
    "Viva Examination",
]

with st.sidebar:
    st.markdown(
        "<div style='padding: 6px 4px 2px 4px;'>"
        "<div style='font-size:21px; font-weight:800; color:#FFFFFF; letter-spacing:-0.4px;'>🔬 LabMate AI</div>"
        "<div style='font-size:11px; color:#7FA196; letter-spacing:0.12em; margin-top:2px;'>VIRTUAL LAB WORKSPACE</div>"
        "</div>",
        unsafe_allow_html=True,
    )
    st.divider()

    page = st.radio(
        "Workspace",
        PAGES,
        key="nav_page",
        format_func=lambda x: {
            "Dashboard": "Dashboard",
            "My Practicals": "My Practicals",
            "Upload Practical": "Upload Practical",
            "AI Instructor": "AI Instructor",
            "Virtual Lab": "Virtual Lab",
            "Viva Examination": "Viva Examination",
        }[x],
        label_visibility="collapsed",
    )

    st.divider()

    if st.session_state.analysis_topic:
        st.markdown(
            f"<div style='font-size:11px; color:#7FA196; letter-spacing:0.1em; margin-bottom:4px;'>ACTIVE PRACTICAL</div>"
            f"<div style='font-size:13px; color:#E8F1EE; background:rgba(255,255,255,0.05); "
            f"padding:8px 10px; border-radius:8px; margin-bottom:14px;'>{st.session_state.analysis_topic}</div>",
            unsafe_allow_html=True,
        )

    st.markdown(
        "<div style='font-size:11px; color:#7FA196; letter-spacing:0.1em; margin-bottom:6px;'>AI CONNECTOR</div>",
        unsafe_allow_html=True,
    )

    if st.button("Test Connection", use_container_width=True):
        with st.spinner("Checking..."):
            ok, msg = check_ai_status()
            st.session_state.ai_status = (ok, msg)

    if st.session_state.ai_status is not None:
        ok, msg = st.session_state.ai_status
        cls = "status-ok" if ok else "status-err"
        st.markdown(
            f"<div class='status-pill {cls}'><span class='status-dot'></span><span>{msg}</span></div>",
            unsafe_allow_html=True,
        )
    elif get_api_key():
        st.markdown(
            "<div class='status-pill status-ok'><span class='status-dot'></span><span>API key ready</span></div>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            "<div class='status-pill status-err'><span class='status-dot'></span><span>API key missing</span></div>",
            unsafe_allow_html=True,
        )

# -------------------------
# 1. DASHBOARD
# -------------------------
if page == "Dashboard":
    st.markdown("""
    <div class="hero-box">
        <div class="hero-title">Good evening, Scientist! 👋</div>
        <p class="hero-sub">Upload a practical, talk with your AI instructor, step through a virtual lab, and practice your viva.</p>
    </div>
    """, unsafe_allow_html=True)

    c1, c2, c3, c4 = st.columns(4)
    stats = [
        (c1, len(st.session_state.uploads), "Practicals Saved"),
        (c2, st.session_state.experiments, "Virtual Labs Run"),
        (c3, st.session_state.chats, "AI Questions Asked"),
        (c4, st.session_state.vivas, "Viva Answers Graded"),
    ]
    for col, num, label in stats:
        with col:
            st.markdown(
                f'<div class="metric-card"><div class="metric-num">{num}</div>'
                f'<div class="metric-label">{label}</div></div>',
                unsafe_allow_html=True,
            )

    st.write("")
    st.subheader("Quick Actions")
    a, b, c = st.columns(3)

    with a:
        st.markdown('<div class="card"><h4>📄 Upload Practical</h4><p style="color:#65766E">Read a PDF or enter a topic manually.</p></div>', unsafe_allow_html=True)
        st.button("Open Uploader →", key="dash_up", use_container_width=True, on_click=go_to, args=("Upload Practical",))

    with b:
        st.markdown('<div class="card"><h4>🤖 AI Instructor</h4><p style="color:#65766E">Ask why a step matters or what happens if skipped.</p></div>', unsafe_allow_html=True)
        st.button("Talk to AI →", key="dash_ai", use_container_width=True, on_click=go_to, args=("AI Instructor",))

    with c:
        st.markdown('<div class="card"><h4>🧪 Virtual Lab</h4><p style="color:#65766E">Walk through 5 simulated experiment stages.</p></div>', unsafe_allow_html=True)
        st.button("Enter Virtual Lab →", key="dash_lab", use_container_width=True, on_click=go_to, args=("Virtual Lab",))

    st.write("")
    st.subheader("Recent Practicals")
    if st.session_state.uploads:
        for item in reversed(st.session_state.uploads[-5:]):
            st.markdown(
                f'<div class="card"><b>📘 {item["topic"]}</b><br>'
                f'<small style="color:#65766E">{item["file"]} • {item["date"]}</small></div>',
                unsafe_allow_html=True,
            )
    else:
        st.info("No practicals saved yet. Click **Open Uploader →** to load your first experiment.")

# -------------------------
# 2. MY PRACTICALS
# -------------------------
elif page == "My Practicals":
    st.title("📁 My Practicals")
    if st.session_state.uploads:
        for item in reversed(st.session_state.uploads):
            with st.container(border=True):
                st.subheader(item["topic"])
                st.caption(f"{item['file']}  •  {item['date']}")
    else:
        st.info("You haven't saved any practicals yet.")

    st.button("Upload a new practical", type="primary", on_click=go_to, args=("Upload Practical",))

# -------------------------
# 3. UPLOAD PRACTICAL
# -------------------------
elif page == "Upload Practical":
    st.title("📄 Practical Document Interpreter")
    st.write("Upload a practical PDF **or** type a practical topic to load it into LabMate AI.")

    uploaded_file = st.file_uploader("Upload Practical PDF (optional)", type=["pdf"])
    manual_topic = st.text_input("Practical title / topic", placeholder="e.g., DNA Isolation from Onion")

    if st.button("🔍 Load & Analyse Practical", type="primary"):
        if uploaded_file is not None:
            with st.spinner("Reading PDF..."):
                text, page_count, error = extract_pdf_text(uploaded_file)
            if error:
                st.error(f"Could not read the PDF: {error}")
                st.stop()
            elif not text.strip():
                st.warning("No readable text found. This may be a scanned PDF.")
                st.stop()
            title = manual_topic.strip() if manual_topic.strip() else uploaded_file.name.replace(".pdf", "")
            st.session_state.analysis_text = text
            st.session_state.analysis_pages = page_count
            st.session_state.analysis_filename = uploaded_file.name
            st.session_state.analysis_topic = title
        elif manual_topic.strip():
            title = manual_topic.strip()
            st.session_state.analysis_text = f"Practical Topic: {title}"
            st.session_state.analysis_pages = 0
            st.session_state.analysis_filename = "Manual Topic"
            st.session_state.analysis_topic = title
        else:
            st.warning("Upload a PDF or enter a practical topic first.")
            st.stop()

        st.session_state.lab_steps = []
        st.session_state.current_step_idx = 0
        st.session_state.viva_question = ""
        st.session_state.viva_feedback = ""
        st.success(f"Loaded: {st.session_state.analysis_topic}")

    if st.session_state.analysis_topic:
        st.divider()
        st.subheader(f"Active Practical: {st.session_state.analysis_topic}")

        if st.session_state.analysis_pages > 0:
            sections = analyse_practical(st.session_state.analysis_text)
            for heading, content in sections.items():
                with st.expander(heading, expanded=bool(content)):
                    st.write(content if content else "Not automatically detected in PDF.")

        if st.button("🤖 Generate AI Lab Briefing"):
            with st.spinner("Asking Gemini AI..."):
                briefing = ask_labmate(
                    "Create a clear, structured lab briefing with: "
                    "1. Aim, 2. Scientific Principle, 3. Materials Required, "
                    "4. Step-by-Step Procedure, 5. Expected/Simulated Observations, 6. Precautions.",
                    context=st.session_state.analysis_text,
                )
                st.markdown(briefing)

        if st.button("Save to My Practicals"):
            already = any(u["topic"] == st.session_state.analysis_topic for u in st.session_state.uploads)
            if already:
                st.info("Already saved in My Practicals.")
            else:
                st.session_state.uploads.append({
                    "topic": st.session_state.analysis_topic,
                    "file": st.session_state.analysis_filename,
                    "date": datetime.now().strftime("%d %b %Y"),
                })
                st.success("Saved to My Practicals!")

# -------------------------
# 4. AI INSTRUCTOR
# -------------------------
elif page == "AI Instructor":
    st.title("🤖 AI Science Instructor")
    if st.session_state.analysis_topic:
        st.caption(f"Context: **{st.session_state.analysis_topic}**")
    else:
        st.caption("Ask any science practical question, or load a practical first.")

    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_q = st.chat_input("Ask why a step is done, what happens if you skip it, or how to interpret results...")
    if user_q:
        st.session_state.chat_history.append({"role": "user", "content": user_q})
        with st.chat_message("user"):
            st.markdown(user_q)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                reply = ask_labmate(user_q, context=st.session_state.analysis_text)
                st.markdown(reply)

        st.session_state.chat_history.append({"role": "assistant", "content": reply})
        st.session_state.chats += 1

# -------------------------
# 5. VIRTUAL LAB
# -------------------------
elif page == "Virtual Lab":
    st.title("🧪 Virtual Laboratory")
    subject = st.selectbox(
        "Subject",
        ["Biology / Biotechnology", "Chemistry", "Physics", "Environmental Science", "Computer Science"],
    )
    sim_topic = st.text_input(
        "Experiment to simulate",
        value=st.session_state.analysis_topic,
        placeholder="e.g., DNA Isolation from Onion",
    )

    if st.button("Generate 5-Stage Simulation", type="primary"):
        if not sim_topic.strip():
            st.warning("Enter an experiment name first.")
        else:
            with st.spinner(f"Building {subject} simulation..."):
                prompt = (
                    f"Break the {subject} practical '{sim_topic}' into exactly 5 sequential stages. "
                    "Separate each stage with the exact marker '---STAGE---'. "
                    "For each stage include: Stage Title, Action to Perform, "
                    "What You Should Observe (simulated), and Why It Matters."
                )
                raw = ask_labmate(prompt, context=st.session_state.analysis_text)
                steps = [s.strip() for s in raw.split("---STAGE---") if s.strip()]
                st.session_state.lab_steps = steps
                st.session_state.current_step_idx = 0
                st.session_state.experiments += 1

    if st.session_state.lab_steps:
        idx = st.session_state.current_step_idx
        total = len(st.session_state.lab_steps)
        st.progress((idx + 1) / total, text=f"Stage {idx + 1} of {total}")

        with st.container(border=True):
            st.markdown(st.session_state.lab_steps[idx])

        b1, b2 = st.columns(2)
        with b1:
            if st.button("⬅ Previous Stage", disabled=(idx == 0)):
                st.session_state.current_step_idx -= 1
                st.rerun()
        with b2:
            if st.button("Next Stage ➡", disabled=(idx == total - 1)):
                st.session_state.current_step_idx += 1
                st.rerun()

# -------------------------
# 6. VIVA EXAMINATION
# -------------------------
elif page == "Viva Examination":
    st.title("🎓 Viva Examination")
    subject = st.selectbox(
        "Subject",
        ["Biology / Biotechnology", "Chemistry", "Physics", "Environmental Science", "Computer Science"],
    )
    viva_topic = st.text_input(
        "Practical topic for viva",
        value=st.session_state.analysis_topic,
        placeholder="e.g., DNA Isolation from Onion",
    )

    if st.button("Generate Viva Question", type="primary"):
        if not viva_topic.strip():
            st.warning("Enter a practical topic first.")
        else:
            with st.spinner("Formulating question..."):
                st.session_state.viva_question = ask_labmate(
                    f"Ask ONE crisp, conceptual {subject} viva question on '{viva_topic}' "
                    "that an examiner would ask. Output only the question.",
                    context=st.session_state.analysis_text,
                )
                st.session_state.viva_feedback = ""

    if st.session_state.viva_question:
        st.markdown(
            f'<div class="card"><b>Examiner:</b><br>{st.session_state.viva_question}</div>',
            unsafe_allow_html=True,
        )
        student_ans = st.text_area("Your Answer", placeholder="Type your answer here...")

        if st.button("Submit Answer"):
            if student_ans.strip():
                with st.spinner("Grading answer..."):
                    st.session_state.viva_feedback = ask_labmate(
                        f"Viva Question: {st.session_state.viva_question}\n"
                        f"Student's Answer: {student_ans}\n"
                        "Give a score out of 10, state what was right, what was missing, "
                        "and provide the ideal concise answer.",
                        context=st.session_state.analysis_text,
                    )
                    st.session_state.vivas += 1
            else:
                st.warning("Type an answer before submitting.")

    if st.session_state.viva_feedback:
        st.divider()
        st.subheader("Examiner Feedback")
        st.markdown(st.session_state.viva_feedback)

st.divider()
st.caption("🔬 LabMate AI | Virtual Science Laboratory")
