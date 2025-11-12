"""
Digital Wellbeing Tracker (Streamlit)
Save as: digital_wellbeing_app.py
Run: pip install -r requirements.txt
     streamlit run digital_wellbeing_app.py
"""

from datetime import datetime, timedelta
import streamlit as st
import pandas as pd
import uuid
import io

st.set_page_config(page_title="Digital Wellbeing Tracker", layout="wide")

# ---------- Helpers ----------
def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def duration_minutes(start, end):
    return (pd.to_datetime(end) - pd.to_datetime(start)).total_seconds() / 60.0

def load_sessions():
    if "sessions" not in st.session_state:
        st.session_state.sessions = pd.DataFrame(columns=[
            "id", "start", "end", "app", "category", "notes", "duration_min"
        ])
    return st.session_state.sessions

def save_sessions(df):
    st.session_state.sessions = df.copy()

def add_session(start, end, app, category, notes=""):
    df = load_sessions()
    sid = str(uuid.uuid4())
    dur = round(duration_minutes(start, end), 2)
    new = {"id": sid, "start": start, "end": end, "app": app, "category": category, "notes": notes, "duration_min": dur}
    df = pd.concat([df, pd.DataFrame([new])], ignore_index=True)
    save_sessions(df)

def export_csv(df):
    return df.to_csv(index=False).encode("utf-8")

# ---------- UI ----------
st.title("📱 Digital Wellbeing Tracker — Streamlit Demo")
st.markdown("Track sessions (start/stop), analyze screen-time by app/category, set daily limits and use a focus timer. Designed for college demo and extension.")

# Left column: Manual logging & live timer
left, mid, right = st.columns([1,1,1])

with left:
    st.header("Manual Session Logger")
    with st.form("manual_form"):
        app_name = st.text_input("App / Activity name", value="browser")
        category = st.selectbox("Category", ["Social", "Study", "Productivity", "Entertainment", "Other"])
        start_time = st.datetime_input("Start time", value=datetime.now() - timedelta(minutes=5))
        end_time = st.datetime_input("End time", value=datetime.now())
        notes = st.text_area("Notes (optional)", height=50)
        submitted = st.form_submit_button("Add session")
        if submitted:
            if end_time <= start_time:
                st.error("End time must be after start time.")
            else:
                add_session(start_time.strftime("%Y-%m-%d %H:%M:%S"),
                            end_time.strftime("%Y-%m-%d %H:%M:%S"),
                            app_name, category, notes)
                st.success("Session added.")

    st.markdown("---")
    st.header("Live Timer")
    if "live_running" not in st.session_state:
        st.session_state.live_running = False
    if "live_start" not in st.session_state:
        st.session_state.live_start = None
    live_app = st.text_input("Current activity (live)", value="reading")
    live_cat = st.selectbox("Live category", ["Study","Productivity","Social","Entertainment","Other"], key="live_cat")
    col1, col2 = st.columns(2)
    if st.session_state.live_running:
        if col1.button("Stop live session"):
            st.session_state.live_running = False
            add_session(st.session_state.live_start.strftime("%Y-%m-%d %H:%M:%S"),
                        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        live_app, live_cat, notes="live session")
            st.success("Live session saved.")
    else:
        if col2.button("Start live session"):
            st.session_state.live_running = True
            st.session_state.live_start = datetime.now()
            st.info(f"Started: {st.session_state.live_start.strftime('%H:%M:%S')}")

    if st.session_state.live_running:
        elapsed = (datetime.now() - st.session_state.live_start).total_seconds()
        st.metric("Live time (mins)", f"{elapsed/60:.2f}")

# Middle column: Analytics & controls
with mid:
    st.header("Analytics")
    df = load_sessions()
    if df.empty:
        st.info("No sessions yet. Add sessions on the left or import CSV.")
    else:
        # date filter
        df["start_dt"] = pd.to_datetime(df["start"])
        df["end_dt"] = pd.to_datetime(df["end"])
        min_date = df["start_dt"].min().date()
        max_date = df["end_dt"].max().date()
        date_range = st.date_input("Filter dates", value=(min_date, max_date))
        if isinstance(date_range, tuple) and len(date_range) == 2:
            sdate, edate = date_range
            mask = (df["start_dt"].dt.date >= sdate) & (df["end_dt"].dt.date <= edate)
            view = df.loc[mask].copy()
        else:
            view = df.copy()

        st.subheader("Summary")
        total_min = round(view["duration_min"].sum(),2)
        st.metric("Total screen time (minutes)", f"{total_min}")
        by_app = view.groupby("app")["duration_min"].sum().sort_values(ascending=False)
        by_cat = view.groupby("category")["duration_min"].sum().sort_values(ascending=False)
        st.write("Top apps by time:")
        st.dataframe(by_app.reset_index().rename(columns={"duration_min":"minutes"}).head(8), height=200)
        st.write("Time by category:")
        st.dataframe(by_cat.reset_index().rename(columns={"duration_min":"minutes"}), height=150)

        st.markdown("**Visualizations**")
        # simple line chart of daily totals
        daily = view.copy()
        daily["date"] = daily["start_dt"].dt.date
        daily_agg = daily.groupby("date")["duration_min"].sum().reset_index()
        st.line_chart(daily_agg.rename(columns={"date":"index"}).set_index("date"))

        # pie for categories
        if not by_cat.empty:
            st.table(by_cat.reset_index().rename(columns={"duration_min":"minutes"}).head(6))

    st.markdown("---")
    st.header("Import / Export")
    uploaded = st.file_uploader("Import sessions CSV (id,start,end,app,category,notes,duration_min)", type=["csv"])
    if uploaded:
        try:
            imp = pd.read_csv(uploaded)
            # basic validation
            required = {"id","start","end","app","category","duration_min"}
            if required.issubset(set(imp.columns)):
                df_all = pd.concat([load_sessions(), imp], ignore_index=True).drop_duplicates(subset=["id"])
                save_sessions(df_all)
                st.success("Imported sessions.")
            else:
                st.error("CSV missing required columns.")
        except Exception as e:
            st.error("Failed to read CSV: " + str(e))

    if st.button("Export sessions as CSV"):
        df = load_sessions()
        if df.empty:
            st.warning("No sessions to export.")
        else:
            b = export_csv(df)
            st.download_button("Download CSV", data=b, file_name="sessions_export.csv", mime="text/csv")

# Right column: Focus Timer & Settings
with right:
    st.header("Focus Timer (Pomodoro-like)")
    if "focus_running" not in st.session_state:
        st.session_state.focus_running = False
    focus_mins = st.number_input("Focus length (min)", min_value=5, max_value=180, value=25)
    break_mins = st.number_input("Break length (min)", min_value=1, max_value=60, value=5)
    colf1, colf2 = st.columns(2)
    if st.session_state.focus_running:
        if colf1.button("Stop Timer"):
            st.session_state.focus_running = False
            st.success("Timer stopped.")
    else:
        if colf2.button("Start Timer"):
            st.session_state.focus_running = True
            st.session_state.focus_end = datetime.now() + timedelta(minutes=focus_mins)
            st.info(f"Focus ends at {st.session_state.focus_end.strftime('%H:%M:%S')}")

    if st.session_state.focus_running:
        remaining = st.session_state.focus_end - datetime.now()
        if remaining.total_seconds() <= 0:
            st.session_state.focus_running = False
            st.balloons()
            st.success("Focus session ended — take a break!")
        else:
            st.metric("Time remaining", f"{int(remaining.total_seconds()//60)} min {int(remaining.total_seconds()%60)} sec")

    st.markdown("---")
    st.header("Daily limits & Alerts")
    if "daily_limits" not in st.session_state:
        st.session_state.daily_limits = {"total_min": 240}  # default 4 hours
    total_limit = st.number_input("Daily total limit (minutes)", min_value=10, max_value=1440, value=st.session_state.daily_limits.get("total_min",240))
    if st.button("Save limits"):
        st.session_state.daily_limits["total_min"] = int(total_limit)
        st.success("Saved daily limit.")

    # check limit against today
    df = load_sessions()
    if not df.empty:
        today = datetime.now().date()
        df["start_dt"] = pd.to_datetime(df["start"])
        today_min = df.loc[df["start_dt"].dt.date == today, "duration_min"].sum()
        st.write(f"Today's logged minutes: **{round(today_min,2)}** / {st.session_state.daily_limits['total_min']}")
        if today_min >= st.session_state.daily_limits["total_min"]:
            st.warning("⚠️ You have reached or exceeded your daily limit!")
        elif today_min >= 0.8 * st.session_state.daily_limits["total_min"]:
            st.info("🔔 You're close to your daily limit (≥80%).")

st.markdown("---")
st.subheader("Sessions table (editable demo)")
df = load_sessions()
if df.empty:
    st.write("No sessions yet.")
else:
    # show table and allow deletion
    st.dataframe(df.drop(columns=["start_dt","end_dt"], errors="ignore").sort_values(by="start", ascending=False).reset_index(drop=True), height=300)
    to_delete = st.text_input("To delete a session, paste its id here and click Delete", value="")
    if st.button("Delete session by id"):
        if to_delete.strip() == "":
            st.warning("Provide an id.")
        else:
            df2 = df[df["id"] != to_delete.strip()]
            if len(df2) == len(df):
                st.error("ID not found.")
            else:
                save_sessions(df2)
                st.success("Deleted.")

st.markdown("### How to demo / test this app")
st.markdown("""
- Use **Manual Logger** to create multiple sessions (simulate different apps and categories for different dates).
- Use **Live Timer** to simulate a running session you later stop to save.
- Import a CSV (or export your sessions) to show persistent data.
- Use Focus Timer to demo attention management.
- Point out the daily limit warnings during viva.
""")

st.markdown("### Sample CSV (for import)")
sample_csv = """id,start,end,app,category,notes,duration_min
1111,2025-11-10 09:00:00,2025-11-10 10:00:00,chrome,Productivity,studying,60
2222,2025-11-10 10:05:00,2025-11-10 11:00:00,instagram,Social,scrolling,55
3333,2025-11-11 20:00:00,2025-11-11 21:30:00,netflix,Entertainment,relax,90
"""
st.code(sample_csv, language="csv")
