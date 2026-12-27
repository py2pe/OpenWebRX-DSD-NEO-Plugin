# OpenWebRX-DSD-NEO-Plugin v0.13.0-experimental

Debian 13 · OpenWebRX+ 1.2.133 / 1.2.134
Base v0.12.0 validada pelo operador.

## Estabilidade e instalação limpa

- Encerramento da telemetria e remoção do token temporário também quando o
  processo decodificador termina antes do navegador desconectar.
- Testes de quatro sessões simultâneas, DMR, P25 P1/P2, TETRA, limite global,
  áudio sintético isolado e liberação de processos/tokens.
- `doctor.sh`: valida instalação e monitora processos, CPU e memória, sem
  exibir argumentos de processos, IDs de rádios, tokens ou coordenadas.
- `bootstrap.sh`: preparação de uma máquina nova, build com commit fixado
  e três runtimes isolados; não usar para atualizar a máquina existente.
- Modos, áudio, painéis, cadastro GPS e decodificadores nativos preservados.
  Nenhuma recompilação necessária na atualização da v0.12.

## Atualizar o servidor atual

    cd /opt
    tar -xzf OpenWebRX-DSD-NEO-Plugin_v0.13.0-experimental.tar.gz
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.12
    bash check.sh
    bash uninstall.sh

Se tudo OK, anotar e reutilizar parâmetros personalizados de instalação
(prefixos, ganho NXDN, limite de sessões etc.).

    systemctl stop openwebrx
    bash uninstall.sh --apply
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.13
    bash install.sh

Se dry-run OK:

    bash install.sh --apply
    bash check.sh
    systemctl start openwebrx
    bash doctor.sh

Ctrl+F5 no navegador. Abrir duas a quatro sessões NEO, alternar modos,
fechar abas e observar o contador retornar a zero quando todas as sessões
NEO forem encerradas. Limite padrão: quatro sessões. Outros limites do
OpenWebRX (clientes, disponibilidade do SDR) podem restringir o teste.
Monitorar por dez minutos:

    bash doctor.sh --duration 600 --interval 10

O monitor não gera carga RF, não abre sessões e não substitui teste real.
CPU representa a soma dos processos NEO em porcentagem de um núcleo;
RSS é a soma, podendo incluir páginas compartilhadas. CPU n/a se o conjunto
de processos mudar entre amostras. O detector conta apenas enquanto há um
processo em execução. Não mede latência ou qualidade do áudio.

## Instalação limpa (somente nova máquina)

Instalar OpenWebRX+ 1.2.133 ou 1.2.134 para Debian 13 pelos canais oficiais:
https://github.com/luarvique/openwebrx e https://luarvique.github.io/ppa/
O script não adiciona repositórios nem chaves apt por conta própria. Se
o PPA oficial já estiver configurado e a versão exata disponível, é possível
informar `--owrx-package-version` com a versão retornada por
`apt-cache policy openwebrx`. O script não atualiza uma instalação existente.

    bash bootstrap.sh --dry-run
    sudo bash bootstrap.sh --apply --jobs 2

O dry-run mostra o plano, não consulta a rede nem valida dependências reais.
O apply instala dependências apt de compilação, pode atualizar dependências
conforme resolução do apt, baixa source DSD-NEO fixado e dependências fixadas
pelo instalador upstream, compila em prefixos /opt e instala o plugin com
backup. Não altera libmbe global nem codecserver de propósito; o apt mantém
a administração de pacotes. Precisa de acesso aos repositórios oficiais,
espaço em disco e tempo de compilação. Se falhar, deixa fontes/builds para
diagnóstico e se recusa a sobrescrever prefixos; não apaga automaticamente.
Se serviço estava ativo, restaura estado ativo após instalação; se inativo,
iniciar manualmente. O backup do instalador reverte somente o plugin, não
pacotes apt ou runtimes. Bootstrap integral ainda não homologado em Debian 13.

## Rollback da atualização

Parar serviço, remover v0.13 (uninstall.sh --apply), reinstalar v0.12 com
parâmetros anteriores, iniciar o serviço. Não remover runtimes nem o cadastro
/etc/openwebrx-dsd-neo/gps_radios.json. Não executar gps-manager init sobre
cadastro existente.

Consulte docs/V0.13-STABILITY.md, docs/ROADMAP.md e docs/TESTES_EXECUTADOS.txt.
