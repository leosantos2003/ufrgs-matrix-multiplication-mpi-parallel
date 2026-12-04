# Otimização do núcleo local MPI

## Escolha

A versão [`matmul_mpi_optimized.c`](../matmul_mpi_optimized.c) calcula quatro elementos da mesma linha de `C` simultaneamente. A mudança está restrita a `multiply_rows`: a distribuição por linhas, os coletivos, o formato de saída e a região cronometrada são os mesmos da [referência MPI](../matmul_mpi.c).

No job 843114, para `N = 1024` em um nodo, a média passou de 1,071 s com um processo para 0,203 s com oito processos. Em dois nodos, oito processos foram mais lentos que quatro para os três tamanhos testados. Esses dados apontam oportunidades tanto no cálculo quanto na comunicação, mas **não medem as fases separadamente** e não demonstram qual é o maior gargalo. A otimização do núcleo local foi escolhida por atacar o trabalho cúbico com uma alteração pequena, sem modificar o protocolo MPI. Ela corresponde à proposta de calcular vários elementos por vez nas [oportunidades de otimização](OPORTUNIDADES_OTIMIZACAO.md).

## Funcionamento

Para cada linha local de `A`, o laço percorre grupos de quatro linhas de `bt` (colunas da matriz original `B`). Em cada iteração de `k`, carrega `A[i,k]` e o reutiliza nos quatro produtos, mantendo quatro somas independentes. Isso reduz leituras repetidas de `A` no código e permite ao processador executar operações independentes em paralelo. O benefício real depende do compilador, dos registradores e da hierarquia de memória; não se presume uma instrução SIMD específica.

Cada soma continua percorrendo `k` em ordem crescente. As últimas zero a três colunas são calculadas pelo laço escalar original, e processos sem linhas locais não entram no laço. Não há buffers adicionais nem dependências de bibliotecas. A ordem por elemento é preservada no código-fonte, mas compiladores e flags diferentes ainda podem produzir diferenças de arredondamento; a validação para dados gerais deve usar uma tolerância apropriada.

## Resultado no Hype

No job **843126**, a matriz completa de cada configuração MPI foi validada contra o sequencial antes das medições. A versão otimizada teve tempo médio menor nas 21 configurações comparadas, com ganhos de **1,037× a 3,021×** sobre a MPI de referência. Para `N = 1024`, um nodo e um processo, as médias foram 1074,481 ms e 355,629 ms, respectivamente; para `N = 256`, dois nodos e oito processos, foram 25,815 ms e 24,901 ms.

Os tempos incluem comunicação e cálculo, de modo que o ganho não mede isoladamente o núcleo local. Trata-se de cinco repetições em uma única alocação; oito processos em dois nodos foram mais lentos que quatro nos três tamanhos, e a causa não foi isolada. A [avaliação no Hype](AVALIACAO_HYPE.md) apresenta todas as configurações, a variabilidade e as limitações.

## Verificação local

Ambas as versões MPI foram compiladas com `mpicc -O3 -std=c11 -Wall -Wextra -Wpedantic`, e a sequencial com as mesmas flags usando `gcc`. No computador local, com GCC 13.3.0 e Open MPI 4.1.6, a saída binária completa da versão otimizada foi idêntica à sequencial nos seguintes pares `(N, processos)`:

`(1,1)`, `(2,4)`, `(3,2)`, `(4,3)`, `(5,2)`, `(7,8)`, `(31,4)`, `(32,2)`, `(33,4)`, `(65,3)`, `(256,4)`, `(512,4)` e `(1024,4)`.

Esses casos incluem bordas dos grupos de quatro, divisão irregular e processos sem linhas. As entradas geradas pelos programas são inteiras representáveis exatamente; a igualdade binária observada não comprova igualdade exata para entradas arbitrárias de ponto flutuante.

Também foram realizadas cinco execuções locais por versão e configuração, em ordem embaralhada, no Intel Core i7-1355U. A tabela apresenta médias da região MPI usual, em segundos, e a razão `referência / otimizada`:

| N | Processos | Referência | Otimizada | Razão |
|---:|---:|---:|---:|---:|
| 256 | 1 | 0,013650 | 0,007221 | 1,89× |
| 512 | 1 | 0,054113 | 0,025021 | 2,16× |
| 1024 | 1 | 0,448753 | 0,181483 | 2,47× |
| 512 | 4 | 0,032062 | 0,014427 | 2,22× |
| 1024 | 4 | 0,366714 | 0,270838 | 1,35× |

São testes exploratórios em um único computador, sem controle de afinidade ou isolamento de carga; não são resultados do Hype nem garantem ganho em outras configurações. O tempo inclui comunicação e cálculo, sem separá-los. Em especial, a redução do custo local pode tornar a comunicação proporcionalmente mais importante.

## Como continuar a avaliação

Para compilar e executar a versão otimizada manualmente:

```sh
mpicc -O3 -std=c11 -Wall -Wextra -Wpedantic matmul_mpi_optimized.c -o build/matmul_mpi_optimized
mpirun -np 4 ./build/matmul_mpi_optimized 512 resultado.bin
```

Crie `build/` antes, se necessário. O `Makefile` e o coletor incluem as três versões. Para executar a comparação no Hype, siga o roteiro de [Avaliação no Hype](AVALIACAO_HYPE.md). O coletor valida a matriz completa e mede as duas versões MPI com as mesmas entradas, flags, recursos, afinidade solicitada e configuração de rede, com pelo menos cinco repetições por configuração. Preserve as medições individuais e registre também casos sem ganho. A medição por fase, proposta em [Oportunidades de otimização](OPORTUNIDADES_OTIMIZACAO.md), ajudará a distinguir cálculo de comunicação antes de escolher mudanças adicionais.
