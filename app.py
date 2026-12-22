import base64
from datetime import date, timedelta
from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Jarurat Care Hiring Tracker", page_icon="🤝", layout="wide")

SOURCES = ["College", "LinkedIn", "Referral", "Naukri", "Internshala", "Indeed", "NGO job board", "Social media"]
STAGES = ["Applied", "Screening", "Internship", "Interview", "Offer", "Closed"]
OFFERS = ["Not yet", "Pending", "Accepted", "Declined", "Rejected"]
DATES = ["Job posted", "Offer date", "Joined", "Left"]
COLS = ["Candidate", "Role", "Source", "Stage", "Offer", *DATES, "Cost (INR)", "Converted intern"]


def clean(df):
    df = df.reindex(columns=COLS)
    for c in DATES:
        df[c] = pd.to_datetime(df[c], errors="coerce")
    df["Cost (INR)"] = pd.to_numeric(df["Cost (INR)"], errors="coerce").fillna(0)
    df["Converted intern"] = df["Converted intern"].astype(str).str.lower().eq("true")
    return df


def sample():
    t = date.today()
    d = lambda n: t - timedelta(days=n)
    rows = [
        ["Candidate A", "Intern", "College", "Interview", "Not yet", d(20), None, None, None, 500, False],
        ["Candidate B", "Coordinator", "LinkedIn", "Closed", "Accepted", d(260), d(230), d(220), None, 3000, False],
        ["Candidate C", "Intern", "Referral", "Screening", "Not yet", d(10), None, None, None, 0, False],
        ["Candidate D", "Associate", "Naukri", "Closed", "Rejected", d(60), None, None, None, 1500, False],
    ]
    return clean(pd.DataFrame(rows, columns=COLS))


def to_csv(df):
    return df.to_csv(index=False).encode("utf-8-sig")


s = st.session_state
s.setdefault("df", sample())
s.setdefault("version", 0)
s.setdefault("feedback", [])

ASSETS = Path(__file__).parent / "assets"


def b64(name):
    for path in (ASSETS / name, ASSETS.parent / name):
        if path.exists():
            return base64.b64encode(path.read_bytes()).decode()
    st.warning(f"Image missing: upload {name} to your repository.")
    return ""


st.markdown(f"""<style>
.stApp {{background: url("data:image/jpeg;base64,{b64('bg_desktop.jpg')}") center right / cover fixed;}}
[data-testid="stHeader"] {{background: transparent;}}
[data-testid="stForm"], [data-testid="stExpander"], [data-testid="stMetric"] {{
    background: rgba(255,255,255,.85); border-radius: 12px;}}
[data-testid="stMetric"] {{padding: 12px;}}
.brand {{display: flex; align-items: center; gap: 16px; margin-bottom: 12px;}}
.brand img {{width: 90px;}}
.brand h1 {{font-size: clamp(1.4rem, 4vw, 2.5rem); margin: 0; padding: 0;}}
@media (max-width: 700px) {{
    .stApp {{background: url("data:image/jpeg;base64,{b64('bg_mobile.jpg')}") center bottom / cover;}}
    .block-container {{padding: 3.5rem 1rem 2rem;}}
    .brand img {{width: 64px;}}
    [data-testid="stMetric"] {{padding: 8px 12px;}}
}}
</style>
<div class="brand"><img src="data:image/png;base64,{b64('logo.png')}" alt="Jarurat Care logo">
<h1>Hiring tracker</h1></div>""", unsafe_allow_html=True)

tab_list, tab_dash, tab_feed = st.tabs(["Candidates", "Dashboard", "Feedback"])

with tab_list:
    df = st.data_editor(
        s.df, key=f"editor{s.version}", num_rows="dynamic", hide_index=True, width="stretch",
        column_config={
            "Source": st.column_config.SelectboxColumn(options=SOURCES),
            "Stage": st.column_config.SelectboxColumn(options=STAGES),
            "Offer": st.column_config.SelectboxColumn(options=OFFERS),
            **{c: st.column_config.DateColumn() for c in DATES},
        },
    )
    df = clean(df)

    with st.expander("Add a candidate"):
        with st.form("add", clear_on_submit=True):
            a, b, c, d = st.columns(4)
            name = a.text_input("Name")
            role = b.selectbox("Role", ["Intern", "Associate", "Coordinator", "Lead"])
            source = c.selectbox("Source", SOURCES)
            posted = d.date_input("Job posted")
            if st.form_submit_button("Add candidate"):
                if name.strip():
                    new = clean(pd.DataFrame([{"Candidate": name.strip(), "Role": role, "Source": source,
                                               "Stage": "Applied", "Offer": "Not yet", "Job posted": posted}]))
                    s.df = pd.concat([df, new], ignore_index=True)
                    s.version += 1
                    st.rerun()
                else:
                    st.error("Enter the candidate's name.")

    st.download_button("Download CSV", to_csv(df), "candidates.csv", "text/csv")
    up = st.file_uploader("Load a saved CSV", type="csv")
    if up and st.button("Replace table with this file"):
        s.df = clean(pd.read_csv(up, encoding="utf-8-sig"))
        s.version += 1
        st.rerun()

with tab_dash:
    offers = df[df["Offer"].isin(["Accepted", "Declined"])]
    hired = df[df["Offer"] == "Accepted"]
    days = (df["Offer date"] - df["Job posted"]).dt.days.dropna()
    old = hired[hired["Joined"] <= pd.Timestamp.today() - pd.Timedelta(days=183)]
    stayed = old["Left"].isna() | ((old["Left"] - old["Joined"]).dt.days >= 183)
    interns = int((df["Role"] == "Intern").sum() + df["Converted intern"][df["Role"] != "Intern"].sum())

    def pct(part, whole):
        return f"{part / whole:.0%}" if whole else "No data"

    m = st.columns(5)
    m[0].metric("Time to hire", f"{days.mean():.0f} days" if len(days) else "No data")
    m[1].metric("Offer acceptance", pct(len(hired), len(offers)))
    m[2].metric("Interns converted", pct(df["Converted intern"].sum(), interns))
    m[3].metric("6-month retention", pct(stayed.sum(), len(old)))
    m[4].metric("Cost per hire", f"₹{df['Cost (INR)'].sum() / len(hired):,.0f}" if len(hired) else "No data")

    left, right = st.columns(2)
    left.subheader("Candidates by stage")
    left.bar_chart(df["Stage"].value_counts())
    right.subheader("Hires by source")
    if len(hired):
        right.bar_chart(hired["Source"].value_counts())
    else:
        right.info("Mark an offer as Accepted to see which sources work.")

with tab_feed:
    with st.form("survey", clear_on_submit=True):
        kind = st.selectbox("Survey type", ["Candidate after interview", "30-day check-in", "60-day check-in",
                                            "90-day check-in", "Exit interview"])
        score = st.slider("Rating (1 = poor, 5 = great)", 1, 5, 3)
        note = st.text_area("Comments")
        if st.form_submit_button("Save feedback"):
            s.feedback.append({"Date": date.today(), "Survey": kind, "Rating": score, "Comments": note})
            st.success("Feedback saved.")
    if s.feedback:
        fb = pd.DataFrame(s.feedback)
        st.metric("Average rating", f"{fb['Rating'].mean():.1f} / 5")
        st.dataframe(fb, hide_index=True, width="stretch")
        st.download_button("Download feedback CSV", to_csv(fb), "feedback.csv", "text/csv")
    else:
        st.info("No feedback yet. Submit the form to add the first response.")
