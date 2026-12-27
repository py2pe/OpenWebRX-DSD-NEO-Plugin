# OpenWebRX-DSD-NEO-Plugin v0.10.0-experimental

Debian 13, OpenWebRX+ 1.2.133/1.2.134.
Base v0.9.3 validada pelo operador (TETRA UL, duplex, vizinhas e quatro TS).
Novo modo **dPMR NEO**, convencional FDMA/4FSK de 6,25 kHz:
FM discriminado PCM16 mono 48 kHz -> DSD-NEO -fm -> PCM mono 8 kHz.
O painel exibe dial strings, IDs, tipo, scrambling, emergência, duração
e até 20 chamadas recentes com Limpar. Não confundir dPMR com NXDN.
Sem GPS e sem Color Code ao vivo nesta versão; o commit fixado não expõe
CC dPMR no tópico call. Dados e áudio reais precisam de validação RF.

Não há novo build nesta atualização: usa os três runtimes já construídos,
incluindo TETRA schema 2 em /opt/dsd-neo-tetra-runtime-v0.9.3.
Preserva GPS registrado de DMR/P25, panel TETRA e modos originais.
M17 NEO não será desenvolvido por decisão do operador; M17 nativo intacto.

## Pré-teste com sistema funcionando
    /opt/dsd-neo-stereo-runtime/bin/dsd-neo --no-config --frontend none -fm -i - -s 48000 -o - --print-config | grep '^decode'

Esperado decode = "dpmr". Não parar o serviço se a prova falhar.
    cd /opt
    tar -xzf OpenWebRX-DSD-NEO-Plugin_v0.10.0-experimental.tar.gz

## Atualização
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.9.3
    bash check.sh
    bash uninstall.sh

Se OK:
    systemctl stop openwebrx
    bash uninstall.sh --apply
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.10
    bash install.sh

Se dry-run OK:
    bash install.sh --apply
    bash check.sh
    systemctl start openwebrx

Preservar parâmetros personalizados da versão anterior, se diferentes dos
padrões. Ctrl+F5. Sintonizar em FM, selecionar dPMR NEO, verificar áudio,
ID e atividade. Se alterar a frequência, voltar a FM e dPMR NEO para
renovar a telemetria (proteção contra atribuição incorreta de chamada).
Se falhar, com serviço parado, remover v0.10 e reinstalar v0.9.3
com seus parâmetros anteriores; não há runtime novo a remover.

## Próximos passos
Detector auxiliar de protocolo, sem troca automática do modo; depois
regressões, documentação, instalador para máquina limpa e publicação GitHub.
Ver docs/ROADMAP.md e docs/V0.10-DPMR.md.
