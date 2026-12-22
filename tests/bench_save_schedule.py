"""
bench_save_schedule.py <port>

Bench build (t1000e_companion_radio_usb_test). Checks how the three kinds of contact change schedule the one
contacts-file save, using the bench timers (advert 120 s, background 60 s, user edit 5 s):
  - a change from an advert waits the advert delay;
  - a background change (learned path, room sync mark) pulls a pending save in to the background delay;
  - a later advert does not push it out again;
  - a user edit pulls it in to 5 s, and a later background change does not push that out either;
  - all of it ends in exactly one write of the file.
Live mesh traffic schedules saves too, so each step is retried a few times before it counts as failed.
"""
import asyncio, re, sys, time
from meshcore import MeshCore

PORT = sys.argv[1]
ADV, BG, USER = 120, 60, 5      # seconds, as set in [t1000e_tuned_test]


def parse(t):
    return dict(re.findall(r'(\w+):(-?[\d/]+)', t))


async def cli(mc, cmd):
    r = await mc.commands.run_cli_command(cmd)
    return (r.payload or {}).get('text', '')


async def diag(mc):
    d = parse(await cli(mc, 'get diag'))
    return int(d['cs']), int(d['dirty'])


async def main():
    mc = await MeshCore.create_serial(PORT, 115200, default_timeout=10)
    results = []

    def check(name, ok, detail):
        results.append(ok)
        print('%-58s %s  (%s)' % (name, 'ok' if ok else 'FAILED', detail))

    try:
        if 'dirty' not in parse(await cli(mc, 'get diag')):
            sys.exit('this is not a bench build: "get diag" has no dirty: field')

        # 1. advert class, starting from "nothing pending"
        for attempt in range(4):
            await cli(mc, 'test flush')
            await cli(mc, 'test dirty')
            cs, dirty = await diag(mc)
            if ADV - 6 <= dirty <= ADV:
                break
        check('advert change waits the advert delay', ADV - 6 <= dirty <= ADV, 'save in %d s' % dirty)

        # 2. background class pulls it in
        await cli(mc, 'test dirtybg')
        cs, dirty = await diag(mc)
        check('background change pulls the save in', BG - 6 <= dirty <= BG, 'save in %d s' % dirty)

        # 3. a later advert does not push it out
        await cli(mc, 'test dirty')
        cs, dirty = await diag(mc)
        check('a later advert does not push it out', dirty <= BG, 'save in %d s' % dirty)

        # 4. user edit pulls it in to 5 s; 5. a background change does not push that out
        await cli(mc, 'test dirtyuser')
        cs_before, dirty = await diag(mc)
        check('user edit pulls the save in', 0 <= dirty <= USER, 'save in %d s' % dirty)
        await cli(mc, 'test dirtybg')
        cs_before, dirty = await diag(mc)
        check('a later background change does not push it out', 0 <= dirty <= USER, 'save in %d s' % dirty)

        # 6. exactly one write
        await asyncio.sleep(USER + 4)
        cs_after, dirty = await diag(mc)
        check('exactly one write of the contacts file', cs_after == cs_before + 1,
              'saves %d -> %d, next save %s' % (cs_before, cs_after, 'none pending' if dirty < 0 else 'in %d s' % dirty))
    finally:
        try:
            await mc.disconnect()
        except Exception:
            pass
    print('save schedule:', 'PASS' if all(results) and len(results) == 6 else 'FAIL')


asyncio.run(main())
