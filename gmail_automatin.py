"""
╔══════════════════════════════════════════════════════════════╗
║     JARVIS PRIME — Full Auto Reply Mail Bot                 ║
║     Fully automatic — no keyboard press needed!             ║
╠══════════════════════════════════════════════════════════════╣
║  HOW IT WORKS:                                              ║
║  📧 Mail arrives → AI reads it                              ║
║  🧠 Classifies: Placement / College / Family / Friend /Bank ║
║  ✍️  Generates tone-matched reply automatically             ║
║  📤 Sends reply instantly — like a chatbot!                 ║
║  📅 Detects meetings → schedules alerts → auto joins        ║
╚══════════════════════════════════════════════════════════════╝

CUSTOMIZE YOUR CONTACTS BELOW:
  - Add family/friend email addresses in FAMILY_EMAILS & FRIEND_EMAILS
  - Adjust AUTO_REPLY_ENABLED to turn on/off per category

Requirements:
    pip install google-auth google-auth-oauthlib google-auth-httplib2
    pip install google-api-python-client groq schedule python-dateutil pytz plyer
"""

from __future__ import print_function
import os, base64, time, re, threading, webbrowser, schedule
import tkinter as tk
from tkinter import font as tkfont
import pyttsx3
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dateutil import parser as dateparser
import pytz

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from groq import Groq

# ══════════════════════════════════════════════════════════════
# ⚙️  CONFIGURATION — Edit these!
# ══════════════════════════════════════════════════════════════
GROQ_API_KEY       = "paste your api key "   # ← paste your Groq key
YOUR_NAME          = "your name "
YOUR_TIMEZONE      = "Asia/Kolkata"
CHECK_INTERVAL_SEC = 30

# ── Your Family & Friend Emails ──
# Add the actual email addresses of your family and friends here!
FAMILY_EMAILS = [
    "mom@gmail.com",
    "dad@gmail.com",
    "sister@gmail.com",
    # add more family emails here...
]

FRIEND_EMAILS = [
    "mukilarasu2005@gmail.com",   # ← your test account (already added!)
    "bestfriend@gmail.com",
    "collegebuddy@gmail.com",
    # add more friend emails here...
]

# ── Auto Reply Settings per category ──
# Set True = auto reply, False = notify only (no reply)
AUTO_REPLY_ENABLED = {
    "PLACEMENT": True,    # Job/HR mails → professional auto reply
    "COLLEGE":   True,    # College/professor mails → formal auto reply
    "FAMILY":    True,    # Family mails → warm personal reply
    "FRIEND":    True,    # Friend mails → casual friendly reply
    "BANK":      False,   # Bank/OTP mails → NEVER reply (automated)
    "NORMAL":    False,   # Unknown mails → no reply
}

# ── No-reply address patterns (never reply to these) ──
NOREPLY_PATTERNS = [
    r"noreply", r"no-reply", r"donotreply", r"do-not-reply",
    r"mailer", r"automated", r"notification", r"alerts",
    r"support@", r"info@", r"admin@",
]

# ── Priority Keywords ──
PRIORITY_KEYWORDS = {
    "PLACEMENT": ["placement", "hr", "recruiter", "offer letter",
                  "interview", "hiring", "naukri", "linkedin",
                  "internship", "job", "campus drive", "selection",
                  "shortlisted", "assessment", "coding test", "joining"],
    "COLLEGE":   ["college", "university", "department", "principal",
                  "hod", "professor", "faculty", "exam", "result",
                  "timetable", "vsb", "anna university", "internal",
                  "attendance", "assignment", "submission"],
    "BANK":      ["bank", "sbi", "hdfc", "icici", "axis", "otp",
                  "transaction", "debit", "credit", "payment",
                  "account", "statement", "upi", "alert", "razorpay"],
}

URGENCY_WORDS = [
    "urgent", "asap", "immediately", "deadline", "today",
    "last chance", "action required", "critical", "respond now",
    "time sensitive", "expiring", "final reminder",
]

# ── Meeting Platforms ──
MEETING_PLATFORMS = {
    "Zoom":       r"(https?://[\w.-]*zoom\.us/j/[\w?=&]+)",
    "GoogleMeet": r"(https?://meet\.google\.com/[\w\-]+)",
    "Teams":      r"(https?://teams\.microsoft\.com/[\w./?\-&=%]+)",
    "Webex":      r"(https?://[\w.-]*webex\.com/[\w./?\-&=%]+)",
    "Jitsi":      r"(https?://meet\.jit\.si/[\w\-]+)",
    "Skype":      r"(https?://join\.skype\.com/[\w]+)",
}

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/calendar",
]

# ══════════════════════════════════════════════════════════════
# 1. AUTHENTICATION
# ══════════════════════════════════════════════════════════════
def authenticate(retries=1):
    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                print("[JARVIS] Token expired. Re-authenticating...")
                os.remove("token.json")
                if retries > 0:
                    return authenticate(retries - 1)
                return None, None
        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        with open("token.json", "w") as f:
            f.write(creds.to_json())

    gmail    = build("gmail",    "v1", credentials=creds)
    calendar = build("calendar", "v3", credentials=creds)
    print("[JARVIS] ✅ Gmail + Calendar authenticated.")
    return gmail, calendar


# ══════════════════════════════════════════════════════════════
# 2. DESKTOP NOTIFICATION
# ══════════════════════════════════════════════════════════════
def notify(title: str, message: str, urgency: bool = False):
    try:
        from plyer import notification
        notification.notify(
            title=f"{'🚨' if urgency else '🔔'} {title}",
            message=message,
            app_name="JARVIS",
            timeout=10,
        )
    except Exception:
        print(f"\n{'🚨' if urgency else '🔔'} [{title}]\n   {message}\n")


# ══════════════════════════════════════════════════════════════
# 2b. FULLSCREEN POPUP ALERT
# ══════════════════════════════════════════════════════════════
def fullscreen_popup(title: str, message: str, meeting_link: str = None, countdown_sec: int = 0):
    """
    Shows a dramatic fullscreen popup alert.
    - Covers entire screen
    - Shows countdown timer
    - Join button if meeting link provided
    - Auto-dismiss after countdown
    """
    def show():
        root = tk.Tk()
        root.title("JARVIS ALERT")
        root.attributes("-fullscreen", True)
        root.attributes("-topmost", True)
        root.configure(bg="#0a0a0a")
        root.focus_force()

        # Fonts
        title_font   = tkfont.Font(family="Segoe UI", size=32, weight="bold")
        msg_font     = tkfont.Font(family="Segoe UI", size=18)
        timer_font   = tkfont.Font(family="Segoe UI", size=48, weight="bold")
        btn_font     = tkfont.Font(family="Segoe UI", size=16, weight="bold")

        # Background frame
        frame = tk.Frame(root, bg="#0a0a0a")
        frame.place(relx=0.5, rely=0.5, anchor="center")

        # JARVIS label
        tk.Label(frame, text="⚡ JARVIS ALERT ⚡",
                 font=tkfont.Font(family="Segoe UI", size=14),
                 fg="#00ff88", bg="#0a0a0a").pack(pady=(0, 10))

        # Title
        tk.Label(frame, text=title,
                 font=title_font, fg="#ffffff", bg="#0a0a0a",
                 wraplength=900, justify="center").pack(pady=10)

        # Divider
        tk.Frame(frame, bg="#00ff88", height=2, width=600).pack(pady=10)

        # Message
        tk.Label(frame, text=message,
                 font=msg_font, fg="#cccccc", bg="#0a0a0a",
                 wraplength=800, justify="center").pack(pady=10)

        # Countdown timer
        timer_var = tk.StringVar()
        timer_label = tk.Label(frame, textvariable=timer_var,
                               font=timer_font, fg="#ff4444", bg="#0a0a0a")
        timer_label.pack(pady=20)

        # Buttons frame
        btn_frame = tk.Frame(frame, bg="#0a0a0a")
        btn_frame.pack(pady=20)

        def dismiss():
            root.destroy()

        def join_meeting():
            if meeting_link:
                webbrowser.open(meeting_link)
            root.destroy()

        # Join button (if meeting link)
        if meeting_link:
            tk.Button(btn_frame, text="🚀  JOIN MEETING NOW",
                      font=btn_font, bg="#00ff88", fg="#000000",
                      padx=30, pady=12, relief="flat",
                      cursor="hand2", command=join_meeting).pack(side="left", padx=15)

        # Dismiss button
        tk.Button(btn_frame, text="✖  DISMISS",
                  font=btn_font, bg="#ff4444", fg="#ffffff",
                  padx=30, pady=12, relief="flat",
                  cursor="hand2", command=dismiss).pack(side="left", padx=15)

        # Countdown logic
        remaining = [max(countdown_sec, 10)]

        def tick():
            if remaining[0] > 0:
                timer_var.set(f"Auto-dismiss in {remaining[0]}s")
                remaining[0] -= 1
                root.after(1000, tick)
            else:
                root.destroy()

        tick()
        root.mainloop()

    # Run in separate thread so it doesn't block the monitor
    t = threading.Thread(target=show, daemon=True)
    t.start()


# ══════════════════════════════════════════════════════════════
# 2c. TIME-ONLY REMINDER DETECTOR
# ══════════════════════════════════════════════════════════════
def detect_time_reminder(subject: str, body: str) -> str:
    """
    Detects any time/date mention in email even without a meeting link.
    Returns the raw time string if found, else None.
    """
    text = (subject + " " + (body or "")).lower()

    # Check if it's reminder-like content
    reminder_triggers = [
        "meeting", "call", "remind", "reminder", "schedule", "appointment",
        "interview", "session", "class", "lecture", "test", "exam",
        "deadline", "submission", "at ", "by ", "before "
    ]
    if not any(w in text for w in reminder_triggers):
        return None

    # Time patterns to detect
    time_patterns = [
        r'\b(\d{1,2}:\d{2}\s*(?:am|pm)?(?:\s*ist)?)\b',
        r'\b(\d{1,2}\s*(?:am|pm))\b',
        r'(\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\s*(?:202\d)?)',
        r'((?:today|tomorrow|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\s+(?:at\s+)?\d{1,2}(?::\d{2})?\s*(?:am|pm)?)',
        r'(\d{1,2}/\d{1,2}/202\d)',
    ]
    for pattern in time_patterns:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            return m.group(1)
    return None


def schedule_time_reminder(title: str, time_info: str, sender: str):
    """
    Show immediate fullscreen popup for time-based reminders (no meeting link).
    Tries to parse the time and schedule alerts.
    """
    print(f"[JARVIS] ⏰ Scheduling time reminder: {time_info}")

    # Show immediate popup
    fullscreen_popup(
        title=f"⏰ REMINDER DETECTED",
        message=f"📧 From: {sender}\n📌 Subject: {title}\n\n🕐 Time mentioned: {time_info}\n\nJARVIS has noted this reminder!",
        meeting_link=None,
        countdown_sec=20,
    )

    # Try to parse and schedule future alert
    try:
        parsed_dt = dateparser.parse(
            time_info,
            settings={"TIMEZONE": YOUR_TIMEZONE, "RETURN_AS_TIMEZONE_AWARE": True}
        )
        if parsed_dt:
            now   = datetime.now(pytz.timezone(YOUR_TIMEZONE))
            delta = (parsed_dt - now).total_seconds()
            time_str = parsed_dt.strftime("%I:%M %p, %d %b")

            if 0 < delta < 86400:  # within 24 hours
                def fire_reminder():
                    fullscreen_popup(
                        title=f"🚨 REMINDER — RIGHT NOW!",
                        message=f"📌 {title}\n\nThis was scheduled for {time_str}\n\nFrom: {sender}",
                        meeting_link=None,
                        countdown_sec=30,
                    )
                    notify(f"🚨 Reminder: {title}", f"Time: {time_str}", urgency=True)

                def fire_5min():
                    fullscreen_popup(
                        title=f"⏰ 5 MINUTES LEFT",
                        message=f"📌 {title}\n\nAt {time_str}",
                        meeting_link=None,
                        countdown_sec=20,
                    )

                if delta - 300 > 0:
                    t = threading.Timer(delta - 300, fire_5min)
                    t.daemon = True
                    t.start()
                    print(f"[JARVIS] ⏰ 5-min reminder set for {parsed_dt.strftime('%I:%M %p')}")

                t2 = threading.Timer(delta, fire_reminder)
                t2.daemon = True
                t2.start()
                print(f"[JARVIS] ⏰ Main reminder set for {time_str}")

    except Exception as e:
        print(f"[JARVIS] Time parse error: {e}")


# ══════════════════════════════════════════════════════════════
# 3. EMAIL HELPERS
# ══════════════════════════════════════════════════════════════
def get_header(headers, name):
    return next((h["value"] for h in headers
                 if h["name"].lower() == name.lower()), "")


def decode_body(payload):
    body = ""
    if payload.get("body", {}).get("data"):
        body = base64.urlsafe_b64decode(
            payload["body"]["data"]
        ).decode("utf-8", errors="ignore")
    elif payload.get("parts"):
        for part in payload["parts"]:
            if part.get("mimeType") == "text/plain":
                data = part.get("body", {}).get("data", "")
                if data:
                    body = base64.urlsafe_b64decode(data).decode("utf-8", errors="ignore")
                    break
            elif part.get("parts"):
                body = decode_body(part)
                if body:
                    break
    return body.strip()


def mark_as_read(service, msg_id):
    try:
        service.users().messages().modify(
            userId="me", id=msg_id,
            body={"removeLabelIds": ["UNREAD"]}
        ).execute()
    except Exception:
        pass


def send_reply(service, to: str, subject: str, body: str, thread_id: str = None):
    """Send an email reply."""
    msg = MIMEMultipart()
    msg["To"]      = to
    msg["Subject"] = subject if subject.startswith("Re:") else f"Re: {subject}"
    msg.attach(MIMEText(body, "plain"))
    raw  = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    data = {"raw": raw}
    if thread_id:
        data["threadId"] = thread_id
    try:
        service.users().messages().send(userId="me", body=data).execute()
        print(f"[JARVIS] 📤 Auto-replied to {to}")
        return True
    except Exception as e:
        print(f"[JARVIS] ❌ Send error: {e}")
        return False


def is_noreply(email_addr: str) -> bool:
    """Check if sender is a no-reply automated address."""
    addr = email_addr.lower()
    return any(re.search(p, addr) for p in NOREPLY_PATTERNS)


def extract_email_address(sender_string: str) -> str:
    """Extract clean email address from 'Name <email@domain.com>' format."""
    match = re.findall(r"[\w.\-+]+@[\w.\-]+", sender_string)
    return match[0] if match else ""


# ══════════════════════════════════════════════════════════════
# 4. SMART CLASSIFIER
# ══════════════════════════════════════════════════════════════
def classify_email(sender: str, subject: str, body: str):
    """
    AI-powered classifier — no manual lists needed!
    Reads the email content and decides tone automatically.
    Returns (category, is_urgent)
    """
    sender_email = extract_email_address(sender).lower()
    text         = (sender + " " + subject + " " + body).lower()
    is_urgent    = any(w in text for w in URGENCY_WORDS)

    # ── Step 1: Hard keyword check for BANK (never reply) ──
    for kw in PRIORITY_KEYWORDS["BANK"]:
        if kw in text:
            return "BANK", is_urgent

    # ── Step 2: Hard keyword check for PLACEMENT & COLLEGE ──
    for kw in PRIORITY_KEYWORDS["PLACEMENT"]:
        if kw in text:
            return "PLACEMENT", is_urgent

    for kw in PRIORITY_KEYWORDS["COLLEGE"]:
        if kw in text:
            return "COLLEGE", is_urgent

    # ── Step 3: AI decides FRIEND vs PROFESSIONAL for everything else ──
    if GROQ_API_KEY != "your_groq_api_key_here":
        try:
            prompt = f"""Analyze this email carefully and classify it into ONE category.

Email details:
From: {sender}
Subject: {subject}
Body: {(body or "")[:500]}

Classification rules:
- FRIEND: casual/informal writing, personal chat, fun subjects, exclamations like "bro/da/dude/mapla/uyire/yoo/hey", emotional words, jokes, random topics
- FAMILY: from family members, loving tone, personal family matters, mentions home/parents/siblings
- PROFESSIONAL: formal writing, work/business related, structured sentences, "Dear Sir/Madam", corporate language
- SPAM: promotional emails, newsletters, subscriptions, advertisements, no-reply senders

Examples:
- "Hey broooo yapoadii erukaa" → FRIEND
- "uyireeeeee....." → FRIEND  
- "Dear Sir, regarding the assignment submission" → PROFESSIONAL
- "Your OTP is 1234" → SPAM

Reply with ONLY one word: FRIEND, FAMILY, PROFESSIONAL, or SPAM"""

            resp = groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=10,
            )
            ai_category = resp.choices[0].message.content.strip().upper()
            ai_category = re.sub(r"[^A-Z]", "", ai_category)  # clean output

            if ai_category in ("FRIEND", "FAMILY", "PROFESSIONAL"):
                # Map PROFESSIONAL to COLLEGE tone (formal)
                final = "COLLEGE" if ai_category == "PROFESSIONAL" else ai_category
                print(f"[JARVIS] 🧠 AI classified as: {ai_category} → using {final} tone")
                return final, is_urgent
        except Exception as e:
            print(f"[JARVIS] AI classify error: {e}")

    # ── Step 4: Fallback — simple tone detection ──
    casual_words = ["hey", "hi", "bro", "da", "dude", "lol", "haha",
                    "sup", "buddy", "mate", "thanks man", "cool", "awesome"]
    casual_count = sum(1 for w in casual_words if w in text)

    if casual_count >= 2:
        return "FRIEND", is_urgent

    # Default → treat as professional
    return "COLLEGE", is_urgent


# ══════════════════════════════════════════════════════════════
# 5. AI REPLY GENERATOR — Tone-matched per category
# ══════════════════════════════════════════════════════════════
groq_client = Groq(api_key=GROQ_API_KEY)

# ══════════════════════════════════════════════════════════════
# VOICE ENGINE — Jarvis speaks notifications
# ══════════════════════════════════════════════════════════════
_voice_lock = threading.Lock()

def jarvis_speak(text: str):
    """
    Jarvis speaks the given text aloud.
    Runs in background thread — never blocks the monitor.
    """
    def _speak():
        with _voice_lock:
            try:
                engine = pyttsx3.init()
                engine.setProperty("rate", 165)
                engine.setProperty("volume", 1.0)
                voices = engine.getProperty("voices")
                # Try to use a male voice (index 0 usually male on Windows)
                if voices:
                    engine.setProperty("voice", voices[0].id)
                engine.say(text)
                engine.runAndWait()
                engine.stop()
            except Exception as e:
                print(f"[JARVIS Voice] Error: {e}")
    threading.Thread(target=_speak, daemon=True).start()


def jarvis_summarize_and_speak(sender: str, subject: str, body: str, category: str, is_urgent: bool):
    """
    Uses Groq to create a SHORT voice summary of the email,
    then Jarvis speaks it aloud.
    """
    urgency_prefix = "URGENT! " if is_urgent else ""

    # Category-specific intro
    intros = {
        "PLACEMENT": f"{urgency_prefix}Sir, new placement mail received.",
        "COLLEGE":   f"{urgency_prefix}Sir, mail from your college.",
        "FRIEND":    f"Hey Mukil, mail from your friend.",
        "FAMILY":    f"Mukil, mail from your family.",
        "BANK":      f"Sir, bank alert received.",
    }
    intro = intros.get(category, "Sir, new important mail received.")

    # Try AI summary for smart reading
    try:
        prompt = f"""Summarize this email in 2 SHORT spoken sentences for a voice assistant to read aloud.
Rules:
- Mention WHO sent it (use their name or email domain)
- Mention the KEY information (what do they want/say?)
- If there is a time/date/meeting → mention it clearly
- Sound natural when spoken, not robotic
- MAX 2 sentences, under 40 words total
- Do NOT say "the email says" — just state the info directly

Email:
From: {sender}
Subject: {subject}
Content: {(body or subject)[:500]}

Voice summary (2 sentences max):"""

        resp = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=80,
        )
        summary = resp.choices[0].message.content.strip()
        # Clean up
        summary = re.sub(r'"', '', summary)
        full_speech = f"{intro} {summary}"
    except Exception as e:
        print(f"[JARVIS Voice] Summary error: {e}")
        # Fallback — basic voice notification
        full_speech = f"{intro} From {sender}. Subject: {subject}. I have auto-replied."

    print(f"[JARVIS] 🔊 Speaking: {full_speech}")
    jarvis_speak(full_speech)

TONE_PROMPTS = {
    "PLACEMENT": f"""You are JARVIS, the professional AI email assistant for {YOUR_NAME}.
Write a PROFESSIONAL and ENTHUSIASTIC reply to this placement/HR/recruiter email.
Rules:
- Sound genuinely excited about the opportunity
- Confirm availability and interest clearly
- Be polished, confident, and concise (4-5 sentences max)
- Sign off as: Best regards, {YOUR_NAME}
- Do NOT include subject line""",

    "COLLEGE": f"""You are JARVIS, the AI assistant for {YOUR_NAME}, a B.Tech IT student.
Write a FORMAL and RESPECTFUL reply to this college/professor/faculty email.
Rules:
- Use respectful language (Sir/Ma'am where appropriate)
- Acknowledge the email and respond appropriately
- Keep it concise and to the point (3-4 sentences)
- Sign off as: Regards, {YOUR_NAME}
- Do NOT include subject line""",

    "FAMILY": f"""You are JARVIS, the AI assistant for {YOUR_NAME}.
Write a WARM, PERSONAL, and LOVING reply to this family email.
Rules:
- Sound like Mukil himself — warm, caring, natural
- Use casual but loving language
- Keep it short and genuine (3-4 sentences)
- Sign off as: Love, {YOUR_NAME}
- Do NOT include subject line""",

    "FRIEND": f"""You are JARVIS, the AI assistant for {YOUR_NAME}.
Write a CASUAL, FRIENDLY, and FUN reply to this friend's email.
Rules:
- Sound like a real friend — casual, fun, natural Tamil-English mix okay
- Keep it short and chill (2-3 sentences)
- Match their energy from the email
- Sign off as: - {YOUR_NAME}
- Do NOT include subject line""",
}

def generate_auto_reply(sender: str, subject: str, body: str, category: str) -> str:
    """
    Generate a context-aware, tone-matched reply using llama-3.3-70b-versatile.
    Reads the FULL email content and replies meaningfully — not generic!
    """
    tone_instructions = {
        "PLACEMENT": f"""You are replying as {YOUR_NAME}, a B.Tech IT student.
Tone: Professional, enthusiastic, confident.
- Show genuine interest in the opportunity
- Directly address what the email says (interview invite? confirm it. test link? acknowledge it.)
- Confirm availability
- Sign off: Best regards, {YOUR_NAME}""",

        "COLLEGE": f"""You are replying as {YOUR_NAME}, a B.Tech IT student.
Tone: Formal, respectful, polite.
- Address the professor/faculty appropriately (Sir/Ma'am)
- Directly respond to what they said (assignment? confirm submission. exam? ask relevant question.)
- Keep it short and to the point
- Sign off: Regards, {YOUR_NAME}""",

        "FRIEND": f"""You are replying as {YOUR_NAME} to a friend's email.
Tone: Super casual, fun, natural — like texting a friend.
- READ the email carefully and reply to exactly what they said
- If they asked a question, answer it naturally
- Use casual language, can mix Tamil words like "da", "mapla", "super"
- Keep it short, real, and fun
- Sign off: - {YOUR_NAME}""",

        "FAMILY": f"""You are replying as {YOUR_NAME} to a family member's email.
Tone: Warm, caring, loving but natural.
- READ the email and reply to exactly what they said
- Sound like yourself — warm and genuine
- Keep it short and heartfelt
- Sign off: Love, {YOUR_NAME}""",
    }

    instruction = tone_instructions.get(category, tone_instructions["FRIEND"])

    prompt = f"""INSTRUCTIONS:
{instruction}

EMAIL TO REPLY TO:
From: {sender}
Subject: {subject}
Message: {(body or subject)[:1000]}

IMPORTANT RULES:
- Read the email carefully and reply to its ACTUAL content
- Do NOT give a generic reply — make it specific to what they wrote
- Do NOT include Subject line in your reply
- Do NOT add any preamble like "Here is my reply:" — just write the reply directly
- Keep it natural and human

Write the reply now:"""

    try:
        resp = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.6,
            max_tokens=300,
        )
        reply = resp.choices[0].message.content.strip()
        # Remove any accidental subject line prefix
        reply = re.sub(r"^(subject|re|dear|hello).*?:\n", "", reply, flags=re.IGNORECASE)
        return reply.strip()
    except Exception as e:
        print(f"[JARVIS] AI reply error: {e}")
        # Smart fallback based on subject
        if category == "FRIEND":
            return f"Hey da! Got your mail about '{subject}'. Will get back to you soon!\n\n- {YOUR_NAME}"
        elif category == "PLACEMENT":
            return f"Thank you for reaching out regarding '{subject}'. I am very interested and available to proceed.\n\nBest regards,\n{YOUR_NAME}"
        elif category == "COLLEGE":
            return f"Thank you for the email regarding '{subject}'. I have noted it and will act accordingly.\n\nRegards,\n{YOUR_NAME}"
        else:
            return f"Thank you for your email. I will get back to you soon.\n\n- {YOUR_NAME}"


# ══════════════════════════════════════════════════════════════
# 6. MEETING DETECTOR + AUTO JOIN
# ══════════════════════════════════════════════════════════════
def extract_meeting_info(subject: str, body: str):
    full_text = subject + "\n" + body
    meetings  = []
    for platform, pattern in MEETING_PLATFORMS.items():
        for link in re.findall(pattern, full_text, re.IGNORECASE):
            meeting = {"platform": platform, "link": link,
                       "datetime": None, "datetime_raw": None, "title": subject}
            pos    = full_text.lower().find(link[:30].lower())
            window = full_text[max(0, pos - 200): pos + 300]
            for dp in [
                r'\b(\d{1,2}[:/]\d{2}\s*(?:am|pm)?(?:\s*IST)?)\b',
                r'\b(\d{1,2}\s*(?:am|pm))\b',
                r'(\d{1,2}(?:st|nd|rd|th)?\s+\w+\s+202\d)',
                r'(\d{1,2}/\d{1,2}/202\d)',
                r'((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\s+\d{1,2},?\s+202\d)',
            ]:
                m = re.search(dp, window, re.IGNORECASE)
                if m:
                    try:
                        meeting["datetime"] = dateparser.parse(
                            m.group(1),
                            settings={"TIMEZONE": YOUR_TIMEZONE,
                                      "RETURN_AS_TIMEZONE_AWARE": True}
                        )
                    except Exception:
                        meeting["datetime_raw"] = m.group(1)
                    break
            meetings.append(meeting)
    return meetings


def schedule_meeting_alerts(meeting: dict):
    meeting_dt = meeting.get("datetime")
    platform   = meeting["platform"]
    title      = meeting["title"]
    link       = meeting["link"]

    if not meeting_dt:
        raw = meeting.get("datetime_raw", "unknown time")
        # Still show fullscreen even if time unclear
        notify("📅 Meeting Detected", f"{platform}: {title}\nTime: {raw}")
        fullscreen_popup(
            title=f"📅 Meeting Detected — {platform}",
            message=f"{title}\n\nTime mentioned: {raw}\nCheck your email for exact time!",
            meeting_link=link,
            countdown_sec=30,
        )
        return

    now   = datetime.now(pytz.timezone(YOUR_TIMEZONE))
    delta = (meeting_dt - now).total_seconds()
    if delta < 0:
        print(f"[JARVIS] Past meeting skipped: {title}")
        return

    time_str = meeting_dt.strftime("%I:%M %p")
    date_str = meeting_dt.strftime("%d %B %Y")

    print(f"[JARVIS] 📅 Scheduling alerts for {platform} at {time_str}")

    # Immediate confirmation popup
    fullscreen_popup(
        title=f"📅 Meeting Scheduled — {platform}",
        message=f"{title}\n\n🗓  Date : {date_str}\n⏰  Time : {time_str}\n\nI will alert you and auto-join!",
        meeting_link=link,
        countdown_sec=20,
    )

    def alert_60():
        notify("📅 Meeting in 1 Hour", f"{platform}: {title} at {time_str}")
        fullscreen_popup(
            title=f"⏰ 1 Hour Until {platform} Meeting",
            message=f"{title}\n\nAt {time_str}\n\nStart preparing!",
            meeting_link=link,
            countdown_sec=30,
        )

    def alert_30():
        notify("📅 Meeting in 30 Minutes!", f"{platform}: {title} at {time_str}")
        fullscreen_popup(
            title=f"⏰ 30 Minutes Until {platform} Meeting",
            message=f"{title}\n\nAt {time_str}\n\nGet ready now!",
            meeting_link=link,
            countdown_sec=30,
        )

    def alert_5():
        notify("🚨 Meeting in 5 Minutes!", f"{platform}: {title}", urgency=True)
        fullscreen_popup(
            title=f"🚨 5 MINUTES — {platform.upper()} MEETING NOW!",
            message=f"{title}\n\nAt {time_str}\n\nJoining automatically...",
            meeting_link=link,
            countdown_sec=60,
        )

    def alert_join():
        notify("🚀 JOINING MEETING NOW!", f"{platform}: {title}", urgency=True)
        fullscreen_popup(
            title=f"🚀 TIME TO JOIN — {platform.upper()}!",
            message=f"{title}\n\nMeeting is starting RIGHT NOW!\nClick JOIN or it will open automatically.",
            meeting_link=link,
            countdown_sec=15,
        )
        webbrowser.open(link)

    alerts = [
        (delta - 3600, alert_60,  "1-hour"),
        (delta - 1800, alert_30,  "30-min"),
        (delta - 300,  alert_5,   "5-min"),
        (delta,        alert_join, "JOIN"),
    ]
    for wait_sec, fn, label in alerts:
        if wait_sec > 0:
            t = threading.Timer(wait_sec, fn)
            t.daemon = True
            t.start()
            eta = (now + timedelta(seconds=wait_sec)).strftime("%I:%M %p")
            print(f"[JARVIS] ⏰ {label} alert → {eta}")


def add_to_calendar(calendar_service, meeting: dict):
    if not meeting.get("datetime") or not calendar_service:
        return
    end_dt = meeting["datetime"] + timedelta(hours=1)
    try:
        calendar_service.events().insert(
            calendarId="primary",
            body={
                "summary":     f"[JARVIS] {meeting['title']}",
                "description": f"{meeting['platform']} meeting\nLink: {meeting['link']}",
                "start": {"dateTime": meeting["datetime"].isoformat(), "timeZone": YOUR_TIMEZONE},
                "end":   {"dateTime": end_dt.isoformat(),              "timeZone": YOUR_TIMEZONE},
                "reminders": {"useDefault": False, "overrides": [
                    {"method": "popup", "minutes": 60},
                    {"method": "popup", "minutes": 10},
                ]},
            }
        ).execute()
        print(f"[JARVIS] 📆 Calendar: {meeting['title']}")
    except Exception as e:
        print(f"[JARVIS] Calendar error: {e}")


# ══════════════════════════════════════════════════════════════
# 7. CORE — PROCESS EACH EMAIL FULLY AUTOMATICALLY
# ══════════════════════════════════════════════════════════════
def process_email(gmail, calendar_service, msg_id):
    try:
        msg = gmail.users().messages().get(
            userId="me", id=msg_id, format="full"
        ).execute()
    except Exception as e:
        print(f"[JARVIS] Fetch error: {e}")
        return

    headers   = msg["payload"].get("headers", [])
    subject   = get_header(headers, "Subject") or "(No Subject)"
    sender    = get_header(headers, "From")
    body      = decode_body(msg["payload"])
    snippet   = msg.get("snippet", "")
    thread_id = msg.get("threadId")

    sender_email = extract_email_address(sender)

    # ── Classify ──
    category, is_urgent = classify_email(sender, subject, body or snippet)

    print(f"\n{'═'*58}")
    print(f"[JARVIS] 📧 [{category}{'⚡' if is_urgent else ''}] From: {sender_email}")
    print(f"         Subject: {subject}")

    # ── Skip NORMAL + BANK silently ──
    if category in ("NORMAL", "BANK"):
        if category == "BANK":
            notify(f"🏦 Bank Alert", f"{subject}\n{snippet[:80]}")
            print(f"[JARVIS] 🏦 Bank mail — notified, no reply.")
        else:
            print(f"[JARVIS] ⏭️  Normal mail — skipping silently.")
        mark_as_read(gmail, msg_id)
        return

    # ── Check if no-reply address ──
    if is_noreply(sender_email):
        print(f"[JARVIS] ⚠️  No-reply address detected — notifying only.")
        notify(f"[{category}] {subject[:40]}", f"From: {sender}\n{snippet[:100]}")
        mark_as_read(gmail, msg_id)
        return

    # ── HIGH PRIORITY — Notify + Auto Reply ──
    urgency_tag = " ⚡URGENT" if is_urgent else ""
    notify(
        title=f"[{category}{urgency_tag}] {subject[:40]}",
        message=f"From: {sender_email}\n{snippet[:100]}\n✍️ Auto-replying...",
        urgency=is_urgent,
    )

    # ── Voice Notification — Jarvis speaks the mail summary ──
    jarvis_summarize_and_speak(sender, subject, body or snippet, category, is_urgent)

    # ── Meeting Detection (link OR time mention) ──
    meetings = extract_meeting_info(subject, body or snippet)
    for meeting in meetings:
        print(f"[JARVIS] 📅 Meeting: {meeting['platform']} — {meeting['link']}")
        schedule_meeting_alerts(meeting)
        add_to_calendar(calendar_service, meeting)

    # ── Time-only detection (no link needed) ──
    # If no platform link found, still check for time/date mentions
    if not meetings:
        time_found = detect_time_reminder(subject, body or snippet)
        if time_found:
            print(f"[JARVIS] ⏰ Time reminder detected: {time_found}")
            schedule_time_reminder(title=subject, time_info=time_found, sender=sender_email)

    # ── Auto Reply ──
    if AUTO_REPLY_ENABLED.get(category, False):
        reply_text = generate_auto_reply(sender, subject, body or snippet, category)

        if reply_text:
            print(f"\n[JARVIS] 🤖 Auto-reply ({category} tone):")
            print(f"{'─'*50}")
            print(reply_text)
            print(f"{'─'*50}")

            sent = send_reply(gmail, sender_email, subject, reply_text, thread_id)

            if sent:
                print(f"\n{'█'*58}")
                print(f"  ✅ JARVIS AUTO-REPLIED!")
                print(f"{'█'*58}")
                print(f"  📧 To      : {sender_email}")
                print(f"  📌 Subject : Re: {subject}")
                print(f"  🎭 Tone    : {category}")
                print(f"  📝 Message :")
                print(f"{'─'*58}")
                print(reply_text)
                print(f"{'─'*58}\n")
                notify(
                    title=f"✅ JARVIS Replied [{category}]",
                    message=f"To: {sender_email}\n\n{reply_text[:150]}",
                )
            else:
                print(f"[JARVIS] ❌ Reply FAILED to {sender_email}")
                notify(
                    title=f"❌ Reply Failed [{category}]",
                    message=f"Could not send reply to {sender_email}",
                    urgency=True,
                )
        else:
            print(f"[JARVIS] ⚠️ Could not generate reply for {category}")

    mark_as_read(gmail, msg_id)


# ══════════════════════════════════════════════════════════════
# 8. CONTINUOUS MONITOR
# ══════════════════════════════════════════════════════════════
def run_monitor(gmail, calendar_service):
    print(f"\n{'═'*58}")
    print(f"  JARVIS — Full Auto Reply Bot ACTIVE")
    print(f"{'═'*58}")
    print(f"  ⚡ Instant mail detection via Gmail historyId!")
    print(f"  ✅ PLACEMENT → Professional auto reply")
    print(f"  ✅ COLLEGE   → Formal auto reply")
    print(f"  ✅ FAMILY    → Warm personal auto reply")
    print(f"  ✅ FRIEND    → Casual friendly auto reply")
    print(f"  ✅ BANK      → Notify only, no reply")
    print(f"  ✅ Meeting links → Auto-join scheduled")
    print(f"{'═'*58}\n")

    # ── Get starting historyId from Gmail ──
    profile      = gmail.users().getProfile(userId="me").execute()
    last_history = profile["historyId"]
    seen_ids     = set()

    print(f"[JARVIS] 📌 Starting historyId: {last_history}")

    # Morning digest
    def morning_digest():
        notify("☀️ Good Morning " + YOUR_NAME + "!",
               "JARVIS mail monitor is active and watching your inbox.")
        jarvis_speak(f"Good morning Mukil! JARVIS is active and watching your inbox.")
        print(f"[JARVIS] ☀️ Good morning {YOUR_NAME}!")

    schedule.every().day.at("08:00").do(morning_digest)

    while True:
        schedule.run_pending()
        try:
            # ── Poll Gmail history — only NEW changes since last check ──
            history_resp = gmail.users().history().list(
                userId="me",
                startHistoryId=last_history,
                historyTypes=["messageAdded"],
                labelId="INBOX",
            ).execute()

            changes = history_resp.get("history", [])

            if changes:
                for record in changes:
                    for msg_added in record.get("messagesAdded", []):
                        msg   = msg_added["message"]
                        mid   = msg["id"]
                        lbls  = msg.get("labelIds", [])

                        # Only process UNREAD INBOX messages
                        if "UNREAD" in lbls and "INBOX" in lbls and mid not in seen_ids:
                            seen_ids.add(mid)
                            print(f"[JARVIS] ⚡ New mail! Processing instantly...")
                            threading.Thread(
                                target=process_email,
                                args=(gmail, calendar_service, mid),
                                daemon=True,
                            ).start()

                # Update historyId to latest
                last_history = history_resp.get("historyId", last_history)

        except Exception as e:
            err = str(e)
            if "404" in err or "startHistoryId" in err:
                # historyId expired — reset
                profile      = gmail.users().getProfile(userId="me").execute()
                last_history = profile["historyId"]
                print(f"[JARVIS] 🔄 historyId reset: {last_history}")
            else:
                print(f"[JARVIS] Monitor error: {e}")

        time.sleep(5)   # lightweight 5s poll — historyId only changes when mail arrives


# ══════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("╔══════════════════════════════════════════════════════╗")
    print("║    JARVIS PRIME — Full Auto Reply Mail Bot          ║")
    print("╚══════════════════════════════════════════════════════╝\n")

    # Quick config check
    if GROQ_API_KEY == "your_groq_api_key_here":
        print("⚠️  WARNING: Add your GROQ_API_KEY in the config section!")
        print("   Fallback replies will be used until then.\n")

    gmail, calendar_service = authenticate()
    if not gmail:
        print("[JARVIS] Authentication failed. Exiting.")
        exit()

    run_monitor(gmail, calendar_service)
