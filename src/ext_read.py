"""
Read telemetry data by means of UT260 UART
"""

import time
import logging
from crc8 import crc8
from typing import Any
from collections.abc import Callable
from dmmpy.adapters.ft260_uart import find_uart, uart_init, UARTReceiver, PARITY_ODD

log = logging.getLogger('TEST')

def uart_open() -> 'hid.device'|None:
    """Open and initialize UART device"""
    dev = find_uart()
    if dev is None:
        log.error('FT260 UART not found')
        return None
    uart_init(dev, 19200, PARITY_ODD)
    return dev

def msg2dict(m : bytes) -> dict[str,int]|None:
    """Convert message to dictionary validating its checksum"""
    try:
        m = m.strip().decode()
        if m[:2] != '##':
            log.debug('bad message prefix: %s', m)
            return None
        d = dict()
        for e in m[2:].split(','):
            k, v = e.split(':')
            d[k] = int(v, base=10 if len(k) > 1 else 16)
        if '' not in d:
            log.debug('no checksum in %s', m)
            return None            
        if d[''] != crc8(m[:-2]):
            log.debug('invalid checksum: ' + m)
            return None
        del d['']
        return d
    except Exception as e:
        log.debug('bad message: %s', m)
        log.debug(e, exc_info=True)
        return None

def receive(
        dev      : 'hid.device',
        callback : Callable[dict[str,int], Any],
        timeout  : float = 3
    ) -> Any:
    """
    Receives messages calling callback until it returns value evaluating to True.
    Returns that value or None if exited on timeout.
    """
    buff = b''
    wait = timeout
    idle_delay = .1
    with UARTReceiver(dev) as receiver:
        while True:
            time.sleep(idle_delay)
            wait -= idle_delay
            buff += bytes(receiver.get())
            if buff[-1:] == b'\r':
                for l in buff.split(b'\r'):
                    if l and (d := msg2dict(l)):
                        wait = timeout
                        if res := callback(d):
                            return res
                buff = b''
            if wait <= 0:
                return

def receive_one(
        dev      : 'hid.device',
        skip     : int = 0,
        timeout  : float = 3
    ) -> dict[str,int]:
    """
    Receive one message optionally skipping the given number of messages.
    Returns it converted to dict or None on timeout.
    """
    def callback(d : dict[str,int]):
        nonlocal skip
        if skip:
            skip -= 1
            return None
        return d
    return receive(dev, callback, timeout)

if __name__ == '__main__':
    import sys

    def receive_and_print():
        dev = uart_open()
        if dev is None:
            return -1
        def callback(d : dict[str,int]):
            print(d)
        if not receive(dev, callback):
            log.error('receive timeout')
            return -1
        assert False

    def receive_and_print_one():
        dev = uart_open()
        if dev is None:
            return -1
        if d := receive_one(dev):
            print(d)
            return 0
        else:
            log.error('receive timeout')
            return -1

    logging.basicConfig(format='%(message)s', level=logging.DEBUG)
    try:
        res = receive_and_print_one() if '--once' in sys.argv else receive_and_print()
    except KeyboardInterrupt:
        res = 1
    sys.exit(res)
