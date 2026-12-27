import streamlit as st
import pandas as pd
from datetime import date, timedelta
import os
import psycopg2
import psycopg2.extras

st.set_page_config(page_title="MediStore Pro", layout="wide", page_icon="💊", initial_sidebar_state="auto")

st.markdown("""<style>
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
.login-title {text-align: center; font-size: 32px; font-weight: 800; color: white; margin: 0;}
.login-sub {text-align: center; color: #e0f2e7; font-size: 14px; margin-top: 6px; margin-bottom: 18px;}
[data-testid="stSidebar"] {background: linear-gradient(180deg, #0f5132 0%, #0b3d26 100%) !important;}
[data-testid="stSidebar"] * {color: white !important;}
[data-testid="stSidebar"] [data-testid="stRadio"] label {background: rgba(255,255,255,0.08) !important; padding: 10px 12px !important; border-radius: 10px !important; margin-bottom: 6px !important; border: 1px solid rgba(255,255,255,0.10) !important;}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {background: white !important; border: 1px solid white !important;}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) * {color: #0f5132 !important; font-weight: 700 !important;}
[data-testid="stSidebar"] button {background: #ff4d4d !important; color: white !important; border: none !important; border-radius: 10px !important; font-weight: 700 !important;}
@media (max-width: 768px) {.block-container {padding-top: 3rem !important; padding-left: 0.8rem !important; padding-right: 0.8rem !important; padding-bottom: 5rem !important;}}
</style>""", unsafe_allow_html=True)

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
cur.execute("CREATE TABLE IF NOT EXISTS settings (id BIGSERIAL PRIMARY KEY, store_name TEXT, owner TEXT, phone TEXT, address TEXT, status TEXT DEFAULT 'Active', expiry_date TEXT, store_id TEXT)")
cur.execute("CREATE TABLE IF NOT EXISTS stock (id BIGSERIAL PRIMARY KEY, name TEXT, company TEXT, batch TEXT, qty DOUBLE PRECISION, buy_price DOUBLE PRECISION, sell_price DOUBLE PRECISION, expiry DATE, barcode TEXT, store_id TEXT)")
cur.execute("CREATE TABLE IF NOT EXISTS sales (id BIGSERIAL PRIMARY KEY, date DATE, item TEXT, qty DOUBLE PRECISION, price DOUBLE PRECISION, total DOUBLE PRECISION, customer TEXT, payment TEXT, store_id TEXT)")
cur.execute("CREATE TABLE IF NOT EXISTS purchase (id BIGSERIAL PRIMARY KEY, date DATE, item TEXT, qty DOUBLE PRECISION, total DOUBLE PRECISION, supplier TEXT, store_id TEXT)")
cur.execute("CREATE TABLE IF NOT EXISTS udhaar (id BIGSERIAL PRIMARY KEY, date DATE, customer TEXT, amount DOUBLE PRECISION, status TEXT, store_id TEXT)")
cur.execute("CREATE TABLE IF NOT EXISTS users (id BIGSERIAL PRIMARY KEY, username TEXT UNIQUE, password TEXT, role TEXT, store_id TEXT)")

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

if not fetchone("SELECT * FROM users WHERE username='admin'"):
    exec_sql("INSERT INTO users (username,password,role,store_id) VALUES ('admin','admin123','admin','admin')")

if not fetchone("SELECT * FROM settings WHERE store_id='admin'"):
    exec_sql("INSERT INTO settings (store_name,owner,phone,address,status,expiry_date,store_id) VALUES ('Meri Medical Store','Shahzad','0300-0000000','Main Bazaar','Active',%s,'admin')", (str(date.today()+timedelta(days=30)),))

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.role = ""
    st.session_state.store_id = ""
    st.session_state.username = ""

if not st.session_state.logged_in:
    st.markdown("<div style='text-align:center; padding:30px 10px; background: linear-gradient(135deg, #0f5132, #198754); border-radius: 18px;'><div style='font-size:52px;'>💊</div><div class='login-title'>MediStore Pro</div><div class='login-sub'>Medical Store Ka Complete Hisab - Easy & Safe</div></div>", unsafe_allow_html=True)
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

SID = st.session_state.store_id
s = fetchone("SELECT * FROM settings WHERE store_id=%s", (SID,))
if not s:
    exec_sql("INSERT INTO settings (store_name,owner,phone,address,status,expiry_date,store_id) VALUES (%s,%s,%s,%s,'Active',%s,%s)", (f"{SID} Store", SID, "0300-0000000", "Main Bazaar", str(date.today()+timedelta(days=30)), SID))
    s = fetchone("SELECT * FROM settings WHERE store_id=%s", (SID,))

STORE_NAME, OWNER, PHONE, ADDRESS, STATUS, EXP_DATE = s[1], s[2], s[3], s[4], s[5], s[6]

if st.session_state.role == "store" and STATUS == "Inactive":
    st.error("⛔ Aapka Account Inactive Hai. Admin se rabta karen.")
    if st.button("Logout"):
        st.session_state.logged_in = False
        st.rerun()
    st.stop()

st.sidebar.title(f"💊 {STORE_NAME}")
st.sidebar.caption(f"{OWNER} | {PHONE} | Role: {st.session_state.role.upper()}")
if st.session_state.role == "admin":
    menu = st.sidebar.radio("Admin Menu", ["🛡️ Admin Panel"])
else:
    menu = st.sidebar.radio("Menu", ["🏠 Dashboard", "💊 Stock", "🛒 Sale", "📦 Purchase", "📒 Udhaar", "📊 Report", "⚙️ Store Setting", "💾 Backup"])
st.sidebar.markdown("---")
st.sidebar.caption("Made by Mr Shahzad 💊")
if st.sidebar.button("🚪 Logout"):
    st.session_state.logged_in = False
    st.rerun()

if menu == "🛡️ Admin Panel":
    st.title("🛡️ Admin Panel - Shahzad Bhai")
    st.info("Yahan se tum saare stores ko control karoge.")
    c1, c2, c3 = st.columns(3)
    total_sale = fetchone("SELECT COALESCE(SUM(total),0) FROM sales")[0]
    total_stock_val = fetchone("SELECT COALESCE(SUM(qty*buy_price),0) FROM stock")[0]
    total_udhaar = fetchone("SELECT COALESCE(SUM(amount),0) FROM udhaar WHERE status='Pending'")[0]
    c1.metric("Total Sale (All Stores)", f"Rs {total_sale:,.0f}")
    c2.metric("Stock Value (All Stores)", f"Rs {total_stock_val:,.0f}")
    c3.metric("Total Udhaar (All Stores)", f"Rs {total_udhaar:,.0f}")
    st.subheader("🏪 Saare Stores - List")
    users_df = read_sql("SELECT username as Username, role as Role, store_id as Store_ID FROM users ORDER BY id")
    st.dataframe(users_df, use_container_width=True, hide_index=True)
    st.subheader("➕ Naya Store / Customer Add Karo")
    with st.container(border=True):
        with st.form("new_store"):
            nu = st.text_input("Naya Username - jese ali_store")
            np = st.text_input("Naya Password - jese ali123")
            nname = st.text_input("Store Ka Naam - jese Ali Medical Store")
            nowner = st.text_input("Owner Ka Naam - jese Ali")
            nphone = st.text_input("Phone")
            if st.form_submit_button("✅ Naya Store Banao", use_container_width=True):
                if nu and np and nname:
                    if fetchone("SELECT * FROM users WHERE username=%s", (nu.strip(),)):
                        st.error("Ye username pehle se hai!")
                    else:
                        exec_sql("INSERT INTO users (username,password,role,store_id) VALUES (%s,%s,'store',%s)", (nu.strip(), np.strip(), nu.strip()))
                        exec_sql("INSERT INTO settings (store_name,owner,phone,address,status,expiry_date,store_id) VALUES (%s,%s,%s,'Main Bazaar','Active',%s,%s)", (nname, nowner, nphone, str(date.today()+timedelta(days=30)), nu.strip()))
                        st.success(f"Ho gaya! Login: {nu.strip()} / {np.strip()}")
                        st.rerun()
                else:
                    st.error("Username, Password aur Store Naam zaroori hai")
    st.subheader("Kisi Bhi Store Ko Active / Inactive Karo")
    all_stores = read_sql("SELECT store_id, store_name, owner, status, expiry_date FROM settings ORDER BY id")
    if len(all_stores) > 0:
        sel_store = st.selectbox("Konsa Store?", all_stores['store_id'].tolist(), format_func=lambda x: f"{all_stores[all_stores['store_id']==x].iloc[0]['store_name']} - {x} - {all_stores[all_stores['store_id']==x].iloc[0]['status']}")
        b1, b2 = st.columns(2)
        if b1.button("✅ Active Kar Do", use_container_width=True):
            exec_sql("UPDATE settings SET status='Active' WHERE store_id=%s", (sel_store,))
            st.success("Active ho gaya!")
            st.rerun()
        if b2.button("⛔ Inactive Kar Do", use_container_width=True):
            exec_sql("UPDATE settings SET status='Inactive' WHERE store_id=%s", (sel_store,))
            st.warning("Inactive ho gaya!")
            st.rerun()
    st.subheader("Password Change Karo")
    with st.form("pass_change"):
        ch_user = st.selectbox("Kis Ka Password Change Karna Hai?", [r[0] for r in fetchall("SELECT username FROM users")])
        new_pass = st.text_input("Naya Password", type="password")
        if st.form_submit_button("Password Change Karo"):
            if new_pass:
                exec_sql("UPDATE users SET password=%s WHERE username=%s", (new_pass, ch_user))
                st.success(f"{ch_user} ka password change ho gaya!")

if menu == "🏠 Dashboard":
    st.markdown(f"""<div style="background: linear-gradient(90deg, #0f5132, #198754); padding: 18px 20px; border-radius: 14px; color: white;"><h2 style="margin:0; color:white;">💊 {STORE_NAME}</h2><p style="margin:4px 0 0 0; opacity:0.9; font-size:14px;">{OWNER} &nbsp;|&nbsp; {PHONE} &nbsp;|&nbsp; {ADDRESS} &nbsp;|&nbsp; 📅 {date.today().strftime('%d %B %Y')}</p></div>""", unsafe_allow_html=True)
    st.write("")
    today = str(date.today())
    total_stock = fetchone("SELECT COUNT(*), COALESCE(SUM(qty),0), COALESCE(SUM(qty*buy_price),0) FROM stock WHERE store_id=%s", (SID,))
    today_sale = fetchone("SELECT COALESCE(SUM(total),0), COUNT(*) FROM sales WHERE date=%s AND store_id=%s", (today, SID))
    month_sale = fetchone("SELECT COALESCE(SUM(total),0) FROM sales WHERE to_char(date,'YYYY-MM')=%s AND store_id=%s", (today[:7], SID))[0]
    month_pur = fetchone("SELECT COALESCE(SUM(total),0) FROM purchase WHERE to_char(date,'YYYY-MM')=%s AND store_id=%s", (today[:7], SID))[0]
    total_udhaar = fetchone("SELECT COALESCE(SUM(amount),0) FROM udhaar WHERE status='Pending' AND store_id=%s", (SID,))[0]
    low_stock = fetchone("SELECT COUNT(*) FROM stock WHERE qty <= 10 AND store_id=%s", (SID,))[0]
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(f"""<div style="background:#e8f5e9; padding:14px; border-radius:12px; border-left:5px solid #198754;"><p style="margin:0; font-size:13px; color:#555;">Aaj Ki Sale</p><h3 style="margin:4px 0 0 0;">Rs {today_sale[0]:,.0f}</h3><p style="margin:2px 0 0 0; font-size:12px; color:#198754;">{today_sale[1]} Bills Today</p></div>""", unsafe_allow_html=True)
    with c2:
        st.markdown(f"""<div style="background:#e3f2fd; padding:14px; border-radius:12px; border-left:5px solid #0d6efd;"><p style="margin:0; font-size:13px; color:#555;">Is Mahine Ki Sale</p><h3 style="margin:4px 0 0 0;">Rs {month_sale:,.0f}</h3><p style="margin:2px 0 0 0; font-size:12px; color:#0d6efd;">Profit: Rs {month_sale-month_pur:,.0f}</p></div>""", unsafe_allow_html=True)
    with c3:
        st.markdown(f"""<div style="background:#fff3cd; padding:14px; border-radius:12px; border-left:5px solid #ffc107;"><p style="margin:0; font-size:13px; color:#555;">Total Stock Value</p><h3 style="margin:4px 0 0 0;">Rs {total_stock[2]:,.0f}</h3><p style="margin:2px 0 0 0; font-size:12px; color:#856404;">{total_stock[0]} Items | {int(total_stock[1])} Qty</p></div>""", unsafe_allow_html=True)
    with c4:
        st.markdown(f"""<div style="background:#fde8e8; padding:14px; border-radius:12px; border-left:5px solid #dc3545;"><p style="margin:0; font-size:13px; color:#555;">Udhaar Baqi</p><h3 style="margin:4px 0 0 0;">Rs {total_udhaar:,.0f}</h3><p style="margin:2px 0 0 0; font-size:12px; color:#dc3545;">Low Stock: {low_stock} Items</p></div>""", unsafe_allow_html=True)
    st.write("")
    left, right = st.columns([2, 1])
    with left:
        today_pur = fetchone("SELECT COALESCE(SUM(total),0) FROM purchase WHERE date=%s AND store_id=%s", (today, SID))[0]
        today_profit = today_sale[0] - today_pur
        st.markdown(f"""<div style="background:#e8f5e9; padding:16px; border-radius:12px; border:1px solid #198754;"><p style="margin:0; font-size:13px; color:#555;">💰 Aaj Ka Profit</p><h2 style="margin:4px 0 0 0; color:#0f5132;">Rs {today_profit:,.0f}</h2><p style="margin:4px 0 0 0; font-size:12px; color:#555;">Aaj Sale: Rs {today_sale[0]:,.0f} | Aaj Purchase: Rs {today_pur:,.0f}</p></div>""", unsafe_allow_html=True)
        st.write("")
        st.subheader("🏆 Top 5 Bikne Wali Dawaiyan")
        top_df = read_sql(f"SELECT item as Dawai, SUM(qty) as Qty, SUM(total) as Total FROM sales WHERE store_id='{SID}' GROUP BY item ORDER BY Qty DESC LIMIT 5")
        if len(top_df) == 0:
            st.info("Abhi koi sale nahi hai.")
        else:
            st.dataframe(top_df, use_container_width=True, hide_index=True)
        st.subheader("🧾 Aaj Ki Aakhri 5 Sales")
        recent = read_sql(f"SELECT item as Dawai, qty as Qty, total as Total, customer as Customer, payment as Payment FROM sales WHERE date='{today}' AND store_id='{SID}' ORDER BY id DESC LIMIT 5")
        if len(recent) == 0:
            st.caption("Aaj abhi tak koi sale nahi hui.")
        else:
            st.dataframe(recent, use_container_width=True, hide_index=True)
    with right:
        st.subheader("⚠️ Zaroori Alerts")
        if low_stock > 0:
            low_df = read_sql(f"SELECT name as Dawai, qty as Bachi FROM stock WHERE qty <= 10 AND store_id='{SID}' ORDER BY qty")
            st.error(f"{low_stock} Dawaiyan khatam hone wali hain!")
            st.dataframe(low_df, use_container_width=True, hide_index=True)
        else:
            st.success("Stock theek hai.")
        exp = read_sql(f"SELECT name as Dawai, expiry as Expiry FROM stock WHERE expiry <= CURRENT_DATE + INTERVAL '30 days' AND store_id='{SID}' ORDER BY expiry LIMIT 5")
        if len(exp) > 0:
            st.warning("30 din me expire hone wali dawai:")
            st.dataframe(exp, use_container_width=True, hide_index=True)
        else:
            st.success("Koi dawai expire nahi ho rahi.")
    st.caption("Made by Mr Shahzad | MediStore Pro - Support: 0347-1885780")

elif menu == "💊 Stock":
    st.header("💊 Stock")
    with st.expander("➕ Nayi Dawai Add Karo", expanded=False):
        with st.form("add_stock"):
            name = st.text_input("Dawai Ka Naam *")
            company = st.text_input("Company")
            col1, col2 = st.columns(2)
            qty = col1.number_input("Quantity", min_value=0.0, step=1.0)
            buy = col2.number_input("Buy Price", min_value=0.0)
            col3, col4 = st.columns(2)
            sell = col3.number_input("Sale Price", min_value=0.0)
            batch = col4.text_input("Batch No")
            expiry = st.date_input("Expiry", value=date.today()+timedelta(days=365))
            if st.form_submit_button("Add Karo", use_container_width=True):
                if name:
                    exec_sql("INSERT INTO stock (name,company,batch,qty,buy_price,sell_price,expiry,barcode,store_id) VALUES (%s,%s,%s,%s,%s,%s,%s,'',%s)", (name, company, batch, qty, buy, sell, str(expiry), SID))
                    st.success("Add ho gayi!")
                    st.rerun()
    search = st.text_input("🔍 Search...")
    df = read_sql(f"SELECT * FROM stock WHERE store_id='{SID}' AND name ILIKE '%{search}%'")
    st.dataframe(df, use_container_width=True, hide_index=True)
    if len(df) > 0:
        st.subheader("✏️ Stock Edit / Delete")
        sel_id = st.selectbox("Kis Dawai Ko Theek Karna Hai?", df['id'].tolist(), format_func=lambda x: f"{df[df['id']==x].iloc[0]['name']} - Qty: {df[df['id']==x].iloc[0]['qty']}")
        row = df[df['id'] == sel_id].iloc[0]
        c1, c2, c3 = st.columns(3)
        new_qty = c1.number_input("Nayi Quantity", value=float(row['qty']))
        new_sell = c2.number_input("Nayi Sale Price", value=float(row['sell_price']))
        new_buy = c3.number_input("Nayi Buy Price", value=float(row['buy_price']))
        b1, b2 = st.columns(2)
        if b1.button("✅ Stock Edit Karo", use_container_width=True):
            exec_sql("UPDATE stock SET qty=%s, sell_price=%s, buy_price=%s WHERE id=%s AND store_id=%s", (new_qty, new_sell, new_buy, int(sel_id), SID))
            st.success("Stock theek ho gaya!")
            st.rerun()
        if b2.button("🗑️ Stock Delete Karo", use_container_width=True):
            exec_sql("DELETE FROM stock WHERE id=%s AND store_id=%s", (int(sel_id), SID))
            st.warning("Stock delete ho gaya!")
            st.rerun()

elif menu == "🛒 Sale":
    st.header("🛒 Sale / Billing")
    df = read_sql(f"SELECT * FROM stock WHERE qty > 0 AND store_id='{SID}'")
    if len(df) == 0:
        st.warning("Pehle Stock add karen.")
    else:
        item = st.selectbox("Dawai Select Karo", df['name'].tolist())
        row = df[df['name'] == item].iloc[0]
        st.info(f"Available: {row['qty']} | Price: Rs {row['sell_price']} | Exp: {row['expiry']}")
        qty = st.number_input("Quantity", min_value=1.0, max_value=float(row['qty']), step=1.0)
        cust = st.text_input("Customer Ka Naam")
        pay = st.selectbox("Payment", ["Cash", "Udhaar", "JazzCash / EasyPaisa"])
        total = qty * float(row['sell_price'])
        st.metric("Total Bill", f"Rs {total:,.0f}")
        if st.button("✅ Sale Confirm Karo", use_container_width=True):
            exec_sql("UPDATE stock SET qty=qty-%s WHERE id=%s AND store_id=%s", (qty, int(row['id']), SID))
            exec_sql("INSERT INTO sales (date,item,qty,price,total,customer,payment,store_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", (str(date.today()), item, qty, float(row['sell_price']), total, cust, pay, SID))
            if pay == "Udhaar" and cust:
                exec_sql("INSERT INTO udhaar (date,customer,amount,status,store_id) VALUES (%s,%s,%s,'Pending',%s)", (str(date.today()), cust, total, SID))
            st.success("Sale ho gayi!")
            st.rerun()
    st.subheader("Aaj Ki Sales")
    sales_df = read_sql(f"SELECT * FROM sales WHERE date='{date.today()}' AND store_id='{SID}' ORDER BY id DESC")
    st.dataframe(sales_df, use_container_width=True, hide_index=True)
    if len(sales_df) > 0:
        st.subheader("✏️ Sale Edit / Delete")
        sel_sale = st.selectbox("Kis Sale Ko Theek Karna Hai?", sales_df['id'].tolist(), format_func=lambda x: f"{sales_df[sales_df['id']==x].iloc[0]['item']} - Qty: {sales_df[sales_df['id']==x].iloc[0]['qty']} - Rs {sales_df[sales_df['id']==x].iloc[0]['total']}")
        srow = sales_df[sales_df['id'] == sel_sale].iloc[0]
        st.caption(f"Sale: {srow['item']} | Customer: {srow['customer']} | Payment: {srow['payment']}")
        b1, b2 = st.columns(2)
        if b1.button("🗑️ Sale Delete Karo - Stock Wapis Hoga", use_container_width=True):
            exec_sql("UPDATE stock SET qty=qty+%s WHERE name=%s AND store_id=%s", (float(srow['qty']), srow['item'], SID))
            exec_sql("DELETE FROM sales WHERE id=%s AND store_id=%s", (int(sel_sale), SID))
            if srow['payment'] == "Udhaar" and srow['customer']:
                exec_sql("DELETE FROM udhaar WHERE customer=%s AND amount=%s AND store_id=%s AND date=%s", (srow['customer'], float(srow['total']), SID, str(srow['date'])))
            st.warning("Sale delete ho gayi, Stock wapis aa gaya!")
            st.rerun()
        if b2.button("❌ Sirf Sale Delete Karo - Stock Wapis Nahi Hoga", use_container_width=True):
            exec_sql("DELETE FROM sales WHERE id=%s AND store_id=%s", (int(sel_sale), SID))
            st.warning("Sale delete ho gayi!")
            st.rerun()

elif menu == "📦 Purchase":
    st.header("📦 Purchase")
    with st.form("pur"):
        item = st.text_input("Dawai Ka Naam")
        qty = st.number_input("Quantity", min_value=1.0)
        total = st.number_input("Total Bill", min_value=0.0)
        supp = st.text_input("Supplier")
        if st.form_submit_button("Save Karo", use_container_width=True):
            exec_sql("INSERT INTO purchase (date,item,qty,total,supplier,store_id) VALUES (%s,%s,%s,%s,%s,%s)", (str(date.today()), item, qty, total, supp, SID))
            old_stock = fetchone("SELECT * FROM stock WHERE name=%s AND store_id=%s", (item, SID))
            if old_stock:
                per_price = float(total) / float(qty) if float(qty) > 0 else 0
                exec_sql("UPDATE stock SET qty=qty+%s, buy_price=%s WHERE name=%s AND store_id=%s", (qty, per_price, item, SID))
            else:
                per_price = float(total) / float(qty) if float(qty) > 0 else 0
                exec_sql("INSERT INTO stock (name,company,batch,qty,buy_price,sell_price,expiry,barcode,store_id) VALUES (%s,'','',%s,%s,%s,%s,'',%s)", (item, qty, per_price, per_price, str(date.today()+timedelta(days=365)), SID))
            st.success("Save ho gaya!")
            st.rerun()
    df_p = read_sql(f"SELECT * FROM purchase WHERE store_id='{SID}' ORDER BY id DESC LIMIT 50")
    st.dataframe(df_p, use_container_width=True, hide_index=True)
    if len(df_p) > 0:
        st.subheader("✏️ Purchase Edit / Delete")
        sel_pur = st.selectbox("Kis Purchase Ko Theek Karna Hai?", df_p['id'].tolist(), format_func=lambda x: f"{df_p[df_p['id']==x].iloc[0]['item']} - Qty: {df_p[df_p['id']==x].iloc[0]['qty']} - Rs {df_p[df_p['id']==x].iloc[0]['total']} - {df_p[df_p['id']==x].iloc[0]['supplier']}")
        prow = df_p[df_p['id'] == sel_pur].iloc[0]
        st.caption(f"Purchase: {prow['item']} | Supplier: {prow['supplier']} | Date: {prow['date']}")
        c1, c2, c3 = st.columns(3)
        new_p_qty = c1.number_input("Nayi Quantity", value=float(prow['qty']), min_value=0.0, step=1.0)
        new_p_total = c2.number_input("Naya Total Bill", value=float(prow['total']), min_value=0.0)
        new_p_supp = c3.text_input("Naya Supplier", value=str(prow['supplier'] if prow['supplier'] else ""))
        b1, b2, b3 = st.columns(3)
        if b1.button("✅ Purchase Edit Karo", use_container_width=True):
            diff_qty = float(new_p_qty) - float(prow['qty'])
            new_per_price = float(new_p_total) / float(new_p_qty) if float(new_p_qty) > 0 else 0
            exec_sql("UPDATE purchase SET qty=%s, total=%s, supplier=%s WHERE id=%s AND store_id=%s", (float(new_p_qty), float(new_p_total), new_p_supp, sel_pur, SID))
            exec_sql("UPDATE stock SET qty=qty+%s, buy_price=%s WHERE name=%s AND store_id=%s", (diff_qty, new_per_price, prow['item'], SID))
            st.success("Purchase theek ho gayi, Stock bhi update ho gaya!")
        st.rerun()
        
        if b2.button("🗑️ Purchase Delete Karo - Stock Kam Hoga", use_container_width=True):
            exec_sql("UPDATE stock SET qty=qty-%s WHERE name=%s AND store_id=%s", (float(prow['qty']), prow['item'], SID))
            exec_sql("DELETE FROM purchase WHERE id=%s AND store_id=%s", (int(sel_pur), SID))
            st.warning("Purchase delete ho gayi, Stock kam ho gaya!")
            st.rerun()
        if b3.button("❌ Sirf Purchase Delete Karo", use_container_width=True):
            exec_sql("DELETE FROM purchase WHERE id=%s AND store_id=%s", (int(sel_pur), SID))
            st.warning("Purchase delete ho gayi!")
            st.rerun()

elif menu == "📒 Udhaar":
    st.header("📒 Udhaar Khata")
    with st.expander("➕ Naya Udhaar Add Karo", expanded=True):
        with st.form("new_udhaar"):
            c1, c2 = st.columns(2)
            cust_name = c1.text_input("Customer Ka Naam *")
            amt = c2.number_input("Kitne Rs Udhaar Diye?", min_value=0.0, step=10.0)
            if st.form_submit_button("Udhaar Add Karo", use_container_width=True):
                if cust_name and amt > 0:
                    exec_sql("INSERT INTO udhaar (date,customer,amount,status,store_id) VALUES (%s,%s,%s,'Pending',%s)", (str(date.today()), cust_name, amt, SID))
                    st.success("Add ho gaya!")
                    st.rerun()
    df = read_sql(f"SELECT * FROM udhaar WHERE status='Pending' AND store_id='{SID}' ORDER BY id DESC")
    st.dataframe(df, use_container_width=True, hide_index=True)
    if len(df) > 0:
        st.subheader("✏️ Udhaar Edit / Delete")
        st.metric("Total Udhaar Baqi", f"Rs {df['amount'].sum():,.0f}")
        uid = st.selectbox("Kis Ka Udhaar Theek Karna Hai?", df['id'].tolist(), format_func=lambda x: f"{df[df['id']==x].iloc[0]['customer']} - Rs {df[df['id']==x].iloc[0]['amount']}")
        urow = df[df['id'] == uid].iloc[0]
        c1, c2 = st.columns(2)
        new_u_cust = c1.text_input("Naya Customer Naam", value=str(urow['customer']))
        new_u_amt = c2.number_input("Nayi Amount", value=float(urow['amount']), min_value=0.0)
        b1, b2, b3 = st.columns(3)
        if b1.button("✅ Udhaar Edit Karo", use_container_width=True):
            exec_sql("UPDATE udhaar SET customer=%s, amount=%s WHERE id=%s AND store_id=%s", (new_u_cust, float(new_u_amt), int(uid), SID))
            st.success("Udhaar theek ho gaya!")
            st.rerun()
        if b2.button("💰 Clear Kar Do", use_container_width=True):
            exec_sql("UPDATE udhaar SET status='Paid' WHERE id=%s AND store_id=%s", (int(uid), SID))
            st.success("Clear ho gaya!")
            st.rerun()
        if b3.button("🗑️ Delete Kar Do", use_container_width=True):
            exec_sql("DELETE FROM udhaar WHERE id=%s AND store_id=%s", (int(uid), SID))
            st.warning("Delete ho gaya!")
            st.rerun()

elif menu == "📊 Report":
    st.header("📊 Report")
    report_type = st.radio("Report Kis Tarah Chahiye?", ["Monthly", "Yearly"], horizontal=True)
    if report_type == "Monthly":
        month = st.text_input("Monthly (YYYY-MM)", value="2026-12")
        period = month
        sale_q = f"SELECT * FROM sales WHERE to_char(date,'YYYY-MM') = '{month}' AND store_id='{SID}'"
        pur_q = f"SELECT * FROM purchase WHERE to_char(date,'YYYY-MM') = '{month}' AND store_id='{SID}'"
    else:
        year = st.text_input("Yearly (YYYY)", value="2026")
        period = year
        sale_q = f"SELECT * FROM sales WHERE to_char(date,'YYYY') = '{year}' AND store_id='{SID}'"
        pur_q = f"SELECT * FROM purchase WHERE to_char(date,'YYYY') = '{year}' AND store_id='{SID}'"
    sale_month = read_sql(sale_q)
    purchase_month = read_sql(pur_q)
    total_sale = sale_month['total'].sum() if len(sale_month)>0 else 0
    total_purchase = purchase_month['total'].sum() if len(purchase_month)>0 else 0
    total_profit = total_sale - total_purchase
    c1, c2, c3 = st.columns(3)
    c1.metric("Total Sale", f"Rs {total_sale:,.0f}")
    c2.metric("Total Purchase", f"Rs {total_purchase:,.0f}")
    c3.metric("Net Profit", f"Rs {total_profit:,.0f}")
    st.subheader("Sale Detail")
    st.dataframe(sale_month, use_container_width=True, hide_index=True)
    st.subheader("Purchase Detail")
    st.dataframe(purchase_month, use_container_width=True, hide_index=True)
    if st.button("PDF Report Download - 1 Page"):
        from fpdf import FPDF
        pdf = FPDF(orientation='P', unit='mm', format='A4')
        pdf.set_auto_page_break(auto=False)
        pdf.add_page()
        pdf.set_font("Arial", "B", 18)
        pdf.cell(0, 12, STORE_NAME, ln=True, align='C')
        pdf.set_font("Arial", "", 11)
        pdf.cell(0, 7, f"{OWNER} | {PHONE} | {ADDRESS}", ln=True, align='C')
        pdf.cell(0, 7, f"{report_type} Report - Period: {period}", ln=True, align='C')
        pdf.ln(4)
        pdf.set_font("Arial", "B", 13)
        pdf.cell(0, 9, "Summary", ln=True)
        pdf.set_font("Arial", "", 12)
        rows = [("Total Sale", f"Rs {int(total_sale)}"), ("Total Purchase", f"Rs {int(total_purchase)}"), ("Net Profit", f"Rs {int(total_profit)}")]
        for label, val in rows:
            pdf.cell(90, 9, label, border=1)
            pdf.cell(0, 9, val, border=1, ln=True)
        pdf.ln(6)
        pdf.set_font("Arial", "I", 10)
        pdf.cell(0, 7, "Generated by MediStore Pro - Thanks!", ln=True, align='C')
        pdf_bytes = bytes(pdf.output(dest='S'))
        st.download_button(label="PDF Download Karo", data=pdf_bytes, file_name=f"{report_type}_Report_{period}.pdf", mime="application/pdf")

elif menu == "⚙️ Store Setting":
    st.header("⚙️ Store Setting")
    with st.form("set"):
        nn = st.text_input("Store Ka Naam", value=STORE_NAME)
        oo = st.text_input("Owner", value=OWNER)
        pp = st.text_input("Phone", value=PHONE)
        aa = st.text_input("Address", value=ADDRESS)
        if st.form_submit_button("Save Karo", use_container_width=True):
            exec_sql("UPDATE settings SET store_name=%s, owner=%s, phone=%s, address=%s WHERE store_id=%s", (nn, oo, pp, aa, SID))
            st.success("Ho gaya!")
            st.rerun()

elif menu == "💾 Backup":
    st.header("💾 Backup - Apna Data Safe Karo")
    st.info("Roz ya Haftay me 1 baar neeche wala button dabao aur file apne Mobile me save kar lo.")
    import io
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for tbl in ["stock", "sales", "purchase", "udhaar"]:
            df = read_sql(f"SELECT * FROM {tbl} WHERE store_id='{SID}'")
            df.to_excel(writer, sheet_name=tbl, index=False)
    st.download_button("📥 📗 FULL BACKUP Download Karo (Excel - 1 File Me Sab Kuch)", buf.getvalue(), file_name=f"MediStore_Backup_{SID}_{date.today()}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
    st.markdown("---")
    st.subheader("Alag Alag File Chahiye To")
    for tbl in ["stock", "sales", "purchase", "udhaar"]:
        df = read_sql(f"SELECT * FROM {tbl} WHERE store_id='{SID}'")
        st.download_button(f"📥 {tbl} Download (CSV)", df.to_csv(index=False).encode('utf-8'), file_name=f"{tbl}_{date.today()}.csv", use_container_width=True)
    st.caption("Tip: Is Excel file ko WhatsApp pe khud ko bhej do, taake wo hamesha safe rahe.")