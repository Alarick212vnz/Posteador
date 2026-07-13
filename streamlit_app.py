import os
import smtplib
from email.message import EmailMessage
from urllib.parse import quote

import streamlit as st
from PIL import Image

from report_logic import analyze_image, analyze_grafana_image
from db_logic import connect_db, execute_query
from db_report import (
    build_full_report,
    load_history,
    parse_metrics_rows,
    store_balance_sample,
    store_node_metrics,
)

st.set_page_config(page_title="Posteador", page_icon="📤", layout="centered")
st.title("📤 Posteador de reportes")
st.write("Sube una imagen de Grafana y genera un reporte tipo semáforo para enviarlo por WhatsApp o correo.")


def perform_full_run(node1_conn: str, node2_conn: str, q1: str, q2: str, q_balance: str, node1_name: str = "EPSINMP1", node2_name: str = "EPSINMP2") -> dict:
    """Ejecuta las tres acciones: consulta nodo1, consulta nodo2, consulta balance.

    Guarda métricas en el histórico y en `st.session_state`, y genera el reporte final.
    Devuelve un dict con resultados y errores (si los hay).
    """
    results: dict = {}

    # Nodo 1
    if node1_conn and q1:
        engine1, err1 = connect_db(node1_conn)
        if err1:
            results["node1_error"] = str(err1)
        else:
            rows1, qerr1 = execute_query(engine1, q1)
            if qerr1:
                results["node1_error"] = str(qerr1)
            else:
                metrics1 = parse_metrics_rows(rows1)
                if metrics1:
                    store_node_metrics(node1_name, metrics1)
                    st.session_state["node1_metrics"] = metrics1
                    results["node1_metrics"] = metrics1
                else:
                    results["node1_error"] = "No se extrajeron métricas del nodo 1"

    # Nodo 2
    if node2_conn and q2:
        engine2, err2 = connect_db(node2_conn)
        if err2:
            results["node2_error"] = str(err2)
        else:
            rows2, qerr2 = execute_query(engine2, q2)
            if qerr2:
                results["node2_error"] = str(qerr2)
            else:
                metrics2 = parse_metrics_rows(rows2)
                if metrics2:
                    store_node_metrics(node2_name, metrics2)
                    st.session_state["node2_metrics"] = metrics2
                    results["node2_metrics"] = metrics2
                else:
                    results["node2_error"] = "No se extrajeron métricas del nodo 2"

    # Balance
    balance_percent1 = None
    balance_percent2 = None
    balance_node1_name = node1_name
    balance_node2_name = node2_name
    if q_balance:
        if node1_conn:
            engine1b, err1b = connect_db(node1_conn)
            if not err1b:
                rows1b, qerr1b = execute_query(engine1b, q_balance)
                if not qerr1b:
                    m1b = parse_metrics_rows(rows1b)
                    if m1b and m1b.get("balance_percentage") is not None:
                        balance_percent1 = float(m1b.get("balance_percentage"))
                        balance_node1_name = m1b.get("node_name", node1_name)
                        results["balance_node1_metrics"] = m1b

        if node2_conn:
            engine2b, err2b = connect_db(node2_conn)
            if not err2b:
                rows2b, qerr2b = execute_query(engine2b, q_balance)
                if not qerr2b:
                    m2b = parse_metrics_rows(rows2b)
                    if m2b and m2b.get("balance_percentage") is not None:
                        balance_percent2 = float(m2b.get("balance_percentage"))
                        balance_node2_name = m2b.get("node_name", node2_name)
                        results["balance_node2_metrics"] = m2b

        if balance_percent1 is not None and balance_percent2 is not None:
            store_balance_sample(balance_node1_name, balance_percent1, balance_node2_name, balance_percent2)
            st.session_state["balance_sample"] = {
                "node1_name": balance_node1_name,
                "node2_name": balance_node2_name,
                "percent1": balance_percent1,
                "percent2": balance_percent2,
            }
            results["balance"] = {"percent1": balance_percent1, "percent2": balance_percent2}

    # Generar reporte si ambos metrics existen
    if st.session_state.get("node1_metrics") and st.session_state.get("node2_metrics"):
        bp1 = st.session_state.get("balance_sample", {}).get("percent1")
        bp2 = st.session_state.get("balance_sample", {}).get("percent2")
        report_text = build_full_report(node1_name, st.session_state["node1_metrics"], node2_name, st.session_state["node2_metrics"], bp1, bp2)
        st.session_state["generated_report"] = report_text
        results["generated_report"] = report_text

    return results


with st.form("report_form"):
    report_text = st.text_area(
        "Contenido del reporte",
        height=180,
        placeholder="Escribe aquí el resumen del reporte o pega el contenido que deseas enviar...",
        value="",
    )
    uploaded_image = st.file_uploader("Sube una imagen de Grafana", type=["png", "jpg", "jpeg", "webp"])
    submitted = st.form_submit_button("Analizar imagen")

    if submitted:
        if uploaded_image is not None:
            image = Image.open(uploaded_image).convert("RGB")
            analysis = analyze_grafana_image(image)
            if "error" in analysis:
                st.error(analysis["error"])
            else:
                metrics = analysis.get("metrics", [])
                overall = analysis.get("overall", "Amarillo")

                emoji = {"Rojo": "🔴", "Amarillo": "🟡", "Verde": "🟢"}
                lines = [f"Reporte general: {emoji.get(overall, '')} {overall}\n"]
                for m in metrics:
                    val = m.get("value")
                    unit = m.get("unit") or ""
                    lbl = m.get("label") or "Métrica"
                    st.write(f"{emoji.get(m.get('status'))} **{lbl}**: {val} {unit} — {m.get('status')}")
                    lines.append(f"{lbl}: {val} {unit} — {m.get('status')}")

                report_text = "\n".join(lines)
                st.success("Imagen analizada correctamente.")
        else:
            st.warning("Sube una imagen para analizar antes de continuar.")

st.divider()

if "generated_report" not in st.session_state:
    st.session_state["generated_report"] = ""

preview_text = st.session_state["generated_report"] or report_text.strip() or "Sin contenido"
st.text_area("Vista previa del mensaje", value=preview_text, height=140, disabled=True)

st.divider()

st.subheader("Configuración de base de datos Oracle RAC")
node1_connection_string = st.text_input(
    "Cadena de conexión Oracle nodo 1",
    placeholder="oracle+oracledb://user:password@host1:1521/service_name",
    value=os.getenv("DB_CONNECTION_STRING_NODE1", ""),
)
node2_connection_string = st.text_input(
    "Cadena de conexión Oracle nodo 2",
    placeholder="oracle+oracledb://user:password@host2:1521/service_name",
    value=os.getenv("DB_CONNECTION_STRING_NODE2", ""),
)
st.caption(
    "Ingresa una cadena de conexión para cada nodo RAC. "
    "Ejemplo: `oracle+oracledb://user:password@host:1521/service_name`."
)
query_node1 = st.text_area(
    "Consulta SQL nodo 1",
    value=os.getenv("DB_TEST_QUERY_NODE1", "SELECT * FROM v$session WHERE audsid = userenv('sessionid')"),
    height=120,
)
query_node2 = st.text_area(
    "Consulta SQL nodo 2",
    value=os.getenv("DB_TEST_QUERY_NODE2", "SELECT sysdate FROM dual"),
    height=120,
)
query_balance = st.text_area(
    "Consulta de balanceo de carga",
    value=os.getenv("DB_TEST_BALANCE_QUERY", "SELECT inst_id, host_name, status FROM gv$instance"),
    height=120,
)
node1_column, node2_column = st.columns(2)

with node1_column:
    if st.button("Probar conexión nodo 1", use_container_width=True):
        _, error = connect_db(node1_connection_string)
        if error:
            st.error(
                f"Nodo 1: {error}. Sugerencia: revisa cadena, credenciales, conectividad y que los drivers (oracledb/cx_Oracle) estén instalados.")
        else:
            st.success("Nodo 1 conectado correctamente.")

with node2_column:
    if st.button("Probar conexión nodo 2", use_container_width=True):
        _, error = connect_db(node2_connection_string)
        if error:
            st.error(
                f"Nodo 2: {error}. Sugerencia: revisa cadena, credenciales, conectividad y que los drivers (oracledb/cx_Oracle) estén instalados.")
        else:
            st.success("Nodo 2 conectado correctamente.")

execute_node1, execute_node2, execute_balance = st.columns(3)

with execute_node1:
    if st.button("Ejecutar consulta nodo 1", use_container_width=True):
        if not node1_connection_string.strip():
            st.warning("Ingresa la cadena de conexión del nodo 1.")
        elif not query_node1.strip():
            st.warning("Escribe la consulta para el nodo 1.")
        else:
            engine1, error1 = connect_db(node1_connection_string)
            if error1:
                st.error(f"Nodo 1: {error1}")
            else:
                rows1, query_error1 = execute_query(engine1, query_node1)
                if query_error1:
                    st.error(f"Nodo 1 - error al ejecutar consulta: {query_error1}. Revisa sintaxis y permisos.")
                else:
                    metrics1 = parse_metrics_rows(rows1)
                    if metrics1:
                        store_node_metrics("EPSINMP1", metrics1)
                        st.session_state["node1_metrics"] = metrics1
                        st.success(f"Nodo 1: consulta ejecutada y métricas guardadas. Filas: {len(rows1)}")
                    else:
                        st.warning("Nodo 1: no se encontraron métricas en el resultado.")

with execute_node2:
    if st.button("Ejecutar consulta nodo 2", use_container_width=True):
        if not node2_connection_string.strip():
            st.warning("Ingresa la cadena de conexión del nodo 2.")
        elif not query_node2.strip():
            st.warning("Escribe la consulta para el nodo 2.")
        else:
            engine2, error2 = connect_db(node2_connection_string)
            if error2:
                st.error(f"Nodo 2: {error2}")
            else:
                rows2, query_error2 = execute_query(engine2, query_node2)
                if query_error2:
                    st.error(f"Nodo 2 - error al ejecutar consulta: {query_error2}. Revisa sintaxis y permisos.")
                else:
                    metrics2 = parse_metrics_rows(rows2)
                    if metrics2:
                        store_node_metrics("EPSINMP2", metrics2)
                        st.session_state["node2_metrics"] = metrics2
                        st.success(f"Nodo 2: consulta ejecutada y métricas guardadas. Filas: {len(rows2)}")
                    else:
                        st.warning("Nodo 2: no se encontraron métricas en el resultado.")

with execute_balance:
    if st.button("Ejecutar balanceo en ambos nodos", use_container_width=True):
        if not query_balance.strip():
            st.warning("Escribe la consulta de balanceo de carga.")
        else:
            balance_percent1 = None
            balance_percent2 = None
            if node1_connection_string.strip():
                engine1, error1 = connect_db(node1_connection_string)
                if error1:
                    st.error(f"Nodo 1: {error1}")
                else:
                    rows1, query_error1 = execute_query(engine1, query_balance)
                    if query_error1:
                            st.error(f"Nodo 1 - error al ejecutar consulta de balance: {query_error1}. Revisa sintaxis y permisos.")
                    else:
                        metrics1 = parse_metrics_rows(rows1)
                        if metrics1 and metrics1.get("balance_percentage") is not None:
                            balance_percent1 = float(metrics1["balance_percentage"])
                            st.session_state["balance_node1_name"] = metrics1.get("node_name", "EPSINMP1")
                        else:
                            st.warning("Nodo 1: no se encontraron métricas de balanceo.")
            else:
                st.warning("Ingresa la cadena de conexión del nodo 1 para balanceo.")

            if node2_connection_string.strip():
                engine2, error2 = connect_db(node2_connection_string)
                if error2:
                    st.error(f"Nodo 2: {error2}")
                else:
                    rows2, query_error2 = execute_query(engine2, query_balance)
                    if query_error2:
                            st.error(f"Nodo 2 - error al ejecutar consulta de balance: {query_error2}. Revisa sintaxis y permisos.")
                    else:
                        metrics2 = parse_metrics_rows(rows2)
                        if metrics2 and metrics2.get("balance_percentage") is not None:
                            balance_percent2 = float(metrics2["balance_percentage"])
                            st.session_state["balance_node2_name"] = metrics2.get("node_name", "EPSINMP2")
                        else:
                            st.warning("Nodo 2: no se encontraron métricas de balanceo.")
            else:
                st.warning("Ingresa la cadena de conexión del nodo 2 para balanceo.")

            if balance_percent1 is not None and balance_percent2 is not None:
                store_balance_sample(
                    st.session_state.get("balance_node1_name", "EPSINMP1"),
                    balance_percent1,
                    st.session_state.get("balance_node2_name", "EPSINMP2"),
                    balance_percent2,
                )
                st.session_state["balance_sample"] = {
                    "node1_name": st.session_state.get("balance_node1_name", "EPSINMP1"),
                    "node2_name": st.session_state.get("balance_node2_name", "EPSINMP2"),
                    "percent1": balance_percent1,
                    "percent2": balance_percent2,
                }
                st.success("Balance de carga evaluado y guardado.")
            else:
                st.warning("No se pudieron obtener porcentajes de balance para ambos nodos.")

# Automatización: ejecutar todo y generar reporte automáticamente
auto_run = st.checkbox("Automatizar ejecuciones y generar reporte al instante")
if auto_run:
    st.info("Ejecutando consultas en ambos nodos y balance...")
    results = perform_full_run(node1_connection_string, node2_connection_string, query_node1, query_node2, query_balance)
    if results.get("node1_error"):
        st.error(f"Nodo1: {results.get('node1_error')}")
    if results.get("node2_error"):
        st.error(f"Nodo2: {results.get('node2_error')}")
    if results.get("balance"):
        st.success("Balance evaluado.")
    if results.get("generated_report"):
        st.success("Reporte final generado automáticamente.")
        st.session_state["generated_report"] = results.get("generated_report")

if st.button("Generar reporte final", use_container_width=True):
    node1_metrics = st.session_state.get("node1_metrics")
    node2_metrics = st.session_state.get("node2_metrics")
    balance_sample = st.session_state.get("balance_sample")
    if not node1_metrics or not node2_metrics:
        st.warning("Ejecuta las consultas de ambos nodos antes de generar el reporte final.")
    else:
        balance_percent1 = balance_sample["percent1"] if balance_sample else None
        balance_percent2 = balance_sample["percent2"] if balance_sample else None
        generated_report = build_full_report(
            "EPSINMP1",
            node1_metrics,
            "EPSINMP2",
            node2_metrics,
            balance_percent1,
            balance_percent2,
        )
        st.session_state["generated_report"] = generated_report
        st.success("Reporte final generado.")

st.divider()

whatsapp_tab, email_tab = st.tabs(["📱 WhatsApp", "📧 Correo"])

with whatsapp_tab:
    st.write("Envía el reporte como un mensaje prellenado en WhatsApp.")
    phone = st.text_input("Número de WhatsApp", placeholder="Ejemplo: 5215512345678")
    intro_message = st.text_input("Mensaje inicial", value="Hola, te comparto el reporte:")

    if st.button("Abrir WhatsApp", use_container_width=True):
        if not phone:
            st.warning("Ingresa un número de WhatsApp para continuar.")
        elif not st.session_state.get("generated_report", "").strip():
            st.warning("Primero genera el reporte final.")
        else:
            full_message = f"{intro_message}\n\n{st.session_state['generated_report']}".strip()
            encoded_message = quote(full_message)
            wa_url = f"https://wa.me/{phone}?text={encoded_message}"
            st.success("Se generó el enlace para abrir WhatsApp.")
            st.link_button("Abrir chat en WhatsApp", wa_url)
            st.code(wa_url)

with email_tab:
    st.write("Envía el reporte directamente por correo electrónico.")
    recipient = st.text_input("Correo destinatario")
    subject = st.text_input("Asunto", value="Reporte generado")
    smtp_host = st.text_input("Servidor SMTP", value=os.getenv("SMTP_HOST", "smtp.gmail.com"))
    smtp_port = st.number_input(
        "Puerto SMTP",
        min_value=1,
        max_value=65535,
        value=int(os.getenv("SMTP_PORT", "587")),
    )
    username = st.text_input("Usuario SMTP", value=os.getenv("SMTP_USER", ""))
    password = st.text_input(
        "Contraseña o app password",
        type="password",
        value=os.getenv("SMTP_PASSWORD", ""),
    )

    if st.button("Enviar correo", use_container_width=True):
        if not recipient or not username or not password:
            st.warning("Completa el destinatario, usuario y contraseña para enviar el correo.")
        elif not st.session_state.get("generated_report", "").strip():
            st.warning("Primero genera el reporte final.")
        else:
            try:
                message = EmailMessage()
                message["Subject"] = subject or "Reporte generado"
                message["From"] = username
                message["To"] = recipient
                message.set_content(st.session_state["generated_report"])

                if int(smtp_port) == 465:
                    server = smtplib.SMTP_SSL(smtp_host, int(smtp_port))
                else:
                    server = smtplib.SMTP(smtp_host, int(smtp_port))
                    server.starttls()

                server.login(username, password)
                server.send_message(message)
                server.quit()
                st.success("Correo enviado correctamente.")
            except Exception as exc:
                st.error(f"No se pudo enviar el correo: {exc}")

st.caption("Tip: para Gmail, usa un App Password en lugar de tu contraseña normal.")
