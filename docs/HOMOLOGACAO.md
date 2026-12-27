# Plano de homologação — versão 0.1
Não usar em produção até concluir os testes RF e navegador.

| ID | Teste | Critério | Estado |
|---|---|---|---|
| H01 | Pré-validação em OpenWebRX+ 1.2.133 | Versão, âncoras, CLI DSD e sintaxe OK | Patch testado sobre fontes reais; CLI real pendente |
| H02 | Instalação em árvore de teste | 6 arquivos instalados, 3 originais backup | Simulado OK |
| H03 | Rollback | Hash dos arquivos pré-existentes idêntico e novos removidos | Simulado OK |
| H04 | Alteração externa após instalação | Desinstalação se recusa sem tocar arquivos | Simulado OK |
| H05 | Discriminador FM | Entrada PCM S16LE mono 48k sem saturação anormal | Pendente RF |
| H06 | DMR convencional aberto | Voz inteligível e velocidade correta por 3 chamadas | Pendente RF |
| H07 | Slot 1 e slot 2 | Modo S1/S2 reproduz apenas slot desejado em repetidora | Pendente RF |
| H08 | Ambos os slots ativos | Sem distorção crítica, áudio e taxa corretos | Pendente RF |
| H09 | Duas sessões distintas | Sem cruzamento de áudio, dois PIDs independentes | Pipes simulado OK; browser/SDR real pendente |
| H10 | Alternância FM, DMR, DMR NEO, TETRA | Decodificadores originais funcionam e nenhum processo NEO órfão | Pendente servidor |
| H11 | Fechar navegador / mudar perfil | Encoder e decoder encerram, sem vazamento confirmável | Processo simulado OK; browser/SDR real pendente |
| H12 | Retune no mesmo modo | Avaliar atraso de ressincronização e ausência de mistura de sessões | Pendente |
| H13 | 30 min com 2 usuários | CPU/RAM estáveis, sem crash ou backlog crescente | Pendente |
| H14 | Perfil do navegador | Catálogo exibe os 3 modos, bookmarks funcionam | Pendente |
| H15 | Rollback no servidor de lab | FM, DMR e TETRA após restaurar | Pendente |

## Comparativo a registrar
- Versão do OpenWebRX, DSD-NEO e mbelib-neo, arquitetura e distribuição.
- Frequência/canal autorizado, SNR aproximado, modo e slots.
- CPU/RAM do processo OpenWebRX e de cada processo NEO, com 0/1/2/4 clientes.
- Voz audível? Velocidade natural? Silêncio/falha indevida? Estabilidade? Tempo de recuperação ao mudar canal?
- Logs coletados com journalctl -u openwebrx e ps; evitar registrar chaves e dados privados.

Se não houver áudio, conferir primeiro DMR nativo, SNR, sinal e versão da CLI; confirmar saída stereo do binário e testar com uma captura de discriminador local autorizada. Não substituir codecserver ou instalar plugin TETRA para corrigir NEO.
