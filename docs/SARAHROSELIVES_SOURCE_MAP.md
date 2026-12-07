# Fuentes SarahRoseLives aplicables a BricoHams SDR y OpenWebRX+

Fecha: 2026-12-07. Se propone que BricoHams SDR/OpenWebRX+ proporcione el receptor y la UI web, mientras BricoHam Remote Station gestione CAT, audio, roles y PTT con sus propios controles. Esta ficha registra fuentes y licencia; no incorpora código upstream.

| Fuente | Uso identificable | Licencia | Tratamiento |
|---|---|---|---|
| [dsd-neo](https://github.com/SarahRoseLives/dsd-neo) | Fork de arancormonk/dsd-neo; decodificador modular de voz digital: DMR, P25, NXDN, YSF, D-Star, M17 y otros. | GPL-3.0. | Fijado como submódulo separado en external/dsd-neo, upstream commit 31250211a41ab45f2763fc4f50b07900359cc6d8; usar como servicio RX aislado, auditar licencias/dependencias/codec y no fusionar al núcleo. |
| [OP25MCH](https://github.com/SarahRoseLives/OP25MCH) | Cabezal de control móvil para OP25. | Metadata MIT. | Reutilizar UI solo después de comprobar origen upstream, aviso de copyright y licencia de cada fichero. |
| [Pocket25](https://github.com/SarahRoseLives/Pocket25) | Cliente Android P25/trunking, RTL-SDR USB y RTL_TCP; usa DSD-Neo. | GPL-3.0. | App/proceso GPL independiente si se adopta. |
| [AirScope](https://github.com/SarahRoseLives/AirScope) | Receptor SDR de AM, ACARS y ADS-B. | GPL-3.0. | Aplicación RX separada; revisar drivers y dependencias. |
| [InmarScope](https://github.com/SarahRoseLives/InmarScope) | Decoder Inmarsat L-band multi-SDR. | GPL-3.0. | Aplicación separada; no decoder QO-100 ni firmware. |
| [PocketAERO](https://github.com/SarahRoseLives/PocketAERO) | Decoder Inmarsat AERO Android/RTL-SDR USB OTG. | GPL-3.0. | Referencia Android/satélite de aviación; no recepción amateur QO-100. |
| [HackTNC](https://github.com/SarahRoseLives/HackTNC) | HackRF AFSK1200/AX.25 KISS/TCP. | Licencia raíz no confirmada. | Solo arquitectura/compatibilidad; no copiar. |
| [rtl_tcp_echo](https://github.com/SarahRoseLives/rtl_tcp_echo) | Utilidad asociada a RTL-TCP. | No confirmada. | Evaluar protocolo/red, no copiar. |

## Integración propuesta OpenWebRX+ ↔ estación remota

- Registrar cada SDR con propietario exclusivo, driver, URI (USB/RTL-TCP/SoapySDR), frecuencia, sample rate, ancho, ganancia, antena, banda y estado.
- OpenWebRX+ se usa como recepción web y fuente de demodulación/audio/stream RX para la estación remota mediante API/interfaz documentada; mantener control de PTT fuera de OpenWebRX+ y desactivado por defecto.
- Evitar abrir el mismo RTL-SDR o SDRplay desde OpenWebRX+ y otra app a la vez. Definir reserva/liberación del dispositivo y recuperación si el proceso cae.
- Decoders DSD/OP25/AirScope/InmarScope se ejecutan como servicios aparte con permisos mínimos; integrar datos/estado por API, no fusionar fuentes GPL en el núcleo del agente remoto.
- Añadir control de acceso, loopback por defecto, autenticación, límites de tasa y logs; no exponer RTL-TCP, CAT o PTT sin autorización.
- QO-100 requiere su cadena RF y SDR planificada; Inmarsat/AERO son fuentes de referencia de procesamiento L-band, no componentes que se conecten directamente a la estación QO-100.

## Código upstream fijado

- `external/dsd-neo` apunta a `SarahRoseLives/dsd-neo` commit `31250211a41ab45f2763fc4f50b07900359cc6d8` (GPL-3.0). La integración queda como fuente aparte; aún no se ha compilado, ejecutado ni conectado a OpenWebRX+ o al agente remoto.