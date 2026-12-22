"""bench_ble_reboots.py <port> <count>

Bench build (t1000e_companion_radio_ble_test), which prints a diagnostics line on the USB serial port every
15 s and reboots when it reads 'R' there. Reboots it <count> times on USB power; every boot must reach the
main loop quickly. A boot that hangs would only come back when the 30 s hardware watchdog resets it.
"""
import sys, time, glob, serial
PORT = sys.argv[1]; N = int(sys.argv[2])
def first_line(timeout):
    """wait for the port and for one diagnostics line; returns (seconds waited, line) or (None, None)"""
    t0 = time.time(); s = None; buf = b''
    while time.time() - t0 < timeout:
        if s is None:
            try: s = serial.Serial(PORT, 115200, timeout=0.2)
            except Exception: time.sleep(0.1); continue
        try: d = s.read(256)
        except Exception:
            try: s.close()
            except Exception: pass
            s = None; continue
        if d:
            buf += d
            if b'\n' in buf and b'up:' in buf:
                line = [l for l in buf.split(b'\n') if b'up:' in l][0].decode('ascii', 'replace').strip()
                return time.time() - t0, line, s
    return None, None, s
ok = 0; times = []
w, line, s = first_line(40)
print('start:', line)
for i in range(N):
    if s is None: print('no port'); break
    try: s.write(b'R'); s.flush()
    except Exception as e: print('write failed', e)
    try: s.close()
    except Exception: pass
    time.sleep(0.6)
    w, line, s = first_line(75)
    if line is None: print('boot %d: NO diagnostics line within 75 s' % (i + 1)); continue
    up = line.split()[0]
    hf = [x for x in line.split() if x.startswith('hf:')]
    print('boot %2d: back after %4.1f s  %s %s' % (i + 1, w + 0.6, up, hf[0] if hf else ''))
    times.append(w + 0.6)
    if w + 0.6 < 20: ok += 1
if s:
    try: s.close()
    except Exception: pass
print('boots: %d/%d came up without waiting for the watchdog; slowest %.1f s' % (ok, N, max(times) if times else -1))
