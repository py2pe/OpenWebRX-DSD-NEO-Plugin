# Roadmap OpenWebRX-DSD-NEO-Plugin — 26/12/2026

## Histórico
- v0.1/v0.2/v0.3: DMR, painel e diagnóstico GPS/LRRP.
- v0.4: DMR estéreo S1 esquerda/S2 direita, base histórica validada.
- v0.5: P25 P1 validado; v0.5.1/v0.5.2 GPS DMR/P25 e cadastro SSH.
- v0.5.3: P25 P2 detecção confirmada; áudio aberto e GPS pendentes de RF.
- v0.6/v0.6.1: NXDN48 áudio/painel e +3 dB validados; NXDN96 pendente RF.
- v0.7: YSF validado; v0.8: D-STAR validado, D-PRS diagnóstico.
- v0.9/v0.9.1/v0.9.2/v0.9.3: TETRA NEO, modos compactos, quatro TS,
  UL/duplex e vizinhas validados pelo operador. Horário da rede ainda
  não recebido na captura enviada; continua previsto quando anunciado.
- v0.10.0: dPMR NEO painel validado pelo operador; RF pendente.
- v0.11.0: detector validado pelo operador como funcionando; cobertura por protocolo não documentada.
- v0.12.0: revisão GPS e diagnósticos, operador informou funcionamento; cobertura RF por formato permanece incompleta.
- v0.13.0: estabilidade, teste sintético de quatro sessões, doctor e bootstrap; DMR/P25 P1/TETRA e retorno a zero confirmados em RF pelo operador; quatro sessões reais, homologação prolongada e bootstrap integral pendentes.
- v0.99.0: release candidate publicada; instalação limpa pendente.
- v0.99.1: release candidate Control Channel Monitor; build completo, atualização do laboratório e P25 FDMA em RF confirmados. Instalação limpa e demais testes RF pendentes.

## Entregas planejadas
| Versão | Entrega |
|---|---|
| 0.10 | dPMR: áudio e painel; validação em RF |
| 0.11 | AUTO DETECT NEO: implementação experimental para validação de RF |
| 0.12 | Revisão GPS multiprotocolo; pacote experimental para homologação RF |
| 0.13 | Entregue experimentalmente: estabilidade, sessões simultâneas, diagnóstico e bootstrap; teste real pendente |
| 0.99 | Release candidate no GitHub, documentação PT/EN, CI e instalação limpa |
| 0.99.1 | Monitor de controle, quarto runtime isolado e painel AUTO DETECT; testes reais pendentes |
| 1.0 | Primeira release estável: instalação limpa em Debian 13 / OpenWebRX+ 1.2.133 aprovada pelo operador |

M17 NEO excluído do escopo, sem remover M17 original.
Gerenciamento de chaves e evolução de telemetria criptográfica ficam para
depois da primeira release estável; não são pré-requisitos da v1.0. ProVoice e X2-TDMA
postergados, não são pré-requisitos da release. Áudio TETRA por quatro TS
exige refatoração upstream e não bloqueia v1.0.

## Detector auxiliar (validado pelo operador; cobertura individual pendente)
- Modo de diagnóstico dedicado acionado pelo operador, não troca o modo
  por conta própria; permanece na frequência selecionada.
- Identificar protocolos com evidência de sincronismo confirmado/quadros
  válidos, mostrar estado/nível de confiança, permitir seleção manual.
- Avaliar entrada IQ+PCM para famílias distintas; não presumir que auto
  em PCM reconheça TETRA e P25 P2, ou que largura de banda confirme protocolo.
- Limite de processos/tempo e reset ao retunar; nunca classificar apenas
  por ruído. Sem registro de coordenadas nem conteúdo interceptado.
- Validação com sinais de teste por protocolo, ausência de sinal, interferência,
  sinais fracos e sobreposição; documentação de casos não identificados.

## Publicação
- Histórico, tags, changelog, README PT/EN, licenças e créditos.
- Sem dados de rede do operador, registros GPS, chaves, credenciais.
- Instalador reproduzível para Debian 13, versões/commits fixados, dry-run,
  rollback, dependências, quatro runtimes isolados, check, teste CI.
- Release candidate pública somente após revisão; instalação num servidor
  novo sem arquivos atuais, validação de áudio, metadata, reboot, rollback
  e simultaneidade antes da tag v1.0.

- v0.99.2 RC: monitor de anúncios de canais de voz e alocações TETRA; build e atualização do laboratório aprovados, próxima etapa instalação limpa.
