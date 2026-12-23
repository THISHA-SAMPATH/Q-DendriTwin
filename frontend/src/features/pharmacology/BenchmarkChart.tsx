import ReactECharts from 'echarts-for-react/lib/core'
import { LineChart } from 'echarts/charts'
import {
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
} from 'echarts/components'
import * as echarts from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { useMemo } from 'react'

import { chartTheme } from '@/design/tokens'

import { ARMS, type Benchmark } from './schemas'

/**
 * Mean ROC-AUC against training-set size, one line per arm.
 *
 * **Four series, so a legend** — and no direct end labels, because Tanimoto and
 * linear finish 0.004 apart and two labels there would overlap illegibly.
 *
 * The x axis is logarithmic because the training sizes are a geometric ladder
 * (50 to 1210). On a category axis the reader would see four evenly spaced steps
 * and lose the thing that matters most: the quantum deficit is *widest* at the
 * smallest training set and narrows as data grows, which is the opposite of the
 * advantage the blueprint expected to find there.
 *
 * The y axis starts at 0.5 and that line is drawn and labelled, because 0.5 is
 * what a coin scores. At n=50 the quantum arm sits at 0.588, and a reader who
 * cannot see the chance line has no way to judge how close that is.
 */
echarts.use([
  LineChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  MarkLineComponent,
  CanvasRenderer,
])

export function BenchmarkChart({ benchmark }: { benchmark: Benchmark }) {
  const theme = chartTheme()

  const option = useMemo(() => {
    const byArm = new Map(
      ARMS.map((arm) => [
        arm.id,
        benchmark.points
          .map((point) => {
            const found = point.arms.find((a) => a.arm === arm.id)
            return found ? [point.nTrain, found.meanRocAuc.value] : null
          })
          .filter((pair): pair is number[] => pair !== null),
      ]),
    )
    const sdByKey = new Map(
      benchmark.points.flatMap((point) =>
        point.arms.map((a) => [`${point.nTrain}:${a.arm}`, a.meanRocAuc.note ?? '']),
      ),
    )

    // ECharts rounds a log axis out to whole decades, which puts the 50-to-1201
    // data in the middle of a 10-to-10000 span and wastes most of the plot.
    // Pin the range just outside the data instead, and label the actual
    // training sizes rather than powers of ten.
    const sizes = benchmark.points.map((point) => point.nTrain)
    const smallest = sizes.length > 0 ? Math.min(...sizes) : 10
    const largest = sizes.length > 0 ? Math.max(...sizes) : 1000

    return {
      backgroundColor: 'transparent',
      animationDuration: 240,
      grid: { left: 46, right: 16, top: 34, bottom: 34, containLabel: false },
      textStyle: { fontFamily: theme.fontUi },
      legend: {
        top: 0,
        left: 0,
        itemWidth: 14,
        itemHeight: 2,
        itemGap: 14,
        textStyle: { color: theme.ink2, fontSize: 11, fontFamily: theme.fontUi },
        data: ARMS.map((arm) => arm.label),
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross', lineStyle: { color: theme.axis, width: 1 } },
        backgroundColor: theme.surface,
        borderColor: theme.grid,
        textStyle: { color: theme.ink1, fontSize: 12, fontFamily: theme.fontMono },
        formatter: (params: { value: [number, number]; seriesName: string }[]) => {
          if (params.length === 0) return ''
          const n = params[0]!.value[0]
          const rows = params
            .map((p) => {
              const arm = ARMS.find((a) => a.label === p.seriesName)
              const note = sdByKey.get(`${n}:${arm?.id}`) ?? ''
              const sd = /SD ([\d.]+)/.exec(note)?.[1]
              return `${p.seriesName} ${p.value[1].toFixed(3)}${sd ? ` ±${sd}` : ''}`
            })
            .join('<br/>')
          return `${n} training compounds<br/>${rows}<br/>derived`
        },
      },
      xAxis: {
        type: 'log',
        name: 'training compounds',
        nameLocation: 'middle',
        nameGap: 20,
        nameTextStyle: { color: theme.ink3, fontSize: 11 },
        min: smallest * 0.8,
        max: largest * 1.25,
        axisLine: { lineStyle: { color: theme.axis } },
        axisTick: { show: false },
        // One tick per training size actually run: a reader comparing arms
        // wants to find "400", not interpolate it between two powers of ten.
        interval: 0,
        axisLabel: {
          color: theme.ink3,
          fontSize: 11,
          fontFamily: theme.fontMono,
          customValues: sizes,
          formatter: (value: number) => String(Math.round(value)),
        },
        splitLine: { show: false },
      },
      yAxis: {
        type: 'value',
        name: 'ROC AUC',
        nameLocation: 'middle',
        nameGap: 34,
        nameTextStyle: { color: theme.ink3, fontSize: 11 },
        min: 0.5,
        max: 0.95,
        interval: 0.1,
        axisLine: { show: false },
        axisLabel: {
          color: theme.ink3,
          fontSize: 10,
          fontFamily: theme.fontMono,
          formatter: (value: number) => value.toFixed(2),
        },
        splitLine: { lineStyle: { color: theme.grid, opacity: 0.5 } },
      },
      series: ARMS.map((arm, index) => ({
        name: arm.label,
        type: 'line',
        data: byArm.get(arm.id) ?? [],
        showSymbol: true,
        symbolSize: 8,
        lineStyle: { width: 2, color: theme.series[index] },
        itemStyle: {
          color: theme.series[index],
          // A 2px surface ring keeps overlapping markers readable where the
          // Tanimoto and linear arms cross.
          borderColor: theme.surface,
          borderWidth: 2,
        },
        emphasis: { focus: 'series' },
        markLine:
          index === 0
            ? {
                silent: true,
                symbol: 'none',
                label: {
                  formatter: 'chance',
                  color: theme.ink3,
                  fontSize: 10,
                  position: 'insideStartTop',
                },
                lineStyle: { color: theme.axis, width: 1, type: 'dashed' },
                data: [{ yAxis: 0.5 }],
              }
            : undefined,
      })),
    }
  }, [benchmark, theme])

  return (
    <figure className="m-0">
      {/* The canvas carries no accessible content: a screen reader finds an
          empty graphic. The figcaption below and the table view beside it carry
          the same data, so the canvas is hidden rather than announced — the
          same treatment the twin's WebGL surface gets, and for the same
          reason. */}
      <div aria-hidden="true">
        <ReactECharts
          echarts={echarts}
          option={option}
          style={{ height: 212, width: '100%' }}
          opts={{ renderer: 'canvas', devicePixelRatio: 1 }}
          notMerge
        />
      </div>
      <figcaption className="sr-only">
        Mean ROC-AUC against training-set size for four kernels, over{' '}
        {benchmark.seeds.length} scaffold-grouped splits. The quantum kernel is
        below every classical control at every training size.
      </figcaption>
    </figure>
  )
}
