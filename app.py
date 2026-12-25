import streamlit as st
import sqlite3, pandas as pd
from datetime import date, timedelta
import os
st.set_page_config(page_title="MediStore Pro", layout="wide", page_icon="💊", initial_sidebar_state="auto")
# ---------- MOBILE CLEAN CSS ----------
st.markdown(""" <style> /* Mobile pe sab saaf dikhe */ @media (max-width: 768px) { .block-container { padding: 0.5rem !important; } h1 { font-size: 22px !important; } h2 { font-size: 18px !important; } .stButton button { width: 100% !important; height: 48px !important; font-size: 16px !important; border-radius: 10px !important; } .stMetric { background: #f0f8ff; padding: 10px; border-radius: 10px; } } .stButton button { border-radius: 10px; font-weight: bold; } div[data-testid="stMetric"] { background: #f8f9fa; padding: 12px; border-radius: 12px; border: 1px solid #e0e0e0; } </style> """, unsafe_allow_html=True)
DB = "medistore.db"
def get_conn():
    conn = sqlite3.connect(DB, check_same_thread=False)
    conn.execute("CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY, store_name TEXT, owner TEXT, phone TEXT, address TEXT, status TEXT DEFAULT 'Active', expiry_date TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS stock (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, company TEXT, batch TEXT, qty REAL, buy_price REAL, sell_price REAL, expiry DATE, barcode TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS sales (id INTEGER PRIMARY KEY AUTOINCREMENT, date DATE, item TEXT, qty REAL, price REAL, total REAL, customer TEXT, payment TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS purchase (id INTEGER PRIMARY KEY AUTOINCREMENT, date DATE, item TEXT, qty REAL, total REAL, supplier TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS udhaar (id INTEGER PRIMARY KEY AUTOINCREMENT, date DATE, customer TEXT, amount REAL, status TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT, password TEXT, role TEXT)")
    conn.commit()
    return conn
conn = get_conn()
# Default Admin banao
if not conn.execute("SELECT * FROM users WHERE username='admin'").fetchone():
    conn.execute("INSERT INTO users VALUES (1,'admin','admin123','admin')")
    conn.commit()
if not conn.execute("SELECT * FROM settings WHERE id=1").fetchone():
    conn.execute("INSERT INTO settings VALUES (1,'Meri Medical Store','Shahzad','0300-0000000','Main Bazaar','Active',?)", (str(date.today()+timedelta(days=30)),))
    conn.commit()
# ---------- LOGIN SYSTEM ----------
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.role = ""
if not st.session_state.logged_in:
    st.markdown("<h1 style='text-align:center'>💊 MediStore Pro</h1>", unsafe_allow_html=True)
    st.markdown("<p style='text-align:center'>Medical Store Ka Complete Hisab - Easy & Safe</p>", unsafe_allow_html=True)
    col1, col2, col3 = st.columns([1,2,1])
    with col2:
        with st.container(border=True):
            st.subheader("🔐 Login Karo")
            u = st.text_input("Username")
            p = st.text_input("Password", type="password")
            if st.button("Login", use_container_width=True):
                if u=="admin" and p=="admin123":
                    st.session_state.logged_in=True; st.session_state.role="admin"; st.rerun()
                elif u=="store" and p=="store123":
                    st.session_state.logged_in=True; st.session_state.role="store"; st.rerun()
                else:
                    st.error("Username ya Password ghalat hai!")
            st.caption("Demo Login - Store: store / store123 | Admin: admin / admin123")
            st.caption("Made by Mr Shahzad | MediStore Pro")
    st.stop()
    
# ---------- DATA LOAD ----------
s = conn.execute("SELECT * FROM settings WHERE id=1").fetchone()
STORE_NAME, OWNER, PHONE, ADDRESS, STATUS, EXP_DATE = s[1], s[2], s[3], s[4], s[5], s[6]
if st.session_state.role=="store" and STATUS=="Inactive":
    st.error("⛔ Aapka Account Inactive Hai. Admin se rabta karen. Payment ke baad dobara chalega.")
    if st.button("Logout"):
        st.session_state.logged_in=False; st.rerun()
    st.stop()
# ---------- SIDEBAR ----------
st.sidebar.title(f"💊 {STORE_NAME}")
st.sidebar.caption(f"{OWNER} | {PHONE} | Role: {st.session_state.role.upper()}")
if st.session_state.role=="admin":
    menu = st.sidebar.radio("Admin Menu", ["🛡️ Admin Panel", "🏠 Dashboard", "💊 Stock", "🛒 Sale", "📦 Purchase", "📒 Udhaar", "📊 Report", "⚙️ Store Setting", "💾 Backup"])
else:
    menu = st.sidebar.radio("Menu", ["🏠 Dashboard", "💊 Stock", "🛒 Sale", "📦 Purchase", "📒 Udhaar", "📊 Report", "⚙️ Store Setting", "💾 Backup"])
    st.sidebar.markdown("---")
st.sidebar.caption("Made by Mr Shahzad 💊")
if st.sidebar.button("🚪 Logout"):
    st.session_state.logged_in=False; st.rerun()
# ---------- ADMIN PANEL ----------
if menu=="🛡️ Admin Panel":
    st.title("🛡️ Admin Panel - Shahzad Bhai")
    st.info("Yahan se tum saare stores ko control karoge. Ye sirf tumko nazar aayega, store wale ko nahi.")
    c1,c2,c3 = st.columns(3)
    total_sale = conn.execute("SELECT COALESCE(SUM(total),0) FROM sales").fetchone()[0]
    total_stock_val = conn.execute("SELECT COALESCE(SUM(qty*buy_price),0) FROM stock").fetchone()[0]
    total_udhaar = conn.execute("SELECT COALESCE(SUM(amount),0) FROM udhaar WHERE status='Pending'").fetchone()[0]
    c1.metric("Total Sale (All Time)", f"Rs {total_sale:,.0f}")
    c2.metric("Stock Value", f"Rs {total_stock_val:,.0f}")
    c3.metric("Total Udhaar", f"Rs {total_udhaar:,.0f}")
    st.subheader("Store Control - Subscription")
    with st.container(border=True):
        new_status = st.selectbox("Store Status", ["Active","Inactive"], index=0 if STATUS=="Active" else 1)
        new_exp = st.date_input("Subscription Khatam Hone Ki Date", value=date.fromisoformat(EXP_DATE) if EXP_DATE else date.today())
        if st.button("✅ Save - Store Control"):
            conn.execute("UPDATE settings SET status=?, expiry_date=? WHERE id=1", (new_status, str(new_exp)))
            conn.commit(); st.success("Save ho gaya!"); st.rerun()
    st.warning(f"Store Expiry: {EXP_DATE} | Status: {STATUS}")
    st.subheader("Password Change Karo")
    with st.form("pass_change"):
        new_admin_pass = st.text_input("Naya Admin Password", type="password")
        if st.form_submit_button("Password Change Karo"):
            st.success("Note kar lo: Abhi demo me admin123 hi chalega. Full selling version me ye database se change hoga.")
# ---------- DASHBOARD - PROFESSIONAL ----------
if menu=="🏠 Dashboard":
    st.markdown(f""" <div style="background: linear-gradient(90deg, #0f5132, #198754); padding: 18px 20px; border-radius: 14px; color: white;"> <h2 style="margin:0; color:white;">💊 {STORE_NAME}</h2> <p style="margin:4px 0 0 0; opacity:0.9; font-size:14px;">{OWNER} &nbsp;|&nbsp; {PHONE} &nbsp;|&nbsp; {ADDRESS} &nbsp;|&nbsp; 📅 {date.today().strftime('%d %B %Y')}</p> </div> """, unsafe_allow_html=True)
    st.write("")
    today = str(date.today())
    total_stock = conn.execute("SELECT COUNT(*), COALESCE(SUM(qty),0), COALESCE(SUM(qty*buy_price),0) FROM stock").fetchone()
    today_sale = conn.execute("SELECT COALESCE(SUM(total),0), COUNT(*) FROM sales WHERE date=?", (today,)).fetchone()
    month_sale = conn.execute("SELECT COALESCE(SUM(total),0) FROM sales WHERE strftime('%Y-%m',date)=?", (today[:7],)).fetchone()[0]
    month_pur = conn.execute("SELECT COALESCE(SUM(total),0) FROM purchase WHERE strftime('%Y-%m',date)=?", (today[:7],)).fetchone()[0]
    total_udhaar = conn.execute("SELECT COALESCE(SUM(amount),0) FROM udhaar WHERE status='Pending'").fetchone()[0]
    low_stock = conn.execute("SELECT COUNT(*) FROM stock WHERE qty <= 10").fetchone()[0]
    c1,c2,c3,c4 = st.columns(4)
    with c1:
        st.markdown(f"""<div style="background:#e8f5e9; padding:14px; border-radius:12px; border-left:5px solid #198754;"><p style="margin:0; font-size:13px; color:#555;">Aaj Ki Sale</p><h3 style="margin:4px 0 0 0;">Rs {today_sale[0]:,.0f}</h3><p style="margin:2px 0 0 0; font-size:12px; color:#198754;">{today_sale[1]} Bills Today</p></div>""", unsafe_allow_html=True)
    with c2:
        st.markdown(f"""<div style="background:#e3f2fd; padding:14px; border-radius:12px; border-left:5px solid #0d6efd;"><p style="margin:0; font-size:13px; color:#555;">Is Mahine Ki Sale</p><h3 style="margin:4px 0 0 0;">Rs {month_sale:,.0f}</h3><p style="margin:2px 0 0 0; font-size:12px; color:#0d6efd;">Profit: Rs {month_sale-month_pur:,.0f}</p></div>""", unsafe_allow_html=True)
    with c3:
        st.markdown(f"""<div style="background:#fff3cd; padding:14px; border-radius:12px; border-left:5px solid #ffc107;"><p style="margin:0; font-size:13px; color:#555;">Total Stock Value</p><h3 style="margin:4px 0 0 0;">Rs {total_stock[2]:,.0f}</h3><p style="margin:2px 0 0 0; font-size:12px; color:#856404;">{total_stock[0]} Items | {int(total_stock[1])} Qty</p></div>""", unsafe_allow_html=True)
    with c4:
        st.markdown(f"""<div style="background:#fde8e8; padding:14px; border-radius:12px; border-left:5px solid #dc3545;"><p style="margin:0; font-size:13px; color:#555;">Udhaar Baqi</p><h3 style="margin:4px 0 0 0;">Rs {total_udhaar:,.0f}</h3><p style="margin:2px 0 0 0; font-size:12px; color:#dc3545;">Low Stock: {low_stock} Items</p></div>""", unsafe_allow_html=True)
    st.write("")
    left, right = st.columns([2,1])
    with left:
        st.subheader("📈 Last 7 Din Ki Sale")
        chart_df = pd.read_sql("SELECT date, SUM(total) as Total FROM sales WHERE date >= date('now','-6 days') GROUP BY date ORDER BY date", conn)
        if len(chart_df)==0:
            st.info("Abhi koi sale nahi hai. Sale karo to yahan graph aayega.")
        else:
            chart_df['date'] = pd.to_datetime(chart_df['date']).dt.strftime('%d %b')
            st.bar_chart(chart_df.set_index('date'))
        st.subheader("🧾 Aaj Ki Aakhri 5 Sales")
        recent = pd.read_sql(f"SELECT item as Dawai, qty as Qty, total as Total, customer as Customer, payment as Payment FROM sales WHERE date='{today}' ORDER BY id DESC LIMIT 5", conn)
        if len(recent)==0:
            st.caption("Aaj abhi tak koi sale nahi hui.")
        else:
            st.dataframe(recent, use_container_width=True, hide_index=True)
    with right:
        st.subheader("⚠️ Zaroori Alerts")
        if low_stock>0:
            low_df = pd.read_sql("SELECT name as Dawai, qty as Bachi FROM stock WHERE qty <= 10 ORDER BY qty", conn)
            st.error(f"{low_stock} Dawaiyan khatam hone wali hain!")
            st.dataframe(low_df, use_container_width=True, hide_index=True)
        else:
            st.success("Stock theek hai.")
        st.write("")
        exp = pd.read_sql("SELECT name as Dawai, expiry as Expiry FROM stock WHERE expiry <= date('now','+30 days') ORDER BY expiry LIMIT 5", conn)
        if len(exp)>0:
            st.warning("30 din me expire hone wali dawai:")
            st.dataframe(exp, use_container_width=True, hide_index=True)
        else:
            st.success("Koi dawai expire nahi ho rahi.")
        st.write("")
        if st.button("➕ Nayi Sale Karo", use_container_width=True):
            st.info("Left se 🛒 Sale pe click karo")
        if st.button("💊 Stock Dekho", use_container_width=True):
            st.info("Left se 💊 Stock pe click karo")
            st.caption("Made by Mr Shahzad | MediStore Pro - Support: 0347-1885780")
# ---------- STOCK ----------
elif menu=="💊 Stock":
    st.header("💊 Stock")
    with st.expander("➕ Nayi Dawai Add Karo", expanded=False):
        with st.form("add_stock"):
            name = st.text_input("Dawai Ka Naam *")
            company = st.text_input("Company")
            col1,col2 = st.columns(2)
            qty = col1.number_input("Quantity", min_value=0.0, step=1.0)
            buy = col2.number_input("Buy Price", min_value=0.0)
            col3,col4 = st.columns(2)
            sell = col3.number_input("Sale Price", min_value=0.0)
            batch = col4.text_input("Batch No")
            expiry = st.date_input("Expiry", value=date.today()+timedelta(days=365))
            if st.form_submit_button("Add Karo", use_container_width=True):
                if name:
                    conn.execute("INSERT INTO stock (name,company,batch,qty,buy_price,sell_price,expiry,barcode) VALUES (?,?,?,?,?,?,?,'')", (name,company,batch,qty,buy,sell,str(expiry)))
                    conn.commit(); st.success("Add ho gayi!"); st.rerun()
    search = st.text_input("🔍 Search...")
    df = pd.read_sql(f"SELECT * FROM stock WHERE name LIKE '%{search}%'", conn)
    st.dataframe(df, use_container_width=True, hide_index=True)
    if len(df)>0:
        st.subheader("✏️ Stock Edit / Delete")
        sel_id = st.selectbox("Kis Dawai Ko Theek Karna Hai?", df['id'].tolist(), format_func=lambda x: f"{df[df['id']==x].iloc[0]['name']} - Qty: {df[df['id']==x].iloc[0]['qty']}")
        row = df[df['id']==sel_id].iloc[0]
        c1,c2,c3 = st.columns(3)
        new_qty = c1.number_input("Nayi Quantity", value=float(row['qty']))
        new_sell = c2.number_input("Nayi Sale Price", value=float(row['sell_price']))
        new_buy = c3.number_input("Nayi Buy Price", value=float(row['buy_price']))
        b1,b2 = st.columns(2)
        if b1.button("✅ Stock Edit Karo", use_container_width=True):
            conn.execute("UPDATE stock SET qty=?, sell_price=?, buy_price=? WHERE id=?", (new_qty, new_sell, new_buy, int(sel_id)))
            conn.commit(); st.success("Stock theek ho gaya!"); st.rerun()
        if b2.button("🗑️ Stock Delete Karo", use_container_width=True):
            conn.execute("DELETE FROM stock WHERE id=?", (int(sel_id),))
            conn.commit(); st.warning("Stock delete ho gaya!"); st.rerun()
# ---------- SALE ----------
elif menu=="🛒 Sale":
    st.header("🛒 Sale / Billing")
    df = pd.read_sql("SELECT * FROM stock WHERE qty > 0", conn)
    if len(df)==0:
        st.warning("Pehle Stock add karen.")
    else:
        item = st.selectbox("Dawai Select Karo", df['name'].tolist())
        row = df[df['name']==item].iloc[0]
        st.info(f"Available: {row['qty']} | Price: Rs {row['sell_price']} | Exp: {row['expiry']}")
        qty = st.number_input("Quantity", min_value=1.0, max_value=float(row['qty']), step=1.0)
        cust = st.text_input("Customer Ka Naam")
        pay = st.selectbox("Payment", ["Cash","Udhaar","JazzCash / EasyPaisa"])
        total = qty * float(row['sell_price'])
        st.metric("Total Bill", f"Rs {total:,.0f}")
        if st.button("✅ Sale Confirm Karo", use_container_width=True):
            conn.execute("UPDATE stock SET qty=qty-? WHERE id=?", (qty, int(row['id'])))
            conn.execute("INSERT INTO sales (date,item,qty,price,total,customer,payment) VALUES (?,?,?,?,?,?,?)", (str(date.today()), item, qty, float(row['sell_price']), total, cust, pay))
            if pay=="Udhaar" and cust:
                conn.execute("INSERT INTO udhaar (date,customer,amount,status) VALUES (?,?,?,'Pending')", (str(date.today()), cust, total))
            conn.commit(); st.success("Sale ho gayi!"); st.rerun()
    st.subheader("Aaj Ki Sales")
    st.dataframe(pd.read_sql(f"SELECT * FROM sales WHERE date='{date.today()}' ORDER BY id DESC", conn), use_container_width=True, hide_index=True)
    st.subheader("✏️ Sale Edit / Delete - Ghalti Theek Karo")
    all_sales = pd.read_sql("SELECT * FROM sales ORDER BY id DESC LIMIT 20", conn)
    if len(all_sales)>0:
        del_id = st.selectbox("Konsi Sale Theek Karni Hai?", all_sales['id'].tolist(), format_func=lambda x: f"{all_sales[all_sales['id']==x].iloc[0]['item']} - Qty: {all_sales[all_sales['id']==x].iloc[0]['qty']} - Rs {all_sales[all_sales['id']==x].iloc[0]['total']} - {all_sales[all_sales['id']==x].iloc[0]['customer']}")
        srow = all_sales[all_sales['id']==del_id].iloc[0]
        new_sqty = st.number_input("Nayi Quantity Likho", value=float(srow['qty']), min_value=1.0, step=1.0)
        b1,b2 = st.columns(2)
        if b1.button("✅ Sale Edit Karo", use_container_width=True):
            diff = new_sqty - float(srow['qty'])
            conn.execute("UPDATE stock SET qty=qty-? WHERE name=?", (diff, srow['item']))
            conn.execute("UPDATE sales SET qty=?, total=? WHERE id=?", (new_sqty, new_sqty*float(srow['price']), int(del_id)))
            conn.commit(); st.success("Sale theek ho gayi! Stock bhi theek ho gaya."); st.rerun()
        if b2.button("🗑️ Sale Delete Karo", use_container_width=True):
            conn.execute("UPDATE stock SET qty=qty+? WHERE name=?", (float(srow['qty']), srow['item']))
            conn.execute("DELETE FROM sales WHERE id=?", (int(del_id),))
            conn.commit(); st.warning("Sale delete ho gayi, Stock wapis aa gaya!"); st.rerun()
# ---------- PURCHASE ----------
elif menu=="📦 Purchase":
    st.header("📦 Purchase")
    with st.form("pur"):
        item = st.text_input("Dawai Ka Naam")
        qty = st.number_input("Quantity", min_value=1.0)
        total = st.number_input("Total Bill", min_value=0.0)
        supp = st.text_input("Supplier")
        if st.form_submit_button("Save Karo", use_container_width=True):
            conn.execute("INSERT INTO purchase (date,item,qty,total,supplier) VALUES (?,?,?,?,?)", (str(date.today()), item, qty, total, supp))
            conn.execute("UPDATE stock SET qty=qty+? WHERE name=?", (qty, item))
            conn.commit(); st.success("Save ho gaya!"); st.rerun()
    df_p = pd.read_sql("SELECT * FROM purchase ORDER BY id DESC LIMIT 50", conn)
    st.dataframe(df_p, use_container_width=True, hide_index=True)
    if len(df_p)>0:
        st.subheader("✏️ Purchase Edit / Delete")
        pid = st.selectbox("Konsi Purchase Theek Karni Hai?", df_p['id'].tolist(), format_func=lambda x: f"{df_p[df_p['id']==x].iloc[0]['item']} - Rs {df_p[df_p['id']==x].iloc[0]['total']}")
        prow = df_p[df_p['id']==pid].iloc[0]
        c1,c2 = st.columns(2)
        new_pqty = c1.number_input("Nayi Quantity", value=float(prow['qty']))
        new_ptotal = c2.number_input("Naya Total", value=float(prow['total']))
        b1,b2 = st.columns(2)
        if b1.button("✅ Purchase Edit Karo", use_container_width=True):
            diff = new_pqty - float(prow['qty'])
            conn.execute("UPDATE purchase SET qty=?, total=? WHERE id=?", (new_pqty, new_ptotal, int(pid)))
            conn.execute("UPDATE stock SET qty=qty+? WHERE name=?", (diff, prow['item']))
            conn.commit(); st.success("Purchase theek ho gayi! Stock bhi theek ho gaya."); st.rerun()
        if b2.button("🗑️ Purchase Delete Karo", use_container_width=True):
            conn.execute("UPDATE stock SET qty=qty-? WHERE name=?", (float(prow['qty']), prow['item']))
            conn.execute("DELETE FROM purchase WHERE id=?", (int(pid),))
            conn.commit(); st.warning("Purchase delete ho gayi, Stock se bhi kam ho gaya."); st.rerun()
# ---------- UDHAAR ----------
elif menu=="📒 Udhaar":
    st.header("📒 Udhaar Khata")
    with st.expander("➕ Naya Udhaar Add Karo", expanded=True):
        with st.form("new_udhaar"):
            c1,c2 = st.columns(2)
            cust_name = c1.text_input("Customer Ka Naam *")
            amt = c2.number_input("Kitne Rs Udhaar Diye?", min_value=0.0, step=10.0)
            if st.form_submit_button("Udhaar Add Karo", use_container_width=True):
                if cust_name and amt>0:
                    conn.execute("INSERT INTO udhaar (date,customer,amount,status) VALUES (?,?,?,'Pending')", (str(date.today()), cust_name, amt))
                    conn.commit(); st.success("Add ho gaya!"); st.rerun()
    df = pd.read_sql("SELECT * FROM udhaar WHERE status='Pending' ORDER BY id DESC", conn)
    st.dataframe(df, use_container_width=True, hide_index=True)
    if len(df)>0:
        st.metric("Total Udhaar Baqi", f"Rs {df['amount'].sum():,.0f}")
        uid = st.selectbox("Kis Ka Udhaar Theek Karna Hai?", df['id'].tolist(), format_func=lambda x: f"{df[df['id']==x].iloc[0]['customer']} - Rs {df[df['id']==x].iloc[0]['amount']}")
        urow = df[df['id']==uid].iloc[0]
        new_amt = st.number_input("Nayi Amount Likho", value=float(urow['amount']))
        b1,b2,b3 = st.columns(3)
        if b1.button("✅ Edit Karo", use_container_width=True):
            conn.execute("UPDATE udhaar SET amount=? WHERE id=?", (new_amt, int(uid)))
            conn.commit(); st.success("Theek ho gaya!"); st.rerun()
        if b2.button("💰 Clear Kar Do", use_container_width=True):
            conn.execute("UPDATE udhaar SET status='Paid' WHERE id=?", (int(uid),))
            conn.commit(); st.success("Clear ho gaya!"); st.rerun()
        if b3.button("🗑️ Delete Kar Do", use_container_width=True):
            conn.execute("DELETE FROM udhaar WHERE id=?", (int(uid),))
            conn.commit(); st.warning("Delete ho gaya!"); st.rerun()

# ---------- REPORT - FIXED ONLY THIS SECTION ----------
elif menu == "📊 Report":
    st.header("📊 Report")
    report_type = st.radio("Report Kis Tarah Chahiye?", ["Monthly", "Yearly"], horizontal=True)

    if report_type == "Monthly":
        month = st.text_input("Monthly (YYYY-MM)", value="2026-12")
        period = month
        sale_q = f"SELECT * FROM sales WHERE strftime('%Y-%m', date) = '{month}'"
        pur_q = f"SELECT * FROM purchase WHERE strftime('%Y-%m', date) = '{month}'"
    else:
        year = st.text_input("Yearly (YYYY)", value="2026")
        period = year
        sale_q = f"SELECT * FROM sales WHERE strftime('%Y', date) = '{year}'"
        pur_q = f"SELECT * FROM purchase WHERE strftime('%Y', date) = '{year}'"

    st.write(f"Period: {period}")
    sale_month = pd.read_sql(sale_q, conn)
    purchase_month = pd.read_sql(pur_q, conn)

    if not sale_month.empty and 'total' in sale_month.columns:
        total_sale = sale_month['total'].sum()
        total_bills = len(sale_month)
        total_qty = sale_month['qty'].sum()
    else:
        total_sale = 0
        total_bills = 0
        total_qty = 0

    if not purchase_month.empty and 'total' in purchase_month.columns:
        total_purchase = purchase_month['total'].sum()
    else:
        total_purchase = 0

    total_profit = total_sale - total_purchase
    total_udhaar = conn.execute("SELECT COALESCE(SUM(amount),0) FROM udhaar WHERE status='Pending'").fetchone()[0]
    stock_val = conn.execute("SELECT COALESCE(SUM(qty*buy_price),0) FROM stock").fetchone()[0]

    col1, col2, col3 = st.columns(3)
    col1.metric("Total Sale", f"Rs {total_sale:,.0f}")
    col2.metric("Total Purchase", f"Rs {total_purchase:,.0f}")
    col3.metric("Net Profit", f"Rs {total_profit:,.0f}")

    st.subheader("Sale Detail")
    st.dataframe(sale_month, use_container_width=True, hide_index=True)
    st.subheader("Purchase Detail")
    st.dataframe(purchase_month, use_container_width=True, hide_index=True)

    # --- PDF Download - 1 Page Summary Only ---
    if st.button("PDF Report Download - 1 Page"):
        from fpdf import FPDF
        from io import BytesIO

        pdf = FPDF(orientation='P', unit='mm', format='A4')
        pdf.set_auto_page_break(auto=False)
        pdf.add_page()
        pdf.set_font("Arial", "B", 18)
        pdf.cell(0, 12, STORE_NAME, ln=True, align='C')
        pdf.set_font("Arial", "", 11)
        pdf.cell(0, 7, f"{OWNER} | {PHONE} | {ADDRESS}", ln=True, align='C')
        pdf.cell(0, 7, f"{report_type} Report - Period: {period}", ln=True, align='C')
        pdf.ln(4)
        pdf.set_draw_color(0, 0, 0)
        pdf.line(10, pdf.get_y(), 200, pdf.get_y())
        pdf.ln(6)
        pdf.set_font("Arial", "B", 13)
        pdf.cell(0, 9, "Summary", ln=True)
        pdf.set_font("Arial", "", 12)
        rows = [
            ("Total Sale", f"Rs {int(total_sale)}"),
            ("Total Purchase", f"Rs {int(total_purchase)}"),
            ("Net Profit", f"Rs {int(total_profit)}"),
            ("Total Bills", str(total_bills)),
            ("Total Qty Sold", str(int(total_qty))),
            ("Udhaar Baqi (Pending)", f"Rs {int(total_udhaar)}"),
            ("Stock Value (Abhi)", f"Rs {int(stock_val)}"),
        ]
        for label, val in rows:
            pdf.cell(90, 9, label, border=1)
            pdf.cell(0, 9, val, border=1, ln=True)
        pdf.ln(6)
        pdf.set_font("Arial", "I", 10)
        pdf.cell(0, 7, "Generated by MediStore Pro - Thanks!", ln=True, align='C')

        pdf_bytes = bytes(pdf.output(dest='S'))
        st.download_button(
            label="PDF Download Karo",
            data=pdf_bytes,
            file_name=f"{report_type}_Report_{period}.pdf",
            mime="application/pdf"
        )
        st.success("PDF taiyar hai! Upar PDF Download Karo dabao.")
# ---------- SETTINGS ----------
elif menu=="⚙️ Store Setting":
    st.header("⚙️ Store Setting - Customize")
    with st.form("set"):
        nn = st.text_input("Store Ka Naam", value=STORE_NAME)
        oo = st.text_input("Owner", value=OWNER)
        pp = st.text_input("Phone", value=PHONE)
        aa = st.text_input("Address", value=ADDRESS)
        if st.form_submit_button("Save Karo", use_container_width=True):
            conn.execute("UPDATE settings SET store_name=?, owner=?, phone=?, address=? WHERE id=1", (nn,oo,pp,aa))
            conn.commit(); st.success("Ho gaya!"); st.rerun()
# ---------- BACKUP ----------
elif menu=="💾 Backup":
    st.header("💾 Backup - Data Safe")
    st.success("Rozana backup download karke apne WhatsApp pe bhej do. Data kabhi nahi jayega.")
    if os.path.exists(DB):
        with open(DB,"rb") as f:
            st.download_button("💾 Full Backup Download", f, file_name=f"backup_{date.today()}.db", use_container_width=True)
    for tbl in ["stock","sales","purchase","udhaar"]:
        df = pd.read_sql(f"SELECT * FROM {tbl}", conn)
        st.download_button(f"📥 {tbl} Download (CSV)", df.to_csv(index=False).encode('utf-8'), file_name=f"{tbl}.csv", use_container_width=True)