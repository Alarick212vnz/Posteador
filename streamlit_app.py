import os
import smtplib
from email.message import EmailMessage
from urllib.parse import quote

import streamlit as st
from PIL import Image

from report_logic import analyze_image, analyze_grafana_image

st.set_page_config(page_title="Posteador", page_icon="📤", layout="centered")
st.title("📤 Posteador de reportes")
st.write("Sube una imagen de Grafana y genera un reporte tipo semáforo para enviarlo por WhatsApp o correo.")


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

preview_text = report_text.strip() or "Sin contenido"
st.text_area("Vista previa del mensaje", value=preview_text, height=140, disabled=True)

st.divider()

whatsapp_tab, email_tab = st.tabs(["📱 WhatsApp", "📧 Correo"])

with whatsapp_tab:
    st.write("Envía el reporte como un mensaje prellenado en WhatsApp.")
    phone = st.text_input("Número de WhatsApp", placeholder="Ejemplo: 5215512345678")
    intro_message = st.text_input("Mensaje inicial", value="Hola, te comparto el reporte:")

    if st.button("Abrir WhatsApp", use_container_width=True):
        if not phone:
            st.warning("Ingresa un número de WhatsApp para continuar.")
        elif not report_text.strip():
            st.warning("Primero prepara el contenido del reporte.")
        else:
            full_message = f"{intro_message}\n\n{report_text}".strip()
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
        elif not report_text.strip():
            st.warning("Primero prepara el contenido del reporte.")
        else:
            try:
                message = EmailMessage()
                message["Subject"] = subject or "Reporte generado"
                message["From"] = username
                message["To"] = recipient
                message.set_content(report_text)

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
