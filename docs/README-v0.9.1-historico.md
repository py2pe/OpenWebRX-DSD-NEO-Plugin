# OpenWebRX-DSD-NEO-Plugin v0.9.1-experimental
Debian 13 / OpenWebRX+ 1.2.133 e 1.2.134.
Base funcional v0.8.0: D-STAR confirmado pelo operador com áudio perfeito.
Mantém DMR estéreo, P25 P1, P25 P2, NXDN48/96, YSF e D-STAR NEO.
A v0.9.0 acrescenta TETRA NEO sem substituir TETRA original ou TETRA DMO.
A v0.9.1 compacta os botões (12 px, espaçamento de 3 px) e disponibiliza
rolagem somente na seção Modes. Sem alteração de DSP ou binários.

## TETRA NEO
- IQ complexo CF32 a 72 kHz, filtro IF +/-12,5 kHz, TCP loopback dedicado.
- Preset -fT, frequência absoluta da portadora no argumento IQTCP.
- Sem acesso direto ao SDR, sem trunk following e sem chaves.
- Saída esperada PCM mono 8 kHz; uma chamada selecionada pelo decoder,
  não quatro fluxos independentes por timeslot.
- Painel próprio: SSI/origem, GSSI/destino, tipo, duração, estado,
  indicação de criptografia quando fornecida pela API.
- Diagnóstico LIP/GPS: apenas contadores, sem identidade ou coordenadas
  de posição. MCC/MNC, CC, seleção de timeslot e DMO em RF serão
  investigados separadamente; nenhum dado ausente é inventado.
- Sintonize a frequência em FM antes de escolher TETRA NEO. Ao mudar
  a frequência, o decoder anterior encerra: volte a FM e reative TETRA
  NEO. Esta restrição evita atribuir uma chamada à portadora errada.
- Usa o runtime P25 P2 isolado já existente, fixado pelo hash/commit.
  Não recompila nem modifica binários, codecserver ou plugin TETRA.

## Pré-validação no servidor, sem parar o serviço
Extraia o pacote em /opt, mantendo a pasta v0.9.

    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.9.1
    python3 probe_tetra.py /opt/dsd-neo-p25p2-runtime/bin/dsd-neo

Esperado: TETRA raw IQ loopback connection: OK (synthetic silence, not RF).
Se falhar, não pare OpenWebRX; envie o erro.

## Atualização
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.9
    bash check.sh
    bash uninstall.sh

Se OK:
    systemctl stop openwebrx
    bash uninstall.sh --apply
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.9.1
    bash install.sh --nxdn-gain-db 3 --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo --p25p2-binary /opt/dsd-neo-p25p2-runtime/bin/dsd-neo

Se dry-run OK:
    bash install.sh --apply --nxdn-gain-db 3 --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo --p25p2-binary /opt/dsd-neo-p25p2-runtime/bin/dsd-neo
    bash check.sh
    systemctl start openwebrx

Ctrl+F5. Sintonize canal autorizado em FM e selecione TETRA NEO.
Preserve opções anteriores se diferentes dos padrões. Cadastro JSON
DMR/P25 em /etc/openwebrx-dsd-neo/gps_radios.json permanece.
Ainda não é instalador completo do zero.

## Homologação e rollback
Confirmar voz aberta, velocidade e volume, painel de chamada, alternância
TETRA original/NEO, ausência de processos órfãos e regressões.
Nenhuma recepção real TETRA NEO testada neste ambiente.
Com serviço parado, desinstale v0.9.1 e reinstale v0.9 com os mesmos
parâmetros de binários e ganho. Inicie o serviço.
Veja docs/ROADMAP.md e docs/V0.9-TETRA.md.
