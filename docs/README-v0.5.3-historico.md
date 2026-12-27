# OpenWebRX-DSD-NEO-Plugin v0.5.3-experimental
Debian 13 / OpenWebRX+ 1.2.133 e 1.2.134.

Base funcional homologada pelo operador: v0.5.2 (DMR estéreo, P25 P1,
GPS DMR autorizado e gerenciador SSH). Esta versão acrescenta modo
P25 NEO P2 experimental e botão Limpar GPS nos três painéis.
O botão limpa posições, lista e contadores visíveis daquela sessão
no navegador e recolhe o bloco GPS. Não altera cadastro, áudio,
metadados de voz ativos ou decodificador. Novas mensagens voltam a aparecer.

## P25 Phase 2
O novo binário recebe IQ bruto complexo float32 (I,Q), 48 kHz,
selecionado pelo OpenWebRX, por TCP loopback. O DSD-NEO roda seu
demodulador CQPSK internamente. Não conecta a SDR físico nem retuna.
Áudio PCM stereo 8 kHz: S1 esquerda, S2 direita, mute por slot no painel.
Patch P2 de roteamento apenas no playback de dois canais; a política
original de áudio/criptografia e o caminho mono e de gravação ficam
intactos. Um processo por sessão, limite global compartilhado.
Metadados TG, Radio ID, NAC válido, indicação criptografia e GPS via
API autenticada local. Não há seguimento de trunking, WACN/SYSID/RFSS
não são apresentados se não houver dados inequívocos. GPS usa o
cadastro P25 existente; descoberta não revela coordenadas não autorizadas.
Troca de frequência exige alternar FM e voltar ao modo NEO para GPS,
como nas versões anteriores. Recepção real CQPSK e seed P25 P2 dependem
do sinal e de o decoder adquirir os dados necessários. Sem RF validado.

## Compilar antes de parar OpenWebRX
Copie e extraia o pacote em /opt. A v0.5.2 deve permanecer funcionando.
Novo prefixo separado, mantém os dois binários anteriores intactos.

    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.5.3
    bash build-p25p2.sh /opt/dsd-neo-src /opt/dsd-neo-runtime/deps /opt/dsd-neo-p25p2-runtime

O script copia o commit fixado d2f02d879de8e135577a4864c8c90cdcbb75eb0c,
ativa DSD_FORCE_RADIO_PIPELINE (IQ em rede, sem backends físicos),
aplica patch no mixer P25p2, compila em diretório separado e verifica
a configuração CLI e uma conexão IQ TCP de silêncio sintético. Se
falhar, NÃO desinstale v0.5.2. Não instala dependências globais e não
sobrescreve prefixo existente. JOBS=2 por padrão.
Fonte/árvore de compilação permanece em /opt/dsd-neo-p25p2-build.*.

## Atualização (após compilação bem-sucedida)
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.5.2
    bash check.sh
    bash gps-manager.sh list
    bash uninstall.sh

    systemctl stop openwebrx
    bash uninstall.sh --apply

    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.5.3
    bash install.sh --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo --p25p2-binary /opt/dsd-neo-p25p2-runtime/bin/dsd-neo

Se dry-run OK:
    bash install.sh --apply --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo --p25p2-binary /opt/dsd-neo-p25p2-runtime/bin/dsd-neo
    bash check.sh
    systemctl start openwebrx

Preserve opções anteriores (--max-sessions, --no-metadata) se diferentes
dos padrões. Cadastro GPS persistente em /etc/openwebrx-dsd-neo/gps_radios.json;
não migrar novamente. Ctrl+F5. Gerenciador SSH inalterado.
 
## Homologação de campo
1. Teste DMR e P25 P1, use Limpar e confirme que áudio, cadastros e
   novas mensagens continuam.
2. Selecione P25 NEO P2 em um canal de teste autorizado com Phase 2.
   Confirme processo -f2 / iqtcp, telemetria, NAC/TG/ID, voz.
3. Verifique slots separados e mute independente. A recepção GPS real P2
   ainda precisa ser homologada.
4. Teste duas sessões e troca de modos. BrokenPipe de versões anteriores
   não foi diagnosticado nesta atualização.

## Retorno
Com o serviço parado, desinstale v0.5.3 com bash uninstall.sh --apply.
Na pasta v0.5.2 reinstale usando --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo
e os parâmetros antigos. O JSON de autorizações permanece independente.
O binário novo não precisa ser removido.
