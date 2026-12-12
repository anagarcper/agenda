import io
from datetime import date, datetime
import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_calendar import calendar

from db import (
    add_category,
    add_task,
    archive_and_delete_category,
    delete_category,
    delete_task,
    edit_task,
    get_categories,
    get_tasks,
    get_tasks_history,
    update_task_state,
)

# --- Page Config & CSS ---

st.set_page_config(page_title="Agenda - Ana", layout="wide")

st.markdown("""
    <style>
    /* Make Streamlit buttons transparent and tight around content */
    div.stButton > button {
        border: none !important;
        background-color: transparent !important;
        padding: 0 !important;
        margin: 0 !important;
        width: auto !important;
        height: auto !important;
        font-size: 24px !important;  /* Emoji size */
        cursor: pointer;
    }
    div.stButton > button:hover {
        background-color: transparent !important;
    }
    </style>
""", unsafe_allow_html=True)

st.title("📚 Agenda")


# --- Stats Page ---

def show_stats_page():
    st.header("📊 Estadísticas y Progreso")

    df_active = pd.DataFrame(get_tasks(include_done=True))
    df_history = pd.DataFrame(get_tasks_history())

    cols = ["name", "category", "state", "color", "completed_date", "deadline"]
    frames = []
    if not df_active.empty:
        frames.append(df_active[cols])
    if not df_history.empty:
        frames.append(df_history[cols])

    if frames:
        df_total = pd.concat(frames, ignore_index=True)
    else:
        df_total = pd.DataFrame(columns=cols)

    # --- KPIs ---
    total_tasks = len(df_total)
    completed_tasks = df_total[df_total["state"] == "hecho"]
    count_completed = len(completed_tasks)

    exams_done = completed_tasks[completed_tasks["color"].isin(["examen", "final"])]
    count_exams = len(exams_done)

    kpi1, kpi2, kpi3 = st.columns(3)
    kpi1.metric("Tareas Completadas", count_completed)
    kpi2.metric("Exámenes/Finales Superados", count_exams)

    if total_tasks > 0:
        rate = round((count_completed / total_tasks) * 100, 1)
        kpi3.metric("Tasa de Éxito", f"{rate}%")
    else:
        kpi3.metric("Tasa de Éxito", "0%")

    st.markdown("---")

    # --- GRÁFICOS ---
    c1, c2 = st.columns(2)

    with c1:
        st.subheader("Tareas por Categoría")
        if not df_total.empty:
            counts = df_total["category"].value_counts().reset_index()
            counts.columns = ["Categoría", "Cantidad"]
            fig_bar = px.bar(counts, x="Cantidad", y="Categoría", orientation="h", color="Categoría")
            st.plotly_chart(fig_bar, use_container_width=True)
        else:
            st.info("Sin datos.")

    with c2:
        st.subheader("Evolución (Últimos 30 días)")
        df_time = completed_tasks.dropna(subset=["completed_date"]).copy()

        if not df_time.empty:
            df_time["date"] = (
                pd.to_datetime(df_time["completed_date"], format="ISO8601", utc=True)
                .dt.tz_convert("Europe/Madrid")
                .dt.date
            )
            daily_counts = df_time["date"].value_counts().reset_index()
            daily_counts.columns = ["Fecha", "Tareas"]
            daily_counts = daily_counts.sort_values("Fecha")

            fig_line = px.line(daily_counts, x="Fecha", y="Tareas", markers=True)
            st.plotly_chart(fig_line, use_container_width=True)
        else:
            st.warning("No hay datos históricos con fecha (empieza a completar tareas hoy para ver la línea).")

    # --- TABLA DE EXÁMENES PASADOS ---
    st.subheader("Histórico de Exámenes y Finales")
    if not exams_done.empty:
        st.dataframe(exams_done[["name", "category", "deadline", "completed_date"]], use_container_width=True)
    else:
        st.info("Aún no has completado exámenes o finales.")


# --- Sidebar: controls + add task ---

with st.sidebar:
    view_mode = st.radio(
        "Ver",
        options=["Por prioridad", "Por categoría", "Calendario", "Estadísticas"],
        index=0,
    )
    show_done = st.checkbox("Mostrar tareas hechas", value=False)

    with st.expander("Añadir tarea", expanded=False):
        name = st.text_input("Nombre de la tarea")
        categories = get_categories()
        cat = st.selectbox("Categoría", options=categories)

        dl = st.date_input("Fecha límite (opcional)", value=None)
        dl_val = dl.isoformat() if dl is not None else None

        initial_color = st.selectbox(
            "Color inicial (si sin fecha) / examen / final",
            options=["examen", "final", "green", "yellow", "red"],
            index=2,
        )
        manual_override = True if initial_color in ["examen", "final"] else False
        if st.button("Agregar tarea"):
            if not name.strip():
                st.warning("La tarea necesita un nombre.")
            else:
                add_category(cat)
                add_task(name.strip(), cat, dl_val, initial_color, manual_override, state="pendiente")
                st.success("Tarea añadida.")
                st.rerun()

    st.markdown("---")
    new_cat = st.text_input("Crear nueva categoría")
    if new_cat and st.button("Añadir categoría"):
        add_category(new_cat.strip())
        st.success(f"Categoría '{new_cat}' añadida. Selecciónala en el desplegable.")
        st.rerun()

    with st.expander("Borrar categoría", expanded=False):
        all_categories = get_categories()

        if not all_categories:
            st.info("No hay categorías para borrar.")
        else:
            cat_to_delete = st.selectbox(
                "Selecciona categoría a borrar",
                options=all_categories,
                key="cat_delete_select",
            )

            if st.button(f"Borrar '{cat_to_delete}'", key="delete_cat_btn"):
                if cat_to_delete:
                    success, message = delete_category(cat_to_delete)
                    if success:
                        st.success(message)
                        st.rerun()
                    else:
                        st.session_state["archive_candidate"] = cat_to_delete
                        st.error(message)
                else:
                    st.warning("Por favor, selecciona una categoría.")

            if "archive_candidate" in st.session_state and st.session_state["archive_candidate"] == cat_to_delete:
                st.warning(f"⚠️ La categoría **{cat_to_delete}** tiene tareas.")
                st.write("¿Quieres mover esas tareas al historial y borrar la categoría de la agenda actual?")

                if st.button("Sí, archivar tareas y borrar categoría"):
                    success, msg = archive_and_delete_category(cat_to_delete)
                    if success:
                        st.success(msg)
                        del st.session_state["archive_candidate"]
                        st.rerun()
                    else:
                        st.error(msg)

    st.markdown("---")
    st.markdown("**Exportar**")
    if st.button("Exportar a Excel (descarga)"):
        df = pd.DataFrame(get_tasks(include_done=True))
        if not df.empty:
            towrite = io.BytesIO()
            df.to_excel(towrite, index=False, engine="openpyxl")
            towrite.seek(0)
            st.download_button(
                "Descargar Excel",
                data=towrite,
                file_name="tareas.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        else:
            st.info("No hay tareas para exportar")


# --- Main area: task list ---

rows = get_tasks(include_done=show_done)

priority_map = {"red": 0, "yellow": 1, "green": 2}


def sort_key(r):
    cscore = priority_map.get(r["display_color"], 2)
    has_deadline = 0 if r["deadline"] else 1
    dl = datetime.max if not r["deadline"] else datetime.strptime(r["deadline"], "%Y-%m-%d")
    return (cscore, has_deadline, dl)


def mostrar_tarea(r, s, e):  # r: row, s: shows category, e: its an exam/final
    with st.container():
        c = (c22 if e else c11) if c11 else st
        c1, c2, c3, c4, c5 = c.columns([15, 1, 1, 1, 1])

        badge = r["display_color"]
        if badge == "red":
            bgcolor = "#ff6961"
        elif badge == "yellow":
            bgcolor = "#fdfd96"
        elif badge == "green":
            bgcolor = "#77dd77"
        elif badge == "final":
            bgcolor = "#453a73"
        else:
            bgcolor = "#cba0dc"

        fecha_str = r.get("deadline")
        if fecha_str and r["display_color"] in ["examen", "final"]:
            fecha_cute = datetime.strptime(fecha_str, "%Y-%m-%d").strftime("%d/%m")
        else:
            fecha_cute = ""

        if f"show_info_{r['id']}" not in st.session_state:
            st.session_state[f"show_info_{r['id']}"] = False

        if not s or r["category"] == "OTROS":
            c1.markdown(
                f"""
                <div style="background-color:{bgcolor}; padding:10px; border-radius:10px; margin-bottom:5px">
                    <b>{r['name']}  &nbsp;&nbsp; {fecha_cute} </b>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            c1.markdown(
                f"""
                <div style="background-color:{bgcolor}; padding:10px; border-radius:10px; margin-bottom:5px">
                    <b>{r['name']}</b>  &nbsp;&nbsp; {r['category']} &nbsp;&nbsp;&nbsp;&nbsp; <b>{fecha_cute}</b>
                </div>
                """,
                unsafe_allow_html=True,
            )

        if c2.button("✅ ", key=f"done_{r['id']}"):
            update_task_state(r["id"], "hecho")
            st.rerun()

        if c3.button("✏️ ", key=f"edit_{r['id']}"):
            st.session_state[f"show_edit_{r['id']}"] = True

        if st.session_state.get(f"show_edit_{r['id']}", False):
            with st.form(f"form_edit_{r['id']}"):
                new_name = st.text_input("Nombre", value=r["name"])
                edit_categories = get_categories()
                new_cat = st.selectbox(
                    "Categoría",
                    options=edit_categories,
                    index=edit_categories.index(r["category"]) if r["category"] in edit_categories else 0,
                )
                has_dl_edit = st.checkbox("Tiene fecha límite", value=bool(r["deadline"]))
                if has_dl_edit:
                    new_dl = st.date_input(
                        "Fecha límite",
                        value=datetime.strptime(r["deadline"], "%Y-%m-%d").date() if r["deadline"] else date.today(),
                    )
                    new_dl_val = new_dl.isoformat()
                else:
                    new_dl_val = None

                submitted = st.form_submit_button("Guardar cambios")
                if submitted:
                    edit_task(r["id"], new_name.strip(), new_cat, new_dl_val)
                    st.success("Tarea actualizada")
                    st.session_state[f"show_edit_{r['id']}"] = False
                    st.rerun()

        if c4.button("❌ ", key=f"del_{r['id']}"):
            delete_task(r["id"])
            st.rerun()

        if c5.button("ℹ️ ", key=f"info_{r['id']}"):
            st.session_state[f"show_info_{r['id']}"] = not st.session_state[f"show_info_{r['id']}"]

        if st.session_state[f"show_info_{r['id']}"]:
            if r["deadline"]:
                c1.info(
                    f"Fecha límite: {r['deadline']} ({r['days_left']} días)  \n {r['state']}  \n Añadida: {r['added_date']} "
                )
            else:
                c1.info(f"({r['state']}) \n Añadida: {r['added_date']} ")


if view_mode == "Por prioridad":
    rows_sorted = sorted(rows, key=sort_key)
    c11, c0, c22 = st.columns([4, 1, 4])
    c11.subheader("Tareas")
    if not rows_sorted:
        st.info("No hay tareas.")
    else:
        for r in rows_sorted:
            if r["display_color"] not in ["examen", "final"]:
                mostrar_tarea(r, True, False)
    c22.subheader("Exámenes")
    for r in rows_sorted:
        if r["display_color"] in ["examen", "final"]:
            mostrar_tarea(r, True, True)


if view_mode == "Por categoría":
    categories = get_categories()
    c11 = None
    for cat in categories:
        cat_tasks = [r for r in rows if r["category"] == cat]
        if not cat_tasks:
            continue
        st.subheader(cat)
        cat_tasks_sorted = sorted(cat_tasks, key=sort_key)
        for r in cat_tasks_sorted:
            if r["display_color"] in ["examen", "final"]:
                mostrar_tarea(r, False, True)
            else:
                mostrar_tarea(r, False, False)


if view_mode == "Calendario":
    tasks_with_deadline = [r for r in rows if r["deadline"]]
    events = []
    for r in tasks_with_deadline:
        color = "#4CAF50"
        if r["display_color"] == "red":
            color = "#e53935"
        elif r["display_color"] == "yellow":
            color = "#f1c40f"
        elif r["display_color"] == "examen":
            color = "#714e8a"
        elif r["display_color"] == "final":
            color = "#1a237e"
        cate = r["category"] if r["category"] != "OTROS" else ""
        events.append({
            "title": r["name"],
            "start": r["deadline"],
            "color": color,
            "extendedProps": {
                "category": cate,
            },
        })

    state = calendar(
        events=events,
        options={
            "initialView": "dayGridMonth",
            "locale": "es",
            "height": 600,
            "firstDay": 1,
        },
    )

    if state and "eventClick" in state:
        st.success(
            f"Tarea seleccionada: {state['eventClick']['event']['title']} ({state['eventClick']['event']['extendedProps']['category']})"
        )


if view_mode == "Estadísticas":
    show_stats_page()

st.markdown("---")
st.write("Hecho con ❤️ — Puedes desplegar esto en Streamlit Cloud para acceder desde el móvil.")
