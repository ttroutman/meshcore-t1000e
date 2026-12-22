"""cli.py <port> <cmd> [<cmd> ...]

Run companion CLI commands on a USB build and print the replies, for example:
    tests/cli.py /dev/cu.usbmodemXXXX @info "get diag" @stats
Special words: @info (name, firmware version, model), @stats (core, radio and packet counters), @sleep:<seconds>.
"""
import asyncio, sys, time
from meshcore import MeshCore, EventType

async def main():
    port, cmds = sys.argv[1], sys.argv[2:]
    mc = await MeshCore.create_serial(port, 115200, default_timeout=10)
    try:
        for c in cmds:
            if c == '@info':
                r = await mc.commands.send_device_query()
                p = r.payload if hasattr(r, 'payload') else {}
                print('info:', mc.self_info.get('name'), mc.self_info.get('public_key', '')[:8], '|', p.get('ver'), p.get('fw_build'), p.get('model'))
            elif c == '@stats':
                a = await mc.commands.get_stats_core(); b = await mc.commands.get_stats_radio(); d = await mc.commands.get_stats_packets()
                print('stats:', a.payload, b.payload, d.payload)
            elif c.startswith('@sleep:'):
                await asyncio.sleep(float(c.split(':')[1]))
            else:
                r = await mc.commands.run_cli_command(c)
                print('%s  %-12s -> %s' % (time.strftime('%H:%M:%S'), c, getattr(r, 'payload', r)))
    finally:
        try: await mc.disconnect()
        except Exception: pass
asyncio.run(main())
