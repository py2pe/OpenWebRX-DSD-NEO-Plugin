# Instalação, atualização e rollback (1.0.0)

## Pré-requisitos
Debian 13, OpenWebRX+ 1.2.133 ou 1.2.134, SDR e áudio originais funcionando,
root para instalação, internet e espaço em disco para compilar na primeira
vez. Repositórios apt confiáveis devem estar previamente configurados.
O DSD-NEO é compilado sem interfaces de SDR direto e Codec2; recebe áudio/IQ
do OpenWebRX+. As revisões estão em SOURCE-PINS.md.

## Servidor novo
Instale a versão suportada oficial do OpenWebRX+. Não sobrescreva seu
servidor em produção para este teste. No diretório do pacote:
```bash
bash bootstrap.sh --dry-run
sudo bash bootstrap.sh --apply --jobs 2
sudo systemctl start openwebrx
sudo bash check.sh
sudo bash doctor.sh
```
O script valida versão, recusa prefixos existentes, compila fontes fixadas,
inicializa cadastro GPS vazio somente se ausente e aplica instalação
reversível. Preserva o estado anterior do serviço após sucesso; se estava
inativo, inicie manualmente. Falhas podem deixar builds parciais.
Desinstalar o plugin não reverte pacotes apt ou builds.

## Atualização a partir de 0.13.0 / 0.99.0 / 0.99.1 / 0.99.2
Anote caminhos e parâmetros originais. Extraia a versão estável em outro diretório.
Somente para versões anteriores à 0.99.2, antes de desinstalar a versão anterior, compile o monitor isolado no diretório novo:
```bash
sudo bash build-control-monitor.sh /opt/dsd-neo-src /opt/dsd-neo-runtime/deps
```
Só prossiga após os probes da compilação. Quem usa 0.99.2 pode manter a instalação atual ou atualizar reutilizando /opt/dsd-neo-control-runtime-v0.99.2; não execute bootstrap nem recompile.
No diretório da versão anterior:
```bash
sudo bash check.sh
sudo bash uninstall.sh
sudo systemctl stop openwebrx
sudo bash uninstall.sh --apply
```
No diretório novo:
```bash
sudo bash install.sh
sudo bash install.sh --apply
sudo bash check.sh
sudo systemctl start openwebrx
sudo bash doctor.sh
```
Interrompa se ocorrer conflito. Reaproveite caminhos ou opções customizadas
`--binary`, `--p25p2-binary`, `--tetra-binary`, `--max-sessions`,
`--nxdn-gain-db` e `--no-metadata`. Não recompile os três runtimes manuais. Pressione Ctrl+F5.
Preserve cadastro GPS e diretório da versão anterior.

## Desinstalação / rollback
No diretório da versão instalada, execute uninstall.sh sem --apply, pare
o serviço, execute uninstall.sh --apply e reinicie. Para voltar à versão
anterior, reinstale essa versão com os mesmos parâmetros antes de iniciar.
Alterações de terceiros causam recusa, sem sobreposição. Preserve backups
em /var/lib/openwebrx-dsd-neo-plugin.removed-*.
O procedimento não remove runtimes, cadastro GPS ou dependências apt.

## Cadastro GPS via SSH
Somente dispositivos próprios ou explicitamente autorizados. Execute
`sudo bash gps-manager.sh status`. Subcomandos:
`add FAMILY RADIO_ID FREQUENCY_HZ`,
`remove FAMILY RADIO_ID FREQUENCY_HZ`, `list`, `status`.
FAMILY é dmr ou p25; use ID e frequência autorizados (Hz), não os marcadores
literais. Limite de 128 entradas. Cadastro em
/etc/openwebrx-dsd-neo/gps_radios.json. Não inclua em Git nem compartilhe a
listagem. Não execute init sobre cadastro existente.

## Homologação
Validar recepção nativa e modos NEO, DMR estéreo/mute, telemetria, GPS
autorizado em ambiente controlado, isolamento e quatro sessões se hardware
e limites permitirem, saída a zero após fechar sessões, reboot e rollback.
Monitorar com `sudo bash doctor.sh --duration 600 --interval 10`.
Registrar situações pendentes sem compartilhar dados privados.
