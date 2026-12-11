#!/bin/sh
uname -mrs
sw_vers
sysctl machdep.cpu.brand_string hw.machine hw.memsize hw.ncpu hw.physicalcpu hw.logicalcpu
uptime
vm_stat
sysctl vm.swapusage
pmset -g batt
pmset -g therm
top -l 1 -n 0 | head -12
