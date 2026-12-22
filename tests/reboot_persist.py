"""reboot_persist.py <port>

USB production build. The newest four contacts (after some minutes of uptime these usually exist only in RAM)
must still be there after a commanded reboot, together with their stored adverts: the firmware writes pending
changes out before it restarts. Run it when 'get diag' shows cs:0, i.e. before the first periodic save.
"""
import asyncio, sys, time, re
from meshcore import MeshCore, EventType
PORT = sys.argv[1]
def parse(t): return dict(re.findall(r'(\w+):(-?[\d/]+)', t))
async def main():
    mc = await MeshCore.create_serial(PORT, 115200, default_timeout=10)
    d = parse((await mc.commands.run_cli_command('get diag')).payload.get('text', ''))
    cs = (await mc.commands.get_contacts()).payload
    newest = sorted(cs.values(), key=lambda c: c.get('lastmod', 0))[-4:]
    keys = [c['public_key'] for c in newest]
    up = (await mc.commands.get_stats_core()).payload['uptime_secs']
    print('before: diag=%s uptime=%s contacts=%d, newest 4 key prefixes %s' % (d, up, len(cs), [k[:8] for k in keys]))
    t0 = time.time()
    try: await mc.commands.reboot()
    except Exception: pass
    try: await mc.disconnect()
    except Exception: pass
    await asyncio.sleep(12)
    mc = await MeshCore.create_serial(PORT, 115200, default_timeout=10)
    d2 = parse((await mc.commands.run_cli_command('get diag')).payload.get('text', ''))
    cs2 = (await mc.commands.get_contacts()).payload
    up2 = (await mc.commands.get_stats_core()).payload['uptime_secs']
    present = [k in cs2 for k in keys]
    exp = [(await mc.commands.export_contact(k)).type == EventType.CONTACT_URI for k in keys]
    print('after:  diag=%s uptime=%s contacts=%d, newest 4 present=%s, their advert blobs present=%s' % (d2, up2, len(cs2), present, exp))
    await mc.disconnect()
    print('reboot persistence:', 'PASS' if (all(present) and all(exp) and len(cs2) >= len(cs) and up2 < up) else 'FAIL')
asyncio.run(main())
