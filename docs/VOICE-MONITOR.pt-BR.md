# v0.99.2 RC — Voice Channel Monitor / TETRA Channel Allocation Monitor

Release candidate pública derivada da v0.99.1 (tag pública preservada). Nenhum
runtime manual é alterado. O novo prefixo é /opt/dsd-neo-control-runtime-v0.99.2.
AUTO DETECT continua exclusivamente diagnóstico e silencioso; não segue
chamadas nem controla o SDR. Não coleta identificadores de assinantes, chaves,
GPS ou conteúdo de voz nesta telemetria.

## Cobertura e limites

- P25: grants e updates de voz selecionados (TSBK FDMA direto e bridge, MAC
  LCCH TDMA); CRC válido obrigatório. Canal lógico primeiro, frequência
  somente se há uma tabela IDEN populada, não ambígua e confirmada pelo
  estado de identidade do DSD-NEO (trust >= 2). O cálculo usa base e espaçamento,
  com divisor de slots do tipo de canal. Uma IDEN recebida depois do grant
  pode completar sua frequência sem renovar a idade do anúncio. Não cobre
  todos os opcodes/proprietários nem todos os PDUs multifragmento.
- DMR Tier III/Capacity Max: grants de voz não RAS, de BS; frequência
  somente se explícita ou fornecida pelo mapa configurado do decoder.
  Canal lógico sem frequência permanece não resolvido. Connect Plus:
  LCN/TS de grant válido, sem inferir frequência. Cap+: LSN dos grupos
  sinalizados em status completo de bloco único com CRC válido, sem
  mapear dados/voz privada; multi-bloco e XPT ainda não implementados.
- TETRA TMO: alocações MAC claras, validadas pelo caminho de sinalização
  com CRC, da célula atual. Exibe frequência/carrier e máscara bruta de
  slots (hex); não é prova de voz. DMO, alocações criptografadas e de outra
  célula não são exportadas.
- 24 registros no máximo por processo; duplicados são atualizados; mais
  antigos são substituídos. Reset por contexto/epoch/ressintonia. No painel:
  anúncio recente até 10 s, histórico de até 120 s enquanto o controle é
  reconhecido. Um canal que deixou de ser anunciado não é necessariamente
  livre. A lista não representa todas as frequências instaladas.

## Metadados

O objeto owrx_control schema 1 mantém os campos anteriores e acrescenta
channels_schema=1 e channels (até 24 registros). Cada registro contém
kind (1 P25, 2 LPCN, 3 LCN, 4 LSN, 5 TETRA allocation), channel, slot
(TETRA: máscara), slots (P25, 0 desconhecido), hz (0 desconhecido), seq.
Python valida forma e contexto; seq inalterado não renova a idade.
O navegador recebe apenas a lista sanitizada da sessão corrente. O selo
de build exige channels_schema=1; o probe em silêncio exige lista vazia.

## Validar primeiro no servidor existente

No diretório da 0.99.2, compile antes de parar OpenWebRX:
    bash build-control-monitor.sh /opt/dsd-neo-src /opt/dsd-neo-runtime/deps

O novo prefixo não sobrescreve 0.99.1. Aguarde os probes. Guarde o diretório
0.99.1, a configuração e o manifest, o GPS e o snapshot/backup. Só então
faça a atualização conforme INSTALL.pt-BR.md, preservando os parâmetros
originais de áudio, GPS e sessões. Não execute bootstrap no servidor existente.

Homologue P25 FDMA em RF, frequência resolvida, anunciada/não resolvida,
expiração, DMR/TETRA conforme disponibilidade autorizada, perda de sinal,
sessões, áudio manual e GPS. A compilação integral, probes de silêncio autenticados e atualização passaram
no laboratório OpenWebRX+ 1.2.134. O operador aprovou o resultado; ainda
faltam evidências RF discriminadas por protocolo e homologação integral de
áudio/GPS/sessões reais. Os testes C offline compilam um harness extraído.
O bootstrap integral em Debian 13 novo com OpenWebRX+ 1.2.133 foi concluído e aprovado pelo operador. A versão estável 1.0.0 conserva este runtime sem mudanças.
