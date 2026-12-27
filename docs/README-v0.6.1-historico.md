# OpenWebRX-DSD-NEO-Plugin v0.6.1-experimental
Debian 13 / OpenWebRX+ 1.2.133 e 1.2.134.

## Ajuste de áudio v0.6.1
NXDN NEO 48 e 96 recebem ganho digital após decodificação, por padrão
+3 dB (aproximadamente 1,41x amplitude). Alternativas: 0, 3, 6, 9,
12 dB por --nxdn-gain-db no instalador. Saturação de S16 em
-32768/+32767 impede wraparound, mas sinais fortes com ganho podem
sofrer clipping; reduza o ganho se ouvir distorção. Silêncio permanece
silêncio, DMR e P25 não recebem o ganho. Nenhuma recompilação.
NXDN48: operador confirmou recepção real, voz audível e painel.
NXDN96: teste em RF ainda pendente.
Para alterar ganho mantendo manifesto consistente, reinstale esta
versão com outro valor, não edite arquivos instalados manualmente.

## Evolução
Base v0.5.3: DMR estéreo, P25 Phase 1 mono, P25 Phase 2 IQ estéreo,
telemetria autenticada por sessão, GPS DMR/P25 autorizado e botão Limpar.
O operador validou detecção P25 P2, mas a voz aberta e GPS P2 não foram
homologados em RF (sinais observados criptografados).
v0.6.0 acrescenta NXDN NEO 48 (6,25 kHz) e NXDN NEO 96 (12,5 kHz).
Modos originais e os dois binários atuais não são substituídos.
Sem recompilação e sem instalação de dependências.

## NXDN
- -fi / -fn, respectivamente; discriminador FM PCM mono S16LE 48 kHz.
- Áudio esperado mono S16LE 8 kHz; teste de RF ainda necessário.
- Painel independente: RAN confirmado (0..63), TG, ID, tipo, indicação
  de criptografia, duração, estado e diagnóstico GPS com Limpar.
- RAN ausente é desconhecido, não se deduz de IDAS nem de tráfego DCR.
- GPS NXDN: somente contadores de relatórios verificados/rejeitados.
  Nenhuma coordenada ou identidade de GPS NXDN publicada; formato GPS
  NXDN nativo kind=9; formatos ambíguos e verificação fraca rejeitados.
  A autorização de coordenadas NXDN fica para etapa própria.
- Não segue trunking; sem chaves ou mudança na política de criptografia.
- Cada sessão usa processo independente, com limite compartilhado.
  Registro DMR/P25 existente permanece intacto (schema 1).

## Pré-validação sem parar o servidor
    for flag in -fi -fn; do
      /opt/dsd-neo-stereo-runtime/bin/dsd-neo --no-config --frontend none "$flag" -i - -s 48000 -o - --print-config | grep '^decode'
    done

Esperado nxdn48, nxdn96. Se não aparecer, não pare o OpenWebRX.
O instalador também exige as provas de hash e commit dos dois binários.
Extraia em /opt, mantendo o diretório v0.6.

## Atualização
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.6
    bash check.sh
    bash uninstall.sh

Se tudo OK:
    systemctl stop openwebrx
    bash uninstall.sh --apply
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.6.1
    bash install.sh --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo --p25p2-binary /opt/dsd-neo-p25p2-runtime/bin/dsd-neo --nxdn-gain-db 3

Se dry-run OK:
    bash install.sh --apply --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo --p25p2-binary /opt/dsd-neo-p25p2-runtime/bin/dsd-neo --nxdn-gain-db 3
    bash check.sh
    systemctl start openwebrx

Preserve opções anteriores (--max-sessions, --no-metadata) caso
diferentes dos padrões. Ctrl+F5.
Cadastro GPS permanece em /etc/openwebrx-dsd-neo/gps_radios.json.
Não migrar novamente. Gerenciador SSH inalterado.

## Homologação
- Testar NXDN 48 e 96 em canais de teste autorizados com voz aberta.
- Confirmar áudio natural, RAN/TG/ID, status, Clear e isolamento por modo.
- Confirmar DMR, P25 P1/P2 e TETRA nativos ainda operacionais.
- Validar sessão simultânea e encerramento sem processos órfãos.

## Rollback
Com serviço parado, desinstale v0.6.1 com bash uninstall.sh --apply.
Na pasta v0.6 reinstale com os dois parâmetros de binário acima (sem --nxdn-gain-db)
e as opções anteriores. Inicie openwebrx. Nenhum binário ou cadastro
precisa ser removido.

## Referências fixadas
DSD-NEO commit d2f02d879de8e135577a4864c8c90cdcbb75eb0c:
docs/cli.md (-fi/-fn e timing), docs/api.md (call, receive_kind 2 RAN,
positions kind 9), src/runtime/config_user.cpp (nxdn48/nxdn96),
src/core/util/synctype.c (label NXDN), src/app_control/call_view.c,
src/api/api_feed.c. Ver docs/V0.6-NXDN.md.
