// SPDX-FileCopyrightText: 2026 Mirae Research
// SPDX-License-Identifier: Apache-2.0
//
// rig_fw.ino running on a PC against a simulated rig, for testing the host
// software without hardware. Talks the firmware protocol on stdin/stdout.
//
//   make -C rig/firmware/sim && rig/firmware/sim/build/rig_sim [model]
//
// model: topre (default; a made-up Topre-like curve with hysteresis, a leaf
// contact and a Hall magnet), anvil (rigid block), spring (linear spring,
// no hysteresis). The numbers are invented test data, not measurements.
#include "Arduino.h"

#include <errno.h>
#include <fcntl.h>
#include <unistd.h>

#include <deque>
#include <random>
#include <string>

// ---- virtual time -------------------------------------------------------------
static uint64_t now_ns = 1000000000ull;
static inline void tick(uint64_t ns) { now_ns += ns; }
uint32_t micros() { tick(300); return (uint32_t)(now_ns / 1000); }
uint32_t millis() { tick(300); return (uint32_t)(now_ns / 1000000); }
void delayMicroseconds(uint32_t us) { tick((uint64_t)us * 1000); }

// ---- world ------------------------------------------------------------------------
static std::string model = "topre";
static const double SPMM = 1600.0;                 // microsteps per mm
static const double C_MM_PER_GF = 0.0003;          // rig compliance: 30 µm at 100 gf
static const double COUNTS_PER_GF = -8600.0;       // cell in compression reads negative
static const double OFFSET = 123456.0;
static const double NOISE_GF = 0.02;
static const double LOST_MOTION_MM = 0.004;        // nut/bearing lost motion at reversal
static long phys = (long)(40.0 * SPMM);            // steps below the home switch at power-up
static long surface = (long)(130.0 * SPMM);        // where the probe meets the part
static int last_dir = +1;
static double lost_left = 0;                       // lost motion still to take up, mm
static double probe_mm = 40.0;                     // where the probe really is
static std::mt19937 rng(7);

// Force on the probe (gf) at travel x (mm, + = into the part), stroke direction.
static double part_force(double x, bool down) {
  if (x <= 0) return 0;
  if (model == "anvil") return x / 0.00005;        // very stiff: 20000 gf/mm
  if (model == "spring") return 25.0 * x;
  // topre-like: preload jump, tactile peak, dip, spring, bottom-out
  double f = 31.0 * (1 - exp(-x / 0.04));
  f += 16.0 * exp(-pow((x - 0.55) / 0.35, 2));
  f -= 6.0 / (1 + exp(-(x - 1.4) / 0.15));
  f += 4.0 * x;
  if (x > 3.2) f += 30.0 * pow(x - 3.2, 2);
  if (x > 4.0) f += 2500.0 * (x - 4.0);
  if (!down) f -= 9.0 * (1 - exp(-x / 0.3)) * (x < 4.0 ? 1 : 0.4);
  return f < 0 ? 0 : f;
}

static double true_force(bool down) {
  // the probe sinks into the part less than the stage moves: x = stage - C F
  double stage = probe_mm - surface / SPMM;
  // solve f = part_force(stage - C f) by bisection (g(f) = f - part(...) rises with f)
  double lo = 0, hi = 1e5;
  if (part_force(stage, down) <= 0) return 0;
  for (int i = 0; i < 60; i++) {
    double mid = 0.5 * (lo + hi);
    if (mid - part_force(stage - C_MM_PER_GF * mid, down) > 0) hi = mid; else lo = mid;
  }
  return 0.5 * (lo + hi);
}

static double travel_now() {
  double f = true_force(last_dir > 0);
  return probe_mm - surface / SPMM - C_MM_PER_GF * f;
}

// ---- pins ------------------------------------------------------------------------
static int pin_state[64];
static bool home_switch() { return phys <= 0; }

// HX711: a conversion every 12.5 ms; output = mean of the last 4 (sinc-like delay)
static uint64_t next_conv_ns = 0;
static std::deque<double> hist;
static bool sim_hx_ready = false;
static uint32_t hx_word = 0;
static int hx_bit = 0;
static bool sck = false;

static void hx_update() {
  while (now_ns >= next_conv_ns) {
    next_conv_ns = (next_conv_ns ? next_conv_ns : now_ns) + 12500000ull;
    std::normal_distribution<double> n(0, NOISE_GF);
    hist.push_back(true_force(last_dir > 0) + n(rng));
    while (hist.size() > 4) hist.pop_front();
    double m = 0;
    for (double v : hist) m += v;
    m /= hist.size();
    long c = lround(OFFSET + COUNTS_PER_GF * m);
    hx_word = (uint32_t)c & 0xffffff;
    sim_hx_ready = true;
    hx_bit = 0;
  }
}

void pinMode(int, int) {}

void digitalWrite(int pin, int v) {
  tick(100);
  if (pin == 10) {                                  // HX711 SCK
    if (v && !sck && sim_hx_ready) {
      hx_bit++;
      if (hx_bit >= 25) sim_hx_ready = false;
    }
    sck = v;
  } else if (pin == 2 && v && !pin_state[2]) {     // STEP rising edge
    if (pin_state[4] == LOW) {                     // driver enabled
      int d = pin_state[3] == HIGH ? +1 : -1;
      if (d != last_dir) { lost_left = LOST_MOTION_MM; last_dir = d; }
      phys += d;
      // lost motion: the first steps after a reversal do not move the probe
      if (lost_left > 0) lost_left -= 1.0 / SPMM;
      else probe_mm += d / SPMM;
    }
  }
  pin_state[pin & 63] = v;
}

int digitalRead(int pin) {
  tick(100);
  switch (pin) {
    case 11:                                         // HX711 DOUT
      hx_update();
      if (!sim_hx_ready) return HIGH;
      if (hx_bit == 0) return LOW;
      return (hx_word >> (24 - hx_bit)) & 1;
    case 14: return home_switch() ? HIGH : LOW;      // NC switch: open = HIGH
    case 15: return LOW;                             // stop button not pressed
    case 16: {                                       // leaf contact, topre model only
      if (model != "topre") return HIGH;
      double x = travel_now();
      static bool closed = false;
      if (last_dir > 0 && x >= 2.2) closed = true;
      if (last_dir < 0 && x <= 2.05) closed = false;
      return closed ? LOW : HIGH;
    }
    default: return pin_state[pin & 63];
  }
}

int analogRead(int) {
  tick(2000);
  if (model != "topre") return 2048;
  // magnet above the sensor: field ~ 1/d³, 3.3 V ratiometric, A1 sensitivity
  double d = 10.55 - std::max(0.0, std::min(4.2, travel_now()));
  double mT = 7.5 * pow(6.55 / d, 3);
  double v = 1.65 + 0.060 * mT;
  return (int)std::max(0.0, std::min(4095.0, v / 3.3 * 4095.0));
}

// ---- serial on stdin ------------------------------------------------------------
SimSerial Serial;
static std::string inbuf;
int SimSerial::available() {
  char tmp[256];
  ssize_t n = ::read(0, tmp, sizeof tmp);
  if (n > 0) inbuf.append(tmp, n);
  if ((n == 0 || (n < 0 && errno == EIO)) && inbuf.empty()) exit(0);  // host closed the port
  return (int)inbuf.size();
}
int SimSerial::read() {
  if (inbuf.empty()) return -1;
  int c = (unsigned char)inbuf[0];
  inbuf.erase(0, 1);
  return c;
}

#include "../rig_fw/rig_fw.ino"

int main(int argc, char **argv) {
  if (argc > 1) model = argv[1];
  if (model == "anvil") surface = (long)(135.0 * SPMM);
  probe_mm = phys / SPMM;
  fcntl(0, F_SETFL, fcntl(0, F_GETFL) | O_NONBLOCK);
  pin_state[4] = HIGH;
  setup();
  for (;;) {
    loop();
    if (inbuf.empty()) usleep(200);               // idle: do not spin the host CPU
  }
}
