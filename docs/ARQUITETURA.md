# Arquitetura técnica — OpenWebRX-DSD-NEO-Plugin v0.1
Data: 26/12/2026

## Base analisada
O tag OpenWebRX+ **1.2.133** foi resolvido diretamente no GitHub, ao contrário de `v1.2.133`, que não existe como ref. A branch master consultada já aponta para 1.2.134, portanto não foi usada como alvo.

| Fonte | Ponto confirmado |
|---|---|
| [owrx/version.py](https://github.com/luarvique/openwebrx/blob/1.2.133/owrx/version.py) | _versionstring = 1.2.133 |
| [owrx/modes.py](https://github.com/luarvique/openwebrx/blob/1.2.133/owrx/modes.py) | AnalogMode DMR, banda ±6250 Hz, requirement e squelch |
| [owrx/feature.py](https://github.com/luarvique/openwebrx/blob/1.2.133/owrx/feature.py) | catálogo FeatureDetector, cache e dispatch has_<requirement> |
| [owrx/dsp.py](https://github.com/luarvique/openwebrx/blob/1.2.133/owrx/dsp.py) | fábrica _getDemodulator, seletor IF, troca da cadeia, stop, MetaProvider |
| [csdr/chain/digiham.py](https://github.com/luarvique/openwebrx/blob/1.2.133/csdr/chain/digiham.py) | Dmr/DigihamChain: FmDemod, DcBlock, IF 48000, voz 8000 |
| [csdr/module/__init__.py](https://github.com/luarvique/openwebrx/blob/1.2.133/csdr/module/__init__.py) | Module/AutoStartModule/PopenModule, start quando reader e writer definidos |
| [csdr/chain/__init__.py](https://github.com/luarvique/openwebrx/blob/1.2.133/csdr/chain/__init__.py) | _connect com Buffer no formato de saída, replace e stop |
| [csdr/chain/clientaudio.py](https://github.com/luarvique/openwebrx/blob/1.2.133/csdr/chain/clientaudio.py) | Convert, AudioResampler e ADPCM; áudio cliente permanece nativo |
| [csdr/chain/demodulator.py](https://github.com/luarvique/openwebrx/blob/1.2.133/csdr/chain/demodulator.py) | FixedIfSampleRateChain, FixedAudioRateChain, MetaProvider, SlotFilterChain |
| [owrx/connection.py](https://github.com/luarvique/openwebrx/blob/1.2.133/owrx/connection.py) | getDsp cria DspManager para conexão e stopDsp encerra; write_modes e write_metadata |
| [htdocs/lib/Modes.js](https://github.com/luarvique/openwebrx/blob/1.2.133/htdocs/lib/Modes.js) | Modes.setModes recebe lista JSON e redesenha |
| [htdocs/openwebrx.js](https://github.com/luarvique/openwebrx/blob/1.2.133/htdocs/openwebrx.js) | WebSocket modes, inicialização metapanel e filtro DMR |
| [htdocs/lib/MetaPanel.js](https://github.com/luarvique/openwebrx/blob/1.2.133/htdocs/lib/MetaPanel.js) | DmrMetaPanel aceita protocol DMR, campos source/target, sync e slot; não alterar na v0.1 |
| [DSD-NEO docs/network-audio.md](https://github.com/arancormonk/dsd-neo/blob/main/docs/network-audio.md) | pipe stdin S16LE mono 48k; stdout raw digital 8k, frequentemente stereo |
| [DSD-NEO docs/cli.md](https://github.com/arancormonk/dsd-neo/blob/main/docs/cli.md) | -fs, -V slot mask, -z, --frontend none, --print-config |
| [DSD-NEO runtime/decode_mode.c](https://github.com/arancormonk/dsd-neo/blob/d2f02d879de8e135577a4864c8c90cdcbb75eb0c/src/runtime/decode_mode.c) | decode_mode_apply_dmr: dmr_stereo=1, 8000 Hz, 2 canais |
| [DSD-NEO core/audio/dsd_audio2.c](https://github.com/arancormonk/dsd-neo/blob/main/src/core/audio/dsd_audio2.c) | dsd_output_s16_block escreve frames raw e SS3 escolhe mono/estéreo |
| [DSD-NEO docs/api.md](https://github.com/arancormonk/dsd-neo/blob/main/docs/api.md) | API JSON TCP, call/status/quality/metrics/positions e autenticação |
| [TETRA plugin — DMR chain](https://github.com/mbbrzoza/OpenWebRX-Tetra-Plugin/blob/master/tetra/csdr_chain_dmr_ep.py) | padrão BaseDemodulatorChain, IF 48000, PCM 8000, MetaProvider |
| [TETRA plugin — DMR module](https://github.com/mbbrzoza/OpenWebRX-Tetra-Plugin/blob/master/tetra/csdr_module_dmr_ep.py) | PopenModule personalizado, stdin/stdout, stderr->pickle |
| [TETRA plugin — DMR decoder](https://github.com/mbbrzoza/OpenWebRX-Tetra-Plugin/blob/master/tetra/dmr_ep_decoder.py) | discriminador IQ por diferença de fase, TCP entrada e UDP saída; não reutilizado |
| [TETRA plugin — patch DMR EP](https://github.com/mbbrzoza/OpenWebRX-Tetra-Plugin/blob/master/tetra/patch_dmr_ep.py) | registra modo, fábrica e feature; edição por âncoras, backup individual |
| [TETRA plugin — instalador](https://github.com/mbbrzoza/OpenWebRX-Tetra-Plugin/blob/master/tetra/install.sh) | instalação extensa, patches de frontend e backups; evitar no novo plugin |
| [TETRA plugin — patch painel](https://github.com/mbbrzoza/OpenWebRX-Tetra-Plugin/blob/master/tetra/patch_dmr_ep_panel.py) | inserção no MetaPanel.types e HTML; evitada nesta etapa |

Os arquivos do OpenWebRX+ utilizados no ensaio de patch tinham os blob SHA abaixo (GitHub):
- version.py: 858dfd40947be33b86596d2b7ba8ca312aa48862
- modes.py: 7b44da87289df11b66164547c979d5bd6b2c7fac
- dsp.py: ea58e16d77e70c0c058f288615ff7c113a9ec844
- feature.py: 48ae9084e6a2c011eb78ce79fa6b1a281ae6ab57

O conector permitiu a leitura individual dos fontes. O clone integral falhou pela cadeia de certificados do ambiente; não foi desabilitada a verificação TLS. Não foi possível compilar o DSD-NEO, nem carregar PyCSDR real aqui. Consequentemente, a arquitetura e o patch foram validados por leitura de código/sintaxe e ensaios simulados, não por execução integral dos três repositórios.

## Caminho de áudio v0.1

```
SDR -> Selector (IQ complex float 48000 samples/s, canal ±6250)
       -> FmDemod -> DcBlock -> Limit FLOAT -> Convert SHORT
       -> DsdNeoModule (stdin PCM16LE mono 48000)
          -> dsd-neo --no-config --frontend none -fs -i - -s 48000 -o - -V 3 -z 2
          -> PCM16LE 8000 Hz estéreo intercalado
          -> conversão em mono (L+R)/2 com preservação de fragmentos
       -> ClientAudioChain (resampler e compressão configurada)
       -> WebSocket de áudio já existente -> navegador
```

A cadeia do DMR nativo prova a interface de IF e saída, mas não prova os níveis do discriminador para DSD-NEO. A amplitude, polaridade, ganho e robustez do DMR devem ser verificadas com captura conhecida. Não usar áudio FM com deemphasis de voz, nem AGC analógico, antes da entrada DSD. O novo módulo recebe PCM, não I/Q. O decoder não acessa o RTL-SDR ou SDRplay diretamente.

O preset DMR confirma 8 kHz e duas pistas; não usamos `-y` (float). O protocolo da pipe é sem framing; a classe MonoPCM conserva bytes incompletos. O downmix evita overflow usando soma em inteiro Python. A v0.1 suporta uma ou duas pistas escolhidas no instalador, não autodetecção. A escolha normal é duas. S1 e S2 são máscaras de síntese -V (1 e 2), enquanto ambos usa 3. Uma única voz copiada para ambos canais preserva o nível no downmix. Duas vozes simultâneas serão misturadas, não reproduzidas em canais separados.

## Sessões, ciclo de vida
- getDsp da conexão cria DspManager separado; no selector compartilha-se a fonte de SDR. Só os clientes em modos NEO demandam processo adicional.
- O AutoStartModule inicia quando reader e writer ficam disponíveis. Guard de start evita processo duplo; semáforo limita o número de decoders por servidor.
- Uma pipe de entrada, uma saída e uma para stderr, sem portas fixas. As threads mantêm referência ao processo/reader/writer daquela instância. Stderr drenado de forma limitada e sem envio de conteúdo ao journal. Watcher recolhe processos espontaneamente encerrados.
- stop desativa leitura, envia TERM, usa KILL em caso de timeout e aguarda; junções de threads são limitadas. Um writer nativo bloqueado é limitação a testar; será reportado como teardown pendente. Não se promete ausência absoluta de threads pendentes até teste no PyCSDR real.
- Rejeição por capacidade não interrompe o DMR nativo; o usuário fica sem áudio NEO até selecionar novamente.
- Retune na mesma modulação não recria necessariamente o demodulador. A v0.1 não implementa reset de estado por frequência; trocar modo força novo decoder. Implementar DialFrequencyReceiver/reset controlado em etapa posterior.

## Catálogo e frontend
Os novos modos são AnalogMode no sentido da API OpenWebRX (demodulador primário; não significa voz analógica). A conexão publica `type=modes` com nome e modulação. Modes.js recebe o catálogo. O instalador não toca em assets compilados, JS/HTML/CSS nem em MetaPanel.js. O painel de metadados DMR nativo usa contrato próprio e não é alimentado pela v0.1. Confirmação de aparência e escolha do modo fica para bancada.

## Metadados — desenho v0.2, ainda não implementado
A API documentada do DSD-NEO expõe JSON por TCP, com bind padrão loopback, porta explicitável, autenticação por token/arquivo e tópicos call/status/metrics/quality. O tópico call tem slots de índice 0/1, state 1 idle, 2 ativo, 3 ended, src_id, tg_id, protocol_label, kind e enc. A publicação periódica pode parar se a entrada travar. Não inferir criptografia ou qualidade de simples ausência de dados.

Proposta:
1. Uma API local autenticada por processo, sem exposição LAN. Resolver a alocação de portas sem race (verificar lançamento, retry e identificação do processo). Ou estudar nova interface JSON dedicada via pipe no upstream. A v0.1 deliberadamente não abre API.
2. Normalizar e limitar mensagens JSON: schema e tamanho, allowlist de campos, timestamps monotônicos, TTL e sequência; nenhum pickle recebido do decoder externo. Pickle pode ser criado apenas dentro do processo OpenWebRX, de dicionário sanitizado, para o contrato interno se adotado MetaProvider.
3. Contrato interno próprio protocol=DSD-NEO, slots 0/1 com active, source/target, call_kind, encrypted (unknown/true/false), color_code quando comprovado. Não reaproveitar o bug potencial de truthiness do slot 0 no painel DMR original (o JS da referência testa if(data['slot'])).
4. Em owrx/dsp.py, MetaProvider.setMetaWriter liga Buffer; DspManager usa unpickler interno e write_metadata envia WebSocket. O novo painel deve escutar somente o protocolo próprio, limpar ao retunar/desconectar e nunca interferir no TETRA/DMR original. Investigar hook static/plugins.js/empacotamento receiver.js antes de editar frontend.
5. Slots, dados de qualidade, histórico e gravação somente após validar recepção e schema real. Não coletar LRRP/posições ou identificação de terminais sem necessidade e autorização.

## Preservação e reversibilidade
O instalador exige versão 1.2.133, âncoras únicas nos três arquivos originais, compila todas as alterações em memória, rejeita arquivo novo que já exista e usa backup/manifest antes de escrever. A instalação usa arquivos temporários no mesmo filesystem e os.replace; a desinstalação valida todos os hashes e backups antes de tocar os alvos. Não remove alterações de terceiros. Não executa apt, git, pip, systemctl start/restart nem atualiza os outros decodificadores. A interrupção inesperada exige check/uninstall; o manifest mantém os originais.

Os arquivos upstream não são distribuídos neste pacote, apenas os módulos originais do plugin e transformações. Licença do plugin GPL-3.0-or-later. A integração não transfere a licença nem resolve eventuais questões de componentes terceiros ou vocoders.

## Adendo v0.1.2 — compatibilidade 1.2.134
O tag 1.2.134 foi obtido no GitHub e comparado diretamente com 1.2.133.
Os blobs de modes.py, feature.py, csdr/chain/{digiham,demodulator,clientaudio,__init__}.py
e csdr/module/__init__.py são idênticos. O dsp.py (blob 241597fdda783a578e1e9b9e3370b44632e4e3ff)
remove rig_transmit do mapa de validação e adiciona setTransmit. As âncoras
de recepção permanecem iguais. Tags explicitamente permitidos, sem liberação
genérica de versões futuras. Os 15 testes foram executados sobre cada versão
real (processo DSD e PyCSDR simulados), inclusive instalação e reversão.
