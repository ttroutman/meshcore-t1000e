"""bench_reboot_flush.py <port>

Bench build (t1000e_companion_radio_usb_test). Waits (up to 15 minutes) for a brand-new contact to be heard
while a save is still pending, so that the contact exists only in RAM, then reboots. The contact and its
stored advert (checked by exporting it) must both be there afterwards.
"""
import asyncio, sys, time, re, subprocess
from meshcore import MeshCore, EventType

PORT = sys.argv[1]
def parse(t): return dict(re.findall(r'(\w+):(-?[\d/]+)', t))

async def diag(mc):
    r = await mc.commands.run_cli_command('get diag'); return parse(r.payload.get('text', ''))

async def main():
    mc = await MeshCore.create_serial(PORT, 115200, default_timeout=10)
    d0 = await diag(mc); t0 = time.time(); target = None
    print('start', d0)
    base_nc, base_cs = int(d0['nc']), int(d0['cs'])
    while time.time() - t0 < 900:
        d = await diag(mc)
        if int(d['cs']) != base_cs:            # a save happened: start again from here
            base_cs, base_nc = int(d['cs']), int(d['nc'])
        if int(d['nc']) > base_nc and int(d['dirty']) > 15:
            target = d; break
        await asyncio.sleep(2)
    if not target:
        print('no new contact arrived while a save was pending; giving up'); await mc.disconnect(); return 1
    print('pending, unsaved new contact:', target)
    res = await mc.commands.get_contacts()
    cs = res.payload
    newest = max(cs.values(), key=lambda c: c.get('lastmod', 0))
    key = newest['public_key']
    print('newest contact key prefix', key[:12], 'type', newest.get('type'), 'contacts', len(cs))
    exp = await mc.commands.export_contact(key)
    print('export before reboot:', exp.type, 'len', len(str(exp.payload)))
    try: await mc.commands.reboot()
    except Exception as e: print('reboot ->', type(e).__name__)
    try: await mc.disconnect()
    except Exception: pass
    await asyncio.sleep(8)
    mc = await MeshCore.create_serial(PORT, 115200, default_timeout=10)
    d = await diag(mc)
    res = await mc.commands.get_contacts(); cs2 = res.payload
    print('after reboot', d, 'contacts', len(cs2))
    present = key in cs2
    exp = await mc.commands.export_contact(key)
    ok_exp = exp.type == EventType.CONTACT_URI
    print('contact survived:', present, '| blob survived (export works):', ok_exp, exp.type)
    c = await mc.commands.get_stats_core(); print('uptime after', c.payload.get('uptime_secs'))
    await mc.disconnect()
    print('reboot flush:', 'PASS' if (present and ok_exp and len(cs2) >= len(cs)) else 'FAIL')
asyncio.run(main())
