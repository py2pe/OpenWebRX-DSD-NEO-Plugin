# AUTO DETECT — Control Channel Monitor v0.99.1 RC

Release candidate pública, derivado da tag v0.99.0 (965325569d66062e445980fa1d16da34ca344a5d).
Não é aprovação de instalação em produção. A compilação integral do novo runtime, as provas de API com silêncio e a atualização da v0.13.0 foram concluídas no laboratório existente com OpenWebRX+ 1.2.134. O operador confirmou P25 FDMA em RF, contador de mensagens válidas e Protocol Lock. O commit DSD-NEO continua
d2f02d879de8e135577a4864c8c90cdcbb75eb0c.

## Novidades
- Quarto prefixo isolado: /opt/dsd-neo-control-runtime-v0.99.1.
- O AUTO DETECT continua silencioso e não segue canais nem modifica a sintonia.
- API system/owrx_control schema 1 com dados de identidade da rede e contadores
  de mensagens verificadas; sem GPS, IDs de assinantes, áudio ou chaves.
- DMR Tier III: TSCC exige C_ALOHA verificado e frequência atual confirmada.
  CSBK/MBC validado genericamente resulta em CONTROL SIGNALING, não canal dedicado.
  Capacity Plus/Connect Plus/XPT podem informar tecnologia e campos anunciados;
  Rest LSN/Free LCN não provam que a portadora sintonizada é o canal anunciado.
- P25 P1: TSBK com CRC válido. P25 P2: LCCH com CRC próprio válido; FACCH/SACCH
  de voz não são prova de canal de controle. A capacidade TDMA, quando exibida,
  é aquela reportada pelo estado do decoder, não prova de CC TDMA.
- TETRA: SYSINFO válido e portadora principal igual à sintonia, TMO downlink.
  DMO ou portadora secundária não confirmam MCCH.
- Após a primeira amostra da API, exige aumento de pelo menos dois contadores
  de mensagens verificadas. Snapshots idênticos não renovam o resultado.
  Expira após 7 s sem novas provas. Lock da etapa enquanto controle confirmado.
  Intervalos são provisórios e precisam de calibração RF.
- Metadados e processos independentes por sessão, limite global existente,
  reset ao retunar e ausência de comandos de trunking.
- Identidade opcional: mostra apenas valores recebidos e marcados fresh.
  Site e Network de DMR são números brutos; podem diferir da numeração de exibição.
- Voz e demais protocolos continuam utilizando os indicadores anteriores de
  sincronismo/chamada e modos manuais. Não há novo áudio no AUTO DETECT.

## Primeiro teste (servidor novo Debian 13)
Com OpenWebRX+ 1.2.133 ou 1.2.134 e receptor nativo já funcionando:
```bash
bash bootstrap.sh --dry-run
```
Revise e só após aceite:
```bash
sudo bash bootstrap.sh --apply --jobs 2
sudo bash check.sh
sudo bash doctor.sh
```
O bootstrap compila os quatro runtimes a partir de fontes fixadas. Antes de
instalar o plugin, o novo runtime deve passar provas de CLI e API autenticada
sobre IQ de silêncio em -fa e -fT. Não substitui nenhuma instalação existente.
A compilação exige dependências, internet e disco. Se falhar, não apague
prefixos indiscriminadamente; guarde o log e verifique a causa.

## Atualizar um LAB que já possui 0.99.0
Não usar em produção. Preservar o diretório da versão antiga, manifest.json,
cadastro GPS, parâmetros e snapshot/backup do laboratório. O caminho abaixo
pressupõe os prefixos padrão e fonte fixada da instalação anterior.
Compile primeiro sem parar o servidor:
```bash
sudo bash build-control-monitor.sh /opt/dsd-neo-src /opt/dsd-neo-runtime/deps
```
Somente após prova positiva, usar o instalador antigo para verificar e
desinstalar, com serviço parado; reinstalar com o instalador novo. Para voltar,
desinstalar o novo e reinstalar o antigo com os mesmos parâmetros. Nunca
executar bootstrap sobre uma instalação existente. Veja INSTALL.pt-BR.md.

## Critérios pendentes
- Instalação limpa em outro servidor Debian 13 (build e probes do runtime já passaram no laboratório existente).
- P25 P2 LCCH e demais sinais de controle em RF com IQ 72 kHz.
- Sinais DMR convencionais/proprietários, controle/voz compartilhados,
  DMO/TMO e sinais fracos; sem falsos positivos.
- Testar perda de sinal, retune A-B-A, saída do modo, quatro usuários reais,
  consumo de CPU/RAM, áudio/GPS regressão e rollback.
- Usar somente sinais autorizados; não coletar dados privados.
