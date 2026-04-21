from fastapi import FastAPI
import csv
import io
import os
import requests
from datetime import datetime, timezone

app = FastAPI()

SHEET_ID = os.getenv("SHEET_ID")
SHEET_GID = os.getenv("SHEET_GID", "0")

def get_csv_url():
    return f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={SHEET_GID}"

@app.get("/")
def root():
    return {"ok": True, "service": "KRAN Reporte Diario API"}

@app.get("/estado-operativo")
def estado_operativo():
    if not SHEET_ID:
        return {
            "source_status": "error",
            "last_update": None,
            "report_date": None,
            "executive_summary": "Falta configurar SHEET_ID en las variables de entorno.",
            "stopped_equipment": [],
            "critical_shortages": [],
            "overdue_tasks": [],
            "priority_actions": [],
            "data_quality": {
                "is_complete": False,
                "warnings": ["No se configuró SHEET_ID"]
            }
        }

    url = get_csv_url()
    r = requests.get(url, timeout=30)

    if r.status_code != 200:
        return {
            "source_status": "error",
            "last_update": None,
            "report_date": None,
            "executive_summary": f"No se pudo leer la hoja. HTTP {r.status_code}",
            "stopped_equipment": [],
            "critical_shortages": [],
            "overdue_tasks": [],
            "priority_actions": [],
            "data_quality": {
                "is_complete": False,
                "warnings": [f"Error al leer Google Sheet: HTTP {r.status_code}"]
            }
        }

    text = r.text.strip()
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)

    stopped_equipment = []
    critical_shortages = []
    overdue_tasks = []
    priority_actions = []

    for row in rows:
        estado = (row.get("estado") or "").strip().lower()
        equipo = (row.get("equipo") or "").strip()
        ubicacion = (row.get("ubicacion") or "").strip()
        proyecto = (row.get("obra") or "").strip()
        causa = (row.get("causa") or "").strip()
        repuesto = (row.get("repuesto_critico") or "").strip()
        tarea = (row.get("tarea_vencida") or "").strip()
        accion = (row.get("accion_prioritaria") or "").strip()
        responsable = (row.get("responsable") or "").strip()

        if estado == "detenido":
            stopped_equipment.append({
                "equipment_id": "",
                "equipment_name": equipo,
                "location": ubicacion,
                "client_or_project": proyecto,
                "cause": causa,
                "downtime_hours": 0,
                "severity": "alta",
                "blocked_operation": True,
                "required_action": accion,
                "notes": ""
            })

        if repuesto:
            critical_shortages.append({
                "item": repuesto,
                "category": "repuesto",
                "for_equipment": equipo,
                "status": "pendiente",
                "urgency": "alta",
                "estimated_arrival": None,
                "notes": ""
            })

        if tarea:
            overdue_tasks.append({
                "task_id": "",
                "description": tarea,
                "equipment_name": equipo,
                "days_overdue": 0,
                "priority": "media",
                "impact": "Revisar impacto operativo"
            })

        if accion:
            priority_actions.append({
                "priority_order": len(priority_actions) + 1,
                "action": accion,
                "reason": f"Equipo/sector: {equipo or proyecto or 'sin dato'}",
                "owner": responsable or "Sin asignar",
                "deadline": "hoy"
            })

    resumen = (
        f"Se analizaron {len(rows)} registros. "
        f"Equipos detenidos: {len(stopped_equipment)}. "
        f"Faltantes críticos: {len(critical_shortages)}. "
        f"Tareas vencidas: {len(overdue_tasks)}."
    )

    now_iso = datetime.now(timezone.utc).astimezone().isoformat()

    return {
        "source_status": "ok",
        "last_update": now_iso,
        "report_date": now_iso[:10],
        "executive_summary": resumen,
        "stopped_equipment": stopped_equipment,
        "critical_shortages": critical_shortages,
        "overdue_tasks": overdue_tasks,
        "priority_actions": priority_actions,
        "data_quality": {
            "is_complete": True,
            "warnings": []
        }
    }