# OpenWebRX-DSD-NEO-Plugin v0.5.2-experimental
Debian 13 / OpenWebRX+ 1.2.133 e 1.2.134.

Gerenciamento GPS local exclusivamente via SSH, sem interface web
administrativa. Mantém DMR estéreo e P25 P1 mono da v0.5.0, GPS da v0.5.1
e os decodificadores originais. Não requer recompilar DSD-NEO.
P25 Phase 2 e investigação BrokenPipe continuam pendentes.

## Atualização v0.5.1 (migrar ANTES de remover)
Extraia o pacote em /opt. A nova pasta é OpenWebRX-DSD-NEO-Plugin-v0.5.2.

    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.5.1
    bash check.sh
    cat /usr/lib/python3/dist-packages/csdr/module/dsd_neo_config.py
    bash uninstall.sh

Com a v0.5.1 ainda instalada, em outro diretório:

    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.5.2
    bash gps-manager.sh migrate
    bash gps-manager.sh list

A migração copia as autorizações existentes, verifica SHA-256 do
arquivo de configuração contra o manifesto da v0.5.1 e recusa sobrescrever
cadastro existente. Caso existam zero unidades cadastradas, o resultado
da migração é um cadastro vazio. Não utilize IDs descobertos de terceiros
sem autorização. Não execute init no lugar de migrate se houver cadastros.

Somente após conferir a lista:

    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.5.1
    systemctl stop openwebrx
    bash uninstall.sh --apply
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.5.2
    bash install.sh --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo

Se dry-run OK:

    bash install.sh --apply --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo
    bash check.sh
    systemctl start openwebrx

Preserve parâmetros não padrão da instalação anterior (--max-sessions
e --no-metadata, se aplicáveis). As opções --gps-radio e --gps-p25-radio
foram substituídas por gps-manager.sh. Ctrl+F5 no navegador.

## Comandos SSH
Executar como root a partir da pasta v0.5.2:

    bash gps-manager.sh list
    bash gps-manager.sh add dmr 1001 400000000 --name "Unidade A"
    bash gps-manager.sh add p25 2002 410000000 --name "Unidade B"
    bash gps-manager.sh remove dmr 1001 400000000

Os IDs e frequências acima são exemplos, não cadastros reais. Use somente
equipamentos próprios/autorizados. O slot não é cadastrado; a chave é
família + Radio ID + frequência inteira em Hz. O nome é uma etiqueta
administrativa listada no SSH; não é transmitido ao painel.
Sem reiniciar serviço após add/remove; o módulo lê o cadastro no próximo
evento de telemetria. A revisão do cadastro invalida posições de tela
anteriores na próxima atualização do painel. Informação já visualizada
por um cliente não pode ser retirada retroativamente.

## Arquivo persistente
/etc/openwebrx-dsd-neo/gps_radios.json
Gerido exclusivamente pelo script, com lock e substituição atômica.
O arquivo não contém coordenadas nem histórico, apenas cadastro.
O diretorio e arquivo são de root, sem escrita por usuário comum.
O serviço pode ler o cadastro (0644). Não editar manualmente.
Arquivo ausente, corrompido ou permissões inseguras: descoberta sem
coordenadas, mesmo se existiam autorizações anteriores; falha fechada.
O instalador não inclui o cadastro no manifesto de integridade e não o
remove ao desinstalar. check.sh valida o cadastro separado.
Para instalação nova, sem versão a migrar, use bash gps-manager.sh init.

## Rollback
A v0.5.1 ainda utiliza parâmetros --gps-radio e --gps-p25-radio.
Antes de migrar, guarde a configuração antiga e verifique os argumentos
originais. Caso seja necessário voltar, pare o serviço, desinstale
v0.5.2 e reinstale v0.5.1 com os parâmetros originais. O JSON continua
salvo em /etc sem afetar a v0.5.1. Alterações recentes do cadastro precisam
ser reaplicadas explicitamente com os parâmetros antigos se o operador
quiser incorporá-las à v0.5.1.

## Limitações
GPS real P25 e exibição GPS DMR seguem pendentes de homologação em RF.
Descoberta automática não autoriza a exibição de coordenadas de rádios
desconhecidos. A proteção contra retune da v0.5.1 continua; alternar FM
e voltar ao modo NEO em caso de troca de frequência.
