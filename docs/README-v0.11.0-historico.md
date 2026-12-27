# OpenWebRX-DSD-NEO-Plugin v0.11.0-experimental

Debian 13 · OpenWebRX+ 1.2.133 / 1.2.134

Nova ferramenta **AUTO DETECT**, localizada em Modes. Identifica indícios
de protocolo na frequência selecionada. Não é scanner de frequência, não
troca o modo e não toca áudio. O operador escolhe o decoder indicado.

- Etapa multiprotocolo DSD-NEO (-fa, 15 s de entrada IQ após conexão).
- Etapa TETRA (-fT, 8 s de entrada IQ após conexão).
- Ciclo contínuo, uma instância por vez, sujeito ao limite de sessões.
- Nova frequência: descarta a classificação anterior e inicia nova análise.
- Indício de sincronismo, chamada reconhecida ou validação do decodificador
  (quando exposta pela API). Não é uma probabilidade estatística.
- NXDN 48/96: indicação de perfil provável, não confirmação de largura.
- M17 NEO não faz parte do projeto. Preserva o M17 original.

O detector reutiliza o runtime TETRA schema 2 v0.9.3, em IQ de 72 kHz.
Não exige compilar nem trocar os três runtimes existentes.
A cobertura RF do modo automático, sobretudo P25 P2 e NXDN, ainda
precisa ser comprovada; sincronismo sozinho é somente um indício.
Sinais curtos podem cair durante outra etapa. Ver docs/V0.11-DETECT.md.

## Pré-teste (sem interromper serviço)
    /opt/dsd-neo-tetra-runtime-v0.9.3/bin/dsd-neo --no-config --frontend none -fa -i iqtcp:127.0.0.1:12345:72000:cf32:400000000 -o - --print-config | grep '^decode'

Esperado: decode = "auto". É teste CLI, não de RF.
    cd /opt
    tar -xzf OpenWebRX-DSD-NEO-Plugin_v0.11.0-experimental.tar.gz
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.10
    bash check.sh
    bash uninstall.sh

## Atualização
Se os pré-testes estiverem OK, anote parâmetros personalizados da instalação
atual (manifesto/configuração) e preserve-os no novo install.sh.
    systemctl stop openwebrx
    bash uninstall.sh --apply
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.11
    bash install.sh

Se o dry-run passar:
    bash install.sh --apply
    bash check.sh
    systemctl start openwebrx

Ctrl+F5 no navegador. Selecione uma frequência conhecida, clique AUTO DETECT
e aguarde pelo menos um ciclo (23 s + inicialização). Selecione manualmente
o modo sugerido para confirmar áudio/telemetria. O modo detector sai em silêncio.
Para rollback: parar serviço, remover v0.11 com uninstall.sh --apply, reinstalar
v0.10 com seus parâmetros anteriores, então iniciar o serviço.
O cadastro GPS em /etc/openwebrx-dsd-neo/gps_radios.json permanece intacto.
Sem mudança nos decodificadores originais.

Ver docs/ROADMAP.md, docs/TESTES_EXECUTADOS.txt e docs/V0.11-DETECT.md.
