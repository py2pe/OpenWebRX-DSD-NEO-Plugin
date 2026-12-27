# OpenWebRX-DSD-NEO-Plugin
## v0.3.2-experimental — 26/12/2026

Integração experimental de DMR convencional com o OpenWebRX+ 1.2.133 e 1.2.134, para Debian 13 (alvo inicial) e Linux little-endian.

**Não é uma versão homologada.** A integração foi confrontada com o código real do OpenWebRX+ 1.2.133 e os contratos do DSD-NEO. Os testes locais usam um executável simulado e dublês mínimos de PyCSDR. O áudio da v0.1 foi relatado como funcional em servidor de teste; a nova telemetria, o painel e a estabilidade conjunta ainda exigem validação real.

### O que foi implementado
- Três modos novos: **DMR NEO**, **DMR NEO S1** e **DMR NEO S2**; os três são primários e selecionáveis pelo catálogo nativo de modos.
- Banda nominal de 12,5 kHz; IF complexa a 48 kS/s.
- FmDemod, DcBlock, Limit e Convert nativos; entrada S16LE mono de 48 kHz no DSD-NEO.
- Saída S16LE a 8 kHz; estéreo do DSD-NEO convertido em mono (padrão).
- Um processo por cadeia/sessão, até 4 processos simultâneos por processo servidor (configurável).
- Sem ocupação direta do SDR, PulseAudio, codecserver ou DigiHAM. API TCP autenticada exclusivamente em loopback por sessão.
- Patches mínimos em três arquivos Python e uma linha em index.html para carregar um JS independente. MetaPanel.js, TETRA e os demais decodificadores não são editados.
- Instalação e remoção com backup byte a byte, hashes, pré-validação e bloqueio em caso de conflito.

Metadados DMR em tempo real: TG/destino, Radio ID, CC (inclusive 0), tipo, slot, atividade e indicador de criptografia conforme API. Não há chaves, histórico, gravação, controle de troncalização ou mapa nesta versão. S1/S2 são seleção de modo, não o seletor do painel DMR nativo. O decoder usa o comportamento de áudio claro padrão sem configuração de chaves. Não confundir com DMR EP. O projeto não fornece chaves de criptografia.

## Pré-requisitos
1. OpenWebRX+ versão **1.2.133 ou 1.2.134** instalada no servidor de testes. O tag upstream chama-se `1.2.133`, sem v.
2. Python do sistema com `pycsdr` e os módulos `owrx`/`csdr` da distribuição.
3. DSD-NEO instalado separadamente, com `mbelib-neo` compatível. O binário precisa aceitar `-i -`, `-o -`, `-fs`, `-s 48000`, `-V`, `-z`, `--frontend none`, `--no-config` e `--print-config`. A pré-validação executa ajuda e configuração efetiva; não instala nem troca dependências.
4. Acesso administrativo ao servidor, com janela de manutenção. Faça snapshot/backup prévio se usar VM. Preferir uma instância de laboratório, não o seu OpenWebRX público.

## v0.3.2 — descoberta GPS automática
O DSD-NEO agora assina `call` e `positions` mesmo sem `--gps-radio`.
Eventos GPS válidos de rádio não cadastrado geram apenas indicação de detecção,
ID, modalidade, slot e canal. Nenhuma latitude/longitude, velocidade, direção,
hora de fix ou posição dos não cadastrados é enviada ao navegador. A seção
expandida mostra até 20 rádios detectados nos últimos 5 minutos, apenas em RAM
do navegador, sem histórico persistente. A detecção retém os identificadores ao
trocar canal, mas a posição e o botão de mapa são apagados. Ao ressintonizar
na mesma cadeia, alterne FM e DMR NEO para reiniciar a captura.
Para rádios próprios ou monitorados com autorização, cadastrar ID@Hz após
identificar o rádio (via instalação reversível). A lista terá um botão
"Abrir mapa externo" somente quando houver fix recente e autorizado.
O clique abre OpenStreetMap e transfere a coordenada ao site externo;
nenhuma consulta externa é feita automaticamente. Não é mapa integrado
ao OpenWebRX. Não habilitar coordenadas em receptor público.
O modo de voz e a estrutura multiprotocolo permanecem inalterados.
A descoberta real ainda exige teste com transmissões GPS reais autorizadas.

## Atualização da v0.3.1 para v0.3.2
Use `bash check.sh` e `bash uninstall.sh` (dry-run) na pasta v0.3.1,
pare o serviço, desinstale com --apply, instale a nova pasta v0.3.2
com dry-run e --apply e inicie o serviço. Se falhar, reinstale v0.3.1
na pasta anterior. Repita --gps-radio para preservar autorizações já configuradas.

## v0.3.1 — base GPS multiprotocolo (histórico)
O módulo separado `csdr/module/dsd_neo_gps.py` normaliza os formatos
documentados DMR, P25, NXDN, TETRA, D-STAR e M17 num esquema comum versão 1.
Somente a cadeia DMR está conectada à recepção real; outros protocolos
são testados apenas com eventos simulados. Formatos ambiguamente associados
a famílias (kind 5 LIP sobre DMR/UDP, kind 6 NMEA) permanecem pendentes.
A seção GPS / LRRP agora sempre aparece nos modos DMR NEO, inclusive se
GPS não estiver configurado; o botão expande os detalhes. Cada slot guarda
apenas a última posição temporária autorizada e expira independentemente.
Não guarda histórico nem exibe mapa, e não altera o TETRA original.
Não habilite GPS em receptor público; cadastrar ID@Hz de rádio autorizado
uma única vez na instalação. Sem cadastro, o painel indica GPS não configurado.

## Atualização a partir da v0.3.0
Primeiro `bash check.sh` e `bash uninstall.sh` na pasta anterior v0.3.
Pare o serviço, `bash uninstall.sh --apply` na pasta anterior;
execute dry-run e --apply na pasta nova v0.3.1 com o binário existente.
Repita os parâmetros --gps-radio se a instalação anterior já utilizava
GPS. Se a nova pré-validação falhar, reinstale a versão anterior e inicie
o serviço. A remoção restaura os arquivos originais.

## GPS/LRRP opcional
**A descoberta é ativada por padrão na v0.3.2; coordenadas exigem cadastro.** Para um receptor privado e equipamentos próprios
ou autorizados, use `--gps-radio RADIO_ID@FREQUENCY_HZ` na instalação (repita
para cada par ID/frequência). Não habilite GPS em um receptor acessível ao
público: o painel usa o WebSocket do usuário e não implementa autenticação
independente. O ID DMR não é autenticação criptográfica da origem.
Só são aceitos relatórios DMR LRRP/LOCN/Embedded GPS/USBD LIP com origem
verificada pelo decoder, slot conhecido, sem marca de checksum fraco, sem
indicação de posição antiga, com coordenadas válidas e horário de recepção
recente e real. A implementação é conservadora: relatórios Embedded GPS
com flag de checksum fraco são rejeitados. Fix conhecido mais antigo que
120 s é rejeitado. O horário de fix pode ser desconhecido e é indicado
como tal. Frequência e ID devem corresponder à configuração autorizada;
uma ressintonia desativa GPS até alternar FM → DMR NEO para reiniciar
o processo e evitar mistura de canais. O painel exibe apenas a última
posição aceita por slot, por até 60 s, sem persistência, mapa ou envio externo.
Mantenha os relógios do servidor e do navegador sincronizados.
A opção GPS/LRRP expande os campos no painel. Ainda requer teste com
uma transmissão real autorizada; nem todo rádio transmite GPS.

## Atualização a partir da v0.2 (servidor de teste)
Verifique e simule a desinstalação na pasta v0.2, pare o serviço, execute
`bash uninstall.sh --apply` na pasta v0.2. Instale v0.3 na pasta nova
informando `--binary /opt/dsd-neo-runtime/bin/dsd-neo` e, se desejado e
autorizado, `--gps-radio ID@HZ`. Primeiro dry-run, depois --apply.
Se falhar, reinstale a v0.2 na pasta anterior e inicie o serviço.
Não modifique MetaPanel.js nem reinstale bibliotecas ou decodificadores.

## Atualização a partir da v0.1 (histórico)
A v0.3 usa o mesmo manifesto transacional. Primeiro valide a versão antiga com
`bash check.sh` e `bash uninstall.sh` (dry-run, na pasta antiga). Verifique
`/opt/dsd-neo-runtime/bin/dsd-neo -h` quanto a --api, --api-bind e --api-token-file.
Faça backup/snapshot e guarde a pasta antiga (incluindo correções manuais).
Pare o serviço, desinstale v0.1 com `bash uninstall.sh --apply` na pasta antiga,
e execute a pré-validação e instalação abaixo na pasta v0.3, informando
`--binary /opt/dsd-neo-runtime/bin/dsd-neo`. Se a pré-validação falhar,
reinstale v0.1 na pasta antiga e inicie o serviço. Se quiser remover v0.3,
use o próprio desinstalador v0.3 e reinstale v0.1. Nenhuma etapa edita MetaPanel.js.

## 1. Inventário sem alteração

Extraia o pacote no servidor:

```bash
tar -xzf OpenWebRX-DSD-NEO-Plugin_v0.3.2-experimental.tar.gz
cd OpenWebRX-DSD-NEO-Plugin-v0.3.2
command -v dsd-neo
dsd-neo -h
grep _versionstring /usr/lib/python3/dist-packages/owrx/version.py
/usr/bin/python3 -c 'from pycsdr.modules import FmDemod, DcBlock, Limit, Convert; print("PyCSDR OK")'
systemctl status openwebrx --no-pager
```

Se o DSD-NEO não existir, primeiro instale uma versão compatível conforme a documentação upstream:
https://github.com/arancormonk/dsd-neo/blob/main/docs/linux-installation.md
Não atualize o OpenWebRX+ ou codecserver só para instalar este plugin.

## 2. Pré-validação e instalação

`install.sh` e `uninstall.sh` são **dry-run por padrão**. Na pré-validação nada é escrito no alvo. Use o caminho real retornado por `command -v dsd-neo` (exemplo abaixo).

```bash
sudo bash install.sh --binary /usr/local/bin/dsd-neo
```

Se houver erro, não prossiga. Envie a saída da pré-validação para diagnóstico.

Após resultado OK e autorização para interromper o servidor:

```bash
sudo systemctl stop openwebrx
sudo bash install.sh --apply --binary /usr/local/bin/dsd-neo
sudo bash check.sh
sudo systemctl start openwebrx
sudo systemctl status openwebrx --no-pager
```

O serviço deve estar carregado e inativo para alterações. Não há restart automático (se o instalador falhar, analise a saída; o serviço permanece parado).

Se sua instalação fica em outro diretório, informe `--root /caminho/dist-packages`. O estado fica em `/var/lib/openwebrx-dsd-neo-plugin`. Não use `--offline-tree` em uma instalação real; serve apenas para árvores descartáveis de teste.

Parâmetros opcionais:
- `--no-metadata`: mantém áudio, sem abrir API nem modificar frontend.
- `--max-sessions 4`: máximo de processos concorrentes (1 a 32). Inicialmente prefira 2–4. Exceder o limite mantém o modo sem voz e gera aviso no journal; selecione novamente após liberar uma sessão.
- `--output-channels 2`: padrão comprovado no código do preset DMR atual. Use 1 somente se a sua compilação foi comprovadamente configurada para saída mono. A taxa continua 8 kHz.

A existência do binário e compatibilidade da CLI não demonstram que a compilação gera áudio correto. O formato raw não tem cabeçalho. Um binário com layout diferente pode produzir áudio rápido, lento ou distorcido; valide com uma recepção conhecida.

## 3. Teste no navegador

1. Atualize a página (Ctrl+F5). Escolha o perfil SDR habitual.
2. Sintonize um canal DMR convencional de teste, com transmissão aberta e autorizada. Primeiro confirme a voz usando DMR original.
3. Selecione **DMR NEO**; o áudio deve sair no player original. Compare inteligibilidade e velocidade. O painel independente aparecerá no canto inferior esquerdo; confirme os campos com uma transmissão DMR em aberto e autorizada.
4. Teste **DMR NEO S1** e **DMR NEO S2** separadamente em uma repetidora, depois ambos.
5. Abra dois navegadores independentes e sintonize canais distintos na mesma faixa SDR disponível. Não altere a frequência central compartilhada para esse teste.
6. Alterne para FM e DMR nativo; feche os navegadores. Verifique CPU, RAM, processos restantes e logs.
7. Se retunar mantendo o mesmo modo, o DSD-NEO pode conservar estado anterior por um curto tempo. Para forçar a limpeza, selecione FM e volte ao modo NEO. A reinicialização automática por frequência é pendente.

```bash
sudo journalctl -u openwebrx -n 150 --no-pager
ps -eo pid,ppid,pcpu,pmem,etime,args | grep '[d]sd-neo'
sudo journalctl -u openwebrx -f
```

O plugin registra início/fim e erros de processo. O stderr do decoder é drenado e descartado deliberadamente nesta versão para não inundar o journal com payloads/IDs. Para depurar o decoder diretamente, execute-o em uma bancada separada.

## 4. Remover / rollback

Antes da remoção, mude eventuais perfis/bookmarks que usam os modos NEO para DMR original ou FM. A instalação não cria nem altera perfis.

```bash
sudo bash uninstall.sh
sudo systemctl stop openwebrx
sudo bash uninstall.sh --apply
sudo systemctl start openwebrx
sudo systemctl status openwebrx --no-pager
```

Se outro plugin ou uma atualização alterou qualquer arquivo desde a instalação, a remoção se RECUSA a escrever em qualquer alvo. Não force cópia de backups por cima dessas alterações. Envie a mensagem de conflito; será necessário mesclar as diferenças. Backups restaurados permanecem em um diretório `...removed-<número>`.

Em caso de interrupção durante a instalação, use `check.sh`; se o manifest existir, `uninstall.sh --apply`, com o serviço parado, restaura a árvore desde que cada arquivo ainda esteja em estado original ou instalado. O instalador não remove pacotes nem binários do DSD-NEO.

## 5. Testes automatizados

```bash
python3 -m unittest discover -s tests -v
```

Por padrão usa uma árvore sintética e um processo de eco PCM. Para repetir o teste de patch sobre fontes upstream (clone em máquina com acesso GitHub):

```bash
git clone --depth 1 --branch 1.2.133 https://github.com/luarvique/openwebrx.git /tmp/owrx-133
OWRX_TEST_UPSTREAM=/tmp/owrx-133 python3 -m unittest discover -s tests -v
```

Os fontes referenciados são copiados para diretórios temporários, nunca são alterados in-place.

Leia `docs/ARQUITETURA.md`, `docs/HOMOLOGACAO.md` e `docs/TESTES_EXECUTADOS.txt`.

### Correção v0.1.1
A revisão DSD-NEO instalada em servidor de teste imprime `decode = "dmr"` com aspas.
O instalador agora valida tanto o formato com aspas quanto sem aspas, sem
aceitar outros modos. O módulo de áudio é inalterado. 14 testes automatizados
aprovados (incluindo regressão). A homologação RF continua pendente.

### Correção v0.1.2
Aceita exclusivamente OpenWebRX+ 1.2.133 e 1.2.134; registra a versão efetiva
no manifesto. Os arquivos originais modes.py e feature.py são idênticos nos
dois tags. A diferença em dsp.py limita-se ao RigControl. As interfaces CSDR
usadas pelo plugin são idênticas. Os 15 testes automatizados passaram em ambas
as árvores upstream. A execução real com RF ainda precisa de homologação.

### v0.2.0 — painel e API
Fonte: [API do DSD-NEO no commit usado em bancada](https://github.com/arancormonk/dsd-neo/blob/d2f02d879de8e135577a4864c8c90cdcbb75eb0c/docs/api.md).
Cada processo possui porta loopback temporária e token privado, sem expor
o controle do decoder ao browser. O backend assina apenas `call` e envia
metadados pelo WebSocket existente, com protocolo separado `DSD-NEO`.
Não infere valores ausentes; dados são limpos ao trocar modo/frequência e
expiram no navegador sem atualizações. O DSD-NEO pode preservar estado
interno após retune; alternar para FM e voltar força novo processo.
Há uma pequena janela de disputa pela porta temporária; em caso de falha
da telemetria, o modo de áudio sem API está disponível por `--no-metadata`.
19 testes em cada uma das duas árvores de fontes upstream; syntax check JS.
Nenhum teste automatizado usa RF real ou um navegador conectado ao servidor.
