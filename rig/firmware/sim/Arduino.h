// SPDX-FileCopyrightText: 2026 Mirae Research
// SPDX-License-Identifier: Apache-2.0
//
// Minimal Arduino API for running rig_fw.ino on a PC against a simulated
// rig (sim.cpp). Only what the firmware uses. Time is virtual: it advances
// by a small amount on every call so the firmware runs faster than real time.
#pragma once
#include <cctype>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define LED_BUILTIN 25

void pinMode(int pin, int mode);
void digitalWrite(int pin, int v);
int digitalRead(int pin);
int analogRead(int pin);
inline void analogReadResolution(int) {}
uint32_t micros();
uint32_t millis();
void delayMicroseconds(uint32_t us);
inline void noInterrupts() {}
inline void interrupts() {}

class SimSerial {
 public:
  void begin(long) {}
  int available();
  int read();
  void print(const char *s) { fputs(s, stdout); }
  void print(long v) { printf("%ld", v); }
  void print(int v) { printf("%d", v); }
  void print(double v, int digits = 2) { printf("%.*f", digits, v); }
  void println(const char *s) { printf("%s\n", s); fflush(stdout); }
  void println(long v) { printf("%ld\n", v); fflush(stdout); }
  void println(int v) { printf("%d\n", v); fflush(stdout); }
  void println() { printf("\n"); fflush(stdout); }
};
extern SimSerial Serial;
