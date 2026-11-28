/*
 * CARRITO POR GESTOS — firmware del ESP32
 * ----------------------------------------
 * Recibe comandos por WiFi (UDP, puerto 4210) desde la laptop y mueve
 * los motores con un puente H L298N. Si no llegan comandos durante
 * TIMEOUT_MS, frena (failsafe).
 *
 * Protocolo (texto, un comando por paquete):
 *   "HOLA"          -> responde "CARRITO <ip>"   (descubrimiento)
 *   "<DIR> <vel>"   -> DIR en {X,N,S,E,W,NE,NW,SE,SW}, vel 0..255
 *                      ej: "N 200", "SW 150", "X 0"
 *   "P <angulo>"    -> servo 1 (0..180)   [opcional]
 *   "Q <angulo>"    -> servo 2 (0..180)   [opcional]
 *
 * Requiere: placa "ESP32 Dev Module", core de Espressif 3.x.
 * Antes de compilar: copiar secrets.example.h -> secrets.h
 */

#include <WiFi.h>
#include <WiFiUdp.h>
#include <ESPmDNS.h>
#include "secrets.h"

// ---------------- Pines ----------------
const int PIN_ENA = 25;  // PWM lado izquierdo
const int PIN_IN1 = 26;
const int PIN_IN2 = 27;
const int PIN_ENB = 32;  // PWM lado derecho
const int PIN_IN3 = 33;
const int PIN_IN4 = 13;
const int PIN_SERVO1 = 18;
const int PIN_SERVO2 = 19;
const int PIN_LED = 2;   // LED azul integrado en la mayoría de DevKits

const bool INVERTIR_IZQ = false;
const bool INVERTIR_DER = false;

// ---------------- Parámetros ----------------
const uint16_t PUERTO_UDP = 4210;
const uint32_t TIMEOUT_MS = 500;   // failsafe
const float FACTOR_CURVA = 0.6f;   // rueda interior en diagonales
const int PWM_MIN_MOVIL = 140;     // por debajo de esto el motor no arranca (se traba)
const int PASO_RAMPA = 30;         // cuanto sube/baja el PWM en cada paso
const uint32_t PERIODO_RAMPA_MS = 10;
const uint32_t PAUSA_INVERSION_MS = 80;  // pausa en 0 antes de invertir un motor
const int MOTOR_PWM_FREQ = 1000;
const int MOTOR_PWM_BITS = 8;      // 0..255
const int SERVO_PWM_FREQ = 50;     // 20 ms
const int SERVO_PWM_BITS = 16;     // 0..65535

WiFiUDP udp;
char buf[64];
uint32_t ultimoComando = 0;
bool enMovimiento = false;

// ---------------- Motores ----------------
void motorLado(int pinEN, int pinA, int pinB, int vel, bool invertir) {
  if (invertir) vel = -vel;
  vel = constrain(vel, -255, 255);
  digitalWrite(pinA, vel > 0 ? HIGH : LOW);
  digitalWrite(pinB, vel < 0 ? HIGH : LOW);
  ledcWrite(pinEN, abs(vel));
}

// Objetivo y valor actual de cada lado (0 = izquierdo, 1 = derecho).
// mover() solo fija el objetivo; actualizarRampa() lo alcanza de forma gradual
// para evitar picos de corriente que hunden el voltaje de la bateria.
int objetivo[2] = {0, 0};
int actual[2] = {0, 0};
uint32_t pausaHasta[2] = {0, 0};
uint32_t ultimaRampa = 0;

// Mantiene un PWM minimo si la rueda debe moverse
int piso(int v) {
  if (v == 0) return 0;
  int s = v > 0 ? 1 : -1;
  return s * max(abs(v), PWM_MIN_MOVIL);
}

void escribirMotores() {
  motorLado(PIN_ENA, PIN_IN1, PIN_IN2, actual[0], INVERTIR_IZQ);
  motorLado(PIN_ENB, PIN_IN3, PIN_IN4, actual[1], INVERTIR_DER);
}

void actualizarRampa() {
  uint32_t ahora = millis();
  if (ahora - ultimaRampa < PERIODO_RAMPA_MS) return;
  ultimaRampa = ahora;

  for (int i = 0; i < 2; i++) {
    int t = objetivo[i];
    int a = actual[i];
    if (t == 0) {                       // frenar siempre es inmediato
      a = 0;
    } else if (a != 0 && (a > 0) != (t > 0)) {
      a = 0;                            // inversion: pasar por 0 y esperar
      pausaHasta[i] = ahora + PAUSA_INVERSION_MS;
    } else if ((int32_t)(ahora - pausaHasta[i]) < 0) {
      a = 0;                            // en pausa
    } else {
      if (a < t)      a = min(a + PASO_RAMPA, t);
      else if (a > t) a = max(a - PASO_RAMPA, t);
      // salto inicial: no perder tiempo en valores donde el motor no gira
      if (t > 0 && a < PWM_MIN_MOVIL && a < t) a = min(PWM_MIN_MOVIL, t);
      if (t < 0 && a > -PWM_MIN_MOVIL && a > t) a = max(-PWM_MIN_MOVIL, t);
    }
    actual[i] = a;
  }
  escribirMotores();
}

void mover(int izq, int der) {
  objetivo[0] = piso(constrain(izq, -255, 255));
  objetivo[1] = piso(constrain(der, -255, 255));
  enMovimiento = (izq != 0 || der != 0);
  if (!enMovimiento) {                  // parada inmediata, sin esperar la rampa
    actual[0] = actual[1] = 0;
    escribirMotores();
  }
}

void aplicarDireccion(const char* dir, int v) {
  int c = (int)(v * FACTOR_CURVA);
  if      (!strcmp(dir, "N"))  mover( v,  v);
  else if (!strcmp(dir, "S"))  mover(-v, -v);
  else if (!strcmp(dir, "E"))  mover( v, -v);
  else if (!strcmp(dir, "W"))  mover(-v,  v);
  else if (!strcmp(dir, "NE")) mover( v,  c);
  else if (!strcmp(dir, "NW")) mover( c,  v);
  else if (!strcmp(dir, "SE")) mover(-v, -c);
  else if (!strcmp(dir, "SW")) mover(-c, -v);
  else                         mover( 0,  0);  // "X" o desconocido
}

// ---------------- Servos (PWM 50 Hz) ----------------
void servoAngulo(int pin, int angulo) {
  angulo = constrain(angulo, 0, 180);
  uint32_t us = map(angulo, 0, 180, 500, 2500);       // ancho de pulso
  uint32_t duty = (us * 65535UL) / 20000UL;            // 20 ms de periodo
  ledcWrite(pin, duty);
}

// ---------------- WiFi ----------------
void conectarWiFi() {
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);  // menos latencia
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  Serial.printf("Conectando a %s", WIFI_SSID);
  while (WiFi.status() != WL_CONNECTED) {
    digitalWrite(PIN_LED, !digitalRead(PIN_LED));
    delay(250);
    Serial.print(".");
  }
  digitalWrite(PIN_LED, HIGH);
  Serial.printf("\nConectado. IP: %s\n", WiFi.localIP().toString().c_str());
  if (MDNS.begin("carrito")) Serial.println("mDNS: carrito.local");
}

void procesarPaquete(int len) {
  int n = udp.read(buf, sizeof(buf) - 1);
  if (n <= 0) return;
  buf[n] = '\0';

  // Quitar saltos de línea finales
  while (n > 0 && (buf[n - 1] == '\n' || buf[n - 1] == '\r')) buf[--n] = '\0';

  if (!strcmp(buf, "HOLA")) {
    udp.beginPacket(udp.remoteIP(), udp.remotePort());
    udp.printf("CARRITO %s", WiFi.localIP().toString().c_str());
    udp.endPacket();
    return;
  }

  char cmd[4] = {0};
  int valor = 0;
  if (sscanf(buf, "%3s %d", cmd, &valor) < 1) return;

  if (!strcmp(cmd, "P")) { servoAngulo(PIN_SERVO1, valor); return; }
  if (!strcmp(cmd, "Q")) { servoAngulo(PIN_SERVO2, valor); return; }

  aplicarDireccion(cmd, constrain(valor, 0, 255));
  ultimoComando = millis();
}

// ---------------- Setup / loop ----------------
void setup() {
  Serial.begin(115200);
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_IN1, OUTPUT);
  pinMode(PIN_IN2, OUTPUT);
  pinMode(PIN_IN3, OUTPUT);
  pinMode(PIN_IN4, OUTPUT);
  ledcAttach(PIN_ENA, MOTOR_PWM_FREQ, MOTOR_PWM_BITS);
  ledcAttach(PIN_ENB, MOTOR_PWM_FREQ, MOTOR_PWM_BITS);
  ledcAttach(PIN_SERVO1, SERVO_PWM_FREQ, SERVO_PWM_BITS);
  ledcAttach(PIN_SERVO2, SERVO_PWM_FREQ, SERVO_PWM_BITS);
  mover(0, 0);
  servoAngulo(PIN_SERVO1, 90);
  servoAngulo(PIN_SERVO2, 90);

  conectarWiFi();
  udp.begin(PUERTO_UDP);
  Serial.printf("Escuchando UDP en puerto %u\n", PUERTO_UDP);
}

void loop() {
  int len = udp.parsePacket();
  if (len > 0) procesarPaquete(len);
  actualizarRampa();

  // Failsafe: sin comandos recientes -> frenar
  if (enMovimiento && millis() - ultimoComando > TIMEOUT_MS) {
    mover(0, 0);
    Serial.println("Failsafe: sin comandos, frenando");
  }

  // Reconexión si se cae el WiFi
  if (WiFi.status() != WL_CONNECTED) {
    mover(0, 0);
    Serial.println("WiFi perdido, reconectando...");
    conectarWiFi();
  }
}
