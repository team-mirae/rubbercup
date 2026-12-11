# SPDX-FileCopyrightText: 2026 Mirae Research
# SPDX-License-Identifier: Apache-2.0
# Host build of the firmware against a simulated rig (no hardware needed).
CXX ?= g++
CXXFLAGS ?= -O2 -std=c++17 -Wall -Wextra -Wno-unused-parameter

build/rig_sim: sim.cpp Arduino.h ../rig_fw/rig_fw.ino
	mkdir -p build
	$(CXX) $(CXXFLAGS) -I. -o $@ sim.cpp -lm

clean:
	rm -rf build
