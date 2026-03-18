import sqlite3
import hashlib
import random
from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Startup Runway Analysis", page_icon="📊", layout="wide")

DB_PATH = "runway_analysis.db"
CATEGORY_PALETTE = px.colors.qualitative.Alphabet + px.colors.qualitative.Bold + px.colors.qualitative.Set3


# -----------------------------
# Database helpers
# -----------------------------
def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS companies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                cash_on_hand REAL NOT NULL DEFAULT 0,
                runway_months REAL NOT NULL DEFAULT 12,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                color TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(company_id, name),
                FOREIGN KEY(company_id) REFERENCES companies(id) ON DELETE CASCADE
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS recurring_spend_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_id INTEGER NOT NULL,
                category_id INTEGER NOT NULL,
                item_name TEXT NOT NULL,
                monthly_cost REAL NOT NULL,
                description TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(company_id) REFERENCES companies(id) ON DELETE CASCADE,
                FOREIGN KEY(category_id) REFERENCES categories(id) ON DELETE CASCADE
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS one_time_spend_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_id INTEGER NOT NULL,
                category_id INTEGER NOT NULL,
                item_name TEXT NOT NULL,
                cost REAL NOT NULL,
                description TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(company_id) REFERENCES companies(id) ON DELETE CASCADE,
                FOREIGN KEY(category_id) REFERENCES categories(id) ON DELETE CASCADE
            )
            """
        )
        conn.execute("PRAGMA foreign_keys = ON")
        conn.commit()


def format_money(value: float) -> str:
    return f"${value:,.2f}"


def category_color_for(company_name: str, category_name: str, used_colors: set[str]) -> str:
    seed = int(hashlib.sha256(f"{company_name}::{category_name}".encode("utf-8")).hexdigest(), 16)
    rng = random.Random(seed)
    available = [c for c in CATEGORY_PALETTE if c not in used_colors]
    if available:
        return rng.choice(available)
    return rng.choice(CATEGORY_PALETTE)


def get_companies() -> pd.DataFrame:
    with get_conn() as conn:
        return pd.read_sql_query(
            "SELECT id, name, cash_on_hand, runway_months, created_at FROM companies ORDER BY name",
            conn,
        )


def add_company(name: str):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO companies (name, cash_on_hand, runway_months, created_at) VALUES (?, ?, ?, ?)",
            (name, 0.0, 12.0, str(date.today())),
        )
        conn.commit()


def delete_company(company_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM companies WHERE id = ?", (company_id,))
        conn.commit()


def update_company_financials(company_id: int, cash_on_hand: float, runway_months: float):
    with get_conn() as conn:
        conn.execute(
            "UPDATE companies SET cash_on_hand = ?, runway_months = ? WHERE id = ?",
            (cash_on_hand, runway_months, company_id),
        )
        conn.commit()


def get_company(company_id: int) -> sqlite3.Row | None:
    with get_conn() as conn:
        return conn.execute(
            "SELECT id, name, cash_on_hand, runway_months, created_at FROM companies WHERE id = ?",
            (company_id,),
        ).fetchone()


def get_categories(company_id: int) -> pd.DataFrame:
    with get_conn() as conn:
        return pd.read_sql_query(
            "SELECT id, company_id, name, color, created_at FROM categories WHERE company_id = ? ORDER BY name",
            conn,
            params=(company_id,),
        )


def add_category(company_id: int, company_name: str, category_name: str):
    categories_df = get_categories(company_id)
    used_colors = set(categories_df["color"].tolist()) if not categories_df.empty else set()
    color = category_color_for(company_name, category_name, used_colors)
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO categories (company_id, name, color, created_at) VALUES (?, ?, ?, ?)",
            (company_id, category_name, color, str(date.today())),
        )
        conn.commit()


def get_category_map(company_id: int) -> dict[str, int]:
    categories_df = get_categories(company_id)
    if categories_df.empty:
        return {}
    return dict(zip(categories_df["name"], categories_df["id"]))


def get_category_color_map(company_id: int) -> dict[str, str]:
    categories_df = get_categories(company_id)
    if categories_df.empty:
        return {}
    return dict(zip(categories_df["name"], categories_df["color"]))


def add_recurring_item(company_id: int, category_id: int, item_name: str, monthly_cost: float, description: str):
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO recurring_spend_items (company_id, category_id, item_name, monthly_cost, description, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (company_id, category_id, item_name, monthly_cost, description, str(date.today())),
        )
        conn.commit()


def add_one_time_item(company_id: int, category_id: int, item_name: str, cost: float, description: str):
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO one_time_spend_items (company_id, category_id, item_name, cost, description, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (company_id, category_id, item_name, cost, description, str(date.today())),
        )
        conn.commit()


def get_recurring_df(company_id: int) -> pd.DataFrame:
    with get_conn() as conn:
        df = pd.read_sql_query(
            """
            SELECT
                r.id AS ID,
                c.name AS Category,
                c.color AS Color,
                r.item_name AS "Item Name",
                r.monthly_cost AS "Total Monthly Cost",
                r.description AS Description,
                r.created_at AS "Date Added"
            FROM recurring_spend_items r
            JOIN categories c ON r.category_id = c.id
            WHERE r.company_id = ?
            ORDER BY r.created_at DESC, r.id DESC
            """,
            conn,
            params=(company_id,),
        )
    return df


def get_one_time_df(company_id: int) -> pd.DataFrame:
    with get_conn() as conn:
        df = pd.read_sql_query(
            """
            SELECT
                o.id AS ID,
                c.name AS Category,
                c.color AS Color,
                o.item_name AS "Item Name",
                o.cost AS "One-Time Cost",
                o.description AS Description,
                o.created_at AS "Date Added"
            FROM one_time_spend_items o
            JOIN categories c ON o.category_id = c.id
            WHERE o.company_id = ?
            ORDER BY o.created_at DESC, o.id DESC
            """,
            conn,
            params=(company_id,),
        )
    return df


def delete_recurring_item(item_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM recurring_spend_items WHERE id = ?", (item_id,))
        conn.commit()


def delete_one_time_item(item_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM one_time_spend_items WHERE id = ?", (item_id,))
        conn.commit()


def compute_metrics(recurring_df: pd.DataFrame, one_time_df: pd.DataFrame, cash_on_hand: float, runway_months: float):
    monthly_burn = float(recurring_df["Total Monthly Cost"].sum()) if not recurring_df.empty else 0.0
    one_time_total = float(one_time_df["One-Time Cost"].sum()) if not one_time_df.empty else 0.0
    required_for_target = (monthly_burn * runway_months) + one_time_total
    additional_needed = max(required_for_target - cash_on_hand, 0.0)
    current_runway = (cash_on_hand / monthly_burn) if monthly_burn > 0 else None
    return {
        "monthly_burn": monthly_burn,
        "one_time_total": one_time_total,
        "required_for_target": required_for_target,
        "additional_needed": additional_needed,
        "current_runway": current_runway,
    }


init_db()

if "selected_company_id" not in st.session_state:
    st.session_state.selected_company_id = None


# -----------------------------
# Sidebar - company management
# -----------------------------
st.sidebar.title("🏢 Company Manager")

with st.sidebar.expander("Add a company", expanded=True):
    new_company = st.text_input("Company name", placeholder="e.g. AstroMean Inc.")
    if st.button("Add company", use_container_width=True):
        cleaned = new_company.strip()
        companies_df = get_companies()
        existing_names = set(companies_df["name"].tolist()) if not companies_df.empty else set()
        if not cleaned:
            st.sidebar.warning("Please enter a company name.")
        elif cleaned in existing_names:
            st.sidebar.info("That company already exists.")
        else:
            add_company(cleaned)
            refreshed = get_companies()
            created_row = refreshed[refreshed["name"] == cleaned].iloc[0]
            st.session_state.selected_company_id = int(created_row["id"])
            st.sidebar.success(f"Added {cleaned}")
            st.rerun()

companies_df = get_companies()

if companies_df.empty:
    st.title("📊 Startup Runway Analysis")
    st.info("Start by adding a company from the sidebar.")
    st.stop()

company_options = companies_df["name"].tolist()
company_name_to_id = dict(zip(companies_df["name"], companies_df["id"]))

if st.session_state.selected_company_id not in companies_df["id"].tolist():
    st.session_state.selected_company_id = int(companies_df.iloc[0]["id"])

selected_company_name = next(
    name for name, cid in company_name_to_id.items() if int(cid) == int(st.session_state.selected_company_id)
)

selected_company_name = st.sidebar.selectbox(
    "Select company",
    options=company_options,
    index=company_options.index(selected_company_name),
)
st.session_state.selected_company_id = int(company_name_to_id[selected_company_name])
selected_company_id = st.session_state.selected_company_id
selected_company = get_company(selected_company_id)

with st.sidebar.expander("Company financial setup", expanded=True):
    cash_on_hand_input = st.number_input(
        "Current money available ($)",
        min_value=0.0,
        value=float(selected_company["cash_on_hand"]),
        step=1000.0,
        format="%.2f",
        help="Cash currently available to the company.",
    )
    runway_months_input = st.number_input(
        "Target runway (months)",
        min_value=1.0,
        value=float(selected_company["runway_months"]),
        step=1.0,
        format="%.1f",
        help="How many months of runway you want to plan for.",
    )
    if (
        float(cash_on_hand_input) != float(selected_company["cash_on_hand"])
        or float(runway_months_input) != float(selected_company["runway_months"])
    ):
        update_company_financials(selected_company_id, float(cash_on_hand_input), float(runway_months_input))
        st.rerun()

with st.sidebar.expander("Danger zone"):
    if st.button("Delete selected company", type="secondary", use_container_width=True):
        deleted_name = selected_company["name"]
        delete_company(selected_company_id)
        remaining = get_companies()
        st.session_state.selected_company_id = int(remaining.iloc[0]["id"]) if not remaining.empty else None
        st.sidebar.success(f"Deleted {deleted_name}")
        st.rerun()


# -----------------------------
# Main app
# -----------------------------
selected_company = get_company(selected_company_id)
selected_company_name = selected_company["name"]
recurring_df = get_recurring_df(selected_company_id)
one_time_df = get_one_time_df(selected_company_id)
category_df = get_categories(selected_company_id)
category_map = get_category_map(selected_company_id)
category_color_map = get_category_color_map(selected_company_id)
metrics = compute_metrics(
    recurring_df,
    one_time_df,
    float(selected_company["cash_on_hand"]),
    float(selected_company["runway_months"]),
)

st.title("📊 Startup Runway Analysis")
st.caption("Track recurring spend, one-time spend, runway targets, and funding needs across multiple companies with persistent SQLite storage.")
st.subheader(f"Current company: {selected_company_name}")


# -----------------------------
# Add data
# -----------------------------
st.markdown("## Add spending data")
left_col, right_col = st.columns([1.05, 1.45])

with left_col:
    with st.container(border=True):
        st.markdown("### Add a category")
        with st.form("add_category", clear_on_submit=True):
            new_category = st.text_input("Category name", placeholder="e.g. Employee, Marketing, Cloud, Legal")
            add_category_submitted = st.form_submit_button("Add category", use_container_width=True)
            if add_category_submitted:
                cleaned_category = new_category.strip()
                existing_categories = set(category_df["name"].tolist()) if not category_df.empty else set()
                if not cleaned_category:
                    st.warning("Please enter a category name.")
                elif cleaned_category in existing_categories:
                    st.info("That category already exists.")
                else:
                    add_category(selected_company_id, selected_company_name, cleaned_category)
                    st.success("Category added.")
                    st.rerun()

    with st.container(border=True):
        st.markdown("### Add a recurring spend item")
        if category_df.empty:
            st.info("Add at least one category first.")
        else:
            with st.form("add_recurring_spend_item", clear_on_submit=True):
                recurring_category = st.selectbox("Spend category", options=category_df["name"].tolist())
                recurring_item_name = st.text_input("Item name", placeholder="e.g. Jane Doe, AWS account, Outside counsel")
                recurring_monthly_cost = st.number_input(
                    "Total monthly cost ($)",
                    min_value=0.0,
                    value=0.0,
                    step=100.0,
                    format="%.2f",
                )
                recurring_description = st.text_area(
                    "Description",
                    placeholder="Explain what is included in this recurring cost in as much detail as needed.",
                    height=110,
                )
                recurring_submitted = st.form_submit_button("Add recurring spend item", use_container_width=True)
                if recurring_submitted:
                    if not recurring_item_name.strip():
                        st.warning("Please provide an item name.")
                    else:
                        add_recurring_item(
                            selected_company_id,
                            category_map[recurring_category],
                            recurring_item_name.strip(),
                            float(recurring_monthly_cost),
                            recurring_description.strip(),
                        )
                        st.success("Recurring spend item added.")
                        st.rerun()

    with st.container(border=True):
        st.markdown("### Add a one-time spend item")
        if category_df.empty:
            st.info("Add at least one category first.")
        else:
            with st.form("add_one_time_spend_item", clear_on_submit=True):
                one_time_category = st.selectbox("Spend category", options=category_df["name"].tolist(), key="one_time_category")
                one_time_item_name = st.text_input("Item name", placeholder="e.g. Incorporation fees, laptop purchase, trade show booth")
                one_time_cost = st.number_input(
                    "One-time cost ($)",
                    min_value=0.0,
                    value=0.0,
                    step=100.0,
                    format="%.2f",
                )
                one_time_description = st.text_area(
                    "Description",
                    placeholder="Explain what is included in this one-time cost.",
                    height=110,
                )
                one_time_submitted = st.form_submit_button("Add one-time spend item", use_container_width=True)
                if one_time_submitted:
                    if not one_time_item_name.strip():
                        st.warning("Please provide an item name.")
                    else:
                        add_one_time_item(
                            selected_company_id,
                            category_map[one_time_category],
                            one_time_item_name.strip(),
                            float(one_time_cost),
                            one_time_description.strip(),
                        )
                        st.success("One-time spend item added.")
                        st.rerun()

with right_col:
    with st.container(border=True):
        st.markdown("### Runway summary")
        metric_values = [
            ("Monthly burn", format_money(metrics["monthly_burn"])),
            ("One-time costs", format_money(metrics["one_time_total"])),
            (
                f"Cash needed for {float(selected_company['runway_months']):.0f} months",
                format_money(metrics["required_for_target"]),
            ),
            ("Cash on hand", format_money(float(selected_company["cash_on_hand"]))),
            ("Additional cash needed", format_money(metrics["additional_needed"])),
        ]

        top_row = st.columns(3)
        bottom_row = st.columns(2)

        for col, (label, value) in zip(top_row, metric_values[:3]):
            col.metric(label, value)
        for col, (label, value) in zip(bottom_row, metric_values[3:]):
            col.metric(label, value)

        if metrics["current_runway"] is None:
            st.info("Current runway will appear once you add at least one recurring spend item.")
        else:
            st.markdown(f"**Estimated current runway:** {metrics['current_runway']:.2f} months based on current burn and cash on hand.")

        progress_value = (
            min(1.0, float(selected_company["cash_on_hand"]) / metrics["required_for_target"])
            if metrics["required_for_target"] > 0
            else 0.0
        )
        st.progress(progress_value)
        if metrics["required_for_target"] > 0:
            pct = min(100.0, (float(selected_company["cash_on_hand"]) / metrics["required_for_target"]) * 100)
            st.caption(f"You have funded {pct:.1f}% of your target runway.")

        st.markdown("### Category colors")
        if category_df.empty:
            st.caption("No categories yet.")
        else:
            legend_html = "".join(
                [
                    f"<div style='display:flex;align-items:center;gap:8px;margin-bottom:6px;'>"
                    f"<span style='display:inline-block;width:14px;height:14px;border-radius:3px;background:{row['color']};'></span>"
                    f"<span>{row['name']}</span></div>"
                    for _, row in category_df.sort_values('name').iterrows()
                ]
            )
            st.markdown(legend_html, unsafe_allow_html=True)


# -----------------------------
# Tables and deletion
# -----------------------------
st.markdown("## Spending tables")
table_col1, table_col2 = st.columns(2)

with table_col1:
    st.markdown("### Recurring spend items")
    if recurring_df.empty:
        st.info("No recurring spend items added yet.")
    else:
        st.dataframe(recurring_df.drop(columns=["ID", "Color"]), use_container_width=True, hide_index=True)
        with st.expander("Remove a recurring spend item"):
            recurring_labels = [
                f"{row['Category']} → {row['Item Name']} ({format_money(float(row['Total Monthly Cost']))})"
                for _, row in recurring_df.iterrows()
            ]
            selected_recurring_label = st.selectbox("Choose a recurring item to remove", options=recurring_labels)
            if st.button("Remove selected recurring item", type="secondary"):
                selected_idx = recurring_labels.index(selected_recurring_label)
                delete_recurring_item(int(recurring_df.iloc[selected_idx]["ID"]))
                st.success("Recurring spend item removed.")
                st.rerun()

with table_col2:
    st.markdown("### One-time spend items")
    if one_time_df.empty:
        st.info("No one-time spend items added yet.")
    else:
        st.dataframe(one_time_df.drop(columns=["ID", "Color"]), use_container_width=True, hide_index=True)
        with st.expander("Remove a one-time spend item"):
            one_time_labels = [
                f"{row['Category']} → {row['Item Name']} ({format_money(float(row['One-Time Cost']))})"
                for _, row in one_time_df.iterrows()
            ]
            selected_one_time_label = st.selectbox("Choose a one-time item to remove", options=one_time_labels)
            if st.button("Remove selected one-time item", type="secondary"):
                selected_idx = one_time_labels.index(selected_one_time_label)
                delete_one_time_item(int(one_time_df.iloc[selected_idx]["ID"]))
                st.success("One-time spend item removed.")
                st.rerun()


# -----------------------------
# Analytics
# -----------------------------
st.markdown("## Visual analysis")

if not recurring_df.empty:
    recurring_category_summary = (
        recurring_df.groupby("Category", as_index=False)["Total Monthly Cost"]
        .sum()
        .sort_values("Total Monthly Cost", ascending=False)
    )
    recurring_category_summary["Color"] = recurring_category_summary["Category"].map(category_color_map)

    recurring_item_summary = recurring_df.sort_values("Total Monthly Cost", ascending=False).copy()

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        recurring_pie = px.pie(
            recurring_category_summary,
            names="Category",
            values="Total Monthly Cost",
            title="Recurring monthly spend by category",
            hole=0.45,
            color="Category",
            color_discrete_map=category_color_map,
        )
        st.plotly_chart(recurring_pie, use_container_width=True)

    with chart_col2:
        recurring_bar = px.bar(
            recurring_category_summary,
            x="Category",
            y="Total Monthly Cost",
            title="Recurring category cost comparison",
            text_auto=True,
            color="Category",
            color_discrete_map=category_color_map,
        )
        st.plotly_chart(recurring_bar, use_container_width=True)

    runway_curve = pd.DataFrame({"Months": list(range(1, 25))})
    runway_curve["Cash Required"] = (runway_curve["Months"] * metrics["monthly_burn"]) + metrics["one_time_total"]

    chart_col3, chart_col4 = st.columns(2)

    with chart_col3:
        runway_line = px.line(
            runway_curve,
            x="Months",
            y="Cash Required",
            markers=True,
            title="Cash required by runway target",
        )
        st.plotly_chart(runway_line, use_container_width=True)

    with chart_col4:
        top_items = recurring_item_summary.head(10)
        recurring_item_bar = px.bar(
            top_items,
            x="Total Monthly Cost",
            y="Item Name",
            color="Category",
            color_discrete_map=category_color_map,
            orientation="h",
            title="Top recurring spend items",
            text_auto=True,
        )
        recurring_item_bar.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(recurring_item_bar, use_container_width=True)

    breakdown_col1, breakdown_col2 = st.columns(2)

    with breakdown_col1:
        st.markdown("## Recurring category breakdown")
        recurring_breakdown = recurring_category_summary.copy()
        recurring_breakdown["Share of Burn (%)"] = (
            recurring_breakdown["Total Monthly Cost"] / recurring_breakdown["Total Monthly Cost"].sum() * 100
        ).round(2)
        st.dataframe(recurring_breakdown.drop(columns=["Color"]), use_container_width=True, hide_index=True)

    with breakdown_col2:
        st.markdown("## One-time category breakdown")
        if one_time_df.empty:
            st.caption("No one-time category data yet.")
        else:
            one_time_category_summary = (
                one_time_df.groupby("Category", as_index=False)["One-Time Cost"]
                .sum()
                .sort_values("One-Time Cost", ascending=False)
            )
            one_time_breakdown = one_time_category_summary.copy()
            one_time_breakdown["Share of One-Time Spend (%)"] = (
                one_time_breakdown["One-Time Cost"] / one_time_breakdown["One-Time Cost"].sum() * 100
            ).round(2)
            st.dataframe(one_time_breakdown, use_container_width=True, hide_index=True)
            one_time_pie = px.pie(
                one_time_category_summary,
                names="Category",
                values="One-Time Cost",
                title="One-time spend by category",
                hole=0.45,
                color="Category",
                color_discrete_map=category_color_map,
            )
            st.plotly_chart(one_time_pie, use_container_width=True)
elif not one_time_df.empty:
    one_time_category_summary = (
        one_time_df.groupby("Category", as_index=False)["One-Time Cost"]
        .sum()
        .sort_values("One-Time Cost", ascending=False)
    )
    chart_col1, chart_col2 = st.columns(2)
    with chart_col1:
        one_time_only_pie = px.pie(
            one_time_category_summary,
            names="Category",
            values="One-Time Cost",
            title="One-time spend by category",
            hole=0.45,
            color="Category",
            color_discrete_map=category_color_map,
        )
        st.plotly_chart(one_time_only_pie, use_container_width=True)
    with chart_col2:
        one_time_only_bar = px.bar(
            one_time_category_summary,
            x="Category",
            y="One-Time Cost",
            title="One-time category cost comparison",
            text_auto=True,
            color="Category",
            color_discrete_map=category_color_map,
        )
        st.plotly_chart(one_time_only_bar, use_container_width=True)
else:
    st.info("Add recurring or one-time spend items to see visual analysis.")


# -----------------------------
# Export
# -----------------------------
st.markdown("## Export")
export_recurring_df = recurring_df.drop(columns=["ID", "Color"], errors="ignore").copy()
export_one_time_df = one_time_df.drop(columns=["ID", "Color"], errors="ignore").copy()

if (not export_recurring_df.empty) or (not export_one_time_df.empty):
    combined_export_df = pd.concat(
        [
            export_recurring_df.assign(Spend_Type="Recurring").rename(columns={"Total Monthly Cost": "Cost"}),
            export_one_time_df.assign(Spend_Type="One-Time").rename(columns={"One-Time Cost": "Cost"}),
        ],
        ignore_index=True,
    )
    csv = combined_export_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download company spending data as CSV",
        data=csv,
        file_name=f"{selected_company_name.lower().replace(' ', '_')}_spending.csv",
        mime="text/csv",
    )
else:
    st.caption("Add spend items to enable CSV export.")


# -----------------------------
# Footer
# -----------------------------
st.markdown("---")
st.markdown(
    "This app supports recurring monthly costs and one-time costs, assigns each category a distinct persisted color, and stores all company data in SQLite so your information remains available across app restarts."
)
