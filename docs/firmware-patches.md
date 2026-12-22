# What the patches do

Base: MeshCore `companion-v1.19.0` (a2921870). `scripts/build.sh` applies `patches/` in order.

| Patch | What it does | Source |
|---|---|---|
| 0001, 0002 | 30-second hardware watchdog | liamcottle, weebl2000. In MeshCore's `dev` branch |
| 0003 | 256-byte serial buffer, so GPS sentences aren't cut | liamcottle. In `dev` |
| 0004, 0005 | Starts receiving again after a radio settings change | joshhildebrand, [#4037](https://github.com/meshcore-dev/MeshCore/pull/4037). In `dev` |
| 0006 | US preset as the built-in default. The radio starts on it at every boot, and some units fail calibration at the stock 869.618 MHz | This repo, for [#3992](https://github.com/meshcore-dev/MeshCore/issues/3992) |
| 0007 | GPS power pins low when off ([#4079](https://github.com/meshcore-dev/MeshCore/pull/4079)), 150 ms power-up delay ([#1894](https://github.com/meshcore-dev/MeshCore/pull/1894)), ignores adverts with no type (in `dev`), steady tunes ([#4143](https://github.com/meshcore-dev/MeshCore/pull/4143)) | weebl2000, alexsporn, MarkRose, luisbaker |
| 0008 | Storage, low battery and receive watchdog, below. Includes [#4141](https://github.com/meshcore-dev/MeshCore/pull/4141) and the rest of #4143 | This repo, luisbaker |
| 0009 | Turns 0008 on for the T1000-E and adds the bench builds | This repo |

The pull requests in 0007 and 0008 were still open on 2026-12-20.

## Patch 0008

**Storage.** One contacts file, three delays: your edits 5 seconds, learned paths and room sync 30 minutes, adverts
6 hours. A later change never pushes a save back. The adverts kept for "Share" live in memory (18 KB) and are written
with the 6-hour save. A reboot or power-off from the app, the command line, the button or a low battery writes
everything first. The file formats are unchanged.

**Low battery.** Switches off after 5 readings in a row below 3.4 V, 8 seconds apart. Never on USB power.

**Receive watchdog.** After 10 minutes without a packet it sets the radio up again, which takes 0.35 seconds. On a mesh
that is quiet for longer it does this every 10 minutes, harmlessly.

`get diag` on the command line shows the counters since boot: contact saves (`cs`), advert file writes (`bw`), radio
restarts done/failed (`rr`) and free memory (`hf`).

## Settings to change

- **Region:** `LORA_FREQ` and `LORA_SF` in patch 0006, for both builds. Patch 0009 repeats those lines, and
  `EXPECTED_TREE` in `scripts/build.sh` has to match; the script prints the new value.
- **Receive gain:** `set radio.rxgain on`. The v1.19.0 companion turns this radio's boosted gain off at boot
  ([#3864](https://github.com/meshcore-dev/MeshCore/pull/3864)). By the datasheet it is worth about 2 dB for about 2 mA.
- **`agc.reset.interval`:** leave it at 0, the default. Other values stop some radios sending
  ([#4139](https://github.com/meshcore-dev/MeshCore/issues/4139), reported on an X1).
- **Bluetooth PIN:** 123456 until you change it in the app.

## Tests

On one T1000-E, 2026-12-20, hearing 25 to 40 packets a minute. The scripts are in `tests/`; the `bench_` ones need
an image from `scripts/build.sh --bench`, which has short timers. Never leave a bench image on a device in use.

| Test | Result |
|---|---|
| Stock with counters, 105 contacts | Per advert from a contact: contacts file 1.1 to 1.2 s and 8 to 9 page erases, advert file 1.0 to 1.1 s and 6 to 7. Erases are counted in the flash cache and agree with the time taken |
| `soak.py`, 15 minutes | 7 adverts from contacts, 4 new contacts, no writes, no restarts, free memory level |
| `reboot_persist.py`, `bench_reboot_flush.py` | Unsaved contacts and their adverts survived a reboot |
| `bench_save_schedule.py` | All three delays as designed, one write |
| `bench_rx_watchdog.py` | Radio put in standby: nothing for 42 s, restart at 45 s (bench timer), packets by 48 s |
| `bench_quiet_frequency.py` | 5 restarts in 4 minutes on an empty frequency, none failed, reception normal afterwards |
| `bench_ble_reboots.py` | 12 of 12, on USB power |
| Low battery | With the limit raised to 5 V and the switch-off disabled, it tripped every 40 s as it should |

About 40 adverts from contacts an hour were heard, so stock erases roughly 15,000 pages a day. Spread evenly over the
25 pages of that storage, that is about 600 a day each; the chip is rated for at least 10,000.

Not tested: the low-battery switch-off on a real battery, a real freeze, use from a phone over Bluetooth, battery life,
current when off, and coming from Meshtastic.

## Left out

- [#4105](https://github.com/meshcore-dev/MeshCore/pull/4105), record checks on loading: large, new, and could drop good
  records. 0008 only repairs names and path lengths that would overrun.
- [#4122](https://github.com/meshcore-dev/MeshCore/pull/4122), restart on a header error: too little evidence yet.
- [#4142](https://github.com/meshcore-dev/MeshCore/pull/4142), battery readings: one day old. The 5 readings in a row
  cover the same case.
- A newer bootloader: it needs an erase, and a failed update is harder to recover.

## Newer MeshCore versions

Once a release contains 0001 to 0005, drop them. Change `BASE_COMMIT` and `VERSION` in `scripts/build.sh`, run it, fix
the patch it stops on, and set `EXPECTED_TREE` to the value it prints.
