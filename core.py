"""Lógica de negocio: evaluación ECA ruido, automatización de alertas e IA (Responses API).
Proyecto Final 92ST - Monitoreo IoT de ruido + IA para la fase instructora del PAS (MDJM).
"""
import csv
import datetime as dt
import json
import math
import os
import random
from pathlib import Path

# ECA Ruido - D.S. 085-2003-PCM, LAeqT en dB(A): (diurno 07:01-22:00, nocturno 22:01-07:00)
ECA = {"residencial": (60, 50), "comercial": (70, 60), "industrial": (80, 70)}


def limite(zona: str, hora: int) -> int:
    diurno, nocturno = ECA[zona]
    return diurno if 7 <= hora < 22 else nocturno


def evaluar(db: float, zona: str, hora: int) -> dict:
    lim = limite(zona, hora)
    exceso = round(db - lim, 1)
    if exceso > 0:
        estado = "EXCEDE"
    elif exceso > -5:
        estado = "ALERTA"
    else:
        estado = "NORMAL"
    return {"limite": lim, "exceso": exceso, "estado": estado}


def debe_alertar(lecturas: list, n: int = 3) -> bool:
    """Regla del bot: n lecturas consecutivas por encima del ECA = episodio de incumplimiento."""
    ult = lecturas[-n:]
    return len(ult) == n and all(l["estado"] == "EXCEDE" for l in ult)


def simular_lectura(t: int, nodo: str = "JM-01") -> dict:
    """Simulador del sensor de ruido: genera el mismo JSON que publicaría un sensor físico."""
    base = 54 + 4 * math.sin(t / 6)
    rafaga = 16 if (t // 15) % 2 == 1 else 0  # obra/local con música cada cierto tiempo
    return {"nodo": nodo, "ubicacion": "Av. Brasil cdra. 7 - Jesús María",
            "db": round(base + rafaga + random.uniform(-2, 2), 1),
            "ts": dt.datetime.now().isoformat(timespec="seconds")}


# ---------------- IA generativa + Prompt Engineering ----------------
SYSTEM_PROMPT = """Rol: Eres un asistente técnico de la Subgerencia de Operaciones y Control de Sanciones
de la Municipalidad Distrital de Jesús María (Lima, Perú), que apoya la fase instructora del
Procedimiento Administrativo Sancionador (PAS) por ruidos molestos.

Contexto normativo: Estándares de Calidad Ambiental para Ruido (D.S. 085-2003-PCM) y Ley 27444
(TUO aprobado por D.S. 004-2019-JUS). Los datos provienen de un sensor IoT de monitoreo referencial.

Tarea: Redactar un PRE-INFORME TÉCNICO de excedencia de ruido usando EXCLUSIVAMENTE los datos JSON.

Formato obligatorio (Markdown):
1. Datos del monitoreo (nodo, ubicación, zonificación, periodo, horario)
2. Resultados (tabla: lecturas, promedio, máximo, límite ECA, nº de excedencias)
3. Análisis técnico (2-4 oraciones, objetivo)
4. Recomendación (verificación con sonómetro homologado por el área técnica y, de confirmarse,
   evaluación del inicio del PAS)
5. Nivel de prioridad: ALTA / MEDIA / BAJA con justificación de 1 línea

Restricciones:
- No inventes datos, nombres de administrados, RUC ni direcciones que no estén en el JSON.
- No imputes responsabilidad: es un borrador referencial, no un acto administrativo.
- Lenguaje técnico-administrativo, máximo 250 palabras.
- Termina con: "Borrador generado con IA - sujeto a verificación del área técnica"."""


def resumen(lecturas: list) -> dict:
    dbs = [l["db"] for l in lecturas]
    return {"n_lecturas": len(dbs), "promedio_db": round(sum(dbs) / len(dbs), 1),
            "maximo_db": max(dbs), "n_excedencias": sum(l["estado"] == "EXCEDE" for l in lecturas),
            "limite_eca": lecturas[-1]["limite"], "desde": lecturas[0]["ts"], "hasta": lecturas[-1]["ts"]}


def construir_prompt(lecturas: list, zona: str) -> str:
    data = {"nodo": lecturas[-1].get("nodo"), "ubicacion": lecturas[-1].get("ubicacion"),
            "zonificacion": zona, "resumen": resumen(lecturas),
            "ultimas_lecturas": [{"ts": l["ts"], "db": l["db"]} for l in lecturas[-10:]]}
    return "Datos del monitoreo (JSON):\n" + json.dumps(data, ensure_ascii=False, indent=2)


def generar_informe(lecturas: list, zona: str, client=None, model=None) -> str:
    if client is None:
        from openai import OpenAI
        client = OpenAI()  # lee OPENAI_API_KEY del entorno
    r = client.responses.create(
        model=model or os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        instructions=SYSTEM_PROMPT,
        input=construir_prompt(lecturas, zona),
        temperature=0.2,
    )
    return r.output_text


# ---------------- Automatización (bot) ----------------
def guardar_informe(texto: str, carpeta: str = "informes") -> Path:
    Path(carpeta).mkdir(exist_ok=True)
    p = Path(carpeta) / f"preinforme_{dt.datetime.now():%Y%m%d_%H%M%S}.md"
    p.write_text(texto, encoding="utf-8")
    return p


def registrar_alerta(alerta: dict, archivo: str = "registro_alertas.csv") -> None:
    nuevo = not Path(archivo).exists()
    with open(archivo, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(alerta.keys()))
        if nuevo:
            w.writeheader()
        w.writerow(alerta)


def notificar_telegram(texto: str) -> bool:
    """Opcional: si existen TELEGRAM_TOKEN y TELEGRAM_CHAT_ID envía la alerta al bot."""
    token, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not (token and chat):
        return False
    import requests
    r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                      json={"chat_id": chat, "text": texto}, timeout=10)
    return r.ok
