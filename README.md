# Sistema Virtual de Rehabilitación Neuromuscular (Biofeedback sEMG)

Sistema de biofeedback que mide la actividad eléctrica del músculo (sEMG) en tiempo real y avisa al paciente, con una alerta visual y sonora, cuando la contracción supera un umbral de fatiga. Así se evita el sobreesfuerzo durante la rehabilitación.

Proyecto final de **Instrumentación Virtual**, Instituto Tecnológico de Tijuana (verano 2026). Docente: Fortunato Ramírez Arzate.

![Póster del proyecto](docs/poster.jpg)

## Arquitectura

```
Electrodos → AD8232 → ESP32 (ADC + buzzer/LED) ──USB serial──► Servidor Python
                              ▲                                  │
                              └──────── SET_THRESHOLD ───────────┤
                                                                 ├─► TCP :5050 (JSON) ─► Panel LabVIEW
                                                                 ├─► TCP :5050 (JSON) ─► Interfaz Java
                                                                 ├─► Flask :5000 ──────► Dashboard web (celular)
                                                                 └─► Ventana Tkinter
```

El umbral de fatiga se puede cambiar **en vivo** desde LabVIEW o desde Java. El servidor actualiza su propio umbral y reenvía el comando al ESP32, así que el buzzer y el LED físicos responden al nuevo valor sin reprogramar nada.

## El sistema

| Circuito | Colocación de electrodos |
|---|---|
| ![Circuito](hardware/fotos/circuito_esp32_ad8232.jpg) | ![Electrodos](hardware/fotos/colocacion_electrodos.jpg) |

*ESP32 con el módulo AD8232, el buzzer y el LED de alerta. Los electrodos van en el brazo.*

## Componentes

### 1. Firmware del ESP32
📄 [`firmware/emg_esp32/emg_esp32.ino`](firmware/emg_esp32/emg_esp32.ino)

| Paso | Qué hace |
|---|---|
| Lectura | ADC de 12 bits en el pin 34 (salida del AD8232), una muestra cada 20 ms |
| Rectificación | Valor absoluto de la desviación respecto al centro (2048) |
| Zona muerta | Descarta desviaciones menores a 150 cuentas (ruido en reposo) |
| Envolvente | Promedio móvil de 25 muestras |
| Alerta física | Si la envolvente supera el umbral, enciende el buzzer (pin 26) y el LED (pin 25) por al menos 1.5 s |
| Comandos | Escucha `SET_THRESHOLD:<valor>` por serial para cambiar el umbral en vivo |
| Trama | `crudo,envolvente,voltaje,estado` a 115200 baudios |

### 2. Servidor de procesamiento (Python)
📄 [`servidor_python/rehab_server.py`](servidor_python/rehab_server.py)

Corre cuatro tareas en paralelo con hilos:
- **Lectura serial** del ESP32, con reconexión automática si se desconecta.
- **Servidor TCP (puerto 5050)** que manda cada muestra como una línea JSON a todos los clientes conectados (LabVIEW, Java) y recibe los comandos `SET_THRESHOLD` y `GET_THRESHOLD`.
- **Dashboard web con Flask (puerto 5000)**, que se puede abrir desde el celular en la misma red.
- **Ventana Tkinter** con el nivel de esfuerzo y el estado de la alerta.

Los datos compartidos entre hilos se protegen con `threading.Lock`.

Ejemplo de mensaje JSON:
```json
{"t_ms": 1753165200000, "adc_raw": 2210, "voltage_mv": 443.0, "envelope": 275, "threshold": 600, "alert": false, "electrodos_ok": true}
```

### 3. Panel HMI (LabVIEW)
📄 [`labview/control_neuromuscular.vi`](labview/control_neuromuscular.vi)

Se conecta como cliente TCP al servidor, convierte cada línea JSON en un cluster con `Unflatten From JSON` y muestra:
- Gráfica de esfuerzo muscular en tiempo real.
- Voltaje EMG y umbral de fatiga actual.
- LED de alerta de fatiga.
- Perilla para ajustar el umbral, que manda `SET_THRESHOLD` al servidor.

![Panel LabVIEW](docs/resultados/panel_labview_contracciones.png)

### 4. Interfaz de control clínico (Java)
📄 [`interfaz_java/ControlClinicoEMG.java`](interfaz_java/ControlClinicoEMG.java)

Interfaz en Java Swing para el terapeuta. Se conecta al mismo servidor TCP, muestra el voltaje EMG, el umbral actual y el estado (Normal / FATIGA), y permite escribir un nuevo umbral. No usa librerías externas: los campos del JSON se leen con expresiones regulares.

## Resultados

![Sistema funcionando](docs/resultados/sistema_funcionando.jpg)

*El panel de LabVIEW en la laptop y el dashboard web en el celular, recibiendo la señal al mismo tiempo.*

## Cómo correrlo

1. **ESP32:** abre `firmware/emg_esp32/emg_esp32.ino` en el Arduino IDE y súbelo a la placa.
2. **Servidor:**
   ```bash
   cd servidor_python
   pip install -r requirements.txt
   python rehab_server.py
   ```
   Antes de correrlo, cambia `PUERTO_SERIAL` al puerto COM de tu ESP32.
3. **LabVIEW:** abre `labview/control_neuromuscular.vi` y córrelo.
4. **Java:**
   ```bash
   cd interfaz_java
   javac ControlClinicoEMG.java
   java ControlClinicoEMG
   ```
5. **Dashboard web:** abre `http://localhost:5000`, o la IP de la computadora desde el celular.

## Equipo

| Integrante | Responsabilidad |
|---|---|
| Kenia Celeste Acosta Berrelleza | Circuito y firmware base del ESP32; servidor base en Python con el dashboard Flask y la ventana Tkinter |
| Eduardo Del Toro Nuñez | Servidor TCP para LabVIEW y Java, panel HMI en LabVIEW, interfaz Java, y el ajuste de umbral en vivo de punta a punta (incluida la escucha de comandos en el firmware) |
