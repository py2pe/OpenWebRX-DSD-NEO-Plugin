# OpenWebRX-DSD-NEO-Plugin

Primeira release estável, com atualização no OpenWebRX+ 1.2.134 e instalação limpa Debian 13 / OpenWebRX+ 1.2.133 aprovadas pelo operador; cobertura RF detalhada ainda pendente. Consulte [Voice Channel Monitor](docs/VOICE-MONITOR.pt-BR.md) para detalhes e limitações.

**1.0.0 — Primeira release estável** | [English](README.md)

Integração independente para OpenWebRX+ **1.2.133 e 1.2.134**, em Debian 13.
Adiciona modos NEO sem substituir os decodificadores originais.

| Modo | Recursos | Validação em campo |
|---|---|---|
| DMR NEO | Estéreo S1 esquerdo/S2 direito, mute, TG, ID, CC, GPS autorizado | Confirmado |
| P25 NEO P1 | Mono, NAC, TG, ID, suporte a GPS autorizado | Áudio/painel confirmados; cobertura GPS em RF pendente |
| P25 NEO P2 | Estéreo, slots e suporte a GPS autorizado | Detecção confirmada; voz clara/GPS em RF pendentes |
| NXDN NEO 48/96 | RAN, TG, ID, ganho padrão +3 dB, diagnóstico GPS | 48 confirmado; 96 pendente |
| YSF NEO | Áudio e painel de chamadas | Confirmado |
| D-STAR NEO | Áudio, indicativos e diagnóstico D-PRS | Confirmado |
| TETRA NEO | Rede, quatro slots físicos, áudio da chamada selecionada, qualidade | Confirmado; não possui quatro áudios independentes |
| dPMR NEO | Áudio mono e painel | Painel confirmado; RF pendente |
| AUTO DETECT | Diagnóstico auxiliar e painel de controle, seleção manual | Controle P25 FDMA confirmado na v0.99.1; novo painel aceito pelo operador na v0.99.2; cobertura RF detalhada pendente |

M17 original permanece disponível. Não implementa quebra de criptografia,
seguimento de trunking nem rastreamento de terceiros. GPS DMR/P25 requer
cadastro local explícito; outros formatos são apenas diagnósticos.

## Instalação em máquina nova

Instale o OpenWebRX+ de versão suportada a partir do
[projeto oficial](https://github.com/luarvique/openwebrx) ou seu
[repositório de pacotes](https://luarvique.github.io/ppa/). Configure o SDR e
valide o receptor nativo. Clone a tag estável ou descompacte o pacote:

```bash
git clone --branch v1.0.0 https://github.com/py2pe/OpenWebRX-DSD-NEO-Plugin.git
cd OpenWebRX-DSD-NEO-Plugin
bash bootstrap.sh --dry-run
sudo bash bootstrap.sh --apply --jobs 2
sudo systemctl start openwebrx
sudo bash doctor.sh
```

O bootstrap usa fontes fixadas, instala dependências apt de compilação e
mantém quatro runtimes em /opt. O monitor de controle conserva intencionalmente o prefixo testado terminado em v0.99.2. Não configura repositórios apt nem sobrescreve
prefixos existentes. Não execute em uma instalação já existente. O dry-run
do bootstrap apenas exibe o plano; não modifica a máquina.

## Operação e manutenção

- [Instalação, atualização, desinstalação e rollback](docs/INSTALL.pt-BR.md)
- [Arquitetura atual](docs/ARCHITECTURE.md)
- [Histórico de versões](CHANGELOG.md)
- [Revisões de código-fonte fixadas](docs/SOURCE-PINS.md)
- [Créditos e licenças](NOTICE.md)

```bash
sudo bash check.sh
sudo bash doctor.sh --duration 600 --interval 10
sudo bash gps-manager.sh status
```

A telemetria autenticada fica em loopback; proteja o acesso ao OpenWebRX.
Não publique registros GPS, IDs, amostras de comunicação, credenciais ou
arquivos do servidor. O cadastro GPS suporta até 128 entradas; a versão estável
não altera esse limite. Consulte [SECURITY](SECURITY.md).

## Estado da release

Base v0.13 validada em campo com DMR/P25 P1/TETRA e encerramento de processo.
Regressões offline em ambas as versões do OpenWebRX+; não substituem recepção
RF real. Bootstrap integral Debian 13 confirmado e aprovado pelo operador. Quatro sessões reais, rollback e teste prolongado ainda requerem validação formal. Consulte o GitHub Actions para o resultado atual do CI.
Na ressintonia dentro do mesmo modo NEO poderá ser necessário alternar FM →
NEO para renovar o estado. Versões não suportadas são recusadas.
