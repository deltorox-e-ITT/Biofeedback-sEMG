# ECG con AD624 y Arduino

Sistema de adquisición de electrocardiograma (ECG) construido desde cero: amplificador de instrumentación **AD624AD**, etapa de filtrado analógico, digitalización con **Arduino Nano** y visualización en tiempo real en **LabVIEW**.

Lo usé como demostración final del taller de divulgación **"De la sal a tu corazón"** (Divulgadores Universitarios UABC 2026, Tijuana).

> 🚧 **En construcción:** faltan fotos, código y resultados.

## Arquitectura

```
Electrodos (LA, RA, RL) → Protección → AD624 (G = 1000) → 2 filtros RC pasa bajas → Acoplamiento AC → Arduino Nano (ADC, 500 Hz) → USB → LabVIEW (filtrado digital)
```

## El sistema armado

| Circuito en protoboard | Sistema completo |
|---|---|
| ![Circuito](hardware/fotos/circuito_protoboard.jpg) | ![Sistema](hardware/fotos/sistema_completo.jpg) |

*AD624 con su etapa de filtrado y el Arduino Nano en la misma protoboard, alimentados con baterías y conectados por USB a la laptop.*

## Hardware

El circuito original se conectaba a una tarjeta de adquisición NI USB-6211 del laboratorio. Para la demostración en UABC lo adapté para usar un Arduino Nano y alimentarlo con baterías, y así poder llevarlo a cualquier lugar sin depender del equipo del laboratorio.

### Circuito

![Circuito de la demo](hardware/esquematicos/circuito_demo_ad624.png)

*Esquemático del amplificador proporcionado por el Prof. Gilberto Vázquez Alcaraz en la materia Procesamiento de Señales Digitales (Instituto Tecnológico de Tijuana), pensado originalmente para conectarse a una tarjeta NI USB-6211. Yo lo armé, lo probé y lo adapté para usar un Arduino Nano como tarjeta de adquisición.*

| Etapa | Componentes | Función |
|---|---|---|
| Protección de entrada | 47 kΩ en serie + diodos a tierra | Limitan la corriente y protegen al AD624 y a la persona |
| Electrodo de referencia | 1 MΩ a tierra | Referencia del cuerpo al circuito |
| Amplificador | AD624AD, G = 1000 (pines 3-11-13 y 12-16 unidos), offset ajustable con potenciómetro de 10 kΩ | Amplifica la diferencia entre electrodos y rechaza el ruido común |
| Pasa bajas 1 | 4.7 kΩ / 1 µF → f<sub>c</sub> ≈ 34 Hz | Quita ruido de alta frecuencia |
| Pasa bajas 2 | 47 kΩ / 0.1 µF → f<sub>c</sub> ≈ 34 Hz | Segunda etapa; el valor alto de R evita cargar la primera |
| Acoplamiento AC | 1 µF + divisor de 2 × 1 MΩ → f<sub>c</sub> ≈ 0.3 Hz | Quita el DC y centra la señal en 2.5 V para el ADC |
| Alimentación | ±9 V con dos baterías, desacoplo de 0.1 µF | Fuente aislada de la red eléctrica |

## Firmware

📄 [`firmware/ecg_nano/ecg_nano.ino`](firmware/ecg_nano/ecg_nano.ino)

El Arduino Nano funciona como tarjeta de adquisición y hace solo lo que haría una DAQ: muestrear y mandar los datos. **Todo el filtrado digital se hace en LabVIEW.**

| Parámetro | Valor |
|---|---|
| Frecuencia de muestreo | 500 Hz (temporizada con `micros()`, sin `delay()`) |
| Resolución | ADC de 10 bits, ~4.9 mV por cuenta |
| Salida serial | 115200 baudios, una muestra por línea en volts (`0.153`) |
| Calibración | Al arrancar promedia 1 s de señal para medir el offset (~2.5 V) y lo resta |

### Acondicionamiento para el ADC

El ADC del Nano solo lee de 0 a 5 V y la señal del circuito está centrada en 0 V, así que se centra en 2.5 V con un divisor de alta impedancia:

```
"out" (después del capacitor de 1 µF) ──┬──── 10 kΩ ──── A0
                                        │
                             5V ── 1 MΩ ──┤
                                        │
                            GND ── 1 MΩ ──┘
```

- Los resistores de **1 MΩ** centran la señal en 2.5 V y, junto con el capacitor de 1 µF, forman un pasa altas de ~0.3 Hz que no deforma el ECG.
- Se usaron valores altos a propósito: resistores de 10–100 kΩ cargaban el filtro anterior y reducían la señal a la mitad o menos.
- El resistor de **10 kΩ** en serie protege la entrada A0.

Con una ganancia de 1000, un ECG de ~1 mV llega como ~1 V al Arduino.

## Visualización en LabVIEW

📄 [`labview/ecg_visualizador.vi`](labview/ecg_visualizador.vi)

El VI parte de la práctica 1 de la materia Procesamiento de Señales Digitales, adaptada para leer del Arduino por serial en lugar de la NI USB-6211. Recibe por serial los datos del Arduino Nano, arma la forma de onda y la muestra antes y después de filtrarla.

| Panel frontal | Diagrama de bloques |
|---|---|
| ![Panel frontal](labview/panel_frontal.png) | ![Diagrama de bloques](labview/diagrama_de_bloques.png) |

**Cómo funciona:**
1. **Configuración del puerto:** `VISA Configure Serial Port` abre el puerto del Nano con el baudrate elegido en el panel.
2. **Lectura en bloque:** dentro del ciclo principal, un ciclo `For` lee *N* muestras con `VISA Read` y convierte cada línea de texto a número.
3. **Forma de onda:** con `Build Waveform` se le asigna un `dt` de 0.002 s (500 muestras/s), así que el eje de tiempo queda en segundos reales.
4. **Visualización:** la señal se grafica cruda en **Señal Digitalizada** y, después de pasar por el Express VI `Filter`, en **Señal Filtrada**.
5. **Paro:** el botón **STOP** termina el ciclo `While`.

## Resultados

**Señal en tiempo real (LabVIEW):**

![ECG en tiempo real en LabVIEW](docs/resultados/ecg_labview_tiempo_real.gif)

**Arduino IDE – Serial Plotter:** se observan los picos R de cada latido, con la línea base estable entre latidos.

![ECG en Serial Plotter](docs/resultados/ecg_serial_plotter.png)

**LabVIEW:** señal digitalizada en tiempo real, con varios latidos consecutivos en pantalla.

![ECG en LabVIEW](docs/resultados/ecg_labview.png)

*Las capturas son fotos de la pantalla tomadas durante las pruebas.*

## Seguridad
El circuito se conecta a personas, así que:
- Se alimenta solo con baterías (±9 V), sin conexión a la red eléctrica.
- La laptop se usa desconectada del cargador mientras hay electrodos puestos.
- Las entradas tienen resistencias en serie de 47 kΩ y diodos de protección.

---

**Autor:** Eduardo Del Toro Nuñez — Ingeniería Biomédica, Instituto Tecnológico de Tijuana (TecNM)
