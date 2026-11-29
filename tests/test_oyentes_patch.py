#!/usr/bin/env python3
"""bricohams-owrx-oyentes: sin bloqueo ni oyentes fantasma si el navegador se va al crear el DSP."""
import importlib.machinery
import importlib.util
import os
import tempfile
import threading

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
RUTA = os.path.join(RAIZ, 'files', 'bin', 'bricohams-owrx-oyentes')
cargador = importlib.machinery.SourceFileLoader('bhoyentes', RUTA)
m = importlib.util.module_from_spec(importlib.util.spec_from_loader('bhoyentes', cargador))
cargador.exec_module(m)

# Same send()/mp_send()/getDsp()/stopDsp() structure as OpenWebRX+ 1.2.132
ORIGINAL = '''class Client:
    def send(self, data):
        try:
            if self.conn.send(data):
                return
        except IOError:
            logger.exception("error in Client::send()")
        # either exception happened or connection closed
        logger.warning("other side must have closed connection")
        self.close(error=True)

    def mp_send(self, data):
        if self.multithreadingQueue is None:
            return
        try:
            self.multithreadingQueue.put(data, block=False)
        except Full:
            self.close(error=True)

    def handleClose(self):
        self.close()


class Receiver(Client):
    def close(self, error=False):
        self.stopDsp()
        self.removed = True

    def stopDsp(self):
        with self.dspLock:
            if self.dsp is not None:
                self.dsp.stop()
                self.dsp = None

    def getDsp(self):
        with self.dspLock:
            self.dsp = Dsp(self)
'''


class Dsp:
    def __init__(self, handler):
        self.handler = handler
        handler.send('config')          # DspManager also writes while being built

    def stop(self):
        self.handler.stopped = True


class Conn:
    closed = False

    def send(self, data):
        return False                    # the browser has already gone

    def close(self, socketError=False):
        self.closed = socketError


class Log:
    def warning(self, *a):
        pass
    exception = warning


class Full(Exception):
    pass


class Cola:
    def put(self, data, block):
        raise Full()


def cliente(codigo):
    ns = {'logger': Log(), 'Full': Full, 'Dsp': Dsp}
    exec(compile(codigo, 'connection.py', 'exec'), ns)
    c = ns['Receiver']()
    c.conn, c.dsp, c.dspLock = Conn(), None, threading.Lock()
    c.removed = c.stopped = False
    c.multithreadingQueue = Cola()
    return c


def bloqueado(f):
    h = threading.Thread(target=f, daemon=True)
    h.start()
    h.join(2)
    return h.is_alive()


c = cliente(ORIGINAL)
assert bloqueado(c.getDsp) and not c.removed, 'el original debe reproducir el bloqueo'

c = cliente(m.poner(ORIGINAL))
assert not bloqueado(c.getDsp), 'con el parche getDsp() termina'
assert c.conn.closed, 'la conexión queda cerrada'
assert not bloqueado(c.handleClose) and c.removed and c.stopped and c.dsp is None, 'limpieza completa'

c = cliente(m.poner(ORIGINAL))
with c.dspLock:
    assert not bloqueado(lambda: c.mp_send('x')) and c.conn.closed, 'mp_send() con la cola llena tampoco se bloquea'

with tempfile.TemporaryDirectory() as tmp:
    r = os.environ['OWRX_OYENTES_PY'] = os.path.join(tmp, 'connection.py')

    def guardar(t):
        with open(r, 'w', encoding='utf-8', newline='') as f:
            f.write(t)

    def leer():
        with open(r, encoding='utf-8', newline='') as f:
            return f.read()

    guardar(ORIGINAL)
    assert m.main(['-q']) == 0
    parcheado = leer()
    assert parcheado.count(m.MARCA) == 2
    assert m.main(['-q']) == 0 and leer() == parcheado, 'idempotente'
    assert m.main(['-q', '--quitar']) == 0 and leer() == ORIGINAL, 'reversible'
    # only one of the two places recognised: nothing is written
    cambiado = ORIGINAL.replace('except Full:', 'except (Full, OSError):')
    guardar(cambiado)
    assert m.main([]) == 1 and m.main(['-q']) == 0 and leer() == cambiado, 'código desconocido: no se toca'

with open(os.path.join(RAIZ, 'install.sh'), encoding='utf-8') as f:
    instalador = f.read()
assert '/etc/apt/apt.conf.d/99bricohams-owrx-oyentes' in instalador, 'gancho de apt en el instalador'
print('OK oyentes')
