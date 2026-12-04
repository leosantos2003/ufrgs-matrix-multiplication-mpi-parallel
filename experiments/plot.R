#!/usr/bin/env Rscript
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 1) stop('Uso: Rscript experiments/plot.R DIRETORIO')
directory <- args[1]
if (!file.exists(file.path(directory, 'COMPLETE'))) stop('Coleta incompleta')
data <- read.csv(file.path(directory, 'summary.csv'))
raw <- read.csv(file.path(directory, 'raw.csv'))
comparison <- if (file.exists(file.path(directory, 'comparison.csv'))) read.csv(file.path(directory, 'comparison.csv')) else NULL
plotdir <- file.path(directory, 'figures')
dir.create(plotdir, showWarnings = FALSE)
colors <- c(mpi='#0072B2', mpi_optimized='#D55E00')
labels <- c(mpi='MPI referência', mpi_optimized='MPI otimizada')

open_plot <- function(filename, extension) {
  if (extension == 'png') png(paste0(filename, '.png'), width=1500, height=1100, res=180)
  else svg(paste0(filename, '.svg'), width=8.33, height=6.11)
  par(mar=c(5, 7, 5, 1.4), mgp=c(2.7, 0.8, 0), las=1, family='sans', xaxs='i', yaxs='i')
}
for (n in sort(unique(data$n))) {
  seqrow <- data[data$version == 'seq' & data$n == n, ]
  nodes_set <- sort(unique(data$nodes[data$version != 'seq' & data$n == n]))
  for (nodes in nodes_set) {
    mpi <- data[data$version != 'seq' & data$n == n & data$nodes == nodes, ]
    versions <- intersect(names(colors), unique(mpi$version))
    x <- sort(unique(mpi$processes))
    xlim <- c(0, max(x) * 1.12 + 0.1)
    for (metric in c('tempo', 'speedup')) {
      filename <- file.path(plotdir, sprintf('%s_n%d_nodos%d', metric, n, nodes))
      for (extension in c('png', 'svg')) {
        open_plot(filename, extension)
        if (metric == 'tempo') {
          observed <- raw$seconds[raw$version != 'seq' & raw$n == n & raw$nodes == nodes]
          ymax <- max(mpi$mean_seconds + mpi$sd_seconds, seqrow$mean_seconds + seqrow$sd_seconds, observed) * 1.15
          plot(xlim, c(0, ymax), type='n', xlim=xlim, ylim=c(0, ymax), xaxt='n',
               xlab='Processos MPI', ylab='', main=sprintf('Tempo medido • N = %d • %d nodo(s)', n, nodes))
          mtext('Tempo de execução (s)', side=2, line=5.3, las=0)
          rect(0, max(0, seqrow$mean_seconds-seqrow$sd_seconds), xlim[2],
               seqrow$mean_seconds+seqrow$sd_seconds, col='#E5E5E5', border=NA)
          abline(h=seqrow$mean_seconds, col='#555555', lty=2)
          for (v in versions) {
            rows <- mpi[mpi$version == v, ]; rows <- rows[order(rows$processes), ]
            arrows(rows$processes, pmax(0, rows$mean_seconds-rows$sd_seconds), rows$processes,
                   rows$mean_seconds+rows$sd_seconds, angle=90, code=3, length=0.04, col=colors[v])
            lines(rows$processes, rows$mean_seconds, type='b', pch=16, col=colors[v])
            for (p in rows$processes) {
              obs <- raw$seconds[raw$version == v & raw$n == n & raw$nodes == nodes & raw$processes == p]
              spacing <- if (length(x) > 1) min(diff(x)) else 1
              offsets <- seq(-0.10, 0.10, length.out=length(obs)) * spacing
              points(p + offsets, obs, pch=1, col=colors[v], cex=0.6)
            }
          }
          legend('topleft', legend=c(labels[versions], 'Sequencial ± DP'), col=c(colors[versions], '#777777'),
                 lty=c(rep(1, length(versions)), 2), pch=c(rep(16, length(versions)), NA), bty='n', cex=0.8)
          mtext('Círculos: observações; pontos e barras: média ± DP', side=3, line=0.5, cex=0.75)
        } else {
          ymax <- max(mpi$speedup_ci_high, 1) * 1.15
          plot(xlim, c(0, ymax), type='n', xlim=xlim, ylim=c(0, ymax), xaxt='n',
               xlab='Processos MPI', ylab='', main=sprintf('Speedup • N = %d • %d nodo(s)', n, nodes))
          mtext('Speedup sobre o sequencial (vezes)', side=2, line=5.3, las=0)
          abline(h=1, col='#777777', lty=2)
          for (v in versions) {
            rows <- mpi[mpi$version == v, ]; rows <- rows[order(rows$processes), ]
            arrows(rows$processes, rows$speedup_ci_low, rows$processes, rows$speedup_ci_high,
                   angle=90, code=3, length=0.04, col=colors[v])
            lines(rows$processes, rows$speedup, type='b', pch=16, col=colors[v])
          }
          legend('topleft', legend=labels[versions], col=colors[versions], lty=1, pch=16, bty='n', cex=0.8)
          mtext('Razão das médias; barras: intervalo bootstrap percentil de 95%', side=3, line=0.5, cex=0.75)
        }
        axis(1, at=x); box(bty='l'); dev.off()
      }
    }
    if (!is.null(comparison)) {
      gain <- comparison[comparison$n == n & comparison$nodes == nodes, ]
      gain <- gain[order(gain$processes), ]
      filename <- file.path(plotdir, sprintf('ganho_n%d_nodos%d', n, nodes))
      for (extension in c('png', 'svg')) {
        open_plot(filename, extension)
        ymax <- max(gain$gain_ci_high, 1) * 1.15
        plot(gain$processes, gain$gain, type='b', pch=16, col='#009E73', xlim=xlim, ylim=c(0, ymax), xaxt='n',
             xlab='Processos MPI', ylab='', main=sprintf('Ganho MPI • N = %d • %d nodo(s)', n, nodes))
        mtext('Tempo referência / tempo otimizado', side=2, line=5.3, las=0)
        abline(h=1, col='#777777', lty=2)
        arrows(gain$processes, gain$gain_ci_low, gain$processes, gain$gain_ci_high,
               angle=90, code=3, length=0.04, col='#009E73')
        mtext('Razão das médias; barras: intervalo bootstrap percentil de 95%', side=3, line=0.5, cex=0.75)
        axis(1, at=x); box(bty='l'); dev.off()
      }
    }
  }
}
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
    sprintf('%s • %d nodo(s) • %d processo(s)', labels[config$version], config$nodes, config$processes)
  for (extension in c('png', 'svg')) {
    open_plot(filename, extension)
    plot(seq_len(nrow(sample)), sample$seconds, type='b', pch=16, col='#0072B2',
         ylim=c(0, max(sample$seconds) * 1.15), xaxt='n', xlab='Ordem nesta configuração', ylab='',
         main=sprintf('Tempos individuais • N = %d', config$n))
    mtext('Tempo de execução (s)', side=2, line=5.3, las=0)
    mtext(sprintf('%s • execuções na ordem de coleta', label), side=3, line=0.5, cex=0.8)
    ticks <- pretty(c(1, nrow(sample)), n=8)
    axis(1, at=ticks[ticks >= 1 & ticks <= nrow(sample) & ticks == floor(ticks)])
    box(bty='l'); dev.off()
  }
}
cat('Gráficos:', plotdir, '\n')
