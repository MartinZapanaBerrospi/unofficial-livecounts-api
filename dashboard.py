"""Contador en vivo de YouTube y TikTok.

Uso:
    streamlit run dashboard.py

YouTube necesita la variable YOUTUBE_API_KEY (en .streamlit/secrets.toml o en el entorno).
"""

import streamlit as st

from app import views

st.set_page_config(page_title="Contador en vivo · YouTube y TikTok", page_icon=":material/monitoring:",
                   layout="centered")
views.style()

kind, ref = views.route(st.query_params)
if kind:
    views.live_view(kind, ref)
else:
    views.search_view()
views.footer()
