"""rate.py <port> <seconds>

USB build. Packets heard per minute, receive errors per minute, noise floor and the SNR / RSSI spread of what
was heard. Listens only; it changes nothing on the device. Message contents are not printed.
"""
import asyncio, sys, time, re, statistics
from meshcore import MeshCore, EventType
PORT = sys.argv[1]; SECS = float(sys.argv[2])
def parse(t): return dict(re.findall(r'(\w+):(-?[\d/]+)', t))
async def main():
    mc = await MeshCore.create_serial(PORT, 115200, default_timeout=10)
    snrs = []; rssis = []
    def on_rx(ev):
        p = ev.payload or {}
        if 'snr' in p: snrs.append(p['snr'])
        if 'rssi' in p: rssis.append(p['rssi'])
    mc.subscribe(EventType.RX_LOG_DATA, on_rx)
    p0 = (await mc.commands.get_stats_packets()).payload; c0 = (await mc.commands.get_stats_core()).payload
    d0 = parse((await mc.commands.run_cli_command('get diag')).payload.get('text', ''))
    await asyncio.sleep(SECS)
    p1 = (await mc.commands.get_stats_packets()).payload; c1 = (await mc.commands.get_stats_core()).payload
    r1 = (await mc.commands.get_stats_radio()).payload
    d1 = parse((await mc.commands.run_cli_command('get diag')).payload.get('text', ''))
    m = SECS / 60
    print('%s up=%s..%s rr=%s->%s recv/min=%.1f err/min=%.1f nf=%s' % (time.strftime('%H:%M:%S'), c0['uptime_secs'], c1['uptime_secs'], d0.get('rr'), d1.get('rr'), (p1['recv'] - p0['recv']) / m, (p1['recv_errors'] - p0['recv_errors']) / m, r1.get('noise_floor')), end='')
    if snrs:
        q = sorted(snrs); r = sorted(rssis)
        print(' | n=%d snr med=%.1f p10=%.1f min=%.1f | rssi med=%d p10=%d min=%d' % (len(q), statistics.median(q), q[len(q)//10], q[0], statistics.median(r), r[len(r)//10], r[0]))
    else: print(' | no rx log events')
    await mc.disconnect()
asyncio.run(main())
