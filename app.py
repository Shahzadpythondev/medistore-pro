import os
import io
import re
from datetime import date, timedelta

import bcrypt

import pandas as pd
import psycopg2
import psycopg2.extras
from psycopg2.pool import ThreadedConnectionPool
import streamlit as st


# =========================================================
# PASSWORD SECURITY
# =========================================================
def normalize_username(value):
    """Username ke andar spaces ko underscore mein badle."""
    return re.sub(r"\s+", "_", str(value or "").strip())


def hash_password(raw_password):
    """Password ko bcrypt hash mein convert kare."""
    return bcrypt.hashpw(
        str(raw_password).encode("utf-8"),
        bcrypt.gensalt(rounds=12),
    ).decode("utf-8")


def password_matches(raw_password, stored_password):
    """
    New bcrypt hashes verify kare.
    Purane plain-text passwords ko temporary support kare;
    successful login par unhein bcrypt hash mein upgrade kiya jayega.
    """
    if not stored_password:
        return False

    stored = str(stored_password)
    if stored.startswith(("$2a$", "$2b$", "$2y$")):
        try:
            return bcrypt.checkpw(
                str(raw_password).encode("utf-8"),
                stored.encode("utf-8"),
            )
        except (ValueError, TypeError):
            return False

    # Legacy plain-text password compatibility
    return str(raw_password) == stored


def delete_store_completely(store_id):
    """
    Selected store ka tamam data ek database transaction mein delete kare.
    Admin account ko delete karne ki ijazat nahi.
    """
    if not store_id or store_id == "admin":
        raise ValueError("Admin/default store delete nahi kiya ja sakta.")

    pool = get_connection_pool()
    db_conn = pool.getconn()
    cursor = None
    try:
        cursor = db_conn.cursor()
        cursor.execute(
            "SELECT 1 FROM users WHERE store_id=%s AND role='store' LIMIT 1",
            (store_id,),
        )
        if cursor.fetchone() is None:
            raise ValueError("Selected store account nahi mila.")

        # Har table mein sirf selected store_id ka data delete hoga.
        for table_name in ("stock", "sales", "purchase", "udhaar"):
            cursor.execute(
                f"DELETE FROM {table_name} WHERE store_id=%s",
                (store_id,),
            )

        cursor.execute("DELETE FROM settings WHERE store_id=%s", (store_id,))
        cursor.execute(
            "DELETE FROM users WHERE store_id=%s AND role='store'",
            (store_id,),
        )
        db_conn.commit()
    except Exception:
        db_conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        pool.putconn(db_conn)



# =========================================================
# 1. APP CONFIGURATION
# =========================================================
st.set_page_config(
    page_title="MediStore Pro",
    layout="wide",
    page_icon="💊",
    initial_sidebar_state="auto",
)


# =========================================================
# 2. DESIGN / CUSTOM CSS
# =========================================================
st.markdown(
    """<style>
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
    @media (max-width: 768px) {
        .block-container {padding-top: 3rem !important; padding-left: 0.8rem !important; padding-right: 0.8rem !important; padding-bottom: 5rem !important;}
    }
    </style>""",
    unsafe_allow_html=True,
)


# =========================================================
# 3. DATABASE CONNECTION POOL
#    Pool ek baar banta hai; har query ke baad connection
#    wapas pool mein chala jata hai.
# =========================================================
def get_database_url():
    """DATABASE_URL ko Streamlit Secrets ya environment se read kare."""
    try:
        db_url = st.secrets.get("DATABASE_URL", "")
    except Exception:
        db_url = ""

    if not db_url:
        db_url = os.environ.get("DATABASE_URL", "")

    if not db_url:
        st.error(
            "DATABASE_URL nahi mili. Streamlit > Settings > Secrets "
            "mein DATABASE_URL add karein."
        )
        st.stop()

    return db_url


@st.cache_resource
def get_connection_pool():
    """App server ke liye shared, thread-safe PostgreSQL connection pool."""
    db_url = get_database_url()
    return ThreadedConnectionPool(
        minconn=1,
        maxconn=5,
        dsn=db_url,
        connect_timeout=10,
    )


def run_db_query(sql, params=None, fetch=None):
    """
    Database query chalaye.
    fetch='one' ya 'all' data return karta hai; warna query execute hoti hai.
    """
    pool = get_connection_pool()
    db_conn = pool.getconn()
    cursor = None

    try:
        cursor = db_conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
        cursor.execute(sql, params or ())

        if fetch == "one":
            result = cursor.fetchone()
            db_conn.rollback()  # read transaction close
            return result
        if fetch == "all":
            result = cursor.fetchall()
            db_conn.rollback()  # read transaction close
            return result

        affected = cursor.rowcount
        db_conn.commit()
        return affected
    except Exception:
        db_conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        pool.putconn(db_conn)


# =========================================================
# 4. DATABASE HELPER FUNCTIONS
# =========================================================
def fetchone(sql, params=None):
    return run_db_query(sql, params, fetch="one")


def fetchall(sql, params=None):
    return run_db_query(sql, params, fetch="all") or []


def exec_sql(sql, params=None):
    return run_db_query(sql, params)


def read_sql(sql, params=None):
    """Pandas DataFrame banaye; SQL parameters safely pass hon."""
    pool = get_connection_pool()
    db_conn = pool.getconn()
    cursor = None

    try:
        cursor = db_conn.cursor()
        cursor.execute(sql, params or ())
        rows = cursor.fetchall()
        columns = [description[0] for description in cursor.description]
        result = pd.DataFrame(rows, columns=columns)
        db_conn.rollback()  # read transaction close
        return result
    except Exception:
        db_conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        pool.putconn(db_conn)


# =========================================================
# 5. DATABASE TABLES / ONE-TIME INITIALIZATION
#    Tables har page rerun par dobara create nahi hotin.
# =========================================================
@st.cache_resource
def initialize_database():
    pool = get_connection_pool()
    db_conn = pool.getconn()
    cursor = None

    try:
        cursor = db_conn.cursor()
        table_commands = [
            """CREATE TABLE IF NOT EXISTS settings (
                id BIGSERIAL PRIMARY KEY, store_name TEXT, owner TEXT,
                phone TEXT, address TEXT, status TEXT DEFAULT 'Active',
                expiry_date TEXT, store_id TEXT
            )""",
            """CREATE TABLE IF NOT EXISTS stock (
                id BIGSERIAL PRIMARY KEY, name TEXT, company TEXT, batch TEXT,
                qty DOUBLE PRECISION, buy_price DOUBLE PRECISION,
                sell_price DOUBLE PRECISION, expiry DATE, barcode TEXT,
                store_id TEXT
            )""",
            """CREATE TABLE IF NOT EXISTS sales (
                id BIGSERIAL PRIMARY KEY, date DATE, item TEXT,
                qty DOUBLE PRECISION, price DOUBLE PRECISION,
                total DOUBLE PRECISION, customer TEXT, payment TEXT,
                store_id TEXT
            )""",
            """CREATE TABLE IF NOT EXISTS purchase (
                id BIGSERIAL PRIMARY KEY, date DATE, item TEXT,
                qty DOUBLE PRECISION, total DOUBLE PRECISION,
                supplier TEXT, store_id TEXT
            )""",
            """CREATE TABLE IF NOT EXISTS udhaar (
                id BIGSERIAL PRIMARY KEY, date DATE, customer TEXT,
                amount DOUBLE PRECISION, status TEXT, store_id TEXT
            )""",
            """CREATE TABLE IF NOT EXISTS users (
                id BIGSERIAL PRIMARY KEY, username TEXT UNIQUE,
                password TEXT, role TEXT, store_id TEXT
            )""",
        ]

        for command in table_commands:
            cursor.execute(command)

        # Existing default admin/store ko sirf tab create kare jab missing ho.
        cursor.execute("SELECT 1 FROM users WHERE username=%s", ("admin",))
        if cursor.fetchone() is None:
            cursor.execute(
                """INSERT INTO users (username, password, role, store_id)
                   VALUES (%s, %s, %s, %s)""",
                ("admin", hash_password("admin123"), "admin", "admin"),
            )

        cursor.execute("SELECT 1 FROM settings WHERE store_id=%s", ("admin",))
        if cursor.fetchone() is None:
            cursor.execute(
                """INSERT INTO settings
                   (store_name, owner, phone, address, status, expiry_date, store_id)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (
                    "Meri Medical Store",
                    "Shahzad",
                    "0300-0000000",
                    "Main Bazaar",
                    "Active",
                    str(date.today() + timedelta(days=30)),
                    "admin",
                ),
            )
        db_conn.commit()
    except Exception:
        db_conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        pool.putconn(db_conn)


initialize_database()


# =========================================================
# 6. LOGIN SESSION INITIALIZATION
# =========================================================
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.role = ""
    st.session_state.store_id = ""
    st.session_state.username = ""


# =========================================================
# 7. LOGIN SCREEN
# =========================================================
if not st.session_state.logged_in:
    st.markdown(
        """<div style='text-align:center; padding:30px 10px;
        background: linear-gradient(135deg, #0f5132, #198754);
        border-radius: 18px;'>
        <div style='font-size:52px;'>💊</div>
        <div class='login-title'>MediStore Pro</div>
        <div class='login-sub'>Medical Store Ka Complete Hisab - Easy & Safe</div>
        </div>""",
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        with st.container(border=True):
            st.markdown(
                "<h3 style='text-align:center; margin:0;'>🔐 Login Karo</h3>"
                "<p style='text-align:center; color:#777; font-size:13px;'>"
                "Apna Username aur Password likho</p>",
                unsafe_allow_html=True,
            )
            username_input = st.text_input("Username")
            password_input = st.text_input("Password", type="password")

            if st.button("Login ➜", use_container_width=True):
                login_username = normalize_username(username_input)
                user = fetchone(
                    "SELECT * FROM users WHERE username=%s",
                    (login_username,),
                )
                if user and password_matches(password_input, user["password"]):
                    # Legacy plain-text password ko login par bcrypt mein upgrade kare.
                    if not str(user["password"]).startswith(("$2a$", "$2b$", "$2y$")):
                        exec_sql(
                            "UPDATE users SET password=%s WHERE id=%s",
                            (hash_password(password_input), user["id"]),
                        )

                    # Store inactive ho to login session start na ho.
                    if user["role"] == "store":
                        account = fetchone(
                            "SELECT status FROM settings WHERE store_id=%s",
                            (user["store_id"] or user["username"],),
                        )
                        if account and account["status"] == "Inactive":
                            st.error("⛔ Aapka Account Inactive Hai. Admin se rabta karen.")
                            st.stop()

                    st.session_state.logged_in = True
                    st.session_state.role = user["role"]
                    st.session_state.store_id = user["store_id"] or user["username"]
                    st.session_state.username = user["username"]
                    st.rerun()
                else:
                    st.error("Username ya Password ghalat hai!")

    st.markdown(
        "<p style='text-align:center; color:#999; font-size:12px; margin-top:14px;'>"
        "Made by Mr Shahzad | MediStore Pro<br>Support: 0347-1885780</p>",
        unsafe_allow_html=True,
    )
    st.stop()


# =========================================================
# 8. CURRENT STORE DETAILS / ACCOUNT STATUS
# =========================================================
SID = st.session_state.store_id
store_settings = fetchone(
    "SELECT * FROM settings WHERE store_id=%s",
    (SID,),
)

if not store_settings:
    exec_sql(
        """INSERT INTO settings
           (store_name, owner, phone, address, status, expiry_date, store_id)
           VALUES (%s, %s, %s, %s, %s, %s, %s)""",
        (
            f"{SID} Store",
            SID,
            "0300-0000000",
            "Main Bazaar",
            "Active",
            str(date.today() + timedelta(days=30)),
            SID,
        ),
    )
    store_settings = fetchone(
        "SELECT * FROM settings WHERE store_id=%s",
        (SID,),
    )

STORE_NAME = store_settings["store_name"]
OWNER = store_settings["owner"]
PHONE = store_settings["phone"]
ADDRESS = store_settings["address"]
STATUS = store_settings["status"]
EXP_DATE = store_settings["expiry_date"]

if st.session_state.role == "store" and STATUS == "Inactive":
    st.error("⛔ Aapka Account Inactive Hai. Admin se rabta karen.")
    if st.button("Logout"):
        st.session_state.logged_in = False
        st.rerun()
    st.stop()


# =========================================================
# 9. SIDEBAR NAVIGATION
# =========================================================
st.sidebar.title(f"💊 {STORE_NAME}")
st.sidebar.caption(
    f"{OWNER} | {PHONE} | Role: {st.session_state.role.upper()}"
)

if st.session_state.role == "admin":
    menu = st.sidebar.radio("Admin Menu", ["🛡️ Admin Panel"])
else:
    menu = st.sidebar.radio(
        "Menu",
        [
            "🏠 Dashboard",
            "💊 Stock",
            "🛒 Sale",
            "📦 Purchase",
            "📒 Udhaar",
            "📊 Report",
            "⚙️ Store Setting",
            "💾 Backup",
        ],
    )

st.sidebar.markdown("---")
st.sidebar.caption("Made by Mr Shahzad 💊")

if st.sidebar.button("🚪 Logout"):
    st.session_state.logged_in = False
    st.rerun()


# =========================================================
# 10. ADMIN PANEL
# =========================================================
if menu == "🛡️ Admin Panel":
    st.title("🛡️ Admin Panel - Shahzad Bhai")
    st.info("Yahan se tum saare stores ko control karoge. Passwords database mein bcrypt hashes ki form mein save hote hain.")

    c1, c2, c3 = st.columns(3)
    total_sale = fetchone(
        "SELECT COALESCE(SUM(total), 0) AS value FROM sales"
    )["value"]
    total_stock_val = fetchone(
        "SELECT COALESCE(SUM(qty * buy_price), 0) AS value FROM stock"
    )["value"]
    total_udhaar = fetchone(
        """SELECT COALESCE(SUM(amount), 0) AS value
           FROM udhaar WHERE status='Pending'"""
    )["value"]

    c1.metric("Total Sale (All Stores)", f"Rs {total_sale:,.0f}")
    c2.metric("Stock Value (All Stores)", f"Rs {total_stock_val:,.0f}")
    c3.metric("Total Udhaar (All Stores)", f"Rs {total_udhaar:,.0f}")

    st.subheader("🏪 Saare Stores - List")
    users_df = read_sql(
        """SELECT username AS Username, role AS Role, store_id AS Store_ID
           FROM users ORDER BY id"""
    )
    st.dataframe(users_df, use_container_width=True, hide_index=True)

    st.subheader("➕ Naya Store / Customer Add Karo")
    with st.container(border=True):
        with st.form("new_store"):
            nu = st.text_input("Naya Username - jese ali_store")
            np = st.text_input("Naya Password - jese ali123", type="password")
            nname = st.text_input("Store Ka Naam - jese Ali Medical Store")
            nowner = st.text_input("Owner Ka Naam - jese Ali")
            nphone = st.text_input("Phone")

            if st.form_submit_button("✅ Naya Store Banao", use_container_width=True):
                clean_username = normalize_username(nu)
                clean_password = np
                clean_store_name = nname.strip()

                if clean_username and clean_password and clean_store_name:
                    if clean_username.lower() == "admin":
                        st.error("admin username reserved hai. Doosra username use karein.")
                    else:
                        pool = get_connection_pool()
                        db_conn = pool.getconn()
                        cursor = None
                        try:
                            cursor = db_conn.cursor()
                            cursor.execute(
                                "SELECT 1 FROM users WHERE username=%s",
                                (clean_username,),
                            )
                            if cursor.fetchone():
                                st.error("Ye username pehle se hai!")
                            else:
                                cursor.execute(
                                    """INSERT INTO users (username, password, role, store_id)
                                       VALUES (%s, %s, 'store', %s)""",
                                    (
                                        clean_username,
                                        hash_password(clean_password),
                                        clean_username,
                                    ),
                                )
                                cursor.execute(
                                    """INSERT INTO settings
                                       (store_name, owner, phone, address, status, expiry_date, store_id)
                                       VALUES (%s, %s, %s, 'Main Bazaar', 'Active', %s, %s)""",
                                    (
                                        clean_store_name,
                                        nowner.strip(),
                                        nphone.strip(),
                                        str(date.today() + timedelta(days=30)),
                                        clean_username,
                                    ),
                                )
                                db_conn.commit()
                                st.success(
                                    f"Store create ho gaya! Username: {clean_username}"
                                )
                                st.rerun()
                        except psycopg2.IntegrityError:
                            db_conn.rollback()
                            st.error("Ye username pehle se maujood hai. Doosra username try karein.")
                        except Exception as exc:
                            db_conn.rollback()
                            st.error(f"Store save nahi ho saka: {exc}")
                        finally:
                            if cursor is not None:
                                cursor.close()
                            pool.putconn(db_conn)
                else:
                    st.error("Username, Password aur Store Naam zaroori hai")

    st.subheader("🏪 Store Status - Active / Inactive")
    all_stores = read_sql(
        """SELECT s.store_id, s.store_name, s.owner, s.status, s.expiry_date
           FROM settings s
           INNER JOIN users u ON u.store_id=s.store_id
           WHERE u.role='store'
           ORDER BY s.store_name"""
    )

    if all_stores.empty:
        st.info("Abhi koi store account nahi bana.")
    else:
        active_stores = all_stores[
            all_stores["status"].fillna("Active").str.lower() == "active"
        ]
        inactive_stores = all_stores[
            all_stores["status"].fillna("Active").str.lower() != "active"
        ]

        st.markdown("#### ✅ Active Stores")
        if active_stores.empty:
            st.caption("Koi Active Store nahi.")
        else:
            st.dataframe(active_stores, use_container_width=True, hide_index=True)

        st.markdown("#### ⛔ Inactive Stores")
        if inactive_stores.empty:
            st.caption("Koi Inactive Store nahi.")
        else:
            st.dataframe(inactive_stores, use_container_width=True, hide_index=True)

        store_lookup = all_stores.set_index("store_id").to_dict("index")
        store_ids = all_stores["store_id"].tolist()
        sel_store = st.selectbox(
            "Konsa Store Manage Karna Hai?",
            store_ids,
            format_func=lambda value: (
                f"{store_lookup[value]['store_name']} - {value} - "
                f"{store_lookup[value]['status']}"
            ),
            key="admin_manage_store",
        )

        b1, b2 = st.columns(2)
        current_status = str(store_lookup[sel_store]["status"] or "Active").lower()

        if b1.button(
            "⛔ Inactive Kar Do" if current_status == "active" else "✅ Active Kar Do",
            use_container_width=True,
        ):
            next_status = "Inactive" if current_status == "active" else "Active"
            exec_sql(
                "UPDATE settings SET status=%s WHERE store_id=%s",
                (next_status, sel_store),
            )
            st.success(f"Store {next_status} ho gaya!")
            st.rerun()

        with st.expander("🗑️ Store Permanently Delete Karo"):
            st.warning(
                "Warning: Is action se selected store ka stock, sales, purchase, "
                "udhaar, settings aur login account permanently delete ho jayega. "
                "Pehle backup download kar lena."
            )
            st.write(f"Selected Store: **{store_lookup[sel_store]['store_name']} ({sel_store})**")
            confirm_store_id = st.text_input(
                "Confirm karne ke liye neeche exact Store ID likhein",
                key="confirm_delete_store_id",
            )
            confirm_delete = st.checkbox(
                "Main samajhta/samajhti hoon ke ye data permanently delete hoga.",
                key="confirm_delete_store_checkbox",
            )
            if st.button(
                "⚠️ Permanently Delete Store",
                type="primary",
                use_container_width=True,
                key="permanent_delete_store_button",
            ):
                if confirm_store_id.strip() != sel_store:
                    st.error("Store ID match nahi hui. Delete nahi kiya gaya.")
                elif not confirm_delete:
                    st.error("Pehle confirmation checkbox tick karein.")
                else:
                    try:
                        delete_store_completely(sel_store)
                        st.success("Selected store aur uska tamam data delete ho gaya.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Store delete nahi ho saka: {exc}")

    st.subheader("Password Change Karo")
    usernames = [row["username"] for row in fetchall(
        "SELECT username FROM users ORDER BY username"
    )]
    with st.form("pass_change"):
        if usernames:
            ch_user = st.selectbox("Kis Ka Password Change Karna Hai?", usernames)
        else:
            ch_user = None
        new_pass = st.text_input("Naya Password", type="password")

        if st.form_submit_button("Password Change Karo"):
            if ch_user and new_pass:
                exec_sql(
                    "UPDATE users SET password=%s WHERE username=%s",
                    (hash_password(new_pass), ch_user),
                )
                st.success(f"{ch_user} ka password securely change ho gaya!")
                st.rerun()


# =========================================================
# 11. STORE DASHBOARD
# =========================================================
elif menu == "🏠 Dashboard":
    st.markdown(
        f"""<div style="background: linear-gradient(90deg, #0f5132, #198754);
        padding: 18px 20px; border-radius: 14px; color: white;">
        <h2 style="margin:0; color:white;">💊 {STORE_NAME}</h2>
        <p style="margin:4px 0 0 0; opacity:0.9; font-size:14px;">
        {OWNER} &nbsp;|&nbsp; {PHONE} &nbsp;|&nbsp; {ADDRESS} &nbsp;|&nbsp;
        📅 {date.today().strftime('%d %B %Y')}</p></div>""",
        unsafe_allow_html=True,
        )
    st.write("")

    today = date.today()
    today_sale = fetchone(
        """SELECT COALESCE(SUM(total), 0) AS amount, COUNT(*) AS bills
           FROM sales WHERE date=%s AND store_id=%s""",
        (today, SID),
        )
    month_sale = fetchone(
        """SELECT COALESCE(SUM(total), 0) AS value FROM sales
           WHERE date >= %s AND date < %s AND store_id=%s""",
        (today.replace(day=1), (today.replace(day=28) + timedelta(days=4)).replace(day=1), SID),
        )["value"]
    month_pur = fetchone(
        """SELECT COALESCE(SUM(total), 0) AS value FROM purchase
           WHERE date >= %s AND date < %s AND store_id=%s""",
        (today.replace(day=1), (today.replace(day=28) + timedelta(days=4)).replace(day=1), SID),
        )["value"]
    # --- DASHBOARD SAHI PROFIT --
    month_sales_df = read_sql(
        """SELECT * FROM sales
           WHERE date >= %s AND date < %s AND store_id=%s""",
        ((today.replace(day=1)), (today.replace(day=28) + timedelta(days=4)).replace(day=1), SID),
        )
     month_profit = 0
     if not month_sales_df.empty:
        for _, row in month_sales_df.iterrows():
            # --- FIX 1: Profit Sale wale Buy Price se, Stock wale se nahi ---
            if "buy_price" in row and row["buy_price"] is not None and float(row["buy_price"]) > 0:
                buy = float(row["buy_price"])
            else:
                # Purani Sales jahan buy_price save nahi tha, unke liye Stock se lo
                stock_row = fetchone(
                    "SELECT buy_price FROM stock WHERE name=%s AND store_id=%s LIMIT 1",
                    (row["item"], SID),
                )
                buy = float(stock_row["buy_price"]) if stock_row and stock_row["buy_price"] else 0
                sell = float(row["price"]) if row["price"] else 0
                qty = float(row["qty"]) if row["qty"] else 0
                month_profit += (sell - buy) * qty
    total_stock = fetchone(
        """SELECT COUNT(*) AS items, COALESCE(SUM(qty), 0) AS quantity,
                  COALESCE(SUM(qty * buy_price), 0) AS value
           FROM stock WHERE store_id=%s""",
        (SID,),
        )
    total_udhaar = fetchone(
        """SELECT COALESCE(SUM(amount), 0) AS value FROM udhaar
           WHERE status='Pending' AND store_id=%s""",
        (SID,),
        )["value"]
    low_stock = fetchone(
        "SELECT COUNT(*) AS value FROM stock WHERE qty <= 10 AND store_id=%s",
        (SID,),
        )["value"]
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(
            f"""<div style="background:#e8f5e9; padding:14px; border-radius:12px;
            border-left:5px solid #198754;"><p style="margin:0; font-size:13px; color:#555;">
            Aaj Ki Sale</p><h3 style="margin:4px 0 0 0;">Rs {today_sale['amount']:,.0f}</h3>
            <p style="margin:2px 0 0 0; font-size:12px; color:#198754;">
            {today_sale['bills']} Bills Today</p></div>""",
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"""<div style="background:#e3f2fd; padding:14px; border-radius:12px;
            border-left:5px solid #0d6efd;"><p style="margin:0; font-size:13px; color:#555;">
            Is Mahine Ki Sale</p><h3 style="margin:4px 0 0 0;">Rs {month_sale:,.0f}</h3>
            <p style="margin:2px 0 0 0; font-size:12px; color:#0d6efd;">
            Profit: Rs {month_profit:.0f}</p></div>""",
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            f"""<div style="background:#fff3cd; padding:14px; border-radius:12px;
            border-left:5px solid #ffc107;"><p style="margin:0; font-size:13px; color:#555;">
            Total Stock Value</p><h3 style="margin:4px 0 0 0;">Rs {total_stock['value']:,.0f}</h3>
            <p style="margin:2px 0 0 0; font-size:12px; color:#856404;">
            {total_stock['items']} Items | {int(total_stock['quantity'])} Qty</p></div>""",
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            f"""<div style="background:#fde8e8; padding:14px; border-radius:12px;
            border-left:5px solid #dc3545;"><p style="margin:0; font-size:13px; color:#555;">
            Udhaar Baqi</p><h3 style="margin:4px 0 0 0;">Rs {total_udhaar:,.0f}</h3>
            <p style="margin:2px 0 0 0; font-size:12px; color:#dc3545;">
            Low Stock: {low_stock} Items</p></div>""",
            unsafe_allow_html=True,
        )

    st.write("")
    left, right = st.columns([2, 1])

    with left:
        today_pur = fetchone(
            "SELECT COALESCE(SUM(total), 0) AS value FROM purchase WHERE date=%s AND store_id=%s",
            (today, SID),
        )["value"]
        today_sales_df = read_sql(
    "SELECT * FROM sales WHERE date=%s AND store_id=%s",
    (today, SID),
)
    today_profit = 0
    if not today_sales_df.empty:
        for _, row in today_sales_df.iterrows():
            stock_row = fetchone(
                "SELECT buy_price FROM stock WHERE name=%s AND store_id=%s LIMIT 1",
                (row["item"], SID),
            )
            buy = float(stock_row["buy_price"]) if stock_row and stock_row["buy_price"] else 0
            sell = float(row["price"]) if row["price"] else 0
            qty = float(row["qty"]) if row["qty"] else 0
            today_profit += (sell - buy) * qty
        st.markdown(
            f"""<div style="background:#e8f5e9; padding:16px; border-radius:12px;
            border:1px solid #198754;"><p style="margin:0; font-size:13px; color:#555;">
            💰 Aaj Ka Profit</p><h2 style="margin:4px 0 0 0; color:#0f5132;">
            Rs {today_profit:,.0f}</h2><p style="margin:4px 0 0 0; font-size:12px; color:#555;">
            Aaj Sale: Rs {today_sale['amount']:,.0f} | Aaj Purchase: Rs {today_pur:,.0f}
            </p></div>""",
            unsafe_allow_html=True,
        )
        st.write("")
        st.subheader("🏆 Top 5 Bikne Wali Dawaiyan")
        top_df = read_sql(
            """SELECT item AS Dawai, SUM(qty) AS Qty, SUM(total) AS Total
               FROM sales WHERE store_id=%s GROUP BY item
               ORDER BY Qty DESC LIMIT 5""",
            (SID,),
        )
        if top_df.empty:
            st.info("Abhi koi sale nahi hai.")
        else:
            st.dataframe(top_df, use_container_width=True, hide_index=True)

        st.subheader("🧾 Aaj Ki Aakhri 5 Sales")
        recent = read_sql(
            """SELECT item AS Dawai, qty AS Qty, total AS Total,
                      customer AS Customer, payment AS Payment
               FROM sales WHERE date=%s AND store_id=%s
               ORDER BY id DESC LIMIT 5""",
            (today, SID),
        )
        if recent.empty:
            st.caption("Aaj abhi tak koi sale nahi hui.")
        else:
            st.dataframe(recent, use_container_width=True, hide_index=True)

    with right:
        st.subheader("⚠️ Zaroori Alerts")
        if low_stock > 0:
            low_df = read_sql(
                """SELECT name AS Dawai, qty AS Bachi FROM stock
                   WHERE qty <= 10 AND store_id=%s ORDER BY qty""",
                (SID,),
            )
            st.error(f"{low_stock} Dawaiyan khatam hone wali hain!")
            st.dataframe(low_df, use_container_width=True, hide_index=True)
        else:
            st.success("Stock theek hai.")

        exp = read_sql(
            """SELECT name AS Dawai, expiry AS Expiry FROM stock
               WHERE expiry <= CURRENT_DATE + INTERVAL '30 days'
               AND store_id=%s ORDER BY expiry LIMIT 5""",
            (SID,),
        )
        if not exp.empty:
            st.warning("30 din me expire hone wali dawai:")
            st.dataframe(exp, use_container_width=True, hide_index=True)
        else:
            st.success("Koi dawai expire nahi ho rahi.")

    st.caption("Made by Mr Shahzad | MediStore Pro - Support: 0347-1885780")


# =========================================================
# 12. STOCK MANAGEMENT
# =========================================================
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
            expiry = st.date_input("Expiry", value=date.today() + timedelta(days=365))

            if st.form_submit_button("Add Karo", use_container_width=True):
                if name.strip():
                    exec_sql(
                        """INSERT INTO stock
                           (name, company, batch, qty, buy_price, sell_price,
                            expiry, barcode, store_id)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, '', %s)""",
                        (name.strip(), company, batch, qty, buy, sell, expiry, SID),
                    )
                    st.success("Add ho gayi!")

    search = st.text_input("🔍 Search...")
    df = read_sql(
        """SELECT * FROM stock
           WHERE store_id=%s AND name ILIKE %s
           ORDER BY name LIMIT 500""",
        (SID, f"%{search}%"),
    )
    st.dataframe(df, use_container_width=True, hide_index=True)

    if not df.empty:
        st.subheader("✏️ Stock Edit / Delete")
        stock_rows = df.set_index("id").to_dict("index")
        sel_id = st.selectbox(
            "Kis Dawai Ko Theek Karna Hai?",
            df["id"].tolist(),
            format_func=lambda value: (
                f"{stock_rows[value]['name']} - Qty: {stock_rows[value]['qty']}"
            ),
        )
        row = stock_rows[sel_id]

        c1, c2, c3 = st.columns(3)
        new_qty = c1.number_input("Nayi Quantity", value=float(row["qty"]))
        new_sell = c2.number_input("Nayi Sale Price", value=float(row["sell_price"]))
        new_buy = c3.number_input("Nayi Buy Price", value=float(row["buy_price"]))
        b1, b2 = st.columns(2)

        if b1.button("✅ Stock Edit Karo", use_container_width=True):
            exec_sql(
                """UPDATE stock SET qty=%s, sell_price=%s, buy_price=%s
                   WHERE id=%s AND store_id=%s""",
                (new_qty, new_sell, new_buy, int(sel_id), SID),
            )
            st.success("Stock theek ho gaya!")

        if b2.button("🗑️ Stock Delete Karo", use_container_width=True):
            exec_sql(
                "DELETE FROM stock WHERE id=%s AND store_id=%s",
                (int(sel_id), SID),
            )
            st.warning("Stock delete ho gaya!")
            st.rerun()


# =========================================================
# 13. SALES / BILLING
# =========================================================
elif menu == "🛒 Sale":
    st.header("🛒 Sale / Billing")
    df = read_sql(
        """SELECT * FROM stock
           WHERE qty > 0 AND store_id=%s ORDER BY name LIMIT 1000""",
        (SID,),
    )

    if df.empty:
        st.warning("Pehle Stock add karen.")
    else:
        # ID se selection karne par same naam ki multiple medicines bhi alag rahengi.
        stock_options = df.set_index("id").to_dict("index")
        selected_stock_id = st.selectbox(
            "Dawai Select Karo",
            df["id"].tolist(),
            format_func=lambda value: stock_options[value]["name"],
        )
        row = stock_options[selected_stock_id]

        st.info(
            f"Available: {row['qty']} | Price: Rs {row['sell_price']} | Exp: {row['expiry']}"
        )
        qty = st.number_input(
            "Quantity",
            min_value=1.0,
            max_value=float(row["qty"]),
            step=1.0,
        )
        cust = st.text_input("Customer Ka Naam")
        pay = st.selectbox("Payment", ["Cash", "Udhaar", "JazzCash / EasyPaisa"])
        total = qty * float(row["sell_price"])
        st.metric("Total Bill", f"Rs {total:,.0f}")

        if st.button("✅ Sale Confirm Karo", use_container_width=True):
            # --- FIX 1: Profit 100% Accurate ---
            try:
                exec_sql("ALTER TABLE sales ADD COLUMN IF NOT EXISTS buy_price FLOAT DEFAULT 0")
            except:
                pass
            sale_buy_price = float(row["buy_price"]) if "buy_price" in row else 0

            exec_sql(
                """UPDATE stock SET qty=qty-%s
                   WHERE id=%s AND store_id=%s AND qty >= %s""",
                (qty, int(selected_stock_id), SID, qty),
            )
            exec_sql(
                """INSERT INTO sales
                   (date, item, qty, price, total, customer, payment, store_id, buy_price)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (
                    date.today(),
                    row["name"],
                    qty,
                    float(row["sell_price"]),
                    total,
                    cust,
                    pay,
                    SID,
                    sale_buy_price,
                ),
            )
            if pay == "Udhaar" and cust:
                exec_sql(
                    """INSERT INTO udhaar (date, customer, amount, status, store_id)
                       VALUES (%s, %s, %s, 'Pending', %s)""",
                    (date.today(), cust, total, SID),
                )
            st.success("Sale ho gayi!")

    st.subheader("Aaj Ki Sales")
    sales_df = read_sql(
        """SELECT * FROM sales WHERE date=%s AND store_id=%s
           ORDER BY id DESC LIMIT 500""",
        (date.today(), SID),
    )
    st.dataframe(sales_df, use_container_width=True, hide_index=True)

    if not sales_df.empty:
        st.subheader("✏️ Sale Edit / Delete")
        sale_rows = sales_df.set_index("id").to_dict("index")
        sel_sale = st.selectbox(
            "Kis Sale Ko Theek Karna Hai?",
            sales_df["id"].tolist(),
            format_func=lambda value: (
                f"{sale_rows[value]['item']} - Qty: {sale_rows[value]['qty']} "
                f"- Rs {sale_rows[value]['total']}"
            ),
        )
        srow = sale_rows[sel_sale]
        st.caption(
            f"Sale: {srow['item']} | Customer: {srow['customer']} | Payment: {srow['payment']}"
        )
        b1, b2 = st.columns(2)

        if b1.button("🗑️ Sale Delete Karo - Stock Wapis Hoga", use_container_width=True):
            exec_sql(
                """UPDATE stock SET qty=qty+%s
                   WHERE name=%s AND store_id=%s""",
                (float(srow["qty"]), srow["item"], SID),
            )
            exec_sql(
                "DELETE FROM sales WHERE id=%s AND store_id=%s",
                (int(sel_sale), SID),
            )
            if srow["payment"] == "Udhaar" and srow["customer"]:
                exec_sql(
                    """DELETE FROM udhaar
                       WHERE customer=%s AND amount=%s AND store_id=%s AND date=%s""",
                    (srow["customer"], float(srow["total"]), SID, srow["date"]),
                )
            st.warning("Sale delete ho gayi, Stock wapis aa gaya!")
            st.rerun()

        if b2.button("❌ Sirf Sale Delete Karo - Stock Wapis Nahi Hoga", use_container_width=True):
            exec_sql(
                "DELETE FROM sales WHERE id=%s AND store_id=%s",
                (int(sel_sale), SID),
            )
            st.warning("Sale delete ho gayi!")
            st.rerun()


# =========================================================
# 14. PURCHASE MANAGEMENT
# =========================================================
elif menu == "📦 Purchase":
    st.header("📦 Purchase")

    with st.form("pur"):
        # --- FIX 2: Purchase me Purani Dawai Search ---
        stock_list = read_sql("SELECT name, qty, buy_price FROM stock WHERE store_id=%s ORDER BY name", (SID,))
        all_names = stock_list['name'].tolist() if not stock_list.empty else []
 
        choice = st.selectbox("Dawai Ka Naam (Search Karo)",
            ["+ Nayi Dawai Add Karo"] + all_names)

        if choice == "+ Nayi Dawai Add Karo":
            item = st.text_input("Nayi Dawai Ka Naam Likho")
        else:
            item = choice
         # Purani dawai ki detail dikhao
            old_info = stock_list[stock_list['name'] == choice].iloc[0]
            st.info(f"Stock me pehle se hai: Qty = {old_info['qty']} | Purana Buy Price = Rs {old_info['buy_price']}")

        qty = st.number_input("Quantity", min_value=1.0)
        total = st.number_input("Total Bill", min_value=0.0)
        supp = st.text_input("Supplier")

        if st.form_submit_button("Save Karo", use_container_width=True):
            if not item.strip():
                st.error("Dawai Ka Naam zaroori hai.")
            else:
                exec_sql(
                    """INSERT INTO purchase (date, item, qty, total, supplier, store_id)
                       VALUES (%s, %s, %s, %s, %s, %s)""",
                    (date.today(), item.strip(), qty, total, supp, SID),
                )
                old_stock = fetchone(
                    "SELECT * FROM stock WHERE name=%s AND store_id=%s ORDER BY id LIMIT 1",
                    (item.strip(), SID),
                )
                per_price = float(total) / float(qty) if float(qty) > 0 else 0

                if old_stock:
                    exec_sql(
                        """UPDATE stock SET qty=qty+%s, buy_price=%s
                           WHERE id=%s AND store_id=%s""",
                        (qty, per_price, old_stock["id"], SID),
                    )
                else:
                    exec_sql(
                        """INSERT INTO stock
                           (name, company, batch, qty, buy_price, sell_price,
                            expiry, barcode, store_id)
                           VALUES (%s, '', '', %s, %s, %s, %s, '', %s)""",
                        (
                            item.strip(),
                            qty,
                            per_price,
                            per_price,
                            date.today() + timedelta(days=365),
                            SID,
                        ),
                    )
                st.success("Save ho gaya!")

    df_p = read_sql(
        """SELECT * FROM purchase WHERE store_id=%s
           ORDER BY id DESC LIMIT 50""",
        (SID,),
    )
    st.dataframe(df_p, use_container_width=True, hide_index=True)

    if not df_p.empty:
        st.subheader("✏️ Purchase Edit / Delete")
        purchase_rows = df_p.set_index("id").to_dict("index")
        sel_pur = st.selectbox(
            "Kis Purchase Ko Theek Karna Hai?",
            df_p["id"].tolist(),
            format_func=lambda value: (
                f"{purchase_rows[value]['item']} - Qty: {purchase_rows[value]['qty']} "
                f"- Rs {purchase_rows[value]['total']} - {purchase_rows[value]['supplier']}"
            ),
        )
        prow = purchase_rows[sel_pur]
        st.caption(
            f"Purchase: {prow['item']} | Supplier: {prow['supplier']} | Date: {prow['date']}"
        )

        c1, c2, c3 = st.columns(3)
        new_p_qty = c1.number_input(
            "Nayi Quantity", value=float(prow["qty"]), min_value=0.0, step=1.0
        )
        new_p_total = c2.number_input(
            "Naya Total Bill", value=float(prow["total"]), min_value=0.0
        )
        new_p_supp = c3.text_input(
            "Naya Supplier", value=str(prow["supplier"] if prow["supplier"] else "")
        )
        b1, b2, b3 = st.columns(3)

        if b1.button("✅ Purchase Edit Karo", use_container_width=True):
            diff_qty = float(new_p_qty) - float(prow["qty"])
            new_per_price = (
                float(new_p_total) / float(new_p_qty) if float(new_p_qty) > 0 else 0
            )
            exec_sql(
                """UPDATE purchase SET qty=%s, total=%s, supplier=%s
                   WHERE id=%s AND store_id=%s""",
                (float(new_p_qty), float(new_p_total), new_p_supp, int(sel_pur), SID),
            )
            exec_sql(
                """UPDATE stock SET qty=qty+%s, buy_price=%s
                   WHERE name=%s AND store_id=%s""",
                (diff_qty, new_per_price, prow["item"], SID),
            )
            st.success("Purchase theek ho gayi, Stock bhi update ho gaya!")

        if b2.button("🗑️ Purchase Delete Karo - Stock Kam Hoga", use_container_width=True):
            exec_sql(
                """UPDATE stock SET qty=qty-%s
                   WHERE name=%s AND store_id=%s""",
                (float(prow["qty"]), prow["item"], SID),
            )
            exec_sql(
                "DELETE FROM purchase WHERE id=%s AND store_id=%s",
                (int(sel_pur), SID),
            )
            st.warning("Purchase delete ho gayi, Stock kam ho gaya!")
            st.rerun()

        if b3.button("❌ Sirf Purchase Delete Karo", use_container_width=True):
            exec_sql(
                "DELETE FROM purchase WHERE id=%s AND store_id=%s",
                (int(sel_pur), SID),
            )
            st.warning("Purchase delete ho gayi!")
            st.rerun()


# =========================================================
# 15. UDHAR KHATA
# =========================================================
elif menu == "📒 Udhaar":
    st.header("📒 Udhaar Khata")

    with st.expander("➕ Naya Udhaar Add Karo", expanded=True):
        with st.form("new_udhaar"):
            c1, c2 = st.columns(2)
            cust_name = c1.text_input("Customer Ka Naam *")
            amt = c2.number_input("Kitne Rs Udhaar Diye?", min_value=0.0, step=10.0)

            if st.form_submit_button("Udhaar Add Karo", use_container_width=True):
                if cust_name.strip() and amt > 0:
                    exec_sql(
                        """INSERT INTO udhaar (date, customer, amount, status, store_id)
                           VALUES (%s, %s, %s, 'Pending', %s)""",
                        (date.today(), cust_name.strip(), amt, SID),
                    )
                    st.success("Add ho gaya!")

    df = read_sql(
        """SELECT * FROM udhaar WHERE status='Pending' AND store_id=%s
           ORDER BY id DESC LIMIT 1000""",
        (SID,),
    )
    st.dataframe(df, use_container_width=True, hide_index=True)

    if not df.empty:
        st.subheader("✏️ Udhaar Edit / Delete")
        st.metric("Total Udhaar Baqi", f"Rs {df['amount'].sum():,.0f}")
        udhaar_rows = df.set_index("id").to_dict("index")
        uid = st.selectbox(
            "Kis Ka Udhaar Theek Karna Hai?",
            df["id"].tolist(),
            format_func=lambda value: (
                f"{udhaar_rows[value]['customer']} - Rs {udhaar_rows[value]['amount']}"
            ),
        )
        urow = udhaar_rows[uid]
        c1, c2 = st.columns(2)
        new_u_cust = c1.text_input("Naya Customer Naam", value=str(urow["customer"]))
        new_u_amt = c2.number_input(
            "Nayi Amount", value=float(urow["amount"]), min_value=0.0
        )
        b1, b2, b3 = st.columns(3)

        if b1.button("✅ Udhaar Edit Karo", use_container_width=True):
            exec_sql(
                """UPDATE udhaar SET customer=%s, amount=%s
                   WHERE id=%s AND store_id=%s""",
                (new_u_cust, float(new_u_amt), int(uid), SID),
            )
            st.success("Udhaar theek ho gaya!")

        if b2.button("💰 Clear Kar Do", use_container_width=True):
            exec_sql(
                "UPDATE udhaar SET status='Paid' WHERE id=%s AND store_id=%s",
                (int(uid), SID),
            )
            st.success("Clear ho gaya!")

        if b3.button("🗑️ Delete Kar Do", use_container_width=True):
            exec_sql(
                "DELETE FROM udhaar WHERE id=%s AND store_id=%s",
                (int(uid), SID),
            )
            st.warning("Delete ho gaya!")
            st.rerun()


# =========================================================
# 16. REPORTS / PDF EXPORT
# =========================================================
elif menu == "📊 Report":
    st.header("📊 Report")
    report_type = st.radio("Report Kis Tarah Chahiye?", ["Monthly", "Yearly"], horizontal=True)

    if report_type == "Monthly":
        month = st.text_input("Monthly (YYYY-MM)", value=date.today().strftime("%Y-%m"))
        period = month
        sale_q = """SELECT * FROM sales WHERE date::text LIKE %s AND store_id=%s"""
        pur_q = """SELECT * FROM purchase WHERE date::text LIKE %s AND store_id=%s"""
        report_params = (month + "%", SID)
    else:
        year = st.text_input("Yearly (YYYY)", value=str(date.today().year))
        period = year
        sale_q = """SELECT * FROM sales WHERE date::text LIKE %s AND store_id=%s"""
        pur_q = """SELECT * FROM purchase WHERE date::text LIKE %s AND store_id=%s"""
        report_params = (year + "%", SID)

    sale_all = read_sql("SELECT * FROM sales WHERE store_id=%s", (SID,))
    purchase_all = read_sql("SELECT * FROM purchase WHERE store_id=%s", (SID,))

    def _filter_by_period(df):
        if df.empty:
            return df
        d = pd.to_datetime(df["date"], errors="coerce", dayfirst=True)
        if report_type == "Monthly":
            mask = d.dt.strftime("%Y-%m") == period
        else:
            mask = d.dt.strftime("%Y") == period
        return df[mask]

    sale_month = _filter_by_period(sale_all)
    purchase_month = _filter_by_period(purchase_all)
    total_sale = sale_month["total"].sum() if not sale_month.empty and "total" in sale_month.columns else 0
    total_purchase = purchase_month["total"].sum() if not purchase_month.empty and "total" in purchase_month.columns else 0
    total_profit = 0
    if not sale_month.empty:
        for _, row in sale_month.iterrows():
            stock_row = fetchone("SELECT buy_price FROM stock WHERE name=%s AND store_id=%s LIMIT 1", (row["item"], SID))
            buy = float(stock_row["buy_price"]) if stock_row and stock_row["buy_price"] else 0
            sell = float(row["price"]) if row["price"] else 0
            qty = float(row["qty"]) if row["qty"] else 0
            total_profit += (sell - buy) * qty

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
        pdf = FPDF(orientation="P", unit="mm", format="A4")
        pdf.set_auto_page_break(auto=False)
        pdf.add_page()
        pdf.set_font("Arial", "B", 18)
        pdf.cell(0, 12, STORE_NAME, ln=True, align="C")
        pdf.set_font("Arial", "", 11)
        pdf.cell(0, 7, f"{OWNER} | {PHONE} | {ADDRESS}", ln=True, align="C")
        pdf.cell(0, 7, f"{report_type} Report - Period: {period}", ln=True, align="C")
        pdf.ln(4)
        pdf.set_font("Arial", "B", 13)
        pdf.cell(0, 9, "Summary", ln=True)
        pdf.set_font("Arial", "", 12)
        rows = [("Total Sale", f"Rs {int(total_sale)}"), ("Total Purchase", f"Rs {int(total_purchase)}"), ("Net Profit", f"Rs {int(total_profit)}"), ("Total Bills", f"{len(sale_month)}")]
        for label, value in rows:
            pdf.cell(90, 9, label, border=1)
            pdf.cell(0, 9, value, border=1, ln=True)
        pdf.ln(6)
        pdf.set_font("Arial", "I", 10)
        pdf.cell(0, 7, "Generated by MediStore Pro - Thanks!", ln=True, align="C")
        pdf_bytes = bytes(pdf.output(dest="S"))
        st.download_button(label="PDF Download Karo", data=pdf_bytes, file_name=f"{report_type}_Report_{period}.pdf", mime="application/pdf")


# =========================================================
# 17. STORE SETTINGS
# =========================================================
elif menu == "⚙️ Store Setting":
    st.header("⚙️ Store Setting")

    with st.form("set"):
        nn = st.text_input("Store Ka Naam", value=STORE_NAME)
        oo = st.text_input("Owner", value=OWNER)
        pp = st.text_input("Phone", value=PHONE)
        aa = st.text_input("Address", value=ADDRESS)

        if st.form_submit_button("Save Karo", use_container_width=True):
            exec_sql(
                """UPDATE settings SET store_name=%s, owner=%s, phone=%s, address=%s
                   WHERE store_id=%s""",
                (nn, oo, pp, aa, SID),
            )
            st.success("Ho gaya!")


# =========================================================
# 18. DATA BACKUP / EXCEL AND CSV EXPORT
# =========================================================
elif menu == "💾 Backup":
    st.header("💾 Backup - Apna Data Safe Karo")
    st.info(
        "Roz ya Haftay me 1 baar neeche wala button dabao "
        "aur file apne Mobile me save kar lo."
    )

    # Backup page par har table ek hi baar read hoti hai.
    backup_tables = {}
    for table_name in ["stock", "sales", "purchase", "udhaar"]:
        backup_tables[table_name] = read_sql(
            f"SELECT * FROM {table_name} WHERE store_id=%s",
            (SID,),
        )

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for table_name, table_df in backup_tables.items():
            table_df.to_excel(writer, sheet_name=table_name, index=False)

    st.download_button(
        "📥 📗 FULL BACKUP Download Karo (Excel - 1 File Me Sab Kuch)",
        buf.getvalue(),
        file_name=f"MediStore_Backup_{SID}_{date.today()}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )

    st.markdown("---")
    st.subheader("Alag Alag File Chahiye To")
    for table_name, table_df in backup_tables.items():
        st.download_button(
            f"📥 {table_name} Download (CSV)",
            table_df.to_csv(index=False).encode("utf-8"),
            file_name=f"{table_name}_{date.today()}.csv",
            use_container_width=True,
        )

    st.caption(
        "Tip: Is Excel file ko WhatsApp pe khud ko bhej do, taake wo hamesha safe rahe."
    )
