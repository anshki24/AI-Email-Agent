
import os
import json
import sqlite3
from pathlib import Path
from datetime import datetime

import requests
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

# ==========================================
# PROJECT CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database" / "email_agent.db"

DB_PATH.parent.mkdir(parents=True, exist_ok=True)

load_dotenv(BASE_DIR / ".env", override=True)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-flash-lite-latest"
)

st.set_page_config(
    page_title="AI Email Agent",
    page_icon="📧",
    layout="wide"
)

# ==========================================
# DATABASE
# ==========================================

def init_db():
    with sqlite3.connect(DB_PATH) as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company TEXT,
                email TEXT UNIQUE,
                contact_name TEXT,
                role TEXT,
                location TEXT,
                created_at TEXT
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS email_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recipient TEXT,
                subject TEXT,
                status TEXT,
                sent_at TEXT
            )
        """)


init_db()


def get_counts():
    with sqlite3.connect(DB_PATH) as conn:

        contacts = conn.execute(
            "SELECT COUNT(*) FROM contacts"
        ).fetchone()[0]

        sent = conn.execute(
            "SELECT COUNT(*) FROM email_logs WHERE status='Sent'"
        ).fetchone()[0]

        failed = conn.execute(
            "SELECT COUNT(*) FROM email_logs WHERE status='Failed'"
        ).fetchone()[0]

    return contacts, sent, failed


def load_contacts():
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query(
            "SELECT * FROM contacts ORDER BY id DESC",
            conn
        )


# ==========================================
# GEMINI AI EMAIL GENERATOR
# ==========================================

def generate_ai_email(
    company,
    contact_name,
    role,
    location,
    profile
):

    if not GEMINI_API_KEY:
        raise ValueError(
            "Gemini API key missing. Check your .env file."
        )

    url = (
        "https://generativelanguage.googleapis.com/v1beta/"
        f"models/{GEMINI_MODEL}:generateContent"
    )

    prompt = f"""
You are a professional cybersecurity recruitment email writer.

Write a personalized job application email using the details below.

APPLICANT PROFILE:
{profile}

COMPANY:
{company}

HR CONTACT:
{contact_name if contact_name else "Hiring Team"}

JOB ROLE:
{role}

LOCATION:
{location if location else "Not specified"}

INSTRUCTIONS:
1. Write in simple, natural professional English.
2. Keep the email concise and professional.
3. Mention only skills and experience supplied by the applicant.
4. Do not invent achievements, certifications or experience.
5. Include a suitable subject line.
6. Do not use unnecessary fancy language.
7. Return only valid JSON in this format:

{{
    "subject": "Application for [Job Role] Position",
    "body": "Dear Hiring Team,\\n\\nEmail body..."
}}
"""

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt}
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.5,
            "maxOutputTokens": 1200
        }
    }

    response = requests.post(
        url,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": GEMINI_API_KEY
        },
        json=payload,
        timeout=(15, 90)
    )

    if response.status_code != 200:

        try:
            error_message = response.json().get(
                "error", {}
            ).get("message", response.text)

        except ValueError:
            error_message = response.text

        raise RuntimeError(
            f"Gemini API Error ({response.status_code}): "
            f"{error_message}"
        )

    result = response.json()

    try:
        ai_text = (
            result["candidates"][0]
            ["content"]["parts"][0]["text"]
        )

        # Handle optional Markdown code fences
        ai_text = ai_text.strip()

        if ai_text.startswith("```"):
            ai_text = ai_text.split("\n", 1)[1]
            ai_text = ai_text.rsplit("```", 1)[0].strip()

        email_data = json.loads(ai_text)

        subject = email_data["subject"]
        body = email_data["body"]

        return subject, body

    except (KeyError, IndexError, ValueError, TypeError) as error:
        raise RuntimeError(
            f"Could not process AI response: {error}"
        )


# ==========================================
# SIDEBAR
# ==========================================

st.sidebar.title("📧 AI Mail Agent")
st.sidebar.caption("Your email automation workspace")

page = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "HR Contact Manager",
        "Import Contacts",
        "AI Email Generator",
        "Email Campaigns",
        "Email History",
        "Settings"
    ]
)

st.sidebar.divider()

ai_status = (
    "Connected"
    if GEMINI_API_KEY
    else "Not configured"
)

st.sidebar.info(
    f"Gmail: Not connected\n\nGemini AI: {ai_status}"
)


# ==========================================
# DASHBOARD
# ==========================================

if page == "Dashboard":

    st.title("📧 AI Email Command Center")

    st.caption(
        "Manage your cybersecurity job applications intelligently."
    )

    st.divider()

    contacts, sent, failed = get_counts()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Contacts", contacts)
    col2.metric("Emails Sent", sent)
    col3.metric("Pending", 0)
    col4.metric("Failed", failed)

    st.subheader("Quick Actions")

    c1, c2, c3 = st.columns(3)

    with c1:
        if st.button("📥 Import HR Contacts", width="stretch"):
            st.session_state.page = "Import Contacts"
            st.rerun()

    with c2:
        if st.button("👥 View Contacts", width="stretch"):
            st.session_state.page = "HR Contact Manager"
            st.rerun()

    with c3:
        if st.button("✨ AI Email Generator", width="stretch"):
            st.session_state.page = "AI Email Generator"
            st.rerun()

    st.subheader("Recent Contacts")

    contacts_df = load_contacts()

    if contacts_df.empty:
        st.info("No contacts yet. Import your Excel file.")

    else:
        st.dataframe(
            contacts_df.drop(
                columns=["id", "created_at"],
                errors="ignore"
            ),
            width="stretch",
            hide_index=True
        )


# ==========================================
# HR CONTACT MANAGER
# ==========================================

elif page == "HR Contact Manager":

    st.title("👥 HR Contact Manager")

    df = load_contacts()

    if df.empty:

        st.warning(
            "No contacts found. Import an Excel or CSV file first."
        )

    else:

        st.metric("Total HR Contacts", len(df))

        search = st.text_input(
            "Search company or email"
        )

        if search:

            filtered = df[
                df.astype(str).apply(
                    lambda col: col.str.contains(
                        search,
                        case=False,
                        na=False
                    )
                ).any(axis=1)
            ]

            st.dataframe(
                filtered,
                width="stretch",
                hide_index=True
            )

        else:

            st.dataframe(
                df,
                width="stretch",
                hide_index=True
            )


# ==========================================
# IMPORT CONTACTS
# ==========================================

elif page == "Import Contacts":

    st.title("📥 Import HR Contacts")

    st.write(
        "Upload your company and HR contact list in Excel or CSV format."
    )

    uploaded = st.file_uploader(
        "Upload contacts file",
        type=["xlsx", "xls", "csv"]
    )

    if uploaded:

        try:

            if uploaded.name.lower().endswith(".csv"):
                df = pd.read_csv(uploaded)

            else:
                df = pd.read_excel(uploaded)

            df.columns = [
                str(c).strip().lower().replace(" ", "_")
                for c in df.columns
            ]

            st.subheader("File Preview")

            st.dataframe(
                df.head(20),
                width="stretch"
            )

            required = ["company", "email"]

            missing = [
                c for c in required
                if c not in df.columns
            ]

            if missing:

                st.error(
                    "Missing required columns: "
                    + ", ".join(missing)
                )

            else:

                if st.button(
                    "Import Contacts",
                    type="primary"
                ):

                    imported = 0
                    skipped = 0

                    with sqlite3.connect(DB_PATH) as conn:

                        for _, row in df.iterrows():

                            email = str(
                                row.get("email", "")
                            ).strip().lower()

                            company = str(
                                row.get("company", "")
                            ).strip()

                            if (
                                not email
                                or email == "nan"
                                or "@" not in email
                                or not company
                                or company.lower() == "nan"
                            ):

                                skipped += 1
                                continue

                            try:

                                conn.execute("""
                                    INSERT INTO contacts
                                    (
                                        company,
                                        email,
                                        contact_name,
                                        role,
                                        location,
                                        created_at
                                    )
                                    VALUES (?, ?, ?, ?, ?, ?)
                                """, (
                                    company,
                                    email,
                                    str(row.get("contact_name", "")),
                                    str(row.get("role", "")),
                                    str(row.get("location", "")),
                                    datetime.now().isoformat()
                                ))

                                imported += 1

                            except sqlite3.IntegrityError:
                                skipped += 1

                    st.success(f"Imported: {imported}")
                    st.info(f"Skipped or duplicate: {skipped}")

        except Exception as error:

            st.error(
                f"Could not read file: {error}"
            )

    st.divider()

    st.subheader("Required Excel Format")

    sample = pd.DataFrame({
        "company": ["Example Cybersecurity Pvt Ltd"],
        "email": ["hr@example.com"],
        "contact_name": ["HR Team"],
        "role": ["SOC Analyst L1"],
        "location": ["Ahmedabad"]
    })

    st.dataframe(
        sample,
        width="stretch",
        hide_index=True
    )

    st.caption(
        "Use real, verified business contact details. "
        "The example is only sample data."
    )


# ==========================================
# AI EMAIL GENERATOR
# ==========================================

elif page == "AI Email Generator":

    st.title("✨ AI Email Generator")

    st.caption(
        "Generate personalized cybersecurity job application emails."
    )

    if GEMINI_API_KEY:

        st.success(
            f"Gemini connected | Model: {GEMINI_MODEL}"
        )

    else:

        st.error(
            "Gemini API key not found. Check your .env file."
        )

    df = load_contacts()

    st.subheader("1. Select HR Contact")

    contact_options = {}

    if not df.empty:

        for _, row in df.iterrows():

            label = (
                f"{row['company']} | {row['email']}"
            )

            contact_options[label] = row

        selected = st.selectbox(
            "Choose a saved contact",
            ["Enter manually"] + list(contact_options.keys())
        )

        if selected != "Enter manually":

            contact = contact_options[selected]

            default_company = str(contact["company"])
            default_email = str(contact["email"])
            default_name = str(contact["contact_name"] or "")
            default_role = str(contact["role"] or "")
            default_location = str(contact["location"] or "")

        else:

            default_company = ""
            default_email = ""
            default_name = ""
            default_role = ""
            default_location = ""

    else:

        st.info(
            "No saved contacts found. Enter details manually."
        )

        default_company = ""
        default_email = ""
        default_name = ""
        default_role = ""
        default_location = ""

    with st.form("email_generator_form"):

        st.subheader("2. Job Application Details")

        company = st.text_input(
            "Company Name",
            value=default_company
        )

        email = st.text_input(
            "HR Email",
            value=default_email
        )

        contact_name = st.text_input(
            "HR Contact Name",
            value=default_name
        )

        role = st.text_input(
            "Job Role",
            value=default_role,
            placeholder="SOC Analyst L1"
        )

        location = st.text_input(
            "Job Location",
            value=default_location,
            placeholder="Ahmedabad, Gujarat"
        )

        profile = st.text_area(
            "Your Skills and Profile",
            placeholder=(
                "M.Sc. Cyber Security & Digital Forensics, "
                "SOC log analysis, Wazuh, Wireshark, "
                "Nmap, Burp Suite, internship experience "
                "and relevant projects..."
            ),
            height=170
        )

        generate_button = st.form_submit_button(
            "✨ Generate AI Email",
            type="primary",
            width="stretch"
        )

    if generate_button:

        if not GEMINI_API_KEY:

            st.error("Gemini API key is missing.")

        elif not company.strip() or not role.strip():

            st.warning(
                "Please enter company name and job role."
            )

        elif not profile.strip():

            st.warning(
                "Please enter your skills and profile."
            )

        else:

            with st.spinner(
                "Gemini is generating your personalized email..."
            ):

                try:

                    subject, body = generate_ai_email(
                        company=company,
                        contact_name=contact_name,
                        role=role,
                        location=location,
                        profile=profile
                    )

                    st.session_state.generated_subject = subject
                    st.session_state.generated_body = body
                    st.session_state.generated_recipient = email

                    st.success(
                        "Your email has been generated successfully!"
                    )

                except Exception as error:

                    st.error(str(error))

    if "generated_subject" in st.session_state:

        st.divider()

        st.subheader("3. Generated Email")

        st.text_input(
            "Recipient",
            value=st.session_state.get(
                "generated_recipient", ""
            ),
            disabled=True
        )

        st.session_state.generated_subject = st.text_input(
            "Email Subject",
            value=st.session_state.generated_subject
        )

        st.session_state.generated_body = st.text_area(
            "Email Body",
            value=st.session_state.generated_body,
            height=300
        )

        st.caption(
            "Review and edit this email before using it. "
            "Automatic sending is not enabled."
        )

        if st.button("📋 Copy Email Text"):

            st.code(
                f"Subject: {st.session_state.generated_subject}\n\n"
                f"{st.session_state.generated_body}",
                language=None
            )


# ==========================================
# EMAIL CAMPAIGNS
# ==========================================

elif page == "Email Campaigns":

    st.title("🚀 Email Campaign Manager")

    st.warning(
        "Gmail is not connected yet. Automatic sending is disabled."
    )

    st.write(
        "This section will manage individual email campaigns, "
        "sending limits, duplicate checks and delivery logs."
    )

    st.subheader("Safety Controls")

    st.write("• Individual emails only")
    st.write("• Duplicate protection")
    st.write("• Sending approval required")
    st.write("• Sending limits and pause control")


# ==========================================
# EMAIL HISTORY
# ==========================================

elif page == "Email History":

    st.title("📨 Email History")

    with sqlite3.connect(DB_PATH) as conn:

        logs = pd.read_sql_query(
            "SELECT * FROM email_logs ORDER BY id DESC",
            conn
        )

    if logs.empty:

        st.info(
            "No email activity recorded yet."
        )

    else:

        st.dataframe(
            logs,
            width="stretch",
            hide_index=True
        )


# ==========================================
# SETTINGS
# ==========================================

elif page == "Settings":

    st.title("⚙️ Settings")

    st.subheader("Integrations")

    st.write("Gmail API: Not connected")

    st.write(
        "Gemini API: "
        + (
            "Connected"
            if GEMINI_API_KEY
            else "Not configured"
        )
    )

    st.write(
        f"Gemini Model: {GEMINI_MODEL}"
    )

    st.divider()

    st.subheader("Safety")

    st.write("Automatic sending: Disabled")
    st.write("Duplicate protection: Enabled")
    st.write("Sending approval: Required")

    st.caption(
        "Keep API credentials inside .env. "
        "Never upload or share your API key."
    )
