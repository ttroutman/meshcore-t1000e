"""
bench_quiet_frequency.py <port> <quiet MHz> <seconds>

Bench build (t1000e_companion_radio_usb_test). Moves the radio to a frequency with no mesh traffic for the
given time. With nothing to hear, the silence watchdog (45 s in the bench build) must re-initialise the radio
once per period, over and over, without failures, without losing heap and without restarting the MCU. Then
the radio goes back to the settings it had, and reception there must be normal again.

Pick a frequency that is legal where you are and away from your mesh, for example 919.0 on the US band.
The device only listens while it is there. The original settings are restored even if the test is interrupted,
and are read back at the end; if the script is killed outright, set the radio again in the app.
"""
import asyncio, re, statistics, sys, time
from meshcore import MeshCore, EventType

PORT = sys.argv[1]
QUIET = float(sys.argv[2])
HOLD = float(sys.argv[3])
PERIOD = 45       # RX_SILENCE_RECOVERY_SECS in [t1000e_tuned_test]


def parse(t):
    return dict(re.findall(r'(\w+):(-?[\d/]+)', t))


async def snap(mc):
    d = parse((await mc.commands.run_cli_command('get diag')).payload.get('text', ''))
    p = (await mc.commands.get_stats_packets()).payload
    c = (await mc.commands.get_stats_core()).payload
    r = (await mc.commands.get_stats_radio()).payload
    return dict(rr=d.get('rr'), rt=d.get('rt'), hf=d.get('hf'), recv=p.get('recv'), err=p.get('recv_errors'),
                up=c.get('uptime_secs'), flags=c.get('errors'), nf=r.get('noise_floor'))


def radio_of(mc):
    si = mc.self_info
    return (float(si.get('radio_freq')), float(si.get('radio_bw')), int(si.get('radio_sf')), int(si.get('radio_cr')))


async def main():
    mc = await MeshCore.create_serial(PORT, 115200, default_timeout=10)
    home = radio_of(mc)
    print('radio now: %s MHz, BW %s kHz, SF %s, CR %s' % home)
    if abs(home[0] - QUIET) < 0.2:
        sys.exit('the quiet frequency is the frequency the radio is on; pick another')
    a = await snap(mc)
    if a['rt'] is None:
        sys.exit('this is not a bench build: "get diag" has no rt: field')
    print('home      ', a)
    q = a
    try:
        r = await mc.commands.set_radio(QUIET, home[1], home[2], home[3])
        print('moved to %.3f MHz -> %s' % (QUIET, r.type))
        t0 = time.time()
        while time.time() - t0 < HOLD:
            await asyncio.sleep(20)
            q = await snap(mc)
            print('quiet t+%3.0fs' % (time.time() - t0), q)
    finally:
        r = await mc.commands.set_radio(*home)
        print('moved back to %.3f MHz -> %s' % (home[0], r.type))

    snrs, rssis = [], []

    def on_rx(ev):
        p = ev.payload or {}
        if 'snr' in p:
            snrs.append(p['snr'])
            rssis.append(p.get('rssi'))

    mc.subscribe(EventType.RX_LOG_DATA, on_rx)
    b0 = await snap(mc)
    await asyncio.sleep(120)
    b1 = await snap(mc)
    print('home again', b1)
    rate = (b1['recv'] - b0['recv']) / 2.0
    extra = ''
    if snrs:
        qq = sorted(snrs)
        rr = sorted(x for x in rssis if x is not None)
        extra = ', SNR median %.1f min %.1f, RSSI median %s min %s' % (statistics.median(qq), qq[0], statistics.median(rr), rr[0])
    await mc.disconnect()

    # read the stored settings back over a fresh connection
    mc = await MeshCore.create_serial(PORT, 115200, default_timeout=10)
    after = radio_of(mc)
    await mc.disconnect()
    restored = after == home
    print('radio after: %s MHz, BW %s kHz, SF %s, CR %s -> %s' % (after + ('restored' if restored else 'NOT RESTORED',)))

    n_quiet = int(q['rr'].split('/')[0]) - int(a['rr'].split('/')[0])
    fails = int(b1['rr'].split('/')[1])
    expected = int(HOLD // PERIOD)
    heap_drop = int(a['hf']) - int(b1['hf'])
    print('re-inits while quiet: %d (about %d expected), failed: %d, heard on the quiet frequency: %d, '
          'heap change: %d bytes, last re-init took %s ms' % (n_quiet, expected, fails, q['recv'] - a['recv'], -heap_drop, b1['rt']))
    print('back home: %.1f packets/min%s' % (rate, extra))
    ok = (restored and n_quiet >= expected - 1 and fails == 0 and b1['up'] > a['up'] and b1['flags'] == 0
          and heap_drop < 512 and rate > 5)
    print('quiet frequency:', 'PASS' if ok else 'CHECK')


asyncio.run(main())
