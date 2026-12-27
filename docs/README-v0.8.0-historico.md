# OpenWebRX-DSD-NEO-Plugin v0.8.0-experimental
Debian 13 / OpenWebRX+ 1.2.133 e 1.2.134.
Base funcional v0.7.0: YSF confirmado pelo operador, além de DMR,
P25 P1, detecção P25 P2 e NXDN48 com +3 dB. NXDN96 e áudio aberto P25 P2 pendentes.
A v0.8.0 acrescenta D-STAR NEO, sem substituir os modos originais.

## D-STAR NEO
- Preset -fd, discriminador FM 48 kHz PCM S16LE mono.
- Filtro IF +/-3250 Hz, igual ao modo D-STAR original.
- Áudio esperado mono 8 kHz. Sem ganho adicional do NXDN.
- Telemetria local autenticada por sessão, label D-STAR da API.
- Indicativo/origem, destino, tipo, serviço, duração: somente campos
  textuais disponibilizados pelo decoder e validados.
- D-PRS: kind=10, identidade por indicativo (não DMR ID numérico).
  Recebe posições verificadas, mas publica somente contadores de diagnóstico
  nesta versão. Sem coordenadas, identidade de posição, mapa ou payload bruto.
  O botão Limpar limpa contadores visíveis da sessão no navegador.
  A autorização específica por indicativo fica para a consolidação GPS.
- Não deduz RPT1/RPT2, mensagem de texto ou outros campos que a API
  call não exponha separadamente.
- Sem substituição de binário ou recompilação. NXDN mantém ganho +3 dB.

## Pré-validação no servidor, sem parar o serviço
    /opt/dsd-neo-stereo-runtime/bin/dsd-neo --no-config --frontend none -fd -i - -s 48000 -o - --print-config | grep '^decode'

Esperado decode = "dstar". Se não aparecer, não pare OpenWebRX.

## Atualização
Extraia o pacote em /opt, mantendo a pasta v0.7.

    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.7
    bash check.sh
    bash uninstall.sh

Se OK:
    systemctl stop openwebrx
    bash uninstall.sh --apply
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.8
    bash install.sh --nxdn-gain-db 3 --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo --p25p2-binary /opt/dsd-neo-p25p2-runtime/bin/dsd-neo

Se dry-run OK:
    bash install.sh --apply --nxdn-gain-db 3 --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo --p25p2-binary /opt/dsd-neo-p25p2-runtime/bin/dsd-neo
    bash check.sh
    systemctl start openwebrx

Ctrl+F5, selecione D-STAR NEO em canal de teste autorizado.
Preserve opções anteriores se diferentes dos padrões. Cadastro JSON
DMR/P25 em /etc/openwebrx-dsd-neo/gps_radios.json permanece.
Ainda não é instalador completo do zero.

## Homologação
Confirmar voz clara, indicativo/destino quando recebidos, diagnóstico
D-PRS se houver relatório, alternância de modo e retune, regressões e
sessões simultâneas. Nenhuma recepção real D-STAR testada neste ambiente.

## Rollback
Com serviço parado, desinstale v0.8 e reinstale v0.7 com os mesmos
parâmetros de binários e ganho. Inicie o serviço.
Veja docs/ROADMAP.md e docs/V0.8-DSTAR.md.
