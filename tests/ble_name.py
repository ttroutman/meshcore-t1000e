"""ble_name.py [seconds=8]

Lists nearby MeshCore devices with the name the computer has cached for them and the name they are really
advertising right now. The two differ after a rename until the computer forgets the device, so check the
advertised name before concluding that a rename did not work. Needs: pip install bleak
"""
import asyncio, sys
from bleak import BleakScanner
async def main():
    secs = float(sys.argv[1]) if len(sys.argv) > 1 else 8
    found = await BleakScanner.discover(timeout=secs, return_adv=True)
    n = 0
    for addr, (dev, adv) in found.items():
        names = '%s|%s' % (dev.name, adv.local_name)
        if 'meshcore' in names.lower() or '6e400001' in ' '.join(adv.service_uuids).lower():
            n += 1
            print('id=%s… cached_name=%r advertised_local_name=%r rssi=%s services=%s' % (addr[:8], dev.name, adv.local_name, adv.rssi, [u[:8] for u in adv.service_uuids]))
    print('matching devices: %d of %d seen' % (n, len(found)))
asyncio.run(main())
