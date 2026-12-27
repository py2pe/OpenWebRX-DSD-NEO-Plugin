# OpenWebRX-DSD-NEO-Plugin v0.5.1-experimental

Debian 13 / OpenWebRX+ 1.2.133 e 1.2.134.
Base de campo v0.5.0: DMR estéreo e P25 Phase 1 com áudio e painel
homologados pelo operador. A v0.5.1 acrescenta diagnóstico GPS DMR e
integração GPS P25 Phase 1, preservando as cadeias de áudio e o binário.

## GPS
- A API local autenticada passa a assinar call + positions também no P25.
- DMR: diagnóstico de relatórios LRRP, LOCN, Embedded GPS e USBD LIP,
  sem alterar a lista de descoberta DMR da versão anterior.
- P25 P1: relatórios Motorola APX e L3Harris, associados ao único caminho
  FDMA, sem inventar slot TDMA.
- Contadores de relatórios por sessão: posição válida sem exibição,
  posição disponível, identidade/slot não confirmados, verificação
  insuficiente, fix antigo, frequência divergente, formato não associado
  e relatório inválido ou expirado. São contadores de eventos da API,
  não de todos os pacotes RF: o próprio DSD-NEO pode descartar mensagens
  antes de publicá-las.
- Descoberta automática habilitada por padrão, sem coordenadas de rádios
  não cadastrados. P25 mostra contadores agregados para rádios não
  autorizados; posições de equipamentos autorizados aparecem sem clique
  adicional. Autorizações DMR e P25 são independentes.
- Para rádios próprios/autorizados em receptor privado, configure no
  instalador --gps-radio ID@HZ (DMR) ou --gps-p25-radio ID@HZ (P25),
  repetindo para cada par. O argumento não é necessário para a descoberta.
  Não use IDs de exemplo ou de terceiros não autorizados.
- Sem histórico persistente de posições; posições no painel expiram
  após 60 segundos, ao desconectar ou trocar de modo/frequência. O botão
  de mapa externo só fica disponível para posição autorizada e recente.
  O mapa externo recebe a coordenada somente quando aberto explicitamente.
- Após retune, é necessário alternar FM e voltar ao modo NEO para iniciar
  uma sessão nova. Mantemos essa proteção porque o processo recebe PCM
  sem frequência na maioria dos relatórios e pode conservar estado anterior.
- GPS só exibe o que o DSD-NEO entrega; não infere posição por ID, TG,
  NAC ou intensidade do sinal. Formatos ambíguos, como LIP/NMEA sem
  família comprovada, não são usados para posicionamento.

## Atualização
Não compile novamente. Reutilize /opt/dsd-neo-stereo-runtime/bin/dsd-neo.
Extraia o arquivo em /opt; ele cria OpenWebRX-DSD-NEO-Plugin-v0.5.1.

Antes de parar:
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.5
    bash check.sh
    bash uninstall.sh
    cat /usr/lib/python3/dist-packages/csdr/module/dsd_neo_config.py

Se todos os arquivos íntegros:
    systemctl stop openwebrx
    bash uninstall.sh --apply
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.5.1
    bash install.sh --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo

Se o dry-run estiver OK:
    bash install.sh --apply --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo
    bash check.sh
    systemctl start openwebrx

Repita os parâmetros anteriores, se houver (--max-sessions, --gps-radio,
--no-metadata). Para habilitar coordenadas de equipamentos autorizados,
adicione os pares apropriados nas duas chamadas install.sh.
O dry-run não altera arquivos. Não aplique se houver conflito.
Atualize o navegador com Ctrl+F5.

## Validação
- Abra DMR NEO no canal de teste, expanda GPS/LRRP e aguarde mensagem GPS.
  Confira contador e última categoria de relatório.
- Abra P25 NEO P1 no canal de teste, expanda GPS/GNSS. O contador começa
  vazio. Uma posição válida sem cadastro aparece como contagem, não mapa.
- Envie uma posição com um equipamento autorizado de teste e compare o
  relatório exibido com sua referência GPS. Confira o mapa e a expiração.
- Troque de canal e verifique que nenhum mapa anterior permanece acessível.
  Alterne para FM e volte ao modo NEO para reativar GPS no canal novo.
- Teste a voz DMR (L/R e mute), P25 P1, modos nativos e uma segunda sessão.
- P25 P2 ainda não foi implementado. BrokenPipe de troca de modo anterior
  permanece em investigação; não alteramos o ciclo de vida do áudio.

## Retorno
Com serviço parado, na pasta v0.5.1:
    bash uninstall.sh --apply
Na pasta v0.5:
    bash install.sh --apply --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo
    systemctl start openwebrx
Preserve os parâmetros anteriores; se o dry-run da v0.5.1 falhou e nada
foi instalado, basta reinstalar a v0.5.0.
