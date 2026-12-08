#!/usr/bin/env python3
"""bricohams-owrx-vigia: reinicia solo con oyentes fantasma repetidos, y pide la pila de hilos solo si se atiende."""
import importlib.machinery
import importlib.util
import os
import tempfile
import time

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
cargador = importlib.machinery.SourceFileLoader('vigia', os.path.join(RAIZ, 'files', 'bin', 'bricohams-owrx-vigia'))
v = importlib.util.module_from_spec(importlib.util.spec_from_loader('vigia', cargador))
cargador.exec_module(v)
cargador = importlib.machinery.SourceFileLoader('oyentes', os.path.join(RAIZ, 'files', 'bin', 'bricohams-owrx-oyentes'))
o = importlib.util.module_from_spec(importlib.util.spec_from_loader('oyentes', cargador))
cargador.exec_module(o)

# decide: two checks in a row with EXCESO or more ghosts, then at most one restart per PAUSA
e = {}
for oyentes, reales, esperado in ((3, 3, None), (20, 4, 'esperar'), (20, 4, 'reiniciar'), (20, 4, 'esperar'), (20, 4, 'esperar')):
    accion, e = v.decidir(oyentes, reales, e, 1000.0)
    assert accion == esperado, (oyentes, reales, accion, esperado)
assert v.decidir(20, 4, e, 1000.0 + v.PAUSA)[0] == 'reiniciar', 'después de la pausa vuelve a reiniciar'
assert v.decidir(20, 4, {'seguidas': 1}, 0)[0] == 'reiniciar'
assert v.decidir(8, 4, {'seguidas': 5}, 0)[0] is None, 'menos de EXCESO fantasmas: nada'
assert v.decidir(5, 9, {'seguidas': 5}, 0)[1]['seguidas'] == 0, 'más conexiones que oyentes (mapas): nada'

with tempfile.TemporaryDirectory() as tmp:
    # /proc/net/tcp format: established (01) connections whose local port is 8073 (0x1F89)
    tcp = os.path.join(tmp, 'tcp')
    with open(tcp, 'w') as f:
        f.write('  sl  local_address rem_address   st\n'
                '   0: 0100007F:1F89 0100007F:A001 01 x\n'
                '   1: 0100007F:1F89 0100007F:A002 01 x\n'
                '   2: 00000000:1F89 00000000:0000 0A x\n'
                '   3: 0100007F:0050 0100007F:A003 01 x\n')
    assert v.conexiones(8073, (tcp, os.path.join(tmp, 'missing'))) == 2

    # the signal is sent only when the running process started after the faulthandler line was added
    main = os.path.join(tmp, '__main__.py')
    v.MAIN = main
    with open(main, 'w', encoding='utf-8', newline='\n') as f:
        f.write('import signal\ndef run():\n    for sig in [signal.SIGINT, signal.SIGTERM]:\n        pass\n')
    assert not v.atiende_senal(os.getpid()), 'sin el parche no se manda la señal'
    os.environ['OWRX_OYENTES_DIR'] = tmp
    original = 'import signal\n\n\ndef run():\n' + o.CAMBIOS['__main__.py'][0][0] + '        pass\n'
    with open(main, 'w', encoding='utf-8', newline='\n') as f:
        f.write(original)
    o.main(['-q'])
    parcheado = open(main, encoding='utf-8').read()
    assert parcheado.count(o.M.strip()) == 2 and 'faulthandler.register(signal.SIGUSR1, all_threads=True)' in parcheado
    compile(parcheado, main, 'exec')
    os.utime(main, (time.time() + 60, time.time() + 60))
    assert not v.atiende_senal(os.getpid()), 'proceso arrancado antes del parche: no se manda la señal'
    os.utime(main, (time.time() - 3600, time.time() - 3600))
    if os.path.isdir('/proc/%d' % os.getpid()):
        assert v.atiende_senal(os.getpid()), 'proceso arrancado después del parche: sí'
    o.main(['-q', '--quitar'])
    assert open(main, encoding='utf-8', newline='').read() == original, 'reversible'

with open(os.path.join(RAIZ, 'install.sh'), encoding='utf-8') as f:
    instalador = f.read()
assert 'bricohams-owrx-vigia.timer' in instalador, 'el instalador activa el temporizador'
print('OK vigia')
