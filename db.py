import os
from datetime import date, datetime, timezone
import streamlit as st
from dotenv import load_dotenv
from supabase import Client, create_client

load_dotenv()


def _get_config(key: str) -> str:
    val = os.getenv(key)
    if val:
        return val
    try:
        return st.secrets[key]
    except Exception:
        return ""


@st.cache_resource
def get_supabase() -> Client:
    url = _get_config("SUPABASE_URL")
    key = _get_config("SUPABASE_SERVICE_KEY")
    if not url or not key:
        raise ValueError("Faltan SUPABASE_URL o SUPABASE_SERVICE_KEY en variables de entorno o st.secrets.")
    return create_client(url, key)


def add_task(name, category, deadline, color, manual_override, state="pendiente"):
    added = date.today().isoformat()
    last_set = date.today().isoformat() if manual_override else None
    get_supabase().table("tasks").insert({
        "name": name,
        "category": category,
        "deadline": deadline,
        "color": color,
        "manual_override": bool(manual_override),
        "state": state.lower(),
        "added_date": added,
        "last_color_set_date": last_set,
    }).execute()


def update_task_color(task_id, color, manual_override):
    last_set = date.today().isoformat() if manual_override else None
    get_supabase().table("tasks").update({
        "color": color,
        "manual_override": bool(manual_override),
        "last_color_set_date": last_set,
    }).eq("id", task_id).execute()


def update_task_state(task_id, state):
    state_lower = state.lower()
    payload = {
        "state": state_lower,
        "completed_date": datetime.now(timezone.utc).isoformat() if state_lower == "hecho" else None,
    }
    get_supabase().table("tasks").update(payload).eq("id", task_id).execute()


def update_exam_grade(task_id: int, grade: float | None):
    payload = {"grade": float(grade) if grade is not None else None}
    if grade is not None:
        payload["state"] = "hecho"
        # Check if completed_date is already set or set it now only if missing
        res = get_supabase().table("tasks").select("completed_date").eq("id", task_id).execute()
        existing_completed = res.data[0].get("completed_date") if res.data else None
        if not existing_completed:
            payload["completed_date"] = datetime.now(timezone.utc).isoformat()
    get_supabase().table("tasks").update(payload).eq("id", task_id).execute()


def delete_task(task_id):
    get_supabase().table("tasks").delete().eq("id", task_id).execute()


def edit_task(task_id, name, category, deadline):
    get_supabase().table("tasks").update({
        "name": name,
        "category": category,
        "deadline": deadline,
    }).eq("id", task_id).execute()


def get_tasks(include_done=False):
    query = get_supabase().table("tasks_view").select("*")
    if not include_done:
        query = query.neq("state", "hecho")
    res = query.execute()
    return res.data or []


def get_tasks_history():
    res = get_supabase().table("tasks_history").select("*").execute()
    return res.data or []


def get_history_tasks() -> list[dict]:
    res = get_supabase().table("tasks_history").select("*").order("archived_date", desc=True).execute()
    return res.data or []


def get_categories():
    res = get_supabase().table("categories").select("name").execute()
    return [r["name"] for r in (res.data or [])]


def add_category(name):
    try:
        get_supabase().table("categories").upsert(
            {"name": name}, on_conflict="name", ignore_duplicates=True
        ).execute()
    except Exception:
        pass


def delete_category(name):
    """
    Borra una categoría solo si no tiene tareas asociadas.
    """
    try:
        res = (
            get_supabase()
            .table("tasks")
            .select("id", count="exact")
            .eq("category", name)
            .execute()
        )
        task_count = res.count or 0

        if task_count > 0:
            return False, f"Hay {task_count} tarea(s) en la categoría '{name}'"

        get_supabase().table("categories").delete().eq("name", name).execute()
        return True, f"Categoría '{name}' borrada."
    except Exception as e:
        return False, f"Error al borrar la categoría: {e}"


def archive_and_delete_category(cat_name):
    """
    Mueve todas las tareas de una categoría al historial y borra la categoría.
    """
    try:
        get_supabase().rpc("archive_and_delete_category", {"cat_name": cat_name}).execute()
        return True, f"Categoría '{cat_name}' archivada y borrada. Tareas movidas al historial."
    except Exception as e:
        return False, f"Error al archivar: {e}"
