/*
 * FASE 1 — Prueba de motores SIN WiFi
 * ------------------------------------
 * Abre el Monitor Serie (115200 baudios, "Nueva línea") y escribe:
 *   w = adelante   s = atrás   a = girar izq.   d = girar der.
 *   q = curva izq. e = curva der.   x = alto
 *   + / - = subir / bajar velocidad
 *
 * Requiere: placa "ESP32 Dev Module", core de Espressif 3.x
 * (usa la API nueva ledcAttach / ledcWrite).
 */

// ---- Pines L298N (mismos que en carrito.ino) ----
const int PIN_ENA = 25;  // PWM lado izquierdo
const int PIN_IN1 = 26;
const int PIN_IN2 = 27;
const int PIN_ENB = 32;  // PWM lado derecho
const int PIN_IN3 = 33;
const int PIN_IN4 = 13;

// Si un lado gira al revés, cambia su valor a true (o invierte los cables).
const bool INVERTIR_IZQ = false;
const bool INVERTIR_DER = false;

const int PWM_FREQ = 1000;  // Hz
const int PWM_BITS = 8;     // 0..255

int velocidad = 180;

// vel en rango -255..255 (negativo = reversa)
void motorLado(int pinEN, int pinA, int pinB, int vel, bool invertir) {
  if (invertir) vel = -vel;
  vel = constrain(vel, -255, 255);
  if (vel > 0) {
    digitalWrite(pinA, HIGH);
    digitalWrite(pinB, LOW);
  } else if (vel < 0) {
    digitalWrite(pinA, LOW);
    digitalWrite(pinB, HIGH);
  } else {
    // Freno: ambas entradas iguales
    digitalWrite(pinA, LOW);
    digitalWrite(pinB, LOW);
  }
  ledcWrite(pinEN, abs(vel));
}

void mover(int izq, int der) {
  motorLado(PIN_ENA, PIN_IN1, PIN_IN2, izq, INVERTIR_IZQ);
  motorLado(PIN_ENB, PIN_IN3, PIN_IN4, der, INVERTIR_DER);
  Serial.printf("izq=%4d  der=%4d\n", izq, der);
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_IN1, OUTPUT);
  pinMode(PIN_IN2, OUTPUT);
  pinMode(PIN_IN3, OUTPUT);
  pinMode(PIN_IN4, OUTPUT);
  ledcAttach(PIN_ENA, PWM_FREQ, PWM_BITS);
  ledcAttach(PIN_ENB, PWM_FREQ, PWM_BITS);
  mover(0, 0);
  Serial.println("Prueba de motores lista. Teclas: w a s d q e x + -");
}

void loop() {
  if (!Serial.available()) return;
  char c = Serial.read();
  int v = velocidad;
  switch (c) {
    case 'w': mover(v, v); break;
    case 's': mover(-v, -v); break;
    case 'a': mover(-v, v); break;
    case 'd': mover(v, -v); break;
    case 'q': mover(v * 4 / 10, v); break;
    case 'e': mover(v, v * 4 / 10); break;
    case 'x': mover(0, 0); break;
    case '+': velocidad = min(255, velocidad + 25); Serial.printf("vel=%d\n", velocidad); break;
    case '-': velocidad = max(0, velocidad - 25);   Serial.printf("vel=%d\n", velocidad); break;
    default: break;  // ignora \n, \r, etc.
  }
}
