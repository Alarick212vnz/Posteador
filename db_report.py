from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

REPORT_HISTORY_PATH = Path("reports_history.json")


def _now_iso() -> str:
    return datetime.utcnow().isoformat() + "Z"


def _normalize_key(key: str) -> str:
    key = key or ""
    key = key.strip().lower()
    key = key.replace(" ", "_")
    key = key.replace("-", "_")
    return key


def _map_metric_name(key: str) -> str:
    key = _normalize_key(key)
    mapping = {
        "sesiones_totales": "sessions_total",
        "sessions_total": "sessions_total",
        "sesiones": "sessions_total",
        "total_sessions": "sessions_total",
        "tiempo_respuesta_transaccion": "transaction_response",
        "tiempo_transaccion_ms": "transaction_response",
        "transaction_response_ms": "transaction_response",
        "transaccion_ms": "transaction_response",
        "sesiones_seriales": "serial_sessions",
        "serial_sessions": "serial_sessions",
        "seriales_activas": "serial_sessions",
        "tiempo_respuesta_instancia": "instance_response",
        "instance_response_us": "instance_response",
        "instance_response_ms": "instance_response",
        "blocks_corrupted": "blocks_corrupted",
        "global_cache_blocks_corrupted": "blocks_corrupted",
        "blocks_lost": "blocks_lost",
        "global_cache_blocks_lost": "blocks_lost",
        "blocks_received": "blocks_received",
        "global_cache_blocks_received": "blocks_received",
        "ultima_alarma": "last_alarm",
        "last_alarm": "last_alarm",
        "alarm": "last_alarm",
        "balance_porcentaje": "balance_percentage",
        "porcentaje": "balance_percentage",
        "percent": "balance_percentage",
        "nodo": "node_name",
        "node": "node_name",
        "inst_id": "node_name",
        "host_name": "node_name",
    }
    return mapping.get(key, key)


def _parse_scalar(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            if text.endswith("ms") or text.endswith("us") or text.endswith("µs"):
                return text
            return int(text)
        except ValueError:
            try:
                return float(text)
            except ValueError:
                return text
    return value


def parse_metrics_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    metrics: dict[str, Any] = {
        "tablespaces": [],
        "diskgroups": [],
    }
    for row in rows:
        if not isinstance(row, dict):
            continue
        for key, value in row.items():
            if key is None:
                continue
            canonical = _map_metric_name(str(key))
            parsed = _parse_scalar(value)

            if canonical == "node_name" and isinstance(parsed, str):
                metrics[canonical] = parsed
                continue

            if canonical == "balance_percentage":
                metrics[canonical] = parsed
                continue

            if canonical.startswith("tbs_") or canonical.startswith("tablespace"):
                metrics.setdefault("tablespaces", []).append({
                    "name": str(key).upper(),
                    "percent": parsed,
                })
                continue

            if canonical.startswith("asm_dg_") or canonical.startswith("dg_") or "asm dg" in canonical:
                metrics.setdefault("diskgroups", []).append({
                    "name": str(key).upper(),
                    "value": str(value).strip(),
                })
                continue

            if isinstance(value, str) and "gb/" in value.lower() and ("asm" in canonical or "dg" in canonical or "diskgroup" in canonical):
                metrics.setdefault("diskgroups", []).append({
                    "name": str(key).upper(),
                    "value": str(value).strip(),
                })
                continue

            if canonical in metrics and metrics[canonical] is None:
                metrics[canonical] = parsed
            elif canonical not in metrics:
                metrics[canonical] = parsed
    return metrics


def _parse_duration(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().lower()
    if text.endswith("us") or text.endswith("µs"):
        try:
            return float(text[:-2]) / 1000.0
        except ValueError:
            return None
    if text.endswith("ms"):
        try:
            return float(text[:-2])
        except ValueError:
            return None
    if text.endswith("s"):
        try:
            return float(text[:-1]) * 1000.0
        except ValueError:
            return None
    try:
        return float(text)
    except ValueError:
        return None


def load_history(path: Path | None = None) -> dict[str, Any]:
    path = path or REPORT_HISTORY_PATH
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return {"nodes": {}, "balance_history": []}
    return {"nodes": {}, "balance_history": []}


def save_history(history: dict[str, Any], path: Path | None = None) -> None:
    path = path or REPORT_HISTORY_PATH
    path.write_text(json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8")


def store_node_metrics(node_name: str, metrics: dict[str, Any]) -> None:
    history = load_history()
    node_history = history.setdefault("nodes", {})
    node_history.setdefault(node_name, []).append({
        "timestamp": _now_iso(),
        "metrics": metrics,
    })
    save_history(history)


def store_balance_sample(node1_name: str, node1_percent: float, node2_name: str, node2_percent: float) -> None:
    history = load_history()
    balance_history = history.setdefault("balance_history", [])
    balance_history.append({
        "timestamp": _now_iso(),
        "samples": {
            node1_name: float(node1_percent),
            node2_name: float(node2_percent),
        },
    })
    save_history(history)


def _status_icon(status: str) -> str:
    return {"Rojo": "🔴", "Amarillo": "🟡", "Verde": "🟢"}.get(status, "🟡")


def _status_sessions_total(value: Any) -> str:
    try:
        num = int(value)
    except Exception:
        return "Amarillo"
    if 500 <= num <= 620:
        return "Verde"
    if 621 <= num <= 749:
        return "Amarillo"
    if num >= 750:
        return "Rojo"
    return "Amarillo"


def _status_transaction_response(value: Any) -> str:
    ms = _parse_duration(value)
    if ms is None:
        return "Amarillo"
    if ms < 1:
        return "Verde"
    if ms < 10000:
        return "Amarillo"
    return "Rojo"


def _status_serial_sessions(value: Any) -> str:
    try:
        num = int(value)
    except Exception:
        return "Amarillo"
    if 1 <= num <= 10:
        return "Verde"
    if 11 <= num <= 20:
        return "Amarillo"
    if num > 20:
        return "Rojo"
    return "Verde"


def _status_instance_response(value: Any) -> str:
    if value is None:
        return "Amarillo"
    text = str(value).strip().lower()
    if text.endswith("us") or text.endswith("µs"):
        return "Verde"
    ms = _parse_duration(value)
    if ms is None:
        return "Amarillo"
    if ms < 99.9:
        return "Amarillo"
    return "Rojo"


def _status_block_received(value: Any) -> str:
    return "Verde"


def _status_tablespace(percent: Any) -> str:
    try:
        num = int(value)
    except Exception:
        return "Amarillo"
    return "Rojo" if num >= 1 else "Verde"


def _status_blocks_lost(value: Any) -> str:
    try:
        num = int(value)
    except Exception:
        return "Amarillo"
    if num < 100:
        return "Verde"
    if num <= 400:
        return "Amarillo"
    return "Rojo"


def _status_tablespace(percent: Any) -> str:
    if percent is None:
        return "Amarillo"
    if isinstance(percent, str) and percent.endswith("%"):
        try:
            percent = float(percent[:-1].strip())
        except ValueError:
            return "Amarillo"
    try:
        num = float(percent)
    except Exception:
        return "Amarillo"
    if num < 70:
        return "Verde"
    if num <= 75:
        return "Amarillo"
    return "Rojo"


def _get_balance_status(history: dict[str, Any], node1: str, node2: str) -> str:
    samples = [entry for entry in history.get("balance_history", []) if node1 in entry["samples"] and node2 in entry["samples"]]
    if not samples:
        return "Verde"

    def dominant(entry: dict[str, Any]) -> str | None:
        a = entry["samples"][node1]
        b = entry["samples"][node2]
        if a > b:
            return node1
        if b > a:
            return node2
        return None

    current = dominant(samples[-1])
    if current is None:
        return "Verde"

    # measure continued dominance from end backwards
    last_time = datetime.fromisoformat(samples[-1]["timestamp"].rstrip("Z"))
    start_time = last_time
    for entry in reversed(samples[:-1]):
        if dominant(entry) != current:
            break
        entry_time = datetime.fromisoformat(entry["timestamp"].rstrip("Z"))
        start_time = entry_time

    duration = last_time - start_time
    if duration >= timedelta(minutes=15):
        return "Rojo"
    if duration >= timedelta(minutes=10):
        return "Amarillo"
    return "Verde"


def _format_value_with_unit(value: Any, fallback: str) -> str:
    if value is None:
        return fallback
    text = str(value).strip()
    return text if text else fallback


def _format_diskgroup_line(dg: dict[str, Any]) -> str:
    name = dg.get("name", "DISKGROUP")
    value = _format_value_with_unit(dg.get("value"), "")
    status = "Verde"

    lower = value.lower()
    if "bck" in name.lower() or "bck" in lower:
        try:
            used = float(value.split(" ")[0])
            if used < 10:
                status = "Rojo"
        except Exception:
            status = "Amarillo"

    return f"{_status_icon(status)} {name} {value}"


def _format_tablespace_line(ts: dict[str, Any]) -> str:
    name = ts.get("name", "TABLESPACE")
    percent = ts.get("percent")
    status = _status_tablespace(percent)
    display = f"{percent}%" if percent is not None and not str(percent).strip().endswith("%") else _format_value_with_unit(percent, "0%")
    return f"{_status_icon(status)} {name} {display}"


def build_node_report(node_name: str, metrics: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append(f"Estatus de instancia de base de datos {node_name} sin novedades")
    lines.append("")

    sessions = metrics.get("sessions_total")
    sessions_status = _status_sessions_total(sessions)
    lines.append("Sesiones Totales:")
    lines.append(f"{_status_icon(sessions_status)} {sessions}")
    if sessions_status == "Verde":
        lines.append("🟢 Sin anomalias")
    elif sessions_status == "Amarillo":
        lines.append("🟡 Valores en rango de alerta")
    else:
        lines.append("🔴 Valores muy altos")
    lines.append("")

    tx = metrics.get("transaction_response")
    tx_status = _status_transaction_response(tx)
    lines.append("Tiempo de respuesta por Transacción")
    lines.append(f"{_status_icon(tx_status)} {tx}")
    lines.append("")

    serial = metrics.get("serial_sessions")
    serial_status = _status_serial_sessions(serial)
    lines.append("Sesiones seriales activas")
    lines.append(f"{_status_icon(serial_status)} {serial}")
    lines.append("🟢 Sesiones minimas activas" if serial_status == "Verde" else "")
    lines.append("")

    inst = metrics.get("instance_response")
    inst_status = _status_instance_response(inst)
    lines.append("Tiempo de respuesta de la instancia")
    lines.append(f"{_status_icon(inst_status)} {inst}")
    lines.append("")

    lines.append("Bloques(Blocks)")
    corrupted = metrics.get("blocks_corrupted")
    corrupted_status = _status_blocks_corrupted(corrupted)
    lines.append(f"{_status_icon(corrupted_status)} Global Cache Blocks Corrupted------>{corrupted}")

    lost = metrics.get("blocks_lost")
    lost_status = _status_blocks_lost(lost)
    lines.append(f"{_status_icon(lost_status)} Global Cache Blocks Lost-------> {lost}")

    received = metrics.get("blocks_received")
    received_status = _status_block_received(received)
    lines.append(f"{_status_icon(received_status)} Global Cache Blocks received-------> {received}")
    lines.append("")

    diskgroups = metrics.get("diskgroups", [])
    if diskgroups:
        lines.append("DISKGROUP TOTAL/LIBRE")
        for dg in diskgroups:
            lines.append(_format_diskgroup_line(dg))
        lines.append("")

    tablespaces = metrics.get("tablespaces", [])
    if tablespaces:
        lines.append("Tablespace")
        for ts in tablespaces:
            lines.append(_format_tablespace_line(ts))
        lines.append("")

    last_alarm = metrics.get("last_alarm")
    if last_alarm:
        lines.append(f"Última alarma activada el {last_alarm}")
        lines.append("")

    return "\n".join(line for line in lines if line is not None and line != "")


def build_balance_section(node1: str, node2: str, percent1: float, percent2: float, history: dict[str, Any]) -> str:
    status = _get_balance_status(history, node1, node2)
    lines = ["BALANCEO DE CARGA ENTRE NODOS", f"{_status_icon(status)} {node1}: {percent1}%", f"{_status_icon(status)} {node2}: {percent2}%"]
    return "\n".join(lines)


def build_full_report(node1_name: str, node1_metrics: dict[str, Any], node2_name: str, node2_metrics: dict[str, Any], balance_percent1: float | None = None, balance_percent2: float | None = None) -> str:
    history = load_history()
    report_lines: list[str] = ["Buen dia, Gusto en saludarlos.", ""]
    report_lines.append(build_node_report(node1_name, node1_metrics))
    report_lines.append("")
    report_lines.append(build_node_report(node2_name, node2_metrics))
    if balance_percent1 is not None and balance_percent2 is not None:
        report_lines.append("")
        report_lines.append(build_balance_section(node1_name, node2_name, balance_percent1, balance_percent2, history))
    return "\n".join(report_lines)
