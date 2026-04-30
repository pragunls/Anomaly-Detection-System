"""Simple CPU and memory stress workload used to test anomaly detection."""
import sys
import time


def main():
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 30.0
    mem_mb = int(sys.argv[2]) if len(sys.argv) > 2 else 180

    buf = bytearray(mem_mb * 1024 * 1024)
    for i in range(0, len(buf), 4096):
        buf[i] = 1

    stop = time.time() + duration
    x = 0
    while time.time() < stop:
        x = (x + 1) * 3 % 1000003


if __name__ == "__main__":
    main()
