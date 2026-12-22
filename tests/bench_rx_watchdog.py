"""bench_rx_watchdog.py <port> [seconds=90]

Bench build (t1000e_companion_radio_usb_test). 'test rxdead' puts the radio in standby behind the driver's
back, which is what a silently stopped receiver looks like from outside. The receive counter must stay flat
until the silence watchdog fires (45 s in the bench build, 600 s in production), then count again.
"""
import asyncio, sys, time, re
from meshcore import MeshCore
PORT = sys.argv[1]; SECS = float(sys.argv[2]) if len(sys.argv) > 2 else 90
def parse(t): return dict(re.findall(r'(\w+):(-?[\d/]+)', t))
async def snap(mc):
    r = await mc.commands.run_cli_command('get diag'); d = parse(r.payload.get('text', ''))
    p = await mc.commands.get_stats_packets(); c = await mc.commands.get_stats_core(); rd = await mc.commands.get_stats_radio()
    return d.get('rr'), p.payload.get('recv'), p.payload.get('recv_errors'), c.payload.get('uptime_secs'), c.payload.get('errors'), rd.payload.get('noise_floor')
async def main():
    mc = await MeshCore.create_serial(PORT, 115200, default_timeout=10)
    # wait until packets are flowing, so that the 'last sane packet' time is fresh
    a = await snap(mc); t = time.time()
    while time.time() - t < 60:
        await asyncio.sleep(2); b = await snap(mc)
        if b[1] != a[1]: a = b; break
    print('before   rr=%s recv=%s err=%s up=%s flags=%s nf=%s' % a)
    r = await mc.commands.run_cli_command('test rxdead'); print(r.payload.get('text')); t0 = time.time()
    rr0, recv0 = a[0], a[1]; fired_at = None; resumed_at = None; flat_until = None
    while time.time() - t0 < SECS:
        await asyncio.sleep(3); s = await snap(mc); dt = time.time() - t0
        print('t+%3.0fs  rr=%s recv=%s err=%s up=%s flags=%s nf=%s' % ((dt,) + s))
        if fired_at is None and s[0] != rr0: fired_at = dt; recv_at_fire = s[1]
        if fired_at is None and s[1] == recv0: flat_until = dt
        if fired_at is not None and resumed_at is None and s[1] > recv_at_fire: resumed_at = dt
    await mc.disconnect()
    print('receive flat until t+%s s; watchdog fired by t+%s s; receiving again by t+%s s' % (flat_until and round(flat_until), fired_at and round(fired_at), resumed_at and round(resumed_at)))
    print('receive watchdog:', 'PASS' if (fired_at and resumed_at and flat_until and flat_until > 20) else 'CHECK')
asyncio.run(main())
