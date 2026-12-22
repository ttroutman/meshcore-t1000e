"""soak.py <port> <seconds>

USB production build. Runs for the given time and prints, once a minute, the 'get diag' counters next to the
number of adverts heard. On this firmware adverts must not cause flash writes: contact-file saves (cs) and
advert-blob file writes (bw) stay where they are for hours while adverts keep arriving. Also shows whether the
radio keeps receiving, the uptime keeps counting (no resets) and the free heap stays level.
"""
import asyncio, sys, time, re
from meshcore import MeshCore, EventType
PORT = sys.argv[1]; SECS = float(sys.argv[2])
def parse(t): return dict(re.findall(r'(\w+):(-?[\d/]+)', t))
async def main():
    mc = await MeshCore.create_serial(PORT, 115200, default_timeout=10)
    adv = {'n': 0, 'new': 0}
    mc.subscribe(EventType.ADVERTISEMENT, lambda ev: adv.__setitem__('n', adv['n'] + 1))
    mc.subscribe(EventType.NEW_CONTACT, lambda ev: adv.__setitem__('new', adv['new'] + 1))
    c0 = len((await mc.commands.get_contacts()).payload)
    async def snap():
        d = parse((await mc.commands.run_cli_command('get diag')).payload.get('text', ''))
        p = (await mc.commands.get_stats_packets()).payload; c = (await mc.commands.get_stats_core()).payload
        r = (await mc.commands.get_stats_radio()).payload; b = (await mc.commands.get_bat()).payload
        return d, p, c, r, b
    d0, p0, cc0, r0, b0 = await snap(); t0 = time.time(); ups = [cc0['uptime_secs']]
    print('%s start  diag=%s up=%s recv=%s contacts=%d storage=%s/%s kB batt=%s mV' % (time.strftime('%H:%M:%S'), d0, cc0['uptime_secs'], p0['recv'], c0, b0.get('used_kb'), b0.get('total_kb'), b0.get('level')), flush=True)
    while time.time() - t0 < SECS:
        await asyncio.sleep(60)
        d, p, cc, r, b = await snap(); ups.append(cc['uptime_secs'])
        print('%s t+%3.0fm diag=%s up=%s recv=%s adverts=%d flags=%s nf=%s' % (time.strftime('%H:%M:%S'), (time.time() - t0) / 60, d, cc['uptime_secs'], p['recv'], adv['n'], cc.get('errors'), r.get('noise_floor')), flush=True)
    c1 = len((await mc.commands.get_contacts()).payload)
    m = (time.time() - t0) / 60
    print('SUMMARY %.1f min: adverts from known contacts=%d, contacts %d -> %d, contact-file saves %s -> %s, blob-file writes %s -> %s, radio re-inits %s -> %s, recv/min=%.1f, err/min=%.1f, uptime monotonic=%s, heap free %s -> %s' % (
        m, adv['n'], c0, c1, d0['cs'], d['cs'], d0['bw'], d['bw'], d0['rr'], d['rr'], (p['recv'] - p0['recv']) / m, (p['recv_errors'] - p0['recv_errors']) / m, all(b > a for a, b in zip(ups, ups[1:])), d0['hf'], d['hf']))
    await mc.disconnect()
asyncio.run(main())
