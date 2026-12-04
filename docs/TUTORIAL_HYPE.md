# Tutorial: executar a avaliação no Hype do PCAD

Este guia reúne os comandos usados para acessar o PCAD e executar os experimentos deste projeto. O ambiente do cluster pode mudar; confira sempre a disponibilidade da partição, os recursos e as ferramentas antes de submeter um job.

O projeto mede as versões sequencial e MPI. A versão otimizada e sua comparação com a versão gerada por IA ainda não estão incluídas. Os experimentos para a avaliação devem ser realizados no Hype; o teste pequeno deste tutorial serve apenas para verificar o funcionamento.

## 1. Acessar o PCAD

No terminal **do seu computador**, ajuste a permissão da chave, se necessário, e conecte-se:

```bash
chmod 600 ~/.ssh/id_ed25519
ssh -i ~/.ssh/id_ed25519 -o IdentitiesOnly=yes lrsantos@pcad.inf.ufrgs.br
```

Após conectar, o prompt deverá indicar o PCAD, por exemplo:

```text
lrsantos@gppd-hpc:~$
```

`gppd-hpc` é o nodo de acesso. Na verificação realizada para este projeto, `mpicc` estava bloqueado nesse nodo para evitar tarefas pesadas. O script de submissão compila o programa dentro da alocação de computação. Não execute os experimentos diretamente no nodo de acesso.

## 2. Copiar ou atualizar o projeto

Em **outro terminal do seu computador**, na pasta do projeto, execute:

```bash
cd "/home/leonardo/UFRGS/UFRGS - Engenharia de Computação/Cadeiras Eletivas/INF01008 - Programação Paralela/trabalho-3-mpi"

rsync -av \
  -e "ssh -i ~/.ssh/id_ed25519 -o IdentitiesOnly=yes" \
  --exclude='.git/' --exclude='build/' --exclude='results/' \
  ./ lrsantos@pcad.inf.ufrgs.br:~/trabalho-3-mpi/
```

Esse comando copia também arquivos ainda não adicionados ao Git. Ele não apaga arquivos remotos, mas **pode sobrescrever arquivos remotos de mesmo nome**, incluindo ajustes feitos diretamente no PCAD. Confira e preserve esses ajustes antes de atualizar, especialmente `experiments/slurm.sh`. As pastas `build/` e `results/` não são enviadas; os executáveis serão recompilados no job.

De volta ao terminal do **PCAD**:

```bash
cd ~/trabalho-3-mpi
ls
```

Os comandos `sbatch` deste guia devem ser executados na raiz do projeto. O script usa esse diretório como origem e destino dos arquivos.

## 3. Conferir a partição e as ferramentas

No PCAD, execute:

```bash
sinfo -p hype
command -v gcc mpicc python3 Rscript
python3 --version
mpirun --version
srun --mpi=list
scontrol show partition hype
```

- Em `sinfo`, `idle` indica nodo livre; `alloc`, alocado; e `inval` indica que o nodo está em estado inválido para o Slurm. Um job pode aguardar mesmo que a partição esteja ativa.
- O projeto precisa de GCC, MPI, Python 3.9 ou posterior e, para os gráficos, R com `Rscript`. Um caminho exibido para `mpicc` no nodo de acesso não significa que a compilação esteja permitida nele.
- A disponibilidade de `Rscript` no nodo de acesso não garante que ele esteja disponível nos nodos de computação, e vice-versa.
- `srun --mpi=list` mostra os plugins do Slurm. Ver `pmix` na lista não garante, por si só, compatibilidade com a biblioteca MPI instalada.

Na consulta já realizada, a partição `hype` estava ativa com limite de um dia, o Python era 3.11.2, o Open MPI era 4.1.4, e `pmix` e `pmi2` apareciam na lista. O comando `module` e `Rscript` não estavam disponíveis no nodo de acesso. **Essas observações podem mudar** e a execução MPI multinodo ainda precisa ser confirmada pelo teste.

## 4. Revisar o script de submissão

No PCAD:

```bash
nano experiments/slurm.sh
```

O script fornecido solicita inicialmente dois nodos exclusivos da partição `hype`, até oito tarefas por nodo, uma CPU por tarefa e limite de quatro horas. Confirme que os recursos e o tempo são adequados às regras e à disponibilidade atuais. Dentro do job, o script recompila o projeto, coleta os dados, calcula o resumo e gera gráficos.

### Se o R não estiver disponível

O arquivo original no projeto chama `Rscript` diretamente na última linha. Se o R não estiver instalado no nodo de computação, a coleta e o resumo podem ter sido concluídos, mas o job terminará com erro nessa etapa. Para permitir que ele termine sem gerar os gráficos, substitua esta última linha:

```bash
Rscript experiments/plot.R "results/job-${SLURM_JOB_ID}"
```

por:

```bash
if command -v Rscript >/dev/null 2>&1; then
  Rscript experiments/plot.R "results/job-${SLURM_JOB_ID}"
else
  echo "Rscript não encontrado; gere os gráficos em outro ambiente."
fi
```

No `nano`, use `Ctrl+O` e `Enter` para salvar e `Ctrl+X` para sair. Essa alteração em uma cópia remota não modifica automaticamente a cópia no seu computador. Caso sincronize o projeto novamente, cuide para não sobrescrever a alteração sem querer.

## 5. Submeter um teste pequeno

A partir da raiz do projeto no PCAD:

```bash
export SIZES=32
export PROCESSES=1,2
export NODES=1,2
export REPETITIONS=5
export SRUN_OPTIONS=--mpi=pmix

sbatch --time=00:03:00 experiments/slurm.sh
```

O teste mede a versão sequencial e as configurações MPI com um processo em um nodo, dois processos em um nodo e dois processos em dois nodos. Cada configuração é repetida cinco vezes; antes das medições, as matrizes resultantes são comparadas elemento a elemento.

O uso de `--mpi=pmix` é uma configuração **a testar**, não uma compatibilidade já comprovada. Três minutos são uma estimativa: a inicialização de vários passos `srun` pode levar mais tempo. Um tempo solicitado menor pode facilitar o encaixe na fila, mas não garante início mais rápido: a disponibilidade dos dois nodos e as políticas do escalonador também importam. Se o teste atingir o limite, consulte os logs e ajuste o tempo.

O comando retorna algo como:

```text
Submitted batch job 842740
```

Guarde o número retornado. `842740` é apenas o exemplo do teste já submetido; jobs posteriores receberão outros números. É possível desconectar do SSH: o Slurm mantém o job na fila ou em execução.

## 6. Acompanhar e verificar o resultado

No PCAD, substitua `842740` pelo número do seu job:

```bash
squeue -j 842740
```

`PENDING` significa que o job aguarda; `Resources` normalmente indica espera por recursos. `RUNNING` significa que está executando. Para listar todos os seus jobs:

```bash
squeue -u "$USER"
```

Quando o job deixar de aparecer na fila, consulte o histórico:

```bash
sacct -j 842740 --format=JobID,State,ExitCode,Elapsed
```

Na linha principal do job, `COMPLETED` com código `0:0` indica conclusão sem erro. `FAILED`, `TIMEOUT`, `CANCELLED` ou outro estado exige inspeção. `sacct` também pode exibir linhas para os passos do job.

Confira a saída, os erros e o diretório de resultados:

```bash
cat matmul-842740.err
tail -n 40 matmul-842740.out
ls results/job-842740/
```

O arquivo `COMPLETE` indica que **a coleta** terminou; ele é criado antes da análise e dos gráficos. Verifique também a presença de `summary.csv` e `figures/` para saber se essas etapas foram concluídas. Se o R não estiver disponível e o script tiver sido ajustado conforme a seção 4, a pasta de gráficos não será criada no PCAD.

Se for necessário cancelar um job seu, substitua o número e execute:

```bash
scancel 842740
```

## 7. Submeter a coleta para avaliação

Somente após o teste funcional passar, limpe as variáveis usadas nele e confira a configuração do script:

```bash
unset SIZES PROCESSES NODES REPETITIONS
```

Essas variáveis permanecem na sessão até serem alteradas, removidas ou até a sessão terminar. `SRUN_OPTIONS` permanece definido; mantenha-o se o teste confirmou que a opção é adequada, ou ajuste-o conforme o ambiente.

Com os valores atuais do script, a coleta padrão considera N = 256, 512 e 1024; 1, 2, 4 e 8 processos; um e dois nodos nas combinações válidas; e cinco repetições:

```bash
sbatch experiments/slurm.sh
```

O limite padrão é de quatro horas. Ajuste-o e escolha tamanhos representativos com base no tempo observado em testes piloto e nos limites atuais do Hype. Um exemplo de parâmetros alternativos é:

```bash
export SIZES=512,1024,2048
export PROCESSES=1,2,4,8
export NODES=1,2
export REPETITIONS=5

sbatch --time=04:00:00 experiments/slurm.sh
```

O valor escolhido para o limite deve incluir compilação, inicialização, validação, todas as repetições e análise, não apenas os tempos medidos. Ajuste também os recursos do script ao aumentar processos por nodo. Uma coleta interrompida não produz `COMPLETE`; submeta outra com um novo job. Evite executar vários jobs deste projeto simultaneamente no mesmo diretório, pois eles recompilam os mesmos arquivos em `build/`.

## 8. Copiar os resultados para o computador

No terminal **do seu computador**, a partir da pasta local do projeto, substitua `842740` pelo ID desejado:

```bash
mkdir -p results/job-842740
rsync -av \
  -e "ssh -i ~/.ssh/id_ed25519 -o IdentitiesOnly=yes" \
  lrsantos@pcad.inf.ufrgs.br:~/trabalho-3-mpi/results/job-842740/ \
  results/job-842740/

rsync -av \
  -e "ssh -i ~/.ssh/id_ed25519 -o IdentitiesOnly=yes" \
  lrsantos@pcad.inf.ufrgs.br:~/trabalho-3-mpi/matmul-842740.out \
  lrsantos@pcad.inf.ufrgs.br:~/trabalho-3-mpi/matmul-842740.err \
  ./
```

Guarde os dados brutos `raw.csv`, o resumo `summary.csv`, `metadata.json`, `analysis.json`, a pasta `logs/` e as saídas do Slurm. O diretório `figures/`, quando gerado, contém gráficos de tempo e speedup em PNG e SVG e gráficos de sequência das medições.

Para gerar ou regenerar os gráficos **no seu computador**, após copiar uma coleta completa e com R instalado:

```bash
Rscript experiments/plot.R results/job-842740
```

Se for necessário refazer também o resumo:

```bash
python3 experiments/analyze.py results/job-842740
Rscript experiments/plot.R results/job-842740
```

## 9. Diagnóstico rápido

- **Job aguardando com `Resources`:** use `squeue -j ID` e `sinfo -p hype`. Dois nodos precisam estar disponíveis simultaneamente; reduzir o tempo solicitado não garante início imediato.
- **`mpicc` bloqueado no acesso:** a compilação deve ocorrer dentro do job, como no script. Consulte `matmul-ID.err` e `matmul-ID.out` se ela falhar no nodo de computação.
- **Erro de MPI ou PMIx:** consulte primeiro `matmul-ID.err` e os arquivos de `results/job-ID/logs/`. A presença de um plugin em `srun --mpi=list` não prova compatibilidade; verifique a instalação MPI e as orientações do PCAD antes de trocar `SRUN_OPTIONS`.
- **`Rscript: command not found`:** o job original pode ter concluído a coleta e o resumo antes de falhar nos gráficos. Copie os resultados e gere os gráficos localmente; para novos jobs, use a verificação condicional da seção 4.
- **`TIMEOUT`:** verifique quanto avançou em `matmul-ID.out` e nos logs. Aumente o limite de tempo e submeta novamente; não use dados incompletos como se fossem a coleta completa.
- **Sem `COMPLETE`:** a coleta não terminou. Preserve os logs para diagnóstico; o analisador recusa esse diretório incompleto.
- **`COMPLETED`, mas sem gráficos:** confira a mensagem sobre `Rscript` e se `summary.csv` existe. `COMPLETE` sozinho não comprova sucesso das etapas posteriores.

Para detalhes dos tempos medidos, da validação e da interpretação dos resultados, consulte a [avaliação no Hype](AVALIACAO_HYPE.md) e a [explicação do código MPI](MATMUL_MPI.md).
