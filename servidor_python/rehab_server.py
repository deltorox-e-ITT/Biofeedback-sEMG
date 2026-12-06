import json
import socket
import threading
import time
import tkinter as tk
from tkinter import ttk
from flask import Flask, jsonify, render_template_string
from flask_cors import CORS
import serial

# ======================================================
# CONFIGURACIÓN GENERAL Y CONSTANTES
# ======================================================
PUERTO_SERIAL = "COM4"
BAUDRATE = 115200
UMBRAL_FATIGA_DEFAULT = 600  # Umbral inicial en cuentas ADC (ahora ajustable en vivo)

# --- Configuración del servidor TCP para LabVIEW ---
TCP_HOST = "0.0.0.0"
TCP_PORT = 5050

# Candado para manejo hilo-seguro
candado_datos = threading.Lock()
candado_umbral = threading.Lock()

umbral_fatiga = UMBRAL_FATIGA_DEFAULT  # ahora es variable, no constante

datos_actuales = {
    "emg_crudo": 0,
    "envolvente": 0,
    "voltaje": 0.0,
    "electrodos_ok": False,
    "alerta_fatiga": False
}

# Clientes TCP conectados (LabVIEW, Java, etc.)
clientes_tcp = []
candado_clientes = threading.Lock()

# Referencia global a la conexión serial activa, para poder escribirle
# comandos (SET_THRESHOLD) desde el hilo del servidor TCP.
conexion_serial_activa = None
candado_serial_escritura = threading.Lock()

# ======================================================
# DASHBOARD WEB (FLASK EN http://127.0.0.1:5000)
# ======================================================
HTML_DASHBOARD = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Biofeedback EMG - Web Dashboard</title>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap" rel="stylesheet">
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Inter', sans-serif; }
        body { background-color: #0f172a; color: #f8fafc; display: flex; justify-content: center; align-items: center; min-height: 100vh; padding: 20px; }
        .container { width: 100%; max-width: 480px; }
        .card-header { background-color: #1e293b; padding: 18px; border-radius: 12px; text-align: center; margin-bottom: 12px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.2); }
        .card-header h1 { font-size: 1.1rem; font-weight: 700; color: #f8fafc; letter-spacing: 0.5px; }
        .status-badge { text-align: center; font-size: 0.85rem; font-weight: 700; margin-bottom: 16px; color: #10b981; }
        .metrics-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 16px; }
        .metric-card { background-color: #1e293b; padding: 16px; border-radius: 12px; text-align: center; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1); }
        .metric-card label { font-size: 0.75rem; font-weight: 700; color: #94a3b8; display: block; margin-bottom: 6px; }
        .metric-card .value-v { font-size: 1.6rem; font-weight: 700; color: #3b82f6; }
        .metric-card .value-env { font-size: 1.6rem; font-weight: 700; color: #f8fafc; }
        .progress-card { background-color: #1e293b; padding: 16px; border-radius: 12px; margin-bottom: 16px; }
        .progress-card label { font-size: 0.75rem; font-weight: 700; color: #94a3b8; display: block; margin-bottom: 8px; }
        .progress-bar-bg { background-color: #334155; height: 22px; border-radius: 6px; overflow: hidden; }
        .progress-bar-fill { height: 100%; width: 0%; background-color: #10b981; transition: width 0.1s ease, background-color 0.3s; }
        .alert-card { background-color: #334155; padding: 14px; border-radius: 12px; text-align: center; font-weight: 700; font-size: 0.85rem; color: #10b981; margin-bottom: 16px; transition: all 0.3s; }
        .alert-card.alert-active { background-color: #ef4444; color: #ffffff; animation: pulse 1s infinite alternate; }
        .info-umbral-card { border: 1px solid #334155; padding: 12px; border-radius: 12px; background-color: #0f172a; text-align: center; }
        .info-umbral-card p { font-size: 0.85rem; color: #94a3b8; font-weight: 600; }
        .info-umbral-card span { color: #3b82f6; font-weight: 700; }
        @keyframes pulse { from { opacity: 0.85; } to { opacity: 1; } }
    </style>
</head>
<body>

<div class="container">
    <div class="card-header">
        <h1>BIOFEEDBACK MUSCULAR EN TIEMPO REAL (WEB)</h1>
    </div>

    <div id="electrodos" class="status-badge">● ELECTRODOS: VERIFICANDO CONTACTO...</div>

    <div class="metrics-grid">
        <div class="metric-card">
            <label>VOLTAJE ENVOLVENTE</label>
            <div id="val-voltaje" class="value-v">0.000 V</div>
        </div>
        <div class="metric-card">
            <label>ENVOLVENTE (ADC)</label>
            <div id="val-envolvente" class="value-env">0</div>
        </div>
    </div>

    <div class="progress-card">
        <label>NIVEL DE ESFUERZO MUSCULAR</label>
        <div class="progress-bar-bg">
            <div id="bar-fill" class="progress-bar-fill"></div>
        </div>
    </div>

    <div id="card-alerta" class="alert-card">
        ESTADO: DENTRO DE LÍMITES SEGUROS
    </div>

    <div class="info-umbral-card">
        <p>Umbral de Fatiga Configurado: <span id="val-umbral">600</span> ADC</p>
    </div>
</div>

<script>
    async function actualizarDatos() {
        try {
            const response = await fetch('/api/emg/actual');
            const data = await response.json();

            document.getElementById('val-voltaje').innerText = data.voltaje.toFixed(3) + " V";
            document.getElementById('val-envolvente').innerText = data.envolvente;
            document.getElementById('val-umbral').innerText = data.umbral;

            const porcentaje = Math.min((data.envolvente / 2048) * 100, 100);
            const barFill = document.getElementById('bar-fill');
            barFill.style.width = porcentaje + "%";

            const lblElectrodos = document.getElementById('electrodos');
            if (data.electrodos_ok) {
                lblElectrodos.innerText = "● ELECTRODOS: CONECTADOS [OK]";
                lblElectrodos.style.color = "#10b981";
            } else {
                lblElectrodos.innerText = "● ELECTRODOS: SIN CONTACTO / DESCONECTADOS";
                lblElectrodos.style.color = "#ef4444";
            }

            const cardAlerta = document.getElementById('card-alerta');
            if (data.alerta_fatiga) {
                barFill.style.backgroundColor = "#ef4444";
                cardAlerta.innerText = "⚠️ ¡ALERTA DE FATIGA MUSCULAR DETECTADA!";
                cardAlerta.className = "alert-card alert-active";
            } else {
                barFill.style.backgroundColor = "#10b981";
                cardAlerta.innerText = "ESTADO: DENTRO DE LÍMITES SEGUROS";
                cardAlerta.className = "alert-card";
            }
        } catch (e) {}
    }

    setInterval(actualizarDatos, 50);
</script>
</body>
</html>
"""

# ======================================================
# 1. SERVIDOR FLASK (dashboard web, sin cambios de fondo)
# ======================================================
app = Flask(__name__)
CORS(app)

@app.route("/", methods=["GET"])
def pagina_principal():
    return render_template_string(HTML_DASHBOARD)

@app.route("/api/emg/actual", methods=["GET"])
def obtener_datos():
    with candado_datos:
        copia = dict(datos_actuales)
    with candado_umbral:
        copia["umbral"] = umbral_fatiga
    return jsonify(copia)

def iniciar_flask():
    import logging
    log = logging.getLogger("werkzeug")
    log.setLevel(logging.ERROR)
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)

# ======================================================
# 2. HILO DE LECTURA SERIAL
# ======================================================
def lectura_serial():
    global datos_actuales, conexion_serial_activa
    while True:
        try:
            ser = serial.Serial(PUERTO_SERIAL, BAUDRATE, timeout=1)
            with candado_serial_escritura:
                conexion_serial_activa = ser
            print(f"✅ Conectado al ESP32 en {PUERTO_SERIAL}")
            while True:
                if ser.in_waiting > 0:
                    linea = ser.readline().decode("utf-8", errors="ignore").strip()
                    partes = linea.split(",")
                    if len(partes) >= 4:
                        crudo = int(partes[0].strip())
                        envolvente = int(partes[1].strip())
                        voltaje = float(partes[2].strip())
                        estado = bool(int(partes[3].strip()))

                        with candado_umbral:
                            umbral_actual = umbral_fatiga

                        alerta = envolvente >= umbral_actual

                        with candado_datos:
                            datos_actuales = {
                                "emg_crudo": crudo,
                                "envolvente": envolvente,
                                "voltaje": voltaje,
                                "electrodos_ok": estado,
                                "alerta_fatiga": alerta
                            }

                        # --- Reenviar a LabVIEW/Java por TCP ---
                        mensaje_tcp = {
                            "t_ms": int(time.time() * 1000),   # su firmware no manda timestamp; se genera aquí
                            "adc_raw": crudo,
                            "voltage_mv": voltaje * 1000.0,     # su firmware manda Volts; LabVIEW espera mV
                            "envelope": envolvente,             # en cuentas ADC (0-2047), no en mV
                            "threshold": umbral_actual,
                            "alert": alerta,
                            "electrodos_ok": estado,
                        }
                        broadcast_tcp(mensaje_tcp)

                time.sleep(0.01)
        except Exception:
            with candado_serial_escritura:
                conexion_serial_activa = None
            with candado_datos:
                datos_actuales = {
                    "emg_crudo": 0,
                    "envolvente": 0,
                    "voltaje": 0.0,
                    "electrodos_ok": False,
                    "alerta_fatiga": False
                }
            time.sleep(1)

# ======================================================
# 3. SERVIDOR TCP PARA LABVIEW / JAVA
# ======================================================
def broadcast_tcp(mensaje: dict):
    """Manda una línea JSON a todos los clientes TCP conectados (LabVIEW, Java, etc.)."""
    data = (json.dumps(mensaje) + "\n").encode("utf-8")
    with candado_clientes:
        muertos = []
        for c in clientes_tcp:
            try:
                c.sendall(data)
            except OSError:
                muertos.append(c)
        for m in muertos:
            clientes_tcp.remove(m)

def enviar_comando_a_esp32(comando: str):
    """Manda un comando de una línea al ESP32 (ej. SET_THRESHOLD:800)."""
    with candado_serial_escritura:
        ser = conexion_serial_activa
    if ser is not None and ser.is_open:
        try:
            ser.write((comando + "\n").encode("utf-8"))
        except OSError:
            pass

def manejar_comando_cliente(conn: socket.socket, linea: str):
    global umbral_fatiga
    linea = linea.strip()

    if linea.startswith("SET_THRESHOLD:"):
        try:
            valor = float(linea.split(":", 1)[1])
        except ValueError:
            return
        with candado_umbral:
            umbral_fatiga = valor
        # Reenviar el mismo comando al ESP32, para que el buzzer/LED físico
        # también respete el nuevo umbral, no solo el software.
        enviar_comando_a_esp32(f"SET_THRESHOLD:{int(valor)}")
        print(f"[control] nuevo umbral de fatiga: {valor}")

    elif linea == "GET_THRESHOLD":
        with candado_umbral:
            valor = umbral_fatiga
        try:
            conn.sendall((json.dumps({"info": "threshold", "threshold": valor}) + "\n").encode("utf-8"))
        except OSError:
            pass

def manejar_cliente_tcp(conn: socket.socket, addr):
    print(f"[tcp] cliente conectado: {addr}")
    with candado_clientes:
        clientes_tcp.append(conn)

    buffer = ""
    try:
        while True:
            data = conn.recv(1024)
            if not data:
                break
            buffer += data.decode("utf-8", errors="ignore")
            while "\n" in buffer:
                linea, buffer = buffer.split("\n", 1)
                if linea.strip():
                    manejar_comando_cliente(conn, linea)
    except OSError:
        pass
    finally:
        with candado_clientes:
            if conn in clientes_tcp:
                clientes_tcp.remove(conn)
        conn.close()
        print(f"[tcp] cliente desconectado: {addr}")

def iniciar_servidor_tcp():
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_sock.bind((TCP_HOST, TCP_PORT))
    server_sock.listen(5)
    print(f"[tcp] servidor escuchando en {TCP_HOST}:{TCP_PORT} (para LabVIEW)")

    while True:
        conn, addr = server_sock.accept()
        threading.Thread(target=manejar_cliente_tcp, args=(conn, addr), daemon=True).start()

# ======================================================
# 4. INTERFAZ GRÁFICA PYTHON (TKINTER)
# ======================================================
class InterfazBiomedica:
    def __init__(self, root):
        self.root = root
        self.root.title("SISTEMA DE MONITOREO EMG & BIOFEEDBACK v2.0")
        self.root.geometry("520x490")
        self.root.configure(bg="#0f172a")
        self.root.resizable(False, False)

        self.BG_MAIN = "#0f172a"
        self.BG_CARD = "#1e293b"
        self.BG_CARD_INNER = "#334155"
        self.TEXT_MAIN = "#f8fafc"
        self.TEXT_MUTED = "#94a3b8"
        self.COLOR_GREEN = "#10b981"
        self.COLOR_RED = "#ef4444"
        self.COLOR_BLUE = "#3b82f6"

        self.style = ttk.Style()
        self.style.theme_use("clam")
        self.style.configure("Verde.Horizontal.TProgressbar", background=self.COLOR_GREEN, troughcolor=self.BG_CARD_INNER, bordercolor=self.BG_CARD_INNER, thickness=22)
        self.style.configure("Roja.Horizontal.TProgressbar", background=self.COLOR_RED, troughcolor=self.BG_CARD_INNER, bordercolor=self.BG_CARD_INNER, thickness=22)

        # Encabezado
        frame_header = tk.Frame(root, bg=self.BG_CARD, height=60)
        frame_header.pack(fill="x", padx=15, pady=(15, 10))
        lbl_titulo = tk.Label(frame_header, text="BIOFEEDBACK MUSCULAR EN TIEMPO REAL (PYTHON)", font=("Segoe UI", 11, "bold"), bg=self.BG_CARD, fg=self.TEXT_MAIN)
        lbl_titulo.pack(pady=12)

        # Estado Electrodos
        self.lbl_electrodos = tk.Label(root, text="● ELECTRODOS: VERIFICANDO CONTACTO...", font=("Segoe UI", 9, "bold"), bg=self.BG_MAIN, fg=self.TEXT_MUTED)
        self.lbl_electrodos.pack(pady=(2, 8))

        # Tarjetas de Métrica
        frame_cards = tk.Frame(root, bg=self.BG_MAIN)
        frame_cards.pack(fill="x", padx=15, pady=5)

        card_v = tk.Frame(frame_cards, bg=self.BG_CARD, padx=15, pady=10)
        card_v.pack(side="left", expand=True, fill="both", padx=(0, 5))
        tk.Label(card_v, text="VOLTAJE ENVOLVENTE", font=("Segoe UI", 8, "bold"), bg=self.BG_CARD, fg=self.TEXT_MUTED).pack()
        self.lbl_v_num = tk.Label(card_v, text="0.000 V", font=("Segoe UI", 18, "bold"), bg=self.BG_CARD, fg=self.COLOR_BLUE)
        self.lbl_v_num.pack()

        card_env = tk.Frame(frame_cards, bg=self.BG_CARD, padx=15, pady=10)
        card_env.pack(side="right", expand=True, fill="both", padx=(5, 0))
        tk.Label(card_env, text="ENVOLVENTE (ADC)", font=("Segoe UI", 8, "bold"), bg=self.BG_CARD, fg=self.TEXT_MUTED).pack()
        self.lbl_env_num = tk.Label(card_env, text="0", font=("Segoe UI", 18, "bold"), bg=self.BG_CARD, fg=self.TEXT_MAIN)
        self.lbl_env_num.pack()

        # Barra de Esfuerzo
        frame_barra = tk.Frame(root, bg=self.BG_CARD, padx=15, pady=12)
        frame_barra.pack(fill="x", padx=15, pady=10)
        tk.Label(frame_barra, text="NIVEL DE ESFUERZO MUSCULAR", font=("Segoe UI", 8, "bold"), bg=self.BG_CARD, fg=self.TEXT_MUTED).pack(anchor="w", pady=(0, 5))
        self.barra_esfuerzo = ttk.Progressbar(frame_barra, length=460, maximum=2048, mode="determinate", style="Verde.Horizontal.TProgressbar")
        self.barra_esfuerzo.pack(fill="x")

        # Alerta
        self.frame_alerta = tk.Frame(root, bg=self.BG_CARD_INNER, height=50)
        self.frame_alerta.pack(fill="x", padx=15, pady=5)
        self.frame_alerta.pack_propagate(False)
        self.lbl_alerta = tk.Label(self.frame_alerta, text="ESTADO: DENTRO DE LÍMITES SEGUROS", font=("Segoe UI", 10, "bold"), bg=self.BG_CARD_INNER, fg=self.COLOR_GREEN)
        self.lbl_alerta.pack(expand=True)

        # Información del Umbral (ahora sí refleja cambios en vivo, ej. desde LabVIEW)
        frame_info_umbral = tk.Frame(root, bg=self.BG_MAIN, pady=8)
        frame_info_umbral.pack(fill="x", padx=15, pady=(5, 10))
        self.lbl_info = tk.Label(frame_info_umbral, text=f"Umbral de Fatiga Configurado: {UMBRAL_FATIGA_DEFAULT} ADC", font=("Segoe UI", 9, "bold"), bg=self.BG_MAIN, fg=self.COLOR_BLUE)
        self.lbl_info.pack()

        self.actualizar_gui()

    def actualizar_gui(self):
        with candado_datos:
            voltaje = datos_actuales["voltaje"]
            envolvente = datos_actuales["envolvente"]
            electrodos = datos_actuales["electrodos_ok"]
            alerta = datos_actuales["alerta_fatiga"]

        with candado_umbral:
            umbral_mostrar = umbral_fatiga

        self.lbl_v_num.config(text=f"{voltaje:.3f} V")
        self.lbl_env_num.config(text=f"{envolvente}")
        self.lbl_info.config(text=f"Umbral de Fatiga Configurado: {umbral_mostrar:.0f} ADC")
        self.barra_esfuerzo["value"] = envolvente

        if electrodos:
            self.lbl_electrodos.config(text="● ELECTRODOS: CONECTADOS [OK]", fg=self.COLOR_GREEN)
        else:
            self.lbl_electrodos.config(text="● ELECTRODOS: SIN CONTACTO / DESCONECTADOS", fg=self.COLOR_RED)

        if alerta:
            self.barra_esfuerzo.config(style="Roja.Horizontal.TProgressbar")
            self.frame_alerta.config(bg=self.COLOR_RED)
            self.lbl_alerta.config(text="⚠️ ¡ALERTA DE FATIGA MUSCULAR DETECTADA!", bg=self.COLOR_RED, fg="white")
        else:
            self.barra_esfuerzo.config(style="Verde.Horizontal.TProgressbar")
            self.frame_alerta.config(bg=self.BG_CARD_INNER)
            self.lbl_alerta.config(text="ESTADO: DENTRO DE LÍMITES SEGUROS", bg=self.BG_CARD_INNER, fg=self.COLOR_GREEN)

        self.root.after(30, self.actualizar_gui)

# ======================================================
# EJECUCIÓN DEL SISTEMA
# ======================================================
if __name__ == "__main__":
    threading.Thread(target=lectura_serial, daemon=True).start()
    threading.Thread(target=iniciar_flask, daemon=True).start()
    threading.Thread(target=iniciar_servidor_tcp, daemon=True).start()

    print("🚀 Servidor Web Dashboard corriendo en http://127.0.0.1:5000")
    print("🔌 Servidor TCP para LabVIEW corriendo en el puerto 5050")

    root = tk.Tk()
    app = InterfazBiomedica(root)
    root.mainloop()
