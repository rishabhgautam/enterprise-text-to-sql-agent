import os
import requests
import streamlit as st

st.set_page_config(page_title="Telecom Analytics Agent", layout="wide")
st.title("Telecom Analytics Agent")
st.caption("Synthetic data | Read-only conversational analytics")
question = st.text_input("Ask a business question", "What is average handle time by region?")
if st.button("Run analysis"):
    try:
        with st.spinner("Generating and validating SQL..."):
            response = requests.post(os.getenv("API_URL", "http://localhost:8000")+"/query", json={"question": question}, timeout=90)
            response.raise_for_status()
        result = response.json()
        st.metric("Rows returned", result["row_count"])
        st.dataframe(result["rows"], use_container_width=True)
        with st.expander("Generated SQL"):
            st.code(result["sql"], language="sql")
    except requests.RequestException:
        st.error("Query failed. Check the question and API configuration.")
