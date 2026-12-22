#!/usr/bin/env python3
"""Flash a firmware package (.zip) to a SenseCAP T1000-E over USB without losing unsaved contacts.

    scripts/flash.py PACKAGE.zip --port /dev/cu.usbmodemXXXX [--check]
    scripts/flash.py --list                      show the serial ports and what is on them

What it does, in order:
  1. Checks that the port is a T1000-E (USB product name) and that the package is a T1000-E image (file name).
  2. Asks the device who it is over the USB companion protocol. A USB build answers, a Bluetooth build does not.
  3. If a USB build answered: sends 'reboot' (this firmware writes pending contact changes to flash first) and
     waits until the device has really restarted: port gone, then back. Only then does the update start.
     The contacts file is rewritten in place, so an update that starts while it is being written could leave
     it cut short.
     A Bluetooth build cannot be told to reboot over USB. Changes it has not saved yet (learned paths up to
     30 minutes old, contacts heard in the last 6 hours) are lost; the mesh re-teaches them.
  4. Runs adafruit-nrfutil's serial update (1200-baud touch into the bootloader, then the upload).
  5. Waits for the device to come back. With --check, prints the version a USB build reports.

Settings, contacts and channels survive an update.  Needs: pip install meshcore adafruit-nrfutil
"""
import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time

USB_PRODUCT = 'T1000-E'   # USB product name of the running firmware ("T1000-E-BOOT") and of the bootloader
MODEL = 'T1000-E'         # a USB build reports "Seeed Tracker T1000-E"
PACKAGE_WORD = 't1000e'   # every image for this board has this in its file name


def ports():
    from serial.tools import list_ports
    return list(list_ports.comports())


def find_port(name):
    for p in ports():
        if p.device == name:
            return p
    return None


async def _probe(port, reboot):
    """Child process: print one JSON line describing the USB build on this port ({} if nothing answers)."""
    from meshcore import MeshCore
    info = {}
    mc = None
    try:
        mc = await asyncio.wait_for(MeshCore.create_serial(port, 115200, default_timeout=4), 25)
    except Exception:
        mc = None
    if mc is not None and getattr(mc, 'self_info', None):
        info['name'] = mc.self_info.get('name')
        info['key'] = (mc.self_info.get('public_key') or '')[:8]
        try:
            q = await mc.commands.send_device_query()
            p = q.payload if isinstance(getattr(q, 'payload', None), dict) else {}
            info['version'] = p.get('ver')
            info['built'] = p.get('fw_build')
            info['model'] = p.get('model')
        except Exception:
            pass
        if reboot:
            try:
                await mc.commands.reboot()
            except Exception:
                pass          # the device resets before it can answer
            info['reboot_sent'] = True
    if mc is not None:
        try:
            await mc.disconnect()
        except Exception:
            pass
    print(json.dumps(info), flush=True)


def probe(port, reboot=False):
    """Ask in a child process, so that the serial port is certainly closed again when this returns."""
    cmd = [sys.executable, os.path.abspath(__file__), '--_probe', port] + (['--_reboot'] if reboot else [])
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=90).stdout
    except subprocess.TimeoutExpired:
        return {}
    for line in reversed(out.strip().splitlines()):
        try:
            return json.loads(line)
        except ValueError:
            continue
    return {}


def wait_for(cond, seconds, step=0.25):
    t0 = time.time()
    while time.time() - t0 < seconds:
        if cond():
            return time.time() - t0
        time.sleep(step)
    return None


def describe(info):
    return '"%s" (key %s...), %s built %s, %s' % (info.get('name'), info.get('key'), info.get('version'),
                                                 info.get('built'), info.get('model'))


def main():
    ap = argparse.ArgumentParser(description='Flash a firmware package to a T1000-E over USB.')
    ap.add_argument('package', nargs='?', help='firmware .zip (DFU package)')
    ap.add_argument('--port', help='serial port of the device')
    ap.add_argument('--list', action='store_true', help='list serial ports and exit')
    ap.add_argument('--check', action='store_true', help='after flashing, ask a USB build for its version')
    ap.add_argument('--force', action='store_true', help='skip the "is this a T1000-E / a T1000-E image" checks')
    ap.add_argument('--_probe', help=argparse.SUPPRESS)
    ap.add_argument('--_reboot', action='store_true', help=argparse.SUPPRESS)
    a = ap.parse_args()
    sys.stdout.reconfigure(line_buffering=True)   # keep our lines in order with adafruit-nrfutil's when piped

    if a._probe:
        asyncio.run(_probe(a._probe, a._reboot))
        return 0

    if a.list:
        for p in ports():
            print('%-34s %-22s serial %s' % (p.device, p.product or '?', p.serial_number or '?'))
        return 0

    if not a.package or not a.port:
        ap.error('PACKAGE.zip and --port are both needed (or --list)')
    if not os.path.isfile(a.package):
        sys.exit('error: no such file: %s' % a.package)
    nrfutil = shutil.which('adafruit-nrfutil') or os.path.join(os.path.dirname(sys.executable), 'adafruit-nrfutil')
    if not os.path.exists(nrfutil):
        sys.exit('error: adafruit-nrfutil not found (pip install adafruit-nrfutil)')

    # 1. the right device and the right kind of image?
    p = find_port(a.port)
    if p is None:
        sys.exit('error: %s is not a serial port on this machine (try --list)' % a.port)
    print('port %s: USB product "%s", serial %s' % (a.port, p.product, p.serial_number))
    if not a.force:
        if USB_PRODUCT.lower() not in (p.product or '').lower():
            sys.exit('error: that does not look like a %s; not flashing (--force to override)' % USB_PRODUCT)
        if PACKAGE_WORD not in os.path.basename(a.package).lower():
            sys.exit('error: "%s" is not in the package file name; not flashing (--force to override)' % PACKAGE_WORD)

    # 2. + 3. a USB build is asked to save and reboot first
    info = probe(a.port)
    if info:
        print('running now: USB build, ' + describe(info))
        if not a.force and MODEL.lower() not in (info.get('model') or '').lower():
            sys.exit('error: the device says it is not a %s; not flashing (--force to override)' % MODEL)
        if not probe(a.port, reboot=True).get('reboot_sent'):
            sys.exit('error: could not send the reboot command; not flashing')
        gone = wait_for(lambda: not os.path.exists(a.port), 30)
        if gone is None:
            sys.exit('error: the device did not restart within 30 s; not flashing')
        back = wait_for(lambda: os.path.exists(a.port), 30)
        if back is None:
            sys.exit('error: %s did not come back after the reboot (new port name? try --list)' % a.port)
        print('pending changes saved; device restarted (%.1f s)' % (gone + back))
        time.sleep(2)
    else:
        print('running now: no answer on USB, so a Bluetooth build (or the bootloader). Flashing directly;')
        print('             changes that build has not saved yet are lost.')

    # 4. the update itself
    print('flashing %s' % os.path.basename(a.package))
    r = subprocess.run([nrfutil, 'dfu', 'serial', '--package', a.package, '-p', a.port, '-b', '115200',
                        '--singlebank', '--touch', '1200'])
    if r.returncode != 0:
        sys.exit('error: adafruit-nrfutil failed (exit %d). The device keeps its old firmware, or waits in its '
                 'bootloader: run the same command again.' % r.returncode)

    # 5. back?
    if wait_for(lambda: os.path.exists(a.port), 60) is None:
        sys.exit('error: flashed, but %s did not come back within 60 s (try --list)' % a.port)
    print('flashed; device is back on %s' % a.port)
    if a.check:
        time.sleep(4)
        info = probe(a.port)
        if info:
            print('running now: USB build, ' + describe(info))
        else:
            print('running now: no answer on USB, which is normal for a Bluetooth image')
    return 0


if __name__ == '__main__':
    sys.exit(main())
