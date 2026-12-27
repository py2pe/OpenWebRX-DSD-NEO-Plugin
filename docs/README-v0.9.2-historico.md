# OpenWebRX-DSD-NEO-Plugin v0.9.2-experimental
Debian 13 / OpenWebRX+ 1.2.133 e 1.2.134.
Base v0.9.1: modos compactos e TETRA NEO áudio/telemetria básica.
A v0.9.2 traz o monitor TETRA expandido. DMR, P25, NXDN, YSF, D-STAR,
TETRA original e codecserver não mudam.

## Painel TETRA
- Rede verificada: MCC/MNC, LA, CC, portadora e canal de controle DL.
- Modo TMO/DMO, indicação de AIE, algoritmo quando sinalizado.
- Quatro timeslots físicos TMO: uso observado via AACH (FEC, não CRC),
  livre, controle, tráfego ou sem dados; CID/ISSI/destino somente se
  a alocação do mesmo carrier/slot/marcador puder ser associada.
- Relógio TDMA (TN/FN/MN/HF), taxa de AACH aceitos, frames/erros,
  SNR e CFO quando disponíveis; não interpretar CFO como AFC.
- Chamada de áudio selecionada, histórico local limitado a 20 eventos
  de tráfego, botão Limpar e GPS/LIP somente diagnóstico agregado.
- Ainda sem UL calculado, horário de rede e tabela de vizinhos:
  a extensão não implementa esses campos. Sem quatro fluxos de áudio:
  a saída continua mono do decoder. DMO não usa a grade AACH de TMO.

## Construir runtime separado — com OpenWebRX funcionando
    cd /opt
    tar -xzf OpenWebRX-DSD-NEO-Plugin_v0.9.2-experimental.tar.gz
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.9.2
    bash build-tetra-monitor.sh

O script usa o commit já fixado d2f02d879de8e135577a4864c8c90cdcbb75eb0c
em /opt/dsd-neo-src, as dependências existentes em /opt/dsd-neo-runtime/deps
e instala em /opt/dsd-neo-tetra-runtime. Não altera os runtimes anteriores,
nem instala pacotes globais. Recusa prefixo existente. Não parar o serviço
se a compilação/prova falhar. Expõe API só em loopback autenticado.
Esperado: TETRA monitor API schema 1 / four physical slots: OK (silence, not RF)
e TETRA monitor binary ready: /opt/dsd-neo-tetra-runtime/bin/dsd-neo

## Atualização depois do build aprovado
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.9.1
    bash check.sh
    bash uninstall.sh

Se OK:
    systemctl stop openwebrx
    bash uninstall.sh --apply
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.9.2
    bash install.sh

Se dry-run OK:
    bash install.sh --apply
    bash check.sh
    systemctl start openwebrx

Preserve opções anteriores, se diferentes dos padrões.
Ctrl+F5, tune em FM e selecione TETRA NEO. Ao retunar, volte a FM.
Cadastro GPS DMR/P25 em /etc/openwebrx-dsd-neo/gps_radios.json permanece.

## Rollback
Com serviço parado, desinstale v0.9.2 e reinstale v0.9.1
com os parâmetros anteriores. O runtime dedicado não é removido
automaticamente. Não há alteração de rádio, áudio ou chave de criptografia.

## Testes
Veja docs/V0.9.2-TETRA-MONITOR.md. A compilação completa do runtime real
e recepção RF precisam ser verificadas no servidor antes de declarar estável.
