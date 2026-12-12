"""Dashboard Streamlit: recepción IoT (MQTT) + semáforo ECA + bot de alertas + pre-informe con IA."""
import datetime as dt
import json
import os
import queue

import pandas as pd
import streamlit as st

from core import (debe_alertar, evaluar, generar_informe, guardar_informe, notificar_telegram,
                  registrar_alerta, simular_lectura)

BROKER = os.getenv("MQTT_BROKER", "broker.emqx.io")
TOPIC = os.getenv("MQTT_TOPIC", "utp92st/jesusmaria/ruido/jm01")

st.set_page_config(page_title="Monitoreo de Ruido - PAS", page_icon="🔊", layout="wide")
ss = st.session_state
ss.setdefault("lecturas", [])
ss.setdefault("alertas", [])
ss.setdefault("informe", None)
ss.setdefault("en_episodio", False)
ss.setdefault("t", 0)


@st.cache_resource
def iniciar_mqtt():
    import paho.mqtt.client as mqtt
    q = queue.Queue()

    def on_connect(c, u, flags, rc, props=None):
        c.subscribe(TOPIC)

    def on_message(c, u, msg):
        try:
            q.put(json.loads(msg.payload.decode()))
        except Exception:
            pass

    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    c.on_connect, c.on_message = on_connect, on_message
    c.connect(BROKER, 1883, 60)
    c.loop_start()
    return q


# ---------------- Sidebar ----------------
st.sidebar.title("⚙️ Configuración")
st.sidebar.selectbox("Zonificación (ECA)", ["residencial", "comercial", "industrial"], key="zona")
st.sidebar.checkbox("Forzar horario nocturno", key="nocturno")
st.sidebar.checkbox("Modo demo sin broker (simulador interno)", key="demo")
st.sidebar.checkbox("Generar pre-informe IA automáticamente", value=True, key="auto_ia")
st.sidebar.caption(f"Broker: `{BROKER}`\n\nTópico: `{TOPIC}`")
if st.sidebar.button("🗑️ Reiniciar"):
    for k in ("lecturas", "alertas"):
        ss[k] = []
    ss.informe, ss.en_episodio = None, False

st.title("🔊 Monitoreo IoT de ruido + IA para la fase instructora del PAS")
st.caption("Municipalidad Distrital de Jesús María · Subgerencia de Operaciones y Control de Sanciones")


def recibir():
    nuevas = []
    if ss.demo:
        nuevas.append(simular_lectura(ss.t)); ss.t += 1
    else:
        try:
            q = iniciar_mqtt()
            while not q.empty():
                nuevas.append(q.get())
        except Exception as e:
            st.error(f"No se pudo conectar al broker MQTT: {e}. Activa el modo demo.")
    hora = 23 if ss.nocturno else dt.datetime.now().hour
    for m in nuevas:
        m.setdefault("ts", dt.datetime.now().isoformat(timespec="seconds"))
        ss.lecturas.append({**m, **evaluar(float(m["db"]), ss.zona, hora)})
    ss.lecturas = ss.lecturas[-300:]


def bot_alertas():
    """Automatización: detecta episodio, registra CSV, notifica y genera el pre-informe."""
    if debe_alertar(ss.lecturas) and not ss.en_episodio:
        ss.en_episodio = True
        u = ss.lecturas[-1]
        alerta = {"ts": u["ts"], "nodo": u.get("nodo"), "ubicacion": u.get("ubicacion"),
                  "db": u["db"], "limite": u["limite"], "exceso": u["exceso"]}
        ss.alertas.append(alerta)
        registrar_alerta(alerta)
        notificar_telegram(f"🚨 Excedencia de ruido {u['db']} dB (ECA {u['limite']}) en {u.get('ubicacion')}")
        if ss.auto_ia:
            ia()
    elif ss.lecturas and ss.lecturas[-1]["estado"] != "EXCEDE":
        ss.en_episodio = False


def ia():
    try:
        with st.spinner("Generando pre-informe técnico con IA..."):
            texto = generar_informe(ss.lecturas[-30:], ss.zona)
        ruta = guardar_informe(texto)
        ss.informe = (texto, str(ruta))
    except Exception as e:
        st.warning(f"IA no disponible ({e}). Verifica OPENAI_API_KEY.")


@st.fragment(run_every=2)
def panel():
    recibir()
    bot_alertas()
    if not ss.lecturas:
        st.info("Esperando lecturas del sensor... (ejecuta `python sensor_sim.py` o activa el modo demo)")
        return
    u = ss.lecturas[-1]
    color = {"NORMAL": "🟢", "ALERTA": "🟡", "EXCEDE": "🔴"}[u["estado"]]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Nivel actual", f"{u['db']} dB", f"{u['exceso']:+} vs ECA", delta_color="inverse")
    c2.metric("Límite ECA", f"{u['limite']} dB(A)")
    c3.metric("Estado", f"{color} {u['estado']}")
    c4.metric("Alertas (episodios)", len(ss.alertas))

    df = pd.DataFrame(ss.lecturas)
    st.line_chart(df.set_index("ts")[["db", "limite"]], height=260)

    izq, der = st.columns([1, 1])
    with izq:
        st.subheader("🚨 Alertas registradas (bot)")
        st.dataframe(pd.DataFrame(ss.alertas) if ss.alertas else pd.DataFrame(columns=["ts", "db", "limite"]), height=220)
    with der:
        st.subheader("🤖 Pre-informe técnico (IA)")
        if st.button("Generar pre-informe ahora"):
            ia()
        if ss.informe:
            texto, ruta = ss.informe
            st.caption(f"Guardado en `{ruta}`")
            with st.container(height=320):
                st.markdown(texto)


panel()
