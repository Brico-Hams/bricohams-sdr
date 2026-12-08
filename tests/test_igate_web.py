#!/usr/bin/env python3
"""Puente de solo lectura con un iGate LoRa APRS por web (bricohams-rak-aprs igate)."""
import http.server
import importlib.machinery
import importlib.util
import json
import os
import threading

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
BIN = os.path.join(RAIZ, 'files', 'bin')


def cargar(nombre, fichero):
    ldr = importlib.machinery.SourceFileLoader(nombre, os.path.join(BIN, fichero))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader(nombre, ldr))
    ldr.exec_module(m)
    return m


rak = cargar('rakigate', 'bricohams-rak-aprs')

CUERPO = {'datos': b'[]'}


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        assert self.path == '/received-packets.json', self.path
        self.send_response(200)
        self.send_header('Content-Length', str(len(CUERPO['datos'])))
        self.end_headers()
        self.wfile.write(CUERPO['datos'])

    def log_message(self, *a):
        pass


srv = http.server.HTTPServer(('127.0.0.1', 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = 'http://127.0.0.1:%d/' % srv.server_port

POS = 'EA1AAA-7>APRS,WIDE1-1:!4005.00N/00330.00W>pos'
MSG = 'EA1BBB>APRS,WIDE1-1::EA1AAA   :hola{12'
ACK = 'EA1BBB>APRS,WIDE1-1::EA1AAA   :ack12'


class Mqtt:
    def __init__(self):
        self.msgs = []

    def publicar(self, topic, m):
        self.msgs.append((topic, m))
        return True


try:
    # ---------------------------------------------------------------- validación de elementos
    CUERPO['datos'] = json.dumps([
        {'packet': POS, 'rxTime': 't1', 'RSSI': -90, 'SNR': 7.5},
        {'packet': MSG, 'rxTime': 't2', 'RSSI': True, 'SNR': 'x'},
        {'packet': '', 'rxTime': 't3'}, {'packet': 'x' * 513, 'rxTime': 't3'},
        {'packet': 5, 'rxTime': 't3'}, {'packet': POS, 'rxTime': 7}, 'basura', None, {'rxTime': 't'},
    ]).encode()
    ps = rak.paquetes_igate(url)
    assert [p[1] for p in ps] == [POS, MSG], ps
    assert ps[0][0] == ('t1', POS) and ps[0][2] == {'rssi': -90, 'snr': 7.5}
    assert ps[1][2] == {'rssi': None, 'snr': None}

    # ---------------------------------------------------------------- rechazos
    for mala in ('file:///etc/passwd', 'ftp://x', ''):
        try:
            rak.paquetes_igate(mala)
            raise AssertionError('debía rechazar ' + mala)
        except ValueError:
            pass
    CUERPO['datos'] = b'[' + b' ' * 70000 + b']'
    try:
        rak.paquetes_igate(url)
        raise AssertionError('debía rechazar el cuerpo grande')
    except ValueError:
        pass
    CUERPO['datos'] = b'{}'
    try:
        rak.paquetes_igate(url)
        raise AssertionError('debía exigir una lista')
    except ValueError:
        pass

    # ---------------------------------------------------------------- puente
    mqtt = Mqtt()
    chat = rak.ChatAPRS(mqtt)
    puente = rak.PuenteIGate(mqtt, chat, True)
    CUERPO['datos'] = json.dumps([{'packet': POS, 'rxTime': 't1', 'RSSI': -90},
                                  {'packet': MSG, 'rxTime': 't2'}]).encode()
    puente.procesar(rak.paquetes_igate(url), 1000)
    assert [t for t, _ in mqtt.msgs] == ['lora433/APRS'], 'la primera pasada solo va al mapa'

    mqtt.msgs.clear()
    CUERPO['datos'] = json.dumps([{'packet': POS, 'rxTime': 't1'}, {'packet': MSG, 'rxTime': 't2'},
                                  {'packet': MSG, 'rxTime': 't9'}, {'packet': ACK, 'rxTime': 't10'},
                                  {'packet': 3}]).encode()
    n = puente.procesar(rak.paquetes_igate(url), 1001)
    assert n == 2, n
    chats = [m for t, m in mqtt.msgs if t == 'aprs/CLIENT']
    assert len(chats) == 1 and chats[0]['message'] == 'hola', 'el mensaje nuevo llega una vez (duplicado y ack ignorados)'

    mqtt.msgs.clear()
    assert puente.procesar(rak.paquetes_igate(url), 1002) == 0 and not mqtt.msgs, 'sin novedades no publica'

    # ---------------------------------------------------------------- APRS-IS de solo lectura
    lector = rak.APRSISLectura('127.0.0.1', 1, 'N0CALL', '-1', 'm/10')
    assert lector.activo() is True and lector.enviar('N0CALL>APRS:>x') is False and lector.enviados == 0
finally:
    srv.shutdown()

# OpenWebRX+ forgets the APRS map on restart: the bridge restarts with it and resends the iGate's stations
with open(os.path.join(RAIZ, 'files', 'systemd', 'bricohams-igate-aprs.service'), encoding='utf-8') as f:
    unidad = f.read()
assert 'PartOf=openwebrx.service' in unidad and 'WantedBy=multi-user.target openwebrx.service' in unidad
assert 'After=network-online.target mosquitto.service openwebrx.service' in unidad
assert 'ExecStartPre=/bin/sleep 30' in unidad, 'espera a que OpenWebRX+ se suscriba a MQTT'
with open(os.path.join(RAIZ, 'install.sh'), encoding='utf-8') as f:
    assert 'systemctl reenable bricohams-igate-aprs' in f.read(), 'crea el enlace con openwebrx en estaciones ya instaladas'

print('OK test_igate_web')
