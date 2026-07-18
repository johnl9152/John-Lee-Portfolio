"""Competitive Intelligence & Market Scraping Agent.

Add a competitor's URL -> the app scrapes the page, uses Claude to extract
structured intel, stores it, and (once you have 2+) builds a normalized
comparison with charts: pricing, feature-coverage matrix, and a positioning map.

Run: streamlit run app.py
"""

from __future__ import annotations

import html

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

import storage
from analyzer import AnalysisError, analyze_page, build_comparison
from scraper import ScrapeError, scrape

load_dotenv()

st.set_page_config(page_title="Competitive Intel Agent", page_icon="🛰️", layout="wide")


# ── Helpers ───────────────────────────────────────────────────────────────────
def pill(text: str, color: str) -> str:
    return (
        f'<span style="background:{color};color:#fff;padding:3px 10px;border-radius:999px;'
        f'margin:3px;display:inline-block;font-size:0.8rem;">{html.escape(str(text))}</span>'
    )


def add_competitor(url: str) -> None:
    """Scrape + analyze one URL and persist the result. Sets a status message."""
    try:
        with st.spinner(f"Scraping {url} …"):
            page = scrape(url)
        with st.spinner("Analyzing with Claude …"):
            record = analyze_page(page.title, page.url, page.text)
    except ScrapeError as e:
        st.session_state["flash"] = ("error", f"Scrape failed: {e}")
        return
    except AnalysisError as e:
        msg = f"Analysis failed: {e}"
        if e.raw:
            msg += "\n\nRaw response:\n" + e.raw[:500]
        st.session_state["flash"] = ("error", msg)
        return
    except Exception as e:  # noqa: BLE001 — surface anything unexpected to the user
        st.session_state["flash"] = ("error", f"Unexpected error: {e}")
        return

    storage.upsert(record)
    st.session_state.pop("comparison", None)  # invalidate stale comparison
    st.session_state["flash"] = (
        "success",
        f"Added **{record.get('company_name', url)}** — {record.get('category', '')}",
    )


def entry_price(record: dict):
    val = record.get("entry_price_usd")
    return val if isinstance(val, (int, float)) and val > 0 else None


# ── Header ────────────────────────────────────────────────────────────────────
st.title("🛰️ Competitive Intelligence Agent")
st.markdown(
    "Add competitor URLs. The agent **scrapes** each page, uses Claude to **extract** "
    "structured intel, **organizes** it into a normalized comparison, and **visualizes** "
    "the market."
)

# ── Add-URL bar ───────────────────────────────────────────────────────────────
with st.container():
    col_url, col_add = st.columns([5, 1])
    with col_url:
        url_input = st.text_input(
            "Competitor URL",
            placeholder="e.g. https://www.notion.so  (homepage, product, or pricing page)",
            label_visibility="collapsed",
            key="url_input",
        )
    with col_add:
        add_clicked = st.button("Add & Analyze", type="primary", use_container_width=True)

    st.caption(
        "Tip: pricing pages give the richest data. Paste one URL at a time, "
        "or several separated by commas."
    )

if add_clicked:
    raw = st.session_state.get("url_input", "").strip()
    if not raw:
        st.warning("Paste at least one competitor URL first.")
    else:
        urls = [u.strip() for u in raw.split(",") if u.strip()]
        for u in urls:
            add_competitor(u)

# Flash message from the last action.
if "flash" in st.session_state:
    level, msg = st.session_state.pop("flash")
    getattr(st, level)(msg)

competitors = storage.load()

# ── Empty state ───────────────────────────────────────────────────────────────
if not competitors:
    st.info("No competitors yet. Add a URL above to get started.")
    st.stop()

# ── Toolbar ───────────────────────────────────────────────────────────────────
bar_left, bar_mid, bar_right = st.columns([2, 2, 1])
with bar_left:
    st.markdown(f"**{len(competitors)} competitor(s) tracked**")
with bar_mid:
    build_clicked = st.button(
        "🔀 Build / Refresh Comparison",
        use_container_width=True,
        disabled=len(competitors) < 2,
        help="Normalize all competitors into a shared feature matrix and market map.",
    )
with bar_right:
    if st.button("🗑️ Clear all", use_container_width=True):
        storage.clear()
        st.session_state.pop("comparison", None)
        st.rerun()

if build_clicked:
    try:
        with st.spinner("Organizing competitors into a market map …"):
            st.session_state["comparison"] = build_comparison(competitors)
    except AnalysisError as e:
        st.error(f"Could not build comparison: {e}")

# ── Snapshot metrics ──────────────────────────────────────────────────────────
prices = [p for p in (entry_price(c) for c in competitors) if p is not None]
m1, m2, m3, m4 = st.columns(4)
m1.metric("Competitors", len(competitors))
m2.metric("With public pricing", len(prices))
m3.metric("Cheapest entry", f"${min(prices):,.0f}/mo" if prices else "—")
m4.metric("Priciest entry", f"${max(prices):,.0f}/mo" if prices else "—")

st.markdown("---")

tab_overview, tab_pricing, tab_features, tab_map, tab_table = st.tabs(
    ["📇 Profiles", "💰 Pricing", "🧩 Feature Matrix", "🗺️ Market Map", "📋 Raw Table"]
)

# ── Profiles tab ──────────────────────────────────────────────────────────────
with tab_overview:
    for c in competitors:
        name = c.get("company_name", "Unknown")
        with st.expander(f"**{name}** — {c.get('category', '')}", expanded=len(competitors) <= 3):
            top = st.columns([3, 1])
            with top[0]:
                st.markdown(f"*{c.get('positioning', '')}*")
                st.markdown(f"**Target market:** {c.get('target_market', '—')}")
                st.markdown(f"**Pricing model:** {c.get('pricing_model', '—')}")
            with top[1]:
                st.metric("Extraction confidence", f"{c.get('confidence', '—')}%")
                ep = entry_price(c)
                st.metric("Entry price", f"${ep:,.0f}/mo" if ep else "—")

            tiers = c.get("pricing_tiers") or []
            if tiers:
                st.markdown("**Pricing tiers**")
                tier_rows = [
                    {
                        "Tier": t.get("name", "—"),
                        "Monthly (USD)": t.get("monthly_usd"),
                        "Notes": t.get("notes", ""),
                    }
                    for t in tiers
                    if isinstance(t, dict)
                ]
                if tier_rows:
                    st.dataframe(pd.DataFrame(tier_rows), use_container_width=True, hide_index=True)

            cols = st.columns(2)
            with cols[0]:
                st.markdown("**Strengths**")
                st.markdown(" ".join(pill(s, "#16a34a") for s in c.get("strengths", [])) or "—",
                            unsafe_allow_html=True)
                st.markdown("**Key features**")
                st.markdown(" ".join(pill(f, "#334155") for f in c.get("key_features", [])) or "—",
                            unsafe_allow_html=True)
            with cols[1]:
                st.markdown("**Weaknesses / gaps**")
                st.markdown(" ".join(pill(w, "#dc2626") for w in c.get("weaknesses", [])) or "—",
                            unsafe_allow_html=True)
                st.markdown("**Differentiators**")
                st.markdown(" ".join(pill(d, "#7c3aed") for d in c.get("differentiators", [])) or "—",
                            unsafe_allow_html=True)

            st.caption(f"Source: {c.get('source_url', '')}  ·  scraped {c.get('scraped_at', '')}")
            if st.button("Remove", key=f"rm_{c.get('source_url')}"):
                storage.remove(c.get("source_url"))
                st.session_state.pop("comparison", None)
                st.rerun()

# ── Pricing tab ───────────────────────────────────────────────────────────────
with tab_pricing:
    price_rows = [
        {"Competitor": c.get("company_name", "Unknown"), "Entry price ($/mo)": entry_price(c)}
        for c in competitors
        if entry_price(c) is not None
    ]
    if price_rows:
        df_price = pd.DataFrame(price_rows).sort_values("Entry price ($/mo)")
        fig = px.bar(
            df_price,
            x="Entry price ($/mo)",
            y="Competitor",
            orientation="h",
            text="Entry price ($/mo)",
            color="Entry price ($/mo)",
            color_continuous_scale="Blues",
        )
        fig.update_traces(texttemplate="$%{text:,.0f}", textposition="outside")
        fig.update_layout(coloraxis_showscale=False, height=80 + 60 * len(df_price), margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No public entry prices extracted yet. Add pricing pages to populate this chart.")

# ── Feature matrix tab ────────────────────────────────────────────────────────
with tab_features:
    comparison = st.session_state.get("comparison")
    if not comparison:
        st.info(
            "Click **Build / Refresh Comparison** above to normalize features "
            "across competitors into a coverage matrix. (Needs 2+ competitors.)"
        )
    else:
        canonical = comparison.get("canonical_features", [])
        matrix = comparison.get("feature_matrix", {})
        if canonical and matrix:
            grid = pd.DataFrame(
                [[1 if feat in feats else 0 for feat in canonical] for feats in matrix.values()],
                index=list(matrix.keys()),
                columns=canonical,
            )
            fig = px.imshow(
                grid,
                color_continuous_scale=[[0, "#f1f5f9"], [1, "#2563eb"]],
                aspect="auto",
                labels=dict(x="Feature", y="Competitor", color="Has feature"),
            )
            fig.update_layout(coloraxis_showscale=False, height=120 + 45 * len(grid),
                              margin=dict(l=0, r=0, t=10, b=0), xaxis_side="top")
            st.plotly_chart(fig, use_container_width=True)

            coverage = grid.sum(axis=1).sort_values(ascending=False)
            st.markdown("**Feature breadth (count of canonical features covered)**")
            st.bar_chart(coverage)
        else:
            st.warning("The comparison didn't include a usable feature matrix.")

# ── Market map tab ────────────────────────────────────────────────────────────
with tab_map:
    comparison = st.session_state.get("comparison")
    if not comparison:
        st.info("Build the comparison above to generate the positioning map and market summary.")
    else:
        st.markdown("### Market summary")
        st.info(comparison.get("market_summary", "—"))

        axes = comparison.get("positioning_axes", {})
        positions = comparison.get("competitor_positions", {})
        if positions:
            df_pos = pd.DataFrame(
                [{"Competitor": k, "x": v.get("x"), "y": v.get("y")} for k, v in positions.items()]
            )
            fig = px.scatter(
                df_pos, x="x", y="y", text="Competitor",
                labels={"x": axes.get("x_label", "X"), "y": axes.get("y_label", "Y")},
            )
            fig.update_traces(textposition="top center", marker=dict(size=16, color="#2563eb"))
            fig.update_layout(height=520, margin=dict(l=0, r=0, t=10, b=0))
            st.plotly_chart(fig, use_container_width=True)

        gap_col, threat_col = st.columns(2)
        with gap_col:
            st.markdown("### 🟢 Whitespace opportunities")
            for item in comparison.get("whitespace_opportunities", []):
                st.markdown(f"- {item}")
        with threat_col:
            st.markdown("### 🔴 Competitive threats")
            for item in comparison.get("threats", []):
                st.markdown(f"- {item}")

# ── Raw table tab ─────────────────────────────────────────────────────────────
with tab_table:
    table_rows = [
        {
            "Company": c.get("company_name"),
            "Category": c.get("category"),
            "Target market": c.get("target_market"),
            "Pricing model": c.get("pricing_model"),
            "Entry $/mo": entry_price(c),
            "# Features": len(c.get("key_features", [])),
            "Confidence": c.get("confidence"),
            "Source": c.get("source_url"),
        }
        for c in competitors
    ]
    df = pd.DataFrame(table_rows)
    st.dataframe(df, use_container_width=True, hide_index=True)
    st.download_button(
        "⬇️ Download as CSV",
        df.to_csv(index=False).encode("utf-8"),
        file_name="competitive_intel.csv",
        mime="text/csv",
    )
