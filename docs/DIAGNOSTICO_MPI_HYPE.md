# Diagnóstico de comunicação MPI no Hype

Este documento registra as falhas observadas no Hype, os testes realizados e a configuração que permitiu concluir a coleta com `N = 512`. A causa exata da falha de comunicação ainda não foi determinada.

## Contexto e sintoma

Os experimentos usam `srun --mpi=pmix` para executar a versão MPI. No primeiro teste, o job **842740** concluiu a validação e a coleta de `N = 32` em um e dois nodos, usando `hype3` e `hype5`.

Nos logs individuais, o Open MPI 4.1.4 avisou que encontrou um dispositivo OpenFabrics sem portas ativas detectadas ou utilizáveis e que o componente `openib` seria ignorado. Esse aviso, por si só, **não identifica o transporte efetivamente usado** nem comprova a causa de uma falha. A opção `--mpi=pmix` seleciona a integração de inicialização com o Slurm; ela não determina, por si só, o transporte das mensagens MPI.

Em seguida, o job **843092**, com `N = 512`, terminou por limite de tempo após aproximadamente cinco minutos. As validações com um nodo e 1, 2 e 4 processos terminaram. A primeira validação em dois nodos, `hype1` e `hype5`, com dois processos, permaneceu ativa até o cancelamento. A coleta não começou: o diretório desse job continha apenas metadados e logs parciais, sem `raw.csv` ou `COMPLETE`.

O coletor captura a saída do comando e só grava o log individual depois que o processo termina. Por isso, a tentativa interrompida não gerou seu próprio log individual. O último log concluído foi o da validação em um nodo com quatro processos, que informou tempo de **0,043746876 s** e checksum `9663542224`.

## Diagnósticos realizados

Foi criado no PCAD o script `diagnostico_mpi.sh`, com uma alocação de dois nodos e um processo por nodo. Ele recompilou o programa dentro da alocação e executou três tentativas sequenciais, cada uma limitada a 20 segundos:

1. `N = 32`, com seleção padrão do Open MPI;
2. `N = 512`, com seleção padrão;
3. `N = 512`, solicitando `OMPI_MCA_pml=ob1` e `OMPI_MCA_btl=self,vader,tcp`.

O `srun` usou `--mpi=pmix`. Nas duas primeiras tentativas, as variáveis `OMPI_MCA_pml` e `OMPI_MCA_btl` foram removidas do ambiente do comando, permitindo a seleção padrão. Em caso de limite, `timeout` interrompeu a tentativa para que o teste seguinte pudesse começar.

| Job | Nodos | Padrão, N=32 | Padrão, N=512 | TCP explícito, N=512 |
|---|---|---|---|---|
| 843109 | `hype1`, `hype2` | Concluiu; código 0 | Concluiu em 0,101942923 s; código 0 | Concluiu em 0,102186130 s; código 0 |
| 843110 | `hype1`, `hype5` | Concluiu; código 0 | Não concluiu em 20 s; código 124 | Concluiu em 0,103530766 s; código 0 |

Os tempos da tabela são os tempos internos informados pelo programa, não a duração do passo Slurm. Nas tentativas que terminaram, o checksum foi `2347744` para `N = 32` e `9663542224` para `N = 512`. No job 843110, o passo MPI da segunda tentativa foi cancelado pelo `timeout`; o job principal terminou com `COMPLETED` porque o script prosseguiu para o terceiro teste. Assim, é necessário conferir **o código de cada tentativa**, além do estado geral do job.

Os resultados são compatíveis com um problema dependente da seleção de comunicação ou das interfaces disponíveis entre `hype1` e `hype5`. Eles **não identificam o componente ou a interface responsável**, não provam que `hype5` esteja defeituoso e não demonstram se a falha é permanente. Um resultado bem-sucedido por opção também não permite comparar o desempenho dos transportes de maneira confiável.

## Configuração usada na coleta seguinte

Para o próximo teste, foram solicitadas as seguintes variáveis antes da submissão:

```bash
export SRUN_OPTIONS=--mpi=pmix
export OMPI_MCA_pml=ob1
export OMPI_MCA_btl=self,vader,tcp
```

`ob1` é a camada PML selecionada; `self`, `vader` e `tcp` são os componentes BTL solicitados para comunicação consigo mesmo, entre processos no mesmo nodo e por TCP, respectivamente. Eles são uma configuração de diagnóstico e contorno, não uma garantia de que seja a melhor configuração para todos os nodos. Confirme com o PCAD a rede e as opções recomendadas antes de tirar conclusões sobre desempenho multinodo.

O job **843111** concluiu em **31 segundos**, com cinco repetições para `N = 512`, processos 1, 2 e 4 e combinações válidas de um e dois nodos. A validação, a coleta, o resumo e os gráficos terminaram; os nodos registrados foram `hype1` e `hype2`. Os arquivos locais estão em [`results/job-843111/`](../results/job-843111/) e a saída principal em [`matmul-843111.out`](../matmul-843111.out).

O coletor usado naquele job **não registrava automaticamente** as variáveis `OMPI_MCA_*` em `metadata.json`. A configuração acima foi registrada manualmente em [`mpi-environment.txt`](../results/job-843111/mpi-environment.txt), conforme os comandos solicitados para a submissão; esse registro não é uma captura automática do ambiente do job. O coletor atual registra essas variáveis: o [`metadata.json` do job 843126](../results/job-843126/metadata.json) confirma `pml=ob1` e `btl=self,vader,tcp` no ambiente do coletor. A pasta `results/` e os logs principais estão ignorados pelo Git e devem ser preservados separadamente.

## Como repetir o diagnóstico

No PCAD, a partir da raiz do projeto, crie o script abaixo. Ele executa testes curtos; não altera o código C nem gera dados para a avaliação de desempenho. Não o execute simultaneamente com outro job do projeto que recompile os mesmos executáveis em `build/`.

```bash
cd ~/trabalho-3-mpi

cat > diagnostico_mpi.sh <<'SCRIPT'
#!/bin/bash
#SBATCH --job-name=diagnostico-mpi
#SBATCH --partition=hype
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:02:00
#SBATCH --output=diagnostico-%j.out
#SBATCH --error=diagnostico-%j.err

set -u
cd "$SLURM_SUBMIT_DIR" || exit 1
make -B all || exit 1

echo "Nodos: $SLURM_JOB_NODELIST"

echo "=== 1. Configuração padrão, N=32 ==="
env -u OMPI_MCA_pml -u OMPI_MCA_btl \
  timeout -k 5s 20s \
  srun --nodes=2 --ntasks=2 --ntasks-per-node=1 \
       --cpu-bind=cores --mpi=pmix ./build/matmul_mpi 32
echo "Código da tentativa 1: $?"

echo "=== 2. Configuração padrão, N=512 ==="
env -u OMPI_MCA_pml -u OMPI_MCA_btl \
  timeout -k 5s 20s \
  srun --nodes=2 --ntasks=2 --ntasks-per-node=1 \
       --cpu-bind=cores --mpi=pmix ./build/matmul_mpi 512
echo "Código da tentativa 2: $?"

echo "=== 3. TCP explícito, N=512 ==="
env OMPI_MCA_pml=ob1 OMPI_MCA_btl=self,vader,tcp \
  timeout -k 5s 20s \
  srun --nodes=2 --ntasks=2 --ntasks-per-node=1 \
       --cpu-bind=cores --mpi=pmix ./build/matmul_mpi 512
echo "Código da tentativa 3: $?"
SCRIPT
```

Para permitir que o Slurm escolha os dois nodos:

```bash
sbatch diagnostico_mpi.sh
```

Para investigar novamente o par específico do job interrompido, se estiver disponível:

```bash
sbatch --nodelist=hype1,hype5 diagnostico_mpi.sh
```

Anote o ID e, quando o job terminar, substitua `ID` nas consultas:

```bash
sacct -j ID --format=JobID,JobName,State,ExitCode,Elapsed
cat diagnostico-ID.out
cat diagnostico-ID.err
```

O código `0` indica conclusão da tentativa; `124` normalmente indica que ela atingiu o limite de 20 segundos. Outros códigos e mensagens devem ser investigados. A escolha de nodos específicos pode aumentar a espera na fila.

## Próximos cuidados

- Preservar o log do job interrompido e os logs de diagnóstico, anotando nodos, versões, parâmetros MPI e data.
- Consultar a administração ou documentação do PCAD sobre as interfaces e o transporte recomendado; não eliminar o aviso sem entender sua origem.
- Repetir testes em pares de nodos e horários diferentes antes de generalizar a falha ou a solução.
- Usar a mesma configuração de comunicação para as versões e cenários comparados, informando as diferenças quando houver. O job `842740` usou seleção padrão; o registro do job `843111` indica TCP explícito.
- Instrumentar as fases MPI ou usar ferramentas apropriadas se for necessário identificar onde o programa espera; os tempos atuais incluem comunicação e cálculo juntos.
