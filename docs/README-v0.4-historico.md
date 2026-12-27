# OpenWebRX-DSD-NEO-Plugin v0.4.0-experimental
Debian 13 / OpenWebRX+ 1.2.133 e 1.2.134.
Atualização do DMR NEO: um único modo, S1 no canal esquerdo e S2 no
direito, botão de alto-falante independente por slot, ambos habilitados
inicialmente. O mute só afeta PCM: os dois slots continuam sendo decodificados
e mantendo os metadados. Mantém descoberta GPS/registro autorizado da v0.3.2.

## Por que um binário separado?
No DSD-NEO commit d2f02d879de8e135577a4864c8c90cdcbb75eb0c, o mixer
playSynthesizedVoiceSS3 usa dsd_ss3_should_copy_right_to_left e
dsd_ss3_should_copy_left_to_right para duplicar a voz de um slot quando o
outro está silencioso. Para roteamento estrito, patch_stereo.py acrescenta
uma guarda nas duas funções para não copiar em saída de 2 canais.
A política original de mute, criptografia e filtro de voz permanece.
O binário original, sua árvore de fontes, libmbe-neo e codecserver não são
alterados. Não usar o binário modificado para outros projetos/protocolos
sem testes adicionais. A v0.4 usa o transporte nativo HdStereo do OpenWebRX+,
com Format.COMPLEX_SHORT, PCM 8 kHz intercalado LR e resampler/ADPCM nativos.

## Procedimento — compilar antes de parar o serviço
Copiar o tar.gz para /opt e extrair na pasta nova OpenWebRX-DSD-NEO-Plugin-v0.4.
Com o serviço anterior funcionando:
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.4
    bash build-stereo.sh /opt/dsd-neo-src /opt/dsd-neo-runtime/deps /opt/dsd-neo-stereo-runtime
O script exige que o commit fixado esteja disponível no Git local;
não baixa fontes, não instala pacotes, não altera o original, nem sobrescreve
um prefixo já existente. O build usa dois jobs por padrão (JOBS=2).
CMake instala apenas no prefixo novo, com RPATH para as dependências usadas
na instalação original. O script conserva uma árvore de build separada,
testa ajuda e print-config e gera um comprovante SHA-256 do binário.
O instalador recusa o binário normal (sem comprovante strict stereo).
Se o build falhar, não desinstale v0.3.2: envie a saída para diagnóstico.

## Atualização com rollback
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.3.2
    bash check.sh
    bash uninstall.sh
Se OK:
    systemctl stop openwebrx
    bash uninstall.sh --apply
    cd /opt/OpenWebRX-DSD-NEO-Plugin-v0.4
    bash install.sh --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo
Se OK:
    bash install.sh --apply --binary /opt/dsd-neo-stereo-runtime/bin/dsd-neo
    bash check.sh
    systemctl start openwebrx
Repetir --gps-radio ID@HZ caso houvesse cadastro GPS autorizado na versão
anterior. O áudio não depende do GPS. Use Ctrl+F5.
Se houver bookmarks com DMR NEO S1/S2, atualize para DMR NEO e selecione o
alto-falante desejado. Os modos antigos saem do catálogo.
Em caso de erro, se v0.4 estiver instalada, desinstale na pasta v0.4 com
serviço parado. Reinstale v0.3.2 usando seu binário original
/opt/dsd-neo-runtime/bin/dsd-neo, depois inicie o serviço.

## Validação de bancada
Use fones de ouvido estéreo ou dois alto-falantes e um canal autorizado.
S1 sozinho deve sair somente à esquerda e S2 sozinho somente à direita.
Com os dois simultâneos, cada um deve permanecer em seu lado. Desligar o
alto-falante de S1 não deve afetar S2, nem as informações dos slots.
O mute pode ter pequena latência de buffer do navegador. Teste ambos mudos,
retorno ao DMR original, FM, TETRA e uma segunda sessão. A propriedade
dsd_neo_filter é exclusiva da cadeia NEO, não usa dmr_filter da cadeia nativa.
O recurso depende de cliente/sistema com saída estéreo; mono do SO irá misturar.
O patch trata o mixer DMR no modo -fs e não promete roteamento para outros
modos do DSD-NEO. O build integral do binário e o teste real RF/áudio são
pendentes no servidor do usuário. Ver docs/TESTES_EXECUTADOS.txt.
