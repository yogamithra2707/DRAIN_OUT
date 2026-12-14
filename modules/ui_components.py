"""Shared dark navy/blue UI styling, KPI cards, and Plotly dark layout helpers."""

import streamlit as st
import plotly.graph_objects as go

from modules.config import THEME, RISK_COLORS, SIMULATED_DATA_NOTICE


def inject_theme_css() -> None:
    """Apply cohesive dark navy/blue municipal command-centre styling."""
    st.markdown(
        f"""
        <style>
        .stApp {{
            background: radial-gradient(circle at top right, #10213d 0%, {THEME['bg_primary']} 58%);
            color: {THEME['text_primary']};
        }}
        section[data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #0b1528 0%, {THEME['bg_sidebar']} 100%);
            border-right: 1px solid {THEME['border']};
        }}
        [data-testid="stMetric"] {{
            background: linear-gradient(145deg, {THEME['bg_card']} 0%, {THEME['bg_card_elevated']} 100%);
            border: 1px solid {THEME['border']};
            padding: 14px 16px;
            border-radius: 12px;
            box-shadow: 0 4px 14px rgba(0, 0, 0, 0.25);
        }}
        [data-testid="stMetricLabel"] {{
            color: {THEME['text_muted']};
            font-weight: 600;
            font-size: 0.85rem;
        }}
        .block-container {{
            padding-top: 1.4rem;
            padding-bottom: 2rem;
        }}
        .drain-header-bar {{
            background: linear-gradient(90deg, #10203a 0%, #152b4d 60%, #10203a 100%);
            border: 1px solid {THEME['border']};
            border-left: 4px solid {THEME['accent']};
            border-radius: 12px;
            padding: 14px 18px;
            margin-bottom: 0.9rem;
        }}
        .drain-badge {{
            display: inline-block;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            border: 1px solid rgba(56, 189, 248, 0.45);
            background: rgba(56, 189, 248, 0.14);
            color: #7dd3fc;
        }}
        .sim-banner {{
            background: rgba(19, 34, 56, 0.85);
            border: 1px solid #2c4a75;
            border-left: 4px solid #38bdf8;
            border-radius: 10px;
            padding: 10px 14px;
            font-size: 0.86rem;
            color: #cde3ff;
            margin-bottom: 1rem;
        }}
        .risk-pill {{
            display: inline-block;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
            color: #070e1b;
        }}
        div[data-testid="stDataFrame"] {{
            border: 1px solid {THEME['border']};
            border-radius: 10px;
            overflow: hidden;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(page_title: str, subtitle: str, risk_label: str, risk_score: float, zone: str) -> None:
    """Render top command-centre page banner with active zone & risk pill."""
    pill_color = RISK_COLORS.get(risk_label, "#38bdf8")
    st.markdown(
        f"""
        <div class="drain-header-bar">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
                <div>
                    <span class="drain-badge">SIH26085 • TECH SPRINTS • SIMULATED TELEMETRY</span>
                    <h2 style="margin:6px 0 2px 0;color:#edf4ff;">{page_title}</h2>
                    <div style="color:#9fb3d1;font-size:0.9rem;">{subtitle}</div>
                </div>
                <div style="text-align:right;">
                    <div style="font-size:0.8rem;color:#9fb3d1;margin-bottom:4px;">Active Zone: <b>{zone}</b></div>
                    <span class="risk-pill" style="background:{pill_color};">
                        {risk_label.upper()} RISK • {risk_score:.1f}/100
                    </span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_simulated_notice(compact: bool = False) -> None:
    """Clearly label simulated data across views."""
    text = (
        "Simulated Data Mode: Sensor telemetry, GIS demo coordinates, and prototype ML nowcasts are simulated."
        if compact
        else SIMULATED_DATA_NOTICE
    )
    st.markdown(f'<div class="sim-banner">ℹ️ <b>Prototype Notice:</b> {text}</div>', unsafe_allow_html=True)


def apply_dark_plotly_theme(fig: go.Figure, height: int = 340, title: str = "") -> go.Figure:
    """Apply consistent dark navy styling to Plotly figures."""
    fig.update_layout(
        template="plotly_dark",
        title=title if title else None,
        paper_bgcolor="rgba(19, 34, 56, 0.35)",
        plot_bgcolor="rgba(13, 23, 42, 0.55)",
        font=dict(color="#e2edff"),
        height=height,
        margin=dict(l=20, r=20, t=42 if title else 24, b=24),
        xaxis=dict(gridcolor="rgba(56, 189, 248, 0.12)", zerolinecolor="rgba(56, 189, 248, 0.2)"),
        yaxis=dict(gridcolor="rgba(56, 189, 248, 0.12)", zerolinecolor="rgba(56, 189, 248, 0.2)"),
        legend=dict(bgcolor="rgba(0,0,0,0)"),
    )
    return fig
