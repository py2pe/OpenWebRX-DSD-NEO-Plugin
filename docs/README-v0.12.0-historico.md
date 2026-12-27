# OpenWebRX-DSD-NEO-Plugin v0.12.0-experimental

Debian 13 · OpenWebRX+ 1.2.133 / 1.2.134
Base v0.11.0 validada pelo operador.

## Revisão de GPS multiprotocolo

- DMR LRRP/LOCN e P25 Motorola APX/L3Harris: manter cadastro SSH
  de rádios autorizados, sem alteração do formato do arquivo.
- Validação de protocolo e fase P25 quando indicada no relatório.
- Detecção de lacuna de sequência, duplicata, relatório fora de ordem,
  fix antigo, recepção expirada, divergência de sistema/frequência.
- Contagem de formatos válidos e respeito ao botão Limpar.
- NXDN GPS, D-STAR D-PRS, TETRA LIP: diagnóstico agregado, sem coordenadas
  ou identidades na mensagem de diagnóstico.
- YSF/dPMR: sem assinatura de posições (não há adaptador comprovado).
- M17 NEO e gerenciamento de chaves fora do escopo da v1.0.
- Modos, áudio, GPIO/SDR, runtimes e configurações originais preservados.
  Não é necessário recompilar DSD-NEO.

## Atualização (preservar versão anterior)

    cd /opt
    tar -xzf OpenWebRX-DSD-NEO-Plugin_v0.12.0-experimental.tar.gz
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.11
    bash check.sh
    bash uninstall.sh

Se tudo OK, anotar parâmetros personalizados da instalação atual, incluindo
prefixos diferentes, ganho NXDN e limite de sessões. Reutilizá-los no instalador.

    systemctl stop openwebrx
    bash uninstall.sh --apply
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.12
    bash install.sh

Se dry-run OK:

    bash install.sh --apply
    bash check.sh
    systemctl start openwebrx
    systemctl status openwebrx --no-pager
    bash gps-manager.sh status

Não executar gps-manager init em um cadastro existente. O arquivo
/etc/openwebrx-dsd-neo/gps_radios.json não é removido no rollback.

Ctrl+F5 no navegador. Testar DMR (GPS/LRRP e estéreo), P25 P1/P2,
TETRA e AUTO DETECT. Para o GPS dos modos demodulados, retune no
mesmo modo continua exigindo alternar FM → NEO para renovar a sessão.
Teste VPN/navegador simultâneo e encerramento de sessão na próxima etapa.

## Rollback
Parar o serviço, remover v0.12 (uninstall.sh --apply), reinstalar v0.11
com os parâmetros anteriores e iniciar o serviço. Não remover os runtimes.

Ver docs/V0.12-GPS-REVIEW.md, docs/ROADMAP.md e docs/TESTES_EXECUTADOS.txt.
