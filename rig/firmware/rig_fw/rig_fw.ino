// SPDX-FileCopyrightText: 2026 Mirae Research
// SPDX-License-Identifier: Apache-2.0
//
// rubbercup force rig firmware: RP2040 (Raspberry Pi Pico) + HX711 + TMC2209.
//
// Plain Arduino API only, written for the Earle Philhower arduino-pico core.
// Not yet built for the RP2040: so far it has run only in the host-side
// simulator in ../sim.
//
// The firmware moves the stage in microsteps and streams raw samples; all
// calibration (counts per gf, steps per mm, rig compliance, ADC delay) is
// applied on the host. Stage coordinate: z in microsteps, positive DOWN,
// 0 at the home switch (top).
//
// Protocol: one ASCII command per line. Every command ends with exactly one
// line that starts "OK" or "ERR". Sample lines start "D ", notes start "# ".
//   INFO                         firmware, position, flags, measured ADC rate
//   EN 0|1                       driver off / on
//   POS                          current position
//   ZERO                         call the current position 0 (does not home)
//   HOME [v]                     find the home switch (upwards), set z = 0
//   MOVE z v                     absolute move at v microsteps/s
//   MEAN n | TARE n              mean of n ADC samples; TARE also stores it
//   LIMIT counts                 safety limit on |raw - tare|, always armed
//   ZMAX z                       lowest allowed position (soft limit)
//   TOUCH v thresh zmax          move down until |raw - tare| >= thresh
//   STROKE ztop zend vdn vup stop dwell_ms
//                                down from ztop until |raw - tare| >= stop or
//                                z = zend, dwell, back up to ztop; streams
//                                "D t_us z raw hall contact phase"
//   STREAM 0|1                   stream samples while idle (phase 9)
//   STOP                         abort any motion (also accepted mid-move)

#include <Arduino.h>
#include <ctype.h>
#include <math.h>

// ---- pins (Raspberry Pi Pico GPIO numbers) --------------------------------
constexpr uint8_t PIN_STEP = 2;
constexpr uint8_t PIN_DIR = 3;
constexpr uint8_t PIN_EN = 4;        // TMC2209 EN, active low
constexpr uint8_t PIN_HX_SCK = 10;
constexpr uint8_t PIN_HX_DOUT = 11;
constexpr uint8_t PIN_HOME = 14;     // NC micro switch to GND: HIGH = tripped or broken wire
constexpr uint8_t PIN_ESTOP = 15;    // NC stop button to GND: HIGH = pressed or broken wire
constexpr uint8_t PIN_CONTACT = 16;  // switch under test to GND: LOW = closed
constexpr uint8_t PIN_HALL = 26;     // ADC0, ratiometric Hall sensor output
constexpr uint8_t PIN_LED = LED_BUILTIN;

constexpr bool DIR_DOWN = HIGH;      // flip if "MOVE" goes the wrong way
constexpr int HALL_AVG = 8;

constexpr const char *FW = "rubbercup-rig 0.1.0";

// ---- state ------------------------------------------------------------------
struct Sample {
  uint32_t t;
  int32_t z;
  int32_t raw;
  uint16_t hall;
  uint8_t contact;
};

static int32_t pos = 0;              // microsteps, + = down
static int32_t target = 0;
static float vel = 0, vmax = 0;      // microsteps/s
static float accel = 20000;          // microsteps/s²
static uint32_t next_step_us = 0;
static bool moving = false;
static bool dir_down = true;

static int32_t tare = 0;
static int32_t limit_counts = 0x7fffffff;
static int32_t zmax = 1600L * 160;   // 160 mm until the host sets it
static bool homed = false;
static bool streaming = false;
static bool enabled = false;

static Sample last;
static uint32_t last_sample_us = 0;
static bool homing = false;             // home switch may trip while true
static float rate_hz = 0;
static const char *abort_reason = nullptr;

static char line[160];
static uint8_t line_len = 0;

// ---- HX711 ------------------------------------------------------------------
static inline bool hx_ready() { return digitalRead(PIN_HX_DOUT) == LOW; }

// 25 clocks: channel A, gain 128. Interrupts are off so SCK never stays high
// long enough (60 µs) to power the HX711 down.
static int32_t hx_read() {
  uint32_t v = 0;
  noInterrupts();
  for (int i = 0; i < 24; i++) {
    digitalWrite(PIN_HX_SCK, HIGH);
    delayMicroseconds(1);
    v = (v << 1) | (digitalRead(PIN_HX_DOUT) ? 1u : 0u);
    digitalWrite(PIN_HX_SCK, LOW);
    delayMicroseconds(1);
  }
  digitalWrite(PIN_HX_SCK, HIGH);
  delayMicroseconds(1);
  digitalWrite(PIN_HX_SCK, LOW);
  interrupts();
  if (v & 0x800000) v |= 0xff000000;  // sign-extend 24 bit
  return (int32_t)v;
}

static uint16_t hall_read() {
  uint32_t acc = 0;
  for (int i = 0; i < HALL_AVG; i++) acc += analogRead(PIN_HALL);
  return (uint16_t)(acc / HALL_AVG);
}

// Take a sample if the HX711 has one. Position and time are latched when the
// conversion is collected; the host corrects for the ADC's filter delay.
static bool poll_adc(Sample &s) {
  if (!hx_ready()) return false;
  s.t = micros();
  s.z = pos;
  s.raw = hx_read();
  s.hall = hall_read();
  s.contact = digitalRead(PIN_CONTACT) == LOW;
  if (last_sample_us) {
    float dt = (s.t - last_sample_us) * 1e-6f;
    if (dt > 0) rate_hz = rate_hz ? 0.9f * rate_hz + 0.1f / dt : 1.0f / dt;
  }
  last_sample_us = s.t;
  last = s;
  int32_t d = s.raw - tare;
  if (d < 0) d = -d;
  if (d >= limit_counts && !abort_reason) abort_reason = "force limit";
  return true;
}

static void emit(const Sample &s, uint8_t phase) {
  char buf[80];
  snprintf(buf, sizeof buf, "D %lu %ld %ld %u %u %u", (unsigned long)s.t, (long)s.z,
           (long)s.raw, (unsigned)s.hall, (unsigned)s.contact, (unsigned)phase);
  Serial.println(buf);
}

// ---- stepper ------------------------------------------------------------------
static void driver(bool on) {
  enabled = on;
  digitalWrite(PIN_EN, on ? LOW : HIGH);
}

static void stop_now() {
  moving = false;
  target = pos;
  vel = 0;
}

static void start_move(int32_t z, float v) {
  if (z > zmax) z = zmax;
  target = z;
  vmax = v;
  if (target == pos) { moving = false; return; }
  bool down = target > pos;
  if (down != dir_down || !moving) {
    dir_down = down;
    digitalWrite(PIN_DIR, down ? DIR_DOWN : !DIR_DOWN);
    delayMicroseconds(5);
    vel = 0;
  }
  if (!enabled) driver(true);
  moving = true;
  next_step_us = micros();
}

// One step when it is due. Trapezoidal profile: speed up at accel, cap at
// vmax, slow down so as to stop on the target.
static void service_stepper() {
  if (!moving) return;
  uint32_t now = micros();
  if ((int32_t)(now - next_step_us) < 0) return;
  if (pos == target) { stop_now(); return; }
  // safety: home switch going up, soft limit going down
  if (!dir_down && digitalRead(PIN_HOME) == HIGH && !homing) { abort_reason = "home switch"; return; }
  if (dir_down && pos >= zmax) { abort_reason = "zmax"; return; }

  digitalWrite(PIN_STEP, HIGH);
  delayMicroseconds(2);
  digitalWrite(PIN_STEP, LOW);
  pos += dir_down ? 1 : -1;

  int32_t left = target - pos;
  if (left < 0) left = -left;
  float v_up = sqrtf(vel * vel + 2.0f * accel);
  float v_stop = sqrtf(2.0f * accel * (float)left);
  vel = v_up;
  if (vel > vmax) vel = vmax;
  if (vel > v_stop) vel = v_stop;
  if (vel < 50.0f) vel = 50.0f;
  next_step_us = now + (uint32_t)(1e6f / vel);
}

// ---- serial -------------------------------------------------------------------
static bool read_line() {
  while (Serial.available()) {
    int c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      line[line_len] = 0;
      line_len = 0;
      return true;
    }
    if (line_len < sizeof(line) - 1) line[line_len++] = (char)c;
  }
  return false;
}

// Called inside every motion loop: stops on STOP, the stop button, a stale
// ADC or the force limit. Returns false when the motion must end.
static bool housekeeping() {
  if (read_line()) {
    if (strncmp(line, "STOP", 4) == 0) abort_reason = "stop command";
    else Serial.println("# busy, command ignored");
  }
  if (digitalRead(PIN_ESTOP) == HIGH) abort_reason = "stop button";
  if (moving && last_sample_us && (micros() - last_sample_us) > 250000UL) abort_reason = "adc stale";
  if (abort_reason) {
    stop_now();
    return false;
  }
  return true;
}

static bool reply_abort() {
  if (!abort_reason) return false;
  Serial.print("ERR ");
  Serial.print(abort_reason);
  Serial.print(" pos=");
  Serial.println(pos);
  abort_reason = nullptr;
  return true;
}

// Run the current move to its end, sampling (and optionally streaming).
static bool run_move(int phase_stream = -1) {
  Sample s;
  last_sample_us = micros();
  while (moving) {
    service_stepper();
    if (poll_adc(s) && phase_stream >= 0) emit(s, (uint8_t)phase_stream);
    if (!housekeeping()) return false;
  }
  return !abort_reason;
}

static bool wait_samples(int n, double &mean, double &sd) {
  Sample s;
  double sum = 0, sum2 = 0;
  int got = 0;
  uint32_t t0 = millis();
  while (got < n) {
    if (poll_adc(s)) {
      sum += s.raw;
      sum2 += (double)s.raw * s.raw;
      got++;
    }
    if (!housekeeping()) return false;
    if (millis() - t0 > (uint32_t)n * 200 + 500) { abort_reason = "adc timeout"; return false; }
  }
  mean = sum / n;
  double var = sum2 / n - mean * mean;
  sd = var > 0 ? sqrt(var) : 0;
  return true;
}

// ---- commands -------------------------------------------------------------------
static long arg(int i, long dflt) {
  // i-th whitespace-separated token after the command word
  const char *p = line;
  for (int k = 0; k <= i; k++) {
    while (*p && *p != ' ') p++;
    while (*p == ' ') p++;
    if (!*p) return dflt;
  }
  return strtol(p, nullptr, 10);
}

// Move until the home switch trips (or the move ends). Keeps sampling so the
// stale-ADC check stays meaningful.
static bool seek_home() {
  Sample s;
  last_sample_us = micros();
  while (moving) {
    service_stepper();
    poll_adc(s);
    if (digitalRead(PIN_HOME) == HIGH) stop_now();
    if (!housekeeping()) return false;
  }
  return true;
}

static void cmd_home() {
  float v = arg(0, 3200);
  bool was = homed;
  homed = false;
  homing = true;                         // allow moving onto the switch
  if (digitalRead(PIN_HOME) == HIGH) {   // already on it: back off first
    start_move(pos + 3200, v);
    if (!run_move()) { homed = was; reply_abort(); return; }
  }
  start_move(pos - 1600L * 400, v);      // up to 400 mm
  if (!seek_home()) { homed = was; reply_abort(); return; }
  if (digitalRead(PIN_HOME) != HIGH) { homed = was; Serial.println("ERR home switch not found"); return; }
  // back off 1 mm, approach again slowly
  start_move(pos + 1600, v);
  if (!run_move()) { homed = was; reply_abort(); return; }
  start_move(pos - 3200, 320);
  if (!seek_home()) { homed = was; reply_abort(); return; }
  if (digitalRead(PIN_HOME) != HIGH) { homed = was; Serial.println("ERR home switch not found"); return; }
  pos = target = 0;
  homed = true;
  homing = false;
  start_move(800, 1600);                 // leave the switch by 0.5 mm
  run_move();
  if (!reply_abort()) { Serial.print("OK homed pos="); Serial.println(pos); }
}

static void cmd_touch() {
  float v = arg(0, 160);
  long thresh = arg(1, 1000);
  long zlim = arg(2, zmax);
  start_move(zlim, v);
  Sample s;
  last_sample_us = micros();
  while (moving) {
    service_stepper();
    if (poll_adc(s)) {
      long d = s.raw - tare;
      if (d < 0) d = -d;
      if (d >= thresh) {
        stop_now();
        char buf[64];
        snprintf(buf, sizeof buf, "OK touch pos=%ld raw=%ld", (long)s.z, (long)s.raw);
        Serial.println(buf);
        return;
      }
    }
    if (!housekeeping()) { reply_abort(); return; }
  }
  if (!reply_abort()) Serial.println("ERR notouch");
}

static void cmd_stroke() {
  long ztop = arg(0, pos), zend = arg(1, pos);
  float vdn = arg(2, 320), vup = arg(3, 320);
  long stop = arg(4, 100000);
  long dwell = arg(5, 0);
  if (zend <= ztop) { Serial.println("ERR zend must be below ztop"); return; }
  if (pos != ztop) {
    start_move(ztop, vup > 1600.0f ? vup : 1600.0f);
    if (!run_move()) { reply_abort(); return; }
  }
  Sample s;
  long n = 0;
  const char *why = "travel";
  // down
  start_move(zend, vdn);
  last_sample_us = micros();
  while (moving) {
    service_stepper();
    if (poll_adc(s)) {
      emit(s, 0);
      n++;
      long d = s.raw - tare;
      if (d < 0) d = -d;
      if (d >= stop) { stop_now(); why = "force"; }
    }
    if (!housekeeping()) { reply_abort(); return; }
  }
  long zrev = pos;
  // dwell
  uint32_t t0 = millis();
  while (millis() - t0 < (uint32_t)dwell) {
    if (poll_adc(s)) { emit(s, 1); n++; }
    if (!housekeeping()) { reply_abort(); return; }
  }
  // up
  start_move(ztop, vup);
  while (moving) {
    service_stepper();
    if (poll_adc(s)) { emit(s, 2); n++; }
    if (!housekeeping()) { reply_abort(); return; }
  }
  char buf[80];
  snprintf(buf, sizeof buf, "OK stroke n=%ld zrev=%ld reason=%s", n, zrev, why);
  Serial.println(buf);
}

static void dispatch() {
  char cmd[12] = {0};
  sscanf(line, "%11s", cmd);
  for (char *c = cmd; *c; c++) *c = toupper(*c);
  abort_reason = nullptr;

  if (!strcmp(cmd, "INFO")) {
    char buf[200];
    snprintf(buf, sizeof buf,
             "OK fw=\"%s\" pos=%ld homed=%d en=%d home_sw=%d estop=%d contact=%d rate_mhz=%ld "
             "tare=%ld limit=%ld zmax=%ld raw=%ld hall=%u",
             FW, (long)pos, (int)homed, (int)enabled, (int)(digitalRead(PIN_HOME) == HIGH),
             (int)(digitalRead(PIN_ESTOP) == HIGH), (int)(digitalRead(PIN_CONTACT) == LOW),
             (long)(rate_hz * 1000.0f), (long)tare, (long)limit_counts, (long)zmax,
             (long)last.raw, (unsigned)last.hall);
    Serial.println(buf);
  } else if (!strcmp(cmd, "EN")) {
    driver(arg(0, 1) != 0);
    Serial.println("OK");
  } else if (!strcmp(cmd, "POS")) {
    Serial.print("OK pos=");
    Serial.println(pos);
  } else if (!strcmp(cmd, "ZERO")) {
    pos = target = 0;
    Serial.println("OK pos=0");
  } else if (!strcmp(cmd, "HOME")) {
    cmd_home();
    homing = false;
  } else if (!homed && (!strcmp(cmd, "MOVE") || !strcmp(cmd, "TOUCH") || !strcmp(cmd, "STROKE"))) {
    Serial.println("ERR not homed");
  } else if (!strcmp(cmd, "MOVE")) {
    long z = arg(0, pos);
    float v = arg(1, 1600);
    if (z < 0) z = 0;
    start_move(z, v);
    if (run_move()) { Serial.print("OK pos="); Serial.println(pos); }
    else reply_abort();
  } else if (!strcmp(cmd, "MEAN") || !strcmp(cmd, "TARE")) {
    int n = arg(0, 40);
    if (n < 1) n = 1;
    double m, sd;
    if (!wait_samples(n, m, sd)) { reply_abort(); return; }
    if (cmd[0] == 'T') tare = lround(m);
    Serial.print("OK mean=");
    Serial.print(m, 2);
    Serial.print(" sd=");
    Serial.print(sd, 2);
    Serial.print(" n=");
    Serial.println(n);
  } else if (!strcmp(cmd, "LIMIT")) {
    limit_counts = arg(0, 0x7fffffff);
    Serial.println("OK");
  } else if (!strcmp(cmd, "ZMAX")) {
    zmax = arg(0, zmax);
    Serial.println("OK");
  } else if (!strcmp(cmd, "TOUCH")) {
    cmd_touch();
  } else if (!strcmp(cmd, "STROKE")) {
    cmd_stroke();
  } else if (!strcmp(cmd, "STREAM")) {
    streaming = arg(0, 1) != 0;
    Serial.println("OK");
  } else if (!strcmp(cmd, "STOP")) {
    stop_now();
    Serial.println("OK stopped");
  } else if (cmd[0]) {
    Serial.println("ERR unknown command");
  }
}

void setup() {
  pinMode(PIN_STEP, OUTPUT);
  pinMode(PIN_DIR, OUTPUT);
  pinMode(PIN_EN, OUTPUT);
  pinMode(PIN_HX_SCK, OUTPUT);
  pinMode(PIN_HX_DOUT, INPUT);
  pinMode(PIN_HOME, INPUT_PULLUP);
  pinMode(PIN_ESTOP, INPUT_PULLUP);
  pinMode(PIN_CONTACT, INPUT_PULLUP);
  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_HX_SCK, LOW);
  driver(false);
  analogReadResolution(12);
  Serial.begin(115200);
}

void loop() {
  static uint32_t blink = 0;
  Sample s;
  if (poll_adc(s) && streaming) emit(s, 9);
  if (read_line()) dispatch();
  if (millis() - blink > (homed ? 1000u : 250u)) {
    blink = millis();
    digitalWrite(PIN_LED, !digitalRead(PIN_LED));
  }
}
