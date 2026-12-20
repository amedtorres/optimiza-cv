"""Interfaz Streamlit local para comparar un CV con requisitos de empleo."""

import streamlit as st

from cv_match import compare_text_with_semantics, format_gui_status


st.set_page_config(page_title="Comparador de CV")
st.title("Comparador de CV")
st.write(
    "Compara cada requisito con evidencia textual del CV. "
    "Escribe una entrada por línea."
)

with st.form("comparacion"):
    cv_text = st.text_area("Currículum vitae (CV)", height=180)
    requirements_text = st.text_area("Requisitos del puesto", height=180)
    submitted = st.form_submit_button("Comparar")

if submitted:
    matched, unmatched, warning = compare_text_with_semantics(
        cv_text, requirements_text
    )
    st.info(format_gui_status(cv_text, requirements_text, matched, unmatched))
    if warning:
        st.warning(warning)

    matched_column, unmatched_column = st.columns(2)
    with matched_column:
        st.subheader("Requisitos con evidencia")
        if matched:
            for requirement, line_number, cv_line in matched:
                st.write("Requisito: {}".format(requirement))
                st.caption("Evidencia (línea {} del CV):".format(line_number))
                st.text(cv_line)
        else:
            st.write("No se encontró evidencia.")

    with unmatched_column:
        st.subheader("Requisitos sin coincidencia")
        if unmatched:
            for requirement in unmatched:
                st.write("• {}".format(requirement))
        else:
            st.write("No hay requisitos sin coincidencia.")
