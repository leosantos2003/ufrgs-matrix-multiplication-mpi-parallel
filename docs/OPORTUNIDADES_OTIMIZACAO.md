# Oportunidades de otimização da multiplicação de matrizes MPI

Este documento reúne as oportunidades identificadas na implementação de referência [`matmul_mpi.c`](../matmul_mpi.c). A versão otimizada já implementa uma alteração do núcleo local que calcula quatro elementos por vez, descrita em [Otimização do núcleo local](OTIMIZACAO_NUCLEO_LOCAL.md); os resultados do job 843126 estão em [Avaliação no Hype](AVALIACAO_HYPE.md). As demais oportunidades e as explicações de gargalos abaixo são **hipóteses fundamentadas na estrutura do código**, não ganhos ou causas comprovados. Sua importância depende do tamanho da matriz, da quantidade de processos, da topologia dos nodos e da instalação MPI do PCAD.

## Situação atual

Para matrizes quadradas de dimensão `N`, o rank 0 inicializa `A` e `B` e armazena `B` transposta em `bt`. As linhas de `A` são distribuídas entre os `P` processos; cada processo recebe uma cópia inteira de `bt`, calcula suas linhas de `C` e as devolve ao rank 0.

A região medida contém, nesta ordem, `MPI_Bcast`, `MPI_Scatterv`, `multiply_rows` e `MPI_Gatherv`. O tempo apresentado é o maior tempo total da região entre os processos. A barreira inicial, inicialização, transposição, alocação, checksum, escrita do resultado e redução final dos tempos ficam fora dessa medição. No sequencial, mede-se apenas a multiplicação; além disso, a MPI já usa `B` transposta, enquanto o sequencial acessa suas colunas com salto na memória. Isso deve ser considerado ao interpretar o speedup.

O trabalho aritmético é aproximadamente proporcional a `N³`; em uma divisão equilibrada, cada processo calcula cerca de `N³/P` operações. Cada cópia de `bt` ocupa `8N²` bytes, de modo que a memória agregada dedicada a ela cresce como `8PN²` bytes. O broadcast envolve uma matriz de `N²` doubles; `Scatterv` e `Gatherv` movimentam, cada um, até `N²` doubles no conjunto de dados, parte dos quais pode permanecer no rank 0. O tráfego efetivo na rede e o custo dos coletivos dependem dos algoritmos MPI e do mapeamento dos processos.

## 1. Melhorar a localidade com multiplicação em blocos

**Onde:** `multiply_rows`, nos laços `i`, `j` e `k`.

**Problema possível:** a transposição já torna contíguos os acessos às linhas de `A` e `bt` dentro do produto escalar, mas cada linha de `bt` pode precisar ser carregada novamente para várias linhas locais de `A` quando o conjunto de trabalho não cabe nos caches. A implementação também calcula um único elemento de `C` por vez.

**Proposta:** dividir as dimensões em blocos de linhas, colunas e, se necessário, da dimensão de acumulação. Calcular vários elementos de `C` por bloco, reutilizando dados de `A` e `bt` enquanto permanecerem em cache. Tratar explicitamente blocos parciais nas bordas e inicializar corretamente os acumuladores.

**Justificativa e limites:** maior reutilização pode reduzir transferências entre memória e cache e melhorar o aproveitamento da CPU. O melhor tamanho de bloco depende da hierarquia de cache e dos registradores; blocos pequenos demais aumentam o overhead e blocos grandes demais podem perder localidade. Alterar a ordem das somas pode introduzir diferenças de arredondamento.

**Como verificar:** testar alguns tamanhos de bloco, incluindo matrizes que não sejam múltiplas deles, e comparar tempo de multiplicação local e tempo total contra a referência MPI. Quando disponíveis, contadores de cache e largura de banda ajudam a confirmar a hipótese.

## 2. Vetorizar e otimizar o núcleo local

**Onde:** produto escalar no laço `k` de `multiply_rows`.

**Problema possível:** a soma em uma única variável cria uma dependência entre iterações. O compilador pode não vetorizar esse laço, ou pode produzir código que utiliza pouco as unidades SIMD. A existência da transposição facilita acessos contíguos, mas não garante vetorização eficiente.

**Proposta:** examinar os relatórios de otimização do compilador e o código gerado; experimentar múltiplos acumuladores, desenrolamento e um microkernel que calcule vários elementos por vez. Testar opções específicas da arquitetura apenas nos nodos compatíveis. Como alternativa, caso as regras e bibliotecas do ambiente permitam, avaliar uma rotina BLAS `dgemm` sobre os blocos locais.

**Justificativa e limites:** SIMD, uso de registradores e instruções de multiplicação e soma podem aumentar a vazão de operações. O benefício depende da arquitetura e do compilador; múltiplos acumuladores ou FMA podem mudar o arredondamento. `-march=native` pode gerar executáveis incompatíveis com nodos de outra arquitetura. Uma BLAS multithread pode criar mais threads que as CPUs reservadas: para uma comparação MPI pura, limitar a biblioteca a uma thread por processo e registrar sua versão e configuração.

**Como verificar:** compilar variantes de forma controlada, guardar flags e relatórios, medir o kernel e o tempo total e validar a matriz completa. Se usar BLAS, informar essa dependência e comparar com as mesmas condições de execução.

## 3. Reduzir a replicação de `B` e a pressão no rank 0

**Onde:** alocação de `bt` em todos os processos, `MPI_Bcast` e distribuição por linhas.

**Problema possível:** cada rank mantém `N²` doubles de `bt`. Muitos processos por nodo podem replicar a mesma matriz diversas vezes e pressionar a memória; a matriz completa também precisa ser distribuída. O rank 0 concentra a posse inicial de `A`, `bt` e `C`, além dos buffers locais.

**Proposta:** avaliar duas alternativas, separadamente:

1. **Uma cópia compartilhada de `bt` por nodo:** formar comunicadores por memória compartilhada, manter uma cópia por nodo com janelas de memória compartilhada MPI e distribuir o conteúdo entre nodos. Implementar a sincronização necessária antes da leitura pelos processos locais.
2. **Distribuição bidimensional:** organizar os processos em uma grade e distribuir blocos de `A`, `B` e `C`, por exemplo com um algoritmo em painéis como SUMMA. Cada etapa distribui apenas os painéis necessários ao cálculo local.

**Justificativa e limites:** o compartilhamento por nodo pode reduzir a memória ocupada por cópias locais; a distribuição bidimensional pode reduzir a replicação por processo e distribuir o armazenamento e o trabalho de comunicação. A primeira solução envolve sincronização e efeitos NUMA; a segunda exige vários estágios de comunicação, buffers e tratamento de blocos de borda, podendo perder para a solução simples em problemas pequenos ou poucos processos. O volume total e o tempo de rede não necessariamente diminuem em todas as configurações.

**Como verificar:** medir tempo e uso de memória por processo e por nodo em um e vários nodos, variando processos por nodo. Separar a comparação da versão compartilhada da comparação bidimensional; validar os resultados completos e investigar tempos dos coletivos e gargalos no rank 0.

## 4. Sobrepor comunicação e cálculo em painéis

**Onde:** sequência bloqueante `MPI_Bcast` → `MPI_Scatterv` → cálculo → `MPI_Gatherv`.

**Problema possível:** o cálculo local só começa após a distribuição necessária retornar. Para problemas e configurações em que a comunicação representa parcela relevante do tempo, essa espera pode limitar a escalabilidade.

**Proposta:** particionar os dados em painéis e investigar coletivos não bloqueantes, como `MPI_Ibcast`, com buffers duplos: enquanto um painel é utilizado, o próximo pode ser comunicado. Aguardar a conclusão antes de usar ou reutilizar cada buffer, preservando a ordem compatível dos coletivos em todos os ranks.

**Justificativa e limites:** a sobreposição pode esconder parte da latência atrás de trabalho útil. Ela não é automática: depende de haver computação independente, do progresso efetivo da biblioteca MPI e da granularidade dos painéis. Painéis muito pequenos aumentam a frequência de mensagens e o overhead; a complexidade adicional também pode degradar o desempenho.

**Como verificar:** comparar variantes bloqueante e não bloqueante com a mesma divisão em painéis. Medir o tempo total e o tempo em esperas, com e sem suporte a progresso assíncrono quando disponível; não assumir sobreposição apenas pelo uso de chamadas não bloqueantes.

## 5. Melhorar colocação dos processos e localidade NUMA

**Onde:** execução MPI e alocação/inicialização dos buffers locais e compartilhados.

**Problema possível:** afinidade inadequada, processos disputando os mesmos cores ou acesso frequente à memória de outro domínio NUMA podem reduzir a largura de banda e introduzir variação. A replicação de `bt` e um eventual compartilhamento por nodo tornam a localização física da memória relevantes.

**Proposta:** controlar e registrar a afinidade a cores, a distribuição dos ranks por nodo e a política de memória. Testar inicialização local dos buffers pelo processo que irá usá-los e configurações adequadas à topologia. Comparar números de ranks por nodo mantendo claro o total de cores e nodos utilizados.

**Justificativa e limites:** a colocação adequada pode reduzir contenção e acessos remotos, mas a melhor estratégia depende da topologia e do mecanismo de alocação de páginas. Esta é uma mudança no ambiente de execução, não no algoritmo; ela deve ser aplicada de modo consistente às versões comparadas.

**Como verificar:** registrar a topologia e a afinidade efetiva, comparar configurações controladas em um e vários nodos e, quando possível, medir acessos NUMA e largura de banda. Confirmar que todos os processos receberam os recursos previstos.

## 6. Avaliar o custo da coleta e alternativas para a saída

**Onde:** `MPI_Gatherv` e processamento de `C` no rank 0.

**Problema possível:** toda a matriz resultante é reunida no rank 0, que precisa armazená-la; isso pode limitar memória e comunicação em entradas grandes.

**Proposta:** se o contrato da aplicação permitir manter `C` distribuída, calcular o checksum com redução e, quando necessário, escrever blocos diretamente em um arquivo comum com MPI-IO. Caso o resultado completo em memória no rank 0 seja requisito, manter a coleta e estudar sua implementação e a distribuição de dados, sem simplesmente removê-la.

**Justificativa e limites:** manter `C` distribuída pode eliminar a concentração de dados no rank 0 e alterar o custo de comunicação. Porém, isso muda o local e possivelmente o modo de entrega do resultado: comparar com uma versão que inclui `Gatherv` só é justo se ambas cumprirem o mesmo contrato de saída e os custos equivalentes forem medidos. A ordem da redução do checksum também pode alterar o arredondamento.

**Como verificar:** medir memória e tempo da coleta, da redução e da escrita, conforme o modo de saída. Verificar elemento a elemento o arquivo completo, não apenas o checksum, e apresentar separadamente o desempenho para cada contrato de saída.

## 7. Ajustar a distribuição de trabalho e evitar granularidade excessiva

**Onde:** cálculo de `counts` e `displacements` e atribuição de linhas aos ranks.

**Problema possível:** a distribuição atual já é quase uniforme: o número de linhas por processo difere em no máximo uma. Ainda assim, para `P` próximo ou superior a `N`, alguns ranks recebem uma ou nenhuma linha; o custo dos coletivos e a coordenação podem superar o cálculo. Para matrizes densas, cada linha tem custo semelhante, então um escalonamento dinâmico não é automaticamente melhor.

**Proposta:** selecionar quantidades de processos compatíveis com a carga e avaliar divisões em blocos, especialmente se uma futura decomposição bidimensional alterar a distribuição. Evitar usar ranks sem trabalho útil, salvo quando o experimento quiser estudar explicitamente esse caso. Avaliar balanceamento dinâmico somente se medições mostrarem desequilíbrio real.

**Justificativa e limites:** mais trabalho por processo pode amortizar comunicação e sincronização; uma decomposição por blocos pode oferecer mais opções de distribuição. Por outro lado, usar menos processos reduz o paralelismo disponível, e tamanhos diferentes de blocos podem introduzir desequilíbrio nas bordas.

**Como verificar:** medir tempos por rank e quantidades de linhas ou blocos atribuídos, incluindo casos em que `N` não é divisível por `P`. Comparar eficiência e tempo absoluto para vários valores de `P`, sem confundir redução de recursos com aceleração do algoritmo.

## 8. Investigar a preparação dos dados e a medição de ponta a ponta

**Onde:** inicialização e construção de `bt` no rank 0, antes de `MPI_Barrier`.

**Problema possível:** preparar uma matriz completa transposta no rank 0 custa tempo e memória, embora esse custo esteja fora do tempo MPI atualmente relatado. Uma mudança que apenas transfira trabalho para fora da região cronometrada pode parecer uma melhoria sem acelerar a aplicação completa.

**Proposta:** medir também preparação, transposição e tempo de ponta a ponta, com limites temporais equivalentes entre versões. Se apropriado ao formato de entrada real, estudar leitura ou preparação distribuída e transposição em blocos. A inicialização determinística atual permite reconstruir elementos a partir dos índices, mas usá-la para eliminar comunicação só é válido para esse caso específico e não demonstra ganho para matrizes arbitrárias fornecidas como entrada.

**Justificativa e limites:** a preparação distribuída pode reduzir trabalho concentrado e evitar um gargalo oculto. Seu custo pode mudar de lugar ou gerar comunicação adicional; descartar a entrada e reconstruí-la por uma fórmula alteraria o problema geral. A comparação principal deve manter a mesma entrada e um contrato equivalente de saída.

**Como verificar:** apresentar tanto a métrica atual, para continuidade com a referência, quanto uma métrica de ponta a ponta definida igualmente para as versões. Documentar exatamente o que cada tempo inclui.

## Plano de investigação e situação atual

O plano abaixo orientou a avaliação: a referência foi medida, o núcleo local foi alterado e a comparação com a versão otimizada foi realizada no job 843126. A medição das fases e a investigação de afinidade, comunicação e variação entre alocações continuam pertinentes.

1. **Estabelecer a referência no Hype:** medir a implementação atual para diferentes tamanhos, processos e quantidades de nodos, com pelo menos cinco repetições por configuração. Guardar médias, desvios padrão, dados brutos e ambiente.
2. **Instrumentar antes de concluir:** registrar tempos locais do broadcast, distribuição, cálculo e coleta, além do tempo total original. Reduzir estatísticas por fase fora da região principal, sem acrescentar barreiras entre fases; chamadas MPI podem incluir espera por outros ranks. O máximo de cada fase pode ocorrer em ranks diferentes, portanto a soma desses máximos não equivale necessariamente ao máximo do tempo total.
3. **Atacar primeiro o núcleo local:** testar blocagem e vetorização separadamente e em conjunto, mantendo a comunicação e as flags controladas. Isso permite distinguir ganho de CPU de mudança no algoritmo distribuído.
4. **Investigar comunicação e memória conforme os dados:** testar colocação NUMA, compartilhamento por nodo, painéis ou distribuição bidimensional quando os resultados indicarem limitação de comunicação ou memória. Medir cada mudança isoladamente antes de combiná-las.
5. **Comparar a versão final com a MPI gerada por IA:** para cada configuração, calcular o ganho como `tempo médio MPI da IA / tempo médio MPI otimizado`; valores maiores que 1 indicam aceleração. Alternativamente, reportar a redução percentual do tempo como `100 × (tempo IA − tempo otimizado) / tempo IA`, identificando a métrica. Usar o mesmo problema, entrada, recursos, afinidade, política de threads, critério de saída e limites de medição. Mostrar também casos sem ganho.

Validar a matriz completa contra a implementação sequencial para todos os tamanhos e configurações considerados, inclusive bordas de blocos e divisões irregulares. O fluxo atual descrito na [avaliação no Hype](AVALIACAO_HYPE.md) valida as duas versões MPI elemento a elemento antes das medições e registra o checksum de cada execução. Os testes locais cobriram também dimensões irregulares; eles não substituem os experimentos no Hype.
