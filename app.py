import streamlit as st
import pandas as pd
from datetime import date, timedelta
import os
import psycopg2
import psycopg2.extras
st.set_page_config(page_title="MediStore Pro", layout="wide", page_icon="💊", initial_sidebar_state="auto")

st.markdown("""<style>
#MainMenu {visibility: hidden !important;}
footer {visibility: hidden !important;}
[data-testid="stAppDeployButton"] {display: none !important;}
.stAppDeployButton {display: none !important;}
[data-testid="stStatusWidget"] {display: none !important;}
[data-testid="stToolbar"] {display: none !important;}
[data-testid="collapsedControl"] {display: flex !important; visibility: visible !important;}
header {visibility: visible !important;}

/* --- LOGIN PAGE PROFESSIONAL --- */
.login-card {background: white; padding: 28px 24px; border-radius: 18px; box-shadow: 0 10px 30px rgba(0,0,0,0.12); border: 1px solid #e8e8e8; margin-top: 10px;}
.login-title {text-align: center; font-size: 32px; font-weight: 800; color: #0f5132; margin: 0;}
.login-sub {text-align: center; color: #666; font-size: 14px; margin-top: 6px; margin-bottom: 18px;}

/* --- SIDEBAR PROFESSIONAL - GREEN --- */
[data-testid="stSidebar"] {background: linear-gradient(180deg, #0f5132 0%, #0b3d26 100%) !important;}
[data-testid="stSidebar"] * {color: white !important;}
[data-testid="stSidebar"] [data-testid="stRadio"] label {background: rgba(255,255,255,0.08) !important; padding: 10px 12px !important; border-radius: 10px !important; margin-bottom: 6px !important; border: 1px solid rgba(255,255,255,0.10) !important;}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {background: white !important; border: 1px solid white !important;}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) * {color: #0f5132 !important; font-weight: 700 !important;}
[data-testid="stSidebar"] button {background: #ff4d4d !important; color: white !important; border: none !important; border-radius: 10px !important; font-weight: 700 !important;}
@media (max-width: 768px) {.block-container {padding-top: 3rem !important; padding-left: 0.8rem !important; padding-right: 0.8rem !important; padding-bottom: 5rem !important;}}
</style>""", unsafe_allow_html=True)

# Database connection code...
def get_conn():
    db_url = None
    try:
        db_url = st.secrets["DATABASE_URL"]
    except Exception:
        db_url = os.environ.get("DATABASE_URL", "")
    if not db_url:
        st.error("DATABASE_URL nahi mili. Streamlit > Settings > Secrets me DATABASE_URL daalo.")
        st.stop()
    conn = psycopg2.connect(db_url)
    conn.autocommit = True
    return conn

conn = get_conn()
cur = conn.cursor()

# Tables creation code...
cur.execute("CREATE TABLE IF NOT EXISTS settings (id BIGSERIAL PRIMARY KEY, store_name TEXT, owner TEXT, phone TEXT, address TEXT, status TEXT DEFAULT 'Active', expiry_date TEXT, store_id TEXT)")
cur.execute("CREATE TABLE IF NOT EXISTS stock (id BIGSERIAL PRIMARY KEY, name TEXT, company TEXT, batch TEXT, qty DOUBLE PRECISION, buy_price DOUBLE PRECISION, sell_price DOUBLE PRECISION, expiry DATE, barcode TEXT, store_id TEXT)")
cur.execute("CREATE TABLE IF NOT EXISTS sales (id BIGSERIAL PRIMARY KEY, date DATE, item TEXT, qty DOUBLE PRECISION, price DOUBLE PRECISION, total DOUBLE PRECISION, customer TEXT, payment TEXT, store_id TEXT)")
cur.execute("CREATE TABLE IF NOT EXISTS purchase (id BIGSERIAL PRIMARY KEY, date DATE, item TEXT, qty DOUBLE PRECISION, total DOUBLE PRECISION, supplier TEXT, store_id TEXT)")
cur.execute("CREATE TABLE IF NOT EXISTS udhaar (id BIGSERIAL PRIMARY KEY, date DATE, customer TEXT, amount DOUBLE PRECISION, status TEXT, store_id TEXT)")
cur.execute("CREATE TABLE IF NOT EXISTS users (id BIGSERIAL PRIMARY KEY, username TEXT UNIQUE, password TEXT, role TEXT, store_id TEXT)")

# Function definitions...
def q(sql, params=None):
    c = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    c.execute(sql, params or ())
    return c

def fetchone(sql, params=None):
    c = q(sql, params)
    try:
        return c.fetchone()
    except Exception:
        return None

def fetchall(sql, params=None):
    c = q(sql, params)
    try:
        return c.fetchall()
    except Exception:
        return []

def exec_sql(sql, params=None):
    q(sql, params)

def read_sql(sql, conn_arg=None):
    return pd.read_sql(sql, conn)

# Default user and settings...
if not fetchone("SELECT * FROM users WHERE username='admin'"):
    exec_sql("INSERT INTO users (username,password,role,store_id) VALUES ('admin','admin123','admin','admin')")
if not fetchone("SELECT * FROM settings WHERE store_id='admin'"):
    exec_sql("INSERT INTO settings (store_name,owner,phone,address,status,expiry_date,store_id) VALUES ('Meri Medical Store','Shahzad','0300-0000000','Main Bazaar','Active',%s,'admin')", (str(date.today()+timedelta(days=30)),))

# Session state initialization...
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.role = ""
    st.session_state.store_id = ""
    st.session_state.username = ""

# Login page...
if not st.session_state.logged_in:
    st.markdown("<div style='text-align:center; padding-top:20px;'><div style='font-size:52px;'>💊</div><div class='login-title'>MediStore Pro</div><div class='login-sub'>Medical Store Ka Complete Hisab - Easy & Safe</div></div>", unsafe_allow_html=True)
    col1, col2, col3 = st.columns([1,2,1])
    with col2:
        with st.container(border=True):
            st.markdown("<h3 style='text-align:center; margin:0;'>🔐 Login Karo</h3><p style='text-align:center; color:#777; font-size:13px;'>Apna Username aur Password likho</p>", unsafe_allow_html=True)
            u = st.text_input("Username")
            p = st.text_input("Password", type="password")
            if st.button("Login ➜", use_container_width=True):
                user = fetchone("SELECT * FROM users WHERE username=%s AND password=%s", (u.strip(), p.strip()))
                if user:
                    st.session_state.logged_in = True
                    st.session_state.role = user[3]
                    st.session_state.store_id = user[4] if user[4] else user[1]
                    st.session_state.username = user[1]
                    st.rerun()
                else:
                    st.error("Username ya Password ghalat hai!")
        st.markdown("<p style='text-align:center; color:#999; font-size:12px; margin-top:14px;'>Made by Mr Shahzad | MediStore Pro<br>Support: 0347-1885780</p>", unsafe_allow_html=True)
    st.stop()

# Rest of the app code...

SID = st.session_state.store_id
s = fetchone("SELECT * FROM settings WHERE store_id=%s", (SID,))
if not s:
    exec_sql("INSERT INTO settings (store_name,owner,phone,address,status,expiry_date,store_id) VALUES (%s,%s,%s,%s,'Active',%s,%s)", (f"{SID} Store", SID, "0300-0000000", "Main Bazaar", str(date.today()+timedelta(days=30)), SID))
s = fetchone("SELECT * FROM settings WHERE store_id=%s", (SID,))
STORE_NAME, OWNER, PHONE, ADDRESS, STATUS, EXP_DATE = s[1], s[2], s[3], s[4], s[5], s[6]

if st.session_state.role == "store" and STATUS == "Inactive":
    st.error("⛔ Aapka Account Inactive Hai. Admin se rabta karen.")

if st.button("Logout"):
    st.session_state.logged_in = False; st.rerun()
st.stop()

st.sidebar.title(f"💊 {STORE_NAME}")
st.sidebar.caption(f"{OWNER} | {PHONE} | Role: {st.session_state.role.upper()}")

if st.session_state.role == "admin":
    menu = st.sidebar.radio("Admin Menu", ["🛡️ Admin Panel"])
else:
    menu = st.sidebar.radio("Menu", ["🏠 Dashboard", "💊 Stock
```