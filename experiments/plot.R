#!/usr/bin/env Rscript
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 1) stop('Uso: Rscript experiments/plot.R DIRETORIO')
directory <- args[1]
if (!file.exists(file.path(directory, 'COMPLETE'))) stop('Coleta incompleta')
data <- read.csv(file.path(directory, 'summary.csv'))
raw <- read.csv(file.path(directory, 'raw.csv'))
plotdir <- file.path(directory, 'figures')
dir.create(plotdir, showWarnings = FALSE)

for (n in sort(unique(data$n))) {
  seqrow <- data[data$version == 'seq' & data$n == n, ]
  for (nodes in sort(unique(data$nodes[data$version == 'mpi' & data$n == n]))) {
    mpi <- data[data$version == 'mpi' & data$n == n & data$nodes == nodes, ]
    mpi <- mpi[order(mpi$processes), ]
    for (metric in c('tempo', 'speedup')) {
      filename <- file.path(plotdir, sprintf('%s_n%d_nodos%d', metric, n, nodes))
      for (extension in c('png', 'svg')) {
        if (extension == 'png') png(paste0(filename, '.png'), width=1500, height=1100, res=180)
        else svg(paste0(filename, '.svg'), width=8.33, height=6.11)
        par(mar=c(5.0, 8.2, 5.2, 1.4), mgp=c(2.7, 0.8, 0), las=1, family='sans', xaxs='i', yaxs='i')
        x <- mpi$processes
        xlim <- c(0, max(x) * 1.12 + 0.1)
        if (metric == 'tempo') {
          observed <- raw$seconds[raw$version == 'mpi' & raw$n == n & raw$nodes == nodes]
          ymax <- max(mpi$mean_seconds + mpi$sd_seconds, seqrow$mean_seconds + seqrow$sd_seconds, observed) * 1.15
          plot(x, mpi$mean_seconds, type='n', xlim=xlim, ylim=c(0, ymax), xaxt='n',
               xlab='Processos MPI', ylab='',
               main=sprintf('Tempo medido • N = %d • %d nodo(s)', n, nodes))
          mtext('Tempo de execução (s)', side=2, line=6.3, las=0)
          rect(0, max(0, seqrow$mean_seconds-seqrow$sd_seconds), xlim[2],
               seqrow$mean_seconds+seqrow$sd_seconds, col='#E5E5E5', border=NA)
          abline(h=seqrow$mean_seconds, col='#555555', lty=2, lwd=1.4)
          # Observações individuais, com deslocamento horizontal apenas para legibilidade.
          spacing <- if (length(x) > 1) min(diff(x)) else 1
          for (p in x) {
            observations <- raw$seconds[raw$version == 'mpi' & raw$n == n &
                                        raw$nodes == nodes & raw$processes == p]
            offsets <- if (length(observations) == 1) 0 else seq(-0.12, 0.12, length.out=length(observations)) * spacing
            points(p + offsets, observations, pch=1, col='#666666', cex=0.7)
          }
          arrows(x, pmax(0, mpi$mean_seconds-mpi$sd_seconds), x, mpi$mean_seconds+mpi$sd_seconds,
                 angle=90, code=3, length=0.04, col='#0072B2', lwd=1.4)
          points(x, mpi$mean_seconds, pch=16, col='#0072B2', cex=1.2)
          mtext('Círculos: execuções MPI; pontos e barras: média ± DP; faixa: sequencial ± DP', side=3, line=0.7, cex=0.73)
        } else {
          ymax <- max(mpi$speedup_ci_high, 1) * 1.15
          plot(x, mpi$speedup, type='n', xlim=xlim, ylim=c(0, ymax), xaxt='n',
               xlab='Processos MPI', ylab='',
               main=sprintf('Speedup • N = %d • %d nodo(s)', n, nodes))
          mtext('Speedup sobre a versão sequencial (vezes)', side=2, line=6.3, las=0)
          abline(h=1, col='#777777', lty=2)
          arrows(x, mpi$speedup_ci_low, x, mpi$speedup_ci_high,
                 angle=90, code=3, length=0.04, col='#0072B2', lwd=1.4)
          points(x, mpi$speedup, pch=16, col='#0072B2', cex=1.2)
          mtext('Razão das médias; barras: intervalo bootstrap percentil de 95%', side=3, line=0.7, cex=0.8)
        }
        axis(1, at=x)
        box(bty='l')
        dev.off()
      }
    }
  }
}
# Cada série mostra a ordem dentro de uma configuração, sem misturar escalas.
diagdir <- file.path(plotdir, 'sequencias')
dir.create(diagdir, showWarnings = FALSE)
configs <- unique(raw[c('version', 'n', 'nodes', 'processes')])
for (i in seq_len(nrow(configs))) {
  config <- configs[i, ]
  sample <- raw[raw$version == config$version & raw$n == config$n &
                raw$nodes == config$nodes & raw$processes == config$processes, ]
  sample <- sample[order(sample$timestamp_utc), ]
  filename <- file.path(diagdir, sprintf('sequencia_%s_n%d_nodos%d_p%d',
                          config$version, config$n, config$nodes, config$processes))
  label <- if (config$version == 'seq') 'Sequencial' else
    sprintf('MPI • %d nodo(s) • %d processo(s)', config$nodes, config$processes)
  for (extension in c('png', 'svg')) {
    if (extension == 'png') png(paste0(filename, '.png'), width=1500, height=1100, res=180)
    else svg(paste0(filename, '.svg'), width=8.33, height=6.11)
    par(mar=c(5.0, 8.2, 5.2, 1.4), mgp=c(2.7, 0.8, 0), las=1, family='sans', yaxs='i')
    plot(seq_len(nrow(sample)), sample$seconds, type='b', pch=16, col='#0072B2',
         ylim=c(0, max(sample$seconds) * 1.15), xaxt='n', xlab='Ordem nesta configuração', ylab='',
         main=sprintf('Tempos individuais • N = %d • %s', config$n, label))
    mtext('Tempo de execução (s)', side=2, line=6.3, las=0)
    mtext('Execuções na ordem de coleta; linhas apenas destacam a sequência', side=3, line=0.7, cex=0.8)
    ticks <- pretty(c(1, nrow(sample)), n=8)
    axis(1, at=ticks[ticks >= 1 & ticks <= nrow(sample)])
    box(bty='l')
    dev.off()
  }
}
cat('Gráficos:', plotdir, '\n')
