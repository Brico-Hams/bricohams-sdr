#!/usr/bin/env python3
"""v5.5 · ADMIN_SOLO_LAN: nginx answers 403 to the admin pages (login, settings, clients, bans…)
for clients outside the local network; the public receiver and APIs are untouched.
OpenWebRX+'s own allow_remote_config does not work behind nginx (it sees every client as 127.0.0.1)."""
import os
import pathlib
import re
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
S = (ROOT / 'install.sh').read_text(encoding='utf-8')
TMPL = (ROOT / 'files/nginx/bricohams-sdr.conf.tmpl').read_text(encoding='utf-8')
FUNC = re.search(r'^nginx_sitio\(\) \{.*?^\}', S, re.S | re.M).group(0)
bash = shutil.which('bash')
assert bash, 'bash needed'


def render(modo, lan=None):
    env = dict(os.environ, MESH_WEB='no')
    env.pop('ADMIN_SOLO_LAN', None)
    if lan is not None:
        env['ADMIN_SOLO_LAN'] = lan
    r = subprocess.run([bash, '-c', FUNC + '\nnginx_sitio "$@"', '_', modo, 'sdr.example.org', '/c.pem', '/k.pem'],
                       input=TMPL, capture_output=True, text=True, encoding='utf-8', env=env, check=True)
    return r.stdout


for modo, servidores in (('admin', 2), ('todo', 2), ('no', 1)):
    for lan in (None, 'yes'):
        out = render(modo, lan)
        assert '#@LAN@' not in out, modo
        assert out.count('geo $bh_red_local {') == 1 and out.count('$bh_admin_fuera {') == 1, modo
        assert out.count('if ($bh_admin_fuera) { return 403; }') == servidores, (modo, out.count('if ($bh_admin_fuera)'))
    out = render(modo, 'no')
    assert 'bh_admin_fuera' not in out and 'bh_red_local' not in out and '#@LAN@' not in out, modo

# the map regex: blocks admin paths only for non-local clients, never the public receiver or APIs
regla = re.search(r'"~(\^0:[^"]+)" 1;', TMPL).group(1)
patron = re.compile(regla)
for uri in ('/login', '/logout', '/pwchange', '/settings', '/settings/general', '/settings/bricohams/meshtastic',
            '/settings/bookmarks/aeropuertos', '/clients', '/ban', '/unban', '/broadcast', '/services', '/imageupload',
            '/files/delete'):
    assert patron.match('0:' + uri), uri
    assert not patron.match('1:' + uri), uri
for uri in ('/', '/status.json', '/map', '/ws/', '/bricohams/', '/bricohams/api/visitas', '/static/plugins/receiver/init.js',
            '/loginx', '/settingsfoo', '/tar1090/', '/camara/mastil/', '/files/'):
    assert not patron.match('0:' + uri), uri

# local ranges: IPv4/IPv6 private, loopback, link-local and CGNAT (Tailscale-like VPNs)
for red in ('127.0.0.0/8 1;', '10.0.0.0/8 1;', '172.16.0.0/12 1;', '192.168.0.0/16 1;', '100.64.0.0/10 1;',
            '::1/128 1;', 'fc00::/7 1;', 'fe80::/10 1;'):
    assert red in TMPL, red
assert 'ADMIN_SOLO_LAN="yes"' in (ROOT / 'bricohams.env.example').read_text(encoding='utf-8')
print('OK test_admin_lan: administración solo desde la red local (403 fuera), receptor público intacto')
