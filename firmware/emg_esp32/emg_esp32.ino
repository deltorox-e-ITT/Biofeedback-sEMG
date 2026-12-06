// ======================================================
// ESP32 - EMG CON OFFSET FIJO DE 12 BITS (2048)
// + Escucha de comandos por Serial para ajustar el umbral en vivo
// ======================================================
const int PIN_EMG        = 34; // Entrada Analógica (AD8232 OUTPUT)
const int PIN_BUZZER     = 26; 
const int PIN_LED_ALERTA = 25; 
const int NUM_MUESTRAS = 25;
int historial[NUM_MUESTRAS];
int indiceHistorial = 0;
long sumaHistorial  = 0;
// En sistemas de 12 bits (0 a 4095), el punto medio teórico de reposo es 2048
const int offsetCentro = 2048; 
const int ZONA_MUERTA_RUIDO = 150; // Descarta pequeñas oscilaciones de reposo
int umbralFatiga = 600;   // valor inicial; ahora se puede cambiar en vivo con SET_THRESHOLD:<valor>
bool alertaActiva = false;
unsigned long tiempoInicioAlerta = 0;

// --- Buffer para leer comandos entrantes por Serial ---
String bufferSerial = "";

void setup() {
  Serial.begin(115200);
  pinMode(PIN_BUZZER, OUTPUT);
  pinMode(PIN_LED_ALERTA, OUTPUT);
  digitalWrite(PIN_BUZZER, LOW);
  digitalWrite(PIN_LED_ALERTA, LOW);
  // Inicializar historial del filtro
  for (int i = 0; i < NUM_MUESTRAS; i++) historial[i] = 0;
}

void procesarComandoSerial(String comando) {
  comando.trim();
  if (comando.startsWith("SET_THRESHOLD:")) {
    String valorStr = comando.substring(String("SET_THRESHOLD:").length());
    int nuevoUmbral = valorStr.toInt();
    if (nuevoUmbral > 0) {
      umbralFatiga = nuevoUmbral;
    }
  }
  // GET_THRESHOLD y otros comandos se pueden agregar aquí después si se necesitan
}

void leerComandosSerial() {
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\n') {
      procesarComandoSerial(bufferSerial);
      bufferSerial = "";
    } else if (c != '\r') {
      bufferSerial += c;
    }
  }
}

void loop() {
  // 0. Revisar si llegó algún comando nuevo (ej. SET_THRESHOLD desde Python/LabVIEW)
  leerComandosSerial();

  // 1. Lectura del valor analógico del musculo
  int lecturaCruda = analogRead(PIN_EMG);
  // 2. Rectificación tomando como referencia el centro (2048)
  int desviacion = abs(lecturaCruda - offsetCentro);
  // Filtro de ruido
  if (desviacion < ZONA_MUERTA_RUIDO) {
    desviacion = 0;
  } else {
    desviacion = desviacion - ZONA_MUERTA_RUIDO;
  }
  // 3. Filtro Promedio Móvil (Envolvente)
  sumaHistorial = sumaHistorial - historial[indiceHistorial];
  historial[indiceHistorial] = desviacion;
  sumaHistorial = sumaHistorial + historial[indiceHistorial];
  indiceHistorial = (indiceHistorial + 1) % NUM_MUESTRAS;
  int senalEnvolvente = sumaHistorial / NUM_MUESTRAS;
  float voltajeEnvolvente = (senalEnvolvente * 3.3) / 2048.0;
  // Lógica de Alerta (ahora usa el umbralFatiga, que puede llegar actualizado por Serial)
  if (senalEnvolvente >= umbralFatiga && !alertaActiva) {
    alertaActiva = true;
    tiempoInicioAlerta = millis();
    digitalWrite(PIN_BUZZER, HIGH);
    digitalWrite(PIN_LED_ALERTA, HIGH);
  }
  if (alertaActiva && (millis() - tiempoInicioAlerta >= 1500)) {
    if (senalEnvolvente < umbralFatiga) {
      alertaActiva = false;
      digitalWrite(PIN_BUZZER, LOW);
      digitalWrite(PIN_LED_ALERTA, LOW);
    }
  }
  // TRAMA COMPATIBLE CON PYTHON: Crudo, Envolvente, Voltaje, Estado
  Serial.print(lecturaCruda);
  Serial.print(",");
  Serial.print(senalEnvolvente);
  Serial.print(",");
  Serial.print(voltajeEnvolvente, 3);
  Serial.print(",");
  Serial.println(1); // 1 = Conectado OK
  delay(20);
}
