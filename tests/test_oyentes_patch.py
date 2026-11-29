#!/usr/bin/env python3
"""bricohams-owrx-oyentes: sin bloqueo, sin oyentes fantasma y con paradas repetidas de direwolf seguras."""
import importlib.machinery
import importlib.util
import os
import tempfile
import threading
import time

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
        CpuUsageThread.getSharedInstance().remove_client(self)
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


DIREWOLF = '''import os
import threading


class DirewolfModule(Base):
    def __init__(self):
        self.process = None
        self.tcpSource = None
        self.direwolfConfigPath = "/nonexistent/bh-test"
        self.direwolfConfig = None
        super().__init__()

    def stop(self):
        if self.process is not None:
            self.process.terminate()
            self.process.wait()
            self.process = None
        try:
            os.unlink(self.direwolfConfigPath)
        except Exception:
            pass
        self.direwolfConfig.unwire(self)
        self.direwolfConfig = None
        self.reader.stop()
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


class Cpu:
    @staticmethod
    def getSharedInstance():
        return Cpu()

    def remove_client(self, c):
        c.cpu_libre = True


class Cola:
    def put(self, data, block):
        raise Full()


CON = m.CAMBIOS['connection.py']
DIR = m.CAMBIOS[os.path.join('aprs', 'direwolf.py')]


def cliente(codigo):
    ns = {'logger': Log(), 'Full': Full, 'Dsp': Dsp, 'CpuUsageThread': Cpu}
    exec(compile(codigo, 'connection.py', 'exec'), ns)
    c = ns['Receiver']()
    c.conn, c.dsp, c.dspLock = Conn(), None, threading.Lock()
    c.removed = c.stopped = c.cpu_libre = False
    c.multithreadingQueue = Cola()
    return c


def bloqueado(f):
    h = threading.Thread(target=f, daemon=True)
    h.start()
    h.join(2)
    return h.is_alive()


c = cliente(ORIGINAL)
assert bloqueado(c.getDsp) and not c.removed, 'el original debe reproducir el bloqueo'

c = cliente(m.poner(ORIGINAL, CON))
assert not bloqueado(c.getDsp), 'con el parche getDsp() termina'
assert c.conn.closed, 'la conexión queda cerrada'
assert not bloqueado(c.handleClose) and c.removed and c.stopped and c.dsp is None, 'limpieza completa'

c = cliente(m.poner(ORIGINAL, CON))
with c.dspLock:
    assert not bloqueado(lambda: c.mp_send('x')) and c.conn.closed, 'mp_send() con la cola llena tampoco se bloquea'

class DspRoto:
    def stop(self):
        raise RuntimeError('decoder failed to stop')


def cerrar_con_dsp_roto(codigo):
    c = cliente(codigo)
    c.dsp = DspRoto()
    try:
        c.handleClose()
    except RuntimeError:
        pass
    return c.removed and c.cpu_libre


assert not cerrar_con_dsp_roto(ORIGINAL), 'el original no libera al oyente si falla el decodificador'
assert cerrar_con_dsp_roto(m.poner(ORIGINAL, CON)), 'con el parche se libera igualmente'


class Base:
    pass


class Proceso:
    def __init__(self):
        self.paradas = 0

    def terminate(self):
        self.paradas += 1

    def wait(self):
        time.sleep(0.2)                 # leaves time for the other stop() to come in


class Config:
    def __init__(self):
        self.bajas = 0

    def unwire(self, s):
        self.bajas += 1


class Lector:
    def stop(self):
        pass


def parar_direwolf(codigo, simultaneas):
    ns = {'Base': Base}
    exec(compile(codigo, 'direwolf.py', 'exec'), ns)
    d = ns['DirewolfModule']()
    d.process, d.direwolfConfig, d.reader = Proceso(), Config(), Lector()
    proceso, config, errores = d.process, d.direwolfConfig, []

    def parar():
        try:
            d.stop()
        except Exception as e:
            errores.append(e)

    hilos = [threading.Thread(target=parar, daemon=True) for _ in range(2)]
    for h in hilos:
        h.start()
        if not simultaneas:
            h.join(3)
    for h in hilos:
        h.join(3)
        assert not h.is_alive(), 'stop() no se bloquea'
    return errores, proceso.paradas, config.bajas


for simultaneas in (False, True):
    assert parar_direwolf(DIREWOLF, simultaneas)[0], 'el original falla con dos paradas'
    assert parar_direwolf(m.poner(DIREWOLF, DIR), simultaneas) == ([], 1, 1), 'con el parche para una sola vez'

with tempfile.TemporaryDirectory() as tmp:
    os.environ['OWRX_OYENTES_DIR'] = tmp
    os.mkdir(os.path.join(tmp, 'aprs'))
    originales = {'connection.py': ORIGINAL, os.path.join('aprs', 'direwolf.py'): DIREWOLF}

    def guardar(n, t):
        with open(os.path.join(tmp, n), 'w', encoding='utf-8', newline='') as f:
            f.write(t)

    def leer():
        r = {}
        for n in originales:
            with open(os.path.join(tmp, n), encoding='utf-8', newline='') as f:
                r[n] = f.read()
        return r

    for n, texto in originales.items():
        guardar(n, texto)
    assert m.main(['-q']) == 0
    parcheados = leer()
    assert all(parcheados[n] == m.poner(originales[n], m.CAMBIOS[n]) != originales[n] for n in originales)
    assert m.main(['-q']) == 0 and leer() == parcheados, 'idempotente'
    assert m.main(['-q', '--quitar']) == 0 and leer() == originales, 'reversible'
    # upgrade from the first version, which only changed send() and mp_send()
    v1 = ORIGINAL
    for vieja, nueva in CON[:2]:
        v1 = v1.replace(vieja, nueva)
    guardar('connection.py', v1)
    assert m.main(['-q']) == 0 and leer() == parcheados, 'actualiza la primera versión'
    # unknown code in one file: that file is left alone and the other one is still patched
    m.main(['-q', '--quitar'])
    cambiado = ORIGINAL.replace('except Full:', 'except (Full, OSError):')
    guardar('connection.py', cambiado)
    assert m.main([]) == 1 and m.main(['-q']) == 0
    assert leer() == {**parcheados, 'connection.py': cambiado}, 'código desconocido: no se toca'

with open(os.path.join(RAIZ, 'install.sh'), encoding='utf-8') as f:
    instalador = f.read()
assert '/etc/apt/apt.conf.d/99bricohams-owrx-oyentes' in instalador, 'gancho de apt en el instalador'
print('OK oyentes')
