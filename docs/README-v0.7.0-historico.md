# OpenWebRX-DSD-NEO-Plugin v0.7.0-experimental
Debian 13 / OpenWebRX+ 1.2.133 e 1.2.134.
Base funcional v0.6.1: DMR, P25 P1, detecção P25 P2, NXDN48 e ganho +3 dB
confirmados pelo operador. NXDN96 e áudio aberto P25 P2 ainda pendentes.
A v0.7.0 acrescenta YSF NEO convencional (System Fusion), sem alterar
o decoder YSF original, DMR, P25, NXDN, TETRA ou codecserver.

## Modo YSF NEO
- Preset -fy, discriminador FM 48 kHz PCM S16LE mono, áudio esperado
  mono 8 kHz; IF +/-6250 Hz, igual ao filtro YSF original.
- API local autenticada por sessão, somente eventos call.
- Campo src_text / tg_text (texto de origem/destino), service_label,
  kind e elapsed_ms, somente quando o decoder fornecer.
- DG-ID não lido pela implementação YSF do commit fixado. Não inferir.
- Não promete Wires-X, GPS, mensagens de dados ou detecção de criptografia.
- Sem chaves e sem trunk following; não substitui binários existentes.
- O painel não guarda histórico; desaparece ao trocar de modo.
- Ganho NXDN de 3 dB preservado (ou opção anterior).
- Não precisa recompilar o DSD-NEO.

## Instalação no servidor atual
Pré-validação sem parar:
    /opt/dsd-neo-stereo-runtime/bin/dsd-neo --no-config --frontend none -fy -i - -s 48000 -o - --print-config | grep '^decode'

Esperado decode = "ysf". Se não aparecer, não pare OpenWebRX.
Extraia em /opt mantendo a pasta v0.6.1.

    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.6.1
    bash check.sh
    bash uninstall.sh

Se OK:
    systemctl stop openwebrx
    bash uninstall.sh --apply
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.7
    bash install.sh --nxdn-gain-db 3 --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo --p25p2-binary /opt/dsd-neo-p25p2-runtime/bin/dsd-neo

Se dry-run OK:
    bash install.sh --apply --nxdn-gain-db 3 --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo --p25p2-binary /opt/dsd-neo-p25p2-runtime/bin/dsd-neo
    bash check.sh
    systemctl start openwebrx

Ctrl+F5; selecione YSF NEO em um canal de teste autorizado.
Preserve opções anteriores se diferentes dos padrões.
O JSON GPS existente em /etc/openwebrx-dsd-neo/gps_radios.json permanece.
A versão 0.7 não é um instalador do zero completo.

## Homologação
Confirmar voz clara, indicativo se decodificado, duração, destino,
troca de modo, sessões simultâneas e encerramento de processo.
Teste também os modos originais e NXDN com ganho +3 dB.
Não houve RF real YSF neste ambiente.

## Retorno
Com serviço parado, desinstale 0.7 e reinstale da pasta v0.6.1
com os mesmos parâmetros dos binários e ganho de 3 dB.
Consulte docs/ROADMAP.md e docs/V0.7-YSF.md.
