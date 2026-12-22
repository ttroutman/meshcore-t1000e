# meshcore-t1000e

**Problem:** on a busy mesh, a SenseCAP T1000-E running the
[MeshCore](https://github.com/meshcore-dev/MeshCore) v1.19.0 companion rewrites two files in its flash every time it
hears an advert from one of its contacts. That holds up the radio for about 2 seconds and wears the flash. It can also
[go deaf after some hours](https://github.com/meshcore-dev/MeshCore/issues/4120),
[hang on a reboot](https://github.com/meshcore-dev/MeshCore/issues/1780) or
[stop at boot](https://github.com/meshcore-dev/MeshCore/issues/3992).

**Fix:** this build saves what it hears every 6 hours and before a reboot or power-off. Your own edits still save after
5 seconds. It restarts the radio after 10 minutes without a packet and a frozen chip after 30 seconds, and switches off
at 3.4 V. The cost: a crash loses what it heard since the last save.

**For:** a T1000-E used with a phone, on the US preset (910.525 MHz, SF7). Elsewhere,
[change the frequency first](docs/firmware-patches.md#settings-to-change). Not for repeaters or other boards.

## Does it work?

Tested on one T1000-E on a live mesh ([details](docs/firmware-patches.md#tests)):

| Part | Result |
|---|---|
| Flash writes | None in 15 minutes, with 7 adverts from contacts and 4 new contacts. Stock: about 15 page erases per advert |
| Saving before a reboot | Contacts held only in memory were all there afterwards |
| Radio restart | Worked: radio stopped on purpose, hearing packets 3 seconds after the restart |
| Reboots, Bluetooth test build | 12 of 12 came up |
| Low-battery switch-off | Counts low readings correctly. The switch-off itself is untested |
| A real freeze, use from a phone, battery life | Untested |

## Build and flash

Needs a Mac, Python 3.13, a USB data cable and a T1000-E that already runs MeshCore. Once:

```sh
git clone https://github.com/ttroutman/meshcore-t1000e.git && cd meshcore-t1000e
python3.13 -m venv .venv
.venv/bin/pip install platformio adafruit-nrfutil meshcore bleak
```

Then, each time:

```sh
scripts/build.sh                             # images go to out/
.venv/bin/python scripts/flash.py --list     # shows <port>
.venv/bin/python scripts/flash.py --port <port> out/t1000e_companion_radio_ble-*.zip
```

Settings, contacts and channels stay.

**Check it:** `.venv/bin/python tests/ble_name.py` lists it as `MeshCore-<name>`.

**Back to stock** (untested): open [MeshCore's flasher](https://flasher.meshcore.io/), pick the T1000-E, then Companion
Bluetooth. Stock reads the same files. Don't use Erase, it wipes the node's identity.

More: [what each patch does](docs/firmware-patches.md), [bench tests](docs/firmware-patches.md#tests),
[newer MeshCore versions](docs/firmware-patches.md#newer-meshcore-versions).

## Credits

Built on MeshCore by Scott Powell and contributors
([MIT license](https://github.com/meshcore-dev/MeshCore/blob/main/license.txt)), with code or findings from
[liamcottle](https://github.com/liamcottle), [weebl2000](https://github.com/weebl2000),
[joshhildebrand](https://github.com/joshhildebrand), [MarkRose](https://github.com/MarkRose),
[alexsporn](https://github.com/alexsporn), [luisbaker](https://github.com/luisbaker),
[nf8080](https://github.com/nf8080) and [janis17ais](https://github.com/janis17ais).
