"""Optional dashboard panel for PostgreSQL-backed jobs."""
import httpx
import streamlit as st
from agentbench.experiments import load_inputs, default_config
from agentbench.production.client import request, submit


def render(base):
    with st.expander("Durable experiments", expanded=False):
        st.caption("Jobs run in a separate worker. Pause and cancel take effect after the current task attempt.")
        try:
            if st.button("Queue mock experiment"):
                tasks, _, _ = load_inputs()
                job = submit(base, default_config(tasks))
                st.success(f"Queued {job['id']}")
            if st.button("Refresh jobs"):
                st.rerun()
            jobs = request(base, "GET", "/experiments")
            if not jobs:
                st.info("No durable jobs yet.")
                return
            st.dataframe([{k: j[k] for k in ("id", "state", "cursor", "total", "created_at")}
                          for j in jobs], hide_index=True)
            ids = [j["id"] for j in jobs]
            chosen = st.selectbox("Job", ids)
            job = next(j for j in jobs if j["id"] == chosen)
            actions = {"queued": ["pause", "cancel"], "running": ["pause", "cancel"],
                       "paused": ["resume", "cancel"]}.get(job["state"], [])
            for action in actions:
                if st.button(action.title(), key=f"{chosen}-{action}"):
                    request(base, "POST", f"/experiments/{chosen}/{action}")
                    st.rerun()
            details = request(base, "GET", f"/experiments/{chosen}")
            st.download_button("Download durable job results", __import__("json").dumps(details, indent=2),
                               f"job-{chosen}.json", mime="application/json")
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            st.error(f"Job service unavailable or request rejected ({type(exc).__name__}).")
