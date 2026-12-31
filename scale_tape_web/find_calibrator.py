"""Finds the calibrator on your network and prints its web address.

    python3 find_calibrator.py               the network this computer is on
    python3 find_calibrator.py 192.168.1     another network, first three numbers
"""
import socket
import sys
import time

PORT = 4210    # same in scale_tape_web.ino


def my_network():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("192.0.2.1", 9))    # sends nothing, only picks the network card
        return s.getsockname()[0].rsplit(".", 1)[0]


def find(network, seconds=3):
    """Ask every address in the network; return those that answer."""
    # shortcut: 254 addresses, name the network by hand if yours is larger
    found = set()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(0.05)
        for _ in range(3):    # UDP packets may get lost
            for host in range(1, 255):
                try:
                    s.sendto(b"SCALE?", (f"{network}.{host}", PORT))
                except OSError:
                    pass
            end = time.monotonic() + seconds / 3
            while time.monotonic() < end:
                try:
                    answer, (address, _port) = s.recvfrom(64)
                except OSError:
                    continue
                if answer == b"ScaleCalibrate":
                    found.add(address)
            if found:
                break
    return sorted(found)


def search():
    """Look in this computer's network, then in the calibrator's own hotspot,
    which is not the main network if there is also a cable."""
    try:
        found = find(my_network())
    except OSError:
        found = []
    return found or find("192.168.4")


if __name__ == "__main__":
    try:
        network = sys.argv[1].rstrip(".") if len(sys.argv) > 1 else my_network()
    except OSError:
        sys.exit("This computer is not connected to a network.")
    print(f"Looking in {network}.1 - {network}.254 ...")
    addresses = find(network)
    for address in addresses:
        print(f"Calibrator found: http://{address}")
    if not addresses:
        sys.exit("Not found. Is it switched on, and on the same Wi-Fi as this computer?\n"
                 "You can always join its hotspot ScaleCalibrate and open http://192.168.4.1")
