# OpenWebRX-DSD-NEO-Plugin v0.5.0-experimental

Debian 13 / OpenWebRX+ 1.2.133 e 1.2.134.
Base estável de campo: v0.4.0. Esta versão adiciona P25 NEO P1 sem substituir
P25, DMR, TETRA ou os outros decodificadores originais. O DMR NEO conserva
o mesmo painel, binário, áudio estéreo e controle por slot da v0.4.0.

## Escopo
- Novo modo P25 NEO P1, C4FM/FDMA, áudio mono PCM16 8 kHz.
- Painel separado: estado, NAC hexadecimal, TG/destino, Radio ID,
  tipo, indicação de criptografia e duração. Valores não informados ficam
  em branco; não confundir NAC com Color Code ou metadados de vizinhos.
- Cada cliente tem seu processo DSD-NEO e sua API local autenticada.
  Limite global por servidor compartilhado entre P25 e DMR (padrão 4).
- Sem seguimento de trunking, controle de SDR pelo DSD-NEO ou chaves.
- A decodificação real de RF P25 P1 deve ser testada no servidor.
  CQPSK/LSM, P25 P2, GPS P25 e dados de site não estão habilitados nesta
  versão. A normalização P2 foi preparada, mas não há modo P2 disponível.
- GPS DMR mantém política de descoberta e autorização da v0.4, sem
  alteração de escopo. Consulte docs/README-v0.4-historico.md.

## Atualização de v0.4.0
Não recompile o DSD-NEO. Reutilize
/opt/dsd-neo-stereo-runtime/bin/dsd-neo e seu comprovante SHA-256.
Extraia este pacote em /opt, em pasta separada da v0.4.
Antes de interromper o serviço, valide o binário:
    /opt/dsd-neo-stereo-runtime/bin/dsd-neo --no-config --frontend none -f1 -i - -s 48000 -o - --print-config | grep '^decode'
Resultado esperado: decode = "p25p1".
Se diferente, pare esta atualização e mantenha v0.4 instalada.

    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.4
    bash check.sh
    bash uninstall.sh
Se tudo OK:
    systemctl stop openwebrx
    bash uninstall.sh --apply
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.5
    bash install.sh --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo
Se dry-run OK:
    bash install.sh --apply --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo
    bash check.sh
    systemctl start openwebrx

Preserve eventuais parâmetros de instalação v0.4
(--gps-radio ID@HZ, --max-sessions, --no-metadata). Use Ctrl+F5.
Não execute o apply se a simulação falhar. O instalador valida a versão,
âncoras, configuração -fs/-f1 e SHA-256 do binário isolado.

## Retorno para v0.4
Com o serviço parado, caso v0.5 esteja instalada, execute
bash uninstall.sh --apply a partir da pasta v0.5. Reinstale a v0.4 a partir
da pasta v0.4 usando o mesmo binário e parâmetros anteriores:
    bash install.sh --apply --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo
    systemctl start openwebrx
Se a instalação v0.5 falhou sem alterar arquivos, basta reinstalar v0.4.

## Homologação em RF
1. DMR NEO: confirme áudio L/R e mute independente. Confirme DMR nativo, FM
   e TETRA inalterados; novamente ao trocar de P25 NEO para DMR NEO.
2. Em canal de teste P25 Phase 1 C4FM, selecione P25 NEO P1; compare com
   modo P25 nativo na mesma transmissão. Verifique voz e IDs/NAC.
3. Em duas abas, selecione DMR NEO e P25 NEO P1. Compare processos, áudio
   e painel; fechar uma aba não deve eliminar a outra.
4. Confira journalctl -u openwebrx -n 80 --no-pager.
   O processo P25 usa -f1 e o DMR usa -fs.
5. Não confundir indicação de criptografia com prova de transmissão clara.
   O plugin não altera a política original de criptografia do DSD-NEO.
