import ReactECharts from 'echarts-for-react/lib/core'
import { LineChart } from 'echarts/charts'
import {
  GridComponent,
  MarkAreaComponent,
  MarkLineComponent,
  TooltipComponent,
} from 'echarts/components'
import * as echarts from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { useMemo } from 'react'

import { chartTheme } from '@/design/tokens'

import type { KeyRateCurve } from './schemas'

/**
 * Secure key rate against distance.
 *
 * Only the modules actually used are registered: the full ECharts bundle is
 * about 1 MB and this chart needs a line, a grid, a tooltip and two markers.
 *
 * **One series, so no legend** — identity is not in question, and a legend for a
 * single line is noise. The y axis is logarithmic because the rate spans five
 * orders of magnitude between 0 and the cutoff; on a linear axis everything past
 * 50 km would be flat against zero and the reader would learn nothing.
 *
 * Points past the cutoff have a NEGATIVE rate and cannot sit on a log axis at
 * all. Dropping them silently would imply the curve simply ends, so the
 * insecure region is shaded and labelled instead: the reader sees where the
 * link dies, which is the single most useful thing on the chart.
 */
echarts.use([
  LineChart,
  GridComponent,
  TooltipComponent,
  MarkLineComponent,
  MarkAreaComponent,
  CanvasRenderer,
])

export function KeyRateChart({
  curve,
  sessionDistanceKm,
}: {
  curve: KeyRateCurve
  /**
   * Where the session that has actually been run sits on this axis, if one
   * has. The curve itself cannot show an attack -- see the component note --
   * so the least it can do is show the reader which distance they chose.
   */
  sessionDistanceKm?: number
}) {
  const theme = chartTheme()

  const option = useMemo(() => {
    const secure = curve.points.filter((point) => point.secure)
    const data = secure.map((point) => [point.distanceKm.value, point.keyRate.value])
    const qberByDistance = new Map(
      curve.points.map((point) => [point.distanceKm.value, point.qber.value]),
    )
    const cutoff = curve.cutoffHighKm?.value
    const lastDistance = curve.points.at(-1)?.distanceKm.value ?? 0

    // ECharts rotates a vertical mark line's label to follow the line, which
    // renders the text sideways and clipped against the top of the plot. Both
    // labels are pinned upright.
    const marks: Record<string, unknown>[] = []
    if (cutoff) {
      marks.push({
        xAxis: cutoff,
        label: {
          formatter: 'cutoff',
          color: theme.status.critical,
          fontSize: 10,
          position: 'insideEndTop',
          rotate: 0,
          padding: [0, 0, 0, 4],
        },
        lineStyle: { color: theme.status.critical, width: 1, type: 'dashed' },
      })
    }
    if (sessionDistanceKm != null && sessionDistanceKm <= lastDistance) {
      marks.push({
        xAxis: sessionDistanceKm,
        label: {
          formatter: 'session',
          color: theme.ink2,
          fontSize: 10,
          // Opposite end from the cutoff label, so the two never collide when
          // a session is run near the cutoff -- which is exactly when a reader
          // most wants to compare them.
          position: 'insideEndBottom',
          rotate: 0,
          padding: [0, 0, 0, 4],
        },
        lineStyle: { color: theme.ink2, width: 1, type: 'dotted' },
      })
    }

    return {
      backgroundColor: 'transparent',
      animationDuration: 240,
      grid: { left: 52, right: 14, top: 14, bottom: 34, containLabel: false },
      textStyle: { fontFamily: theme.fontUi },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross', lineStyle: { color: theme.axis, width: 1 } },
        backgroundColor: theme.surface,
        borderColor: theme.grid,
        textStyle: { color: theme.ink1, fontSize: 12, fontFamily: theme.fontMono },
        formatter: (params: { value: [number, number] }[]) => {
          const point = params[0]
          if (!point) return ''
          const [distance, rate] = point.value
          const qber = qberByDistance.get(distance)
          return [
            `${distance} km`,
            `rate ${rate.toExponential(2)} /pulse`,
            qber === undefined || qber === null
              ? ''
              : `QBER ${(qber * 100).toFixed(2)}%`,
            'simulated',
          ]
            .filter(Boolean)
            .join('<br/>')
        },
      },
      xAxis: {
        type: 'value',
        name: 'km',
        nameLocation: 'middle',
        nameGap: 20,
        nameTextStyle: { color: theme.ink3, fontSize: 11 },
        min: 0,
        max: lastDistance,
        axisLine: { lineStyle: { color: theme.axis } },
        axisTick: { show: false },
        axisLabel: { color: theme.ink3, fontSize: 11, fontFamily: theme.fontMono },
        splitLine: { show: false },
      },
      yAxis: {
        type: 'log',
        name: 'bits / pulse',
        nameLocation: 'middle',
        nameGap: 40,
        nameTextStyle: { color: theme.ink3, fontSize: 11 },
        axisLine: { show: false },
        axisLabel: {
          color: theme.ink3,
          fontSize: 10,
          fontFamily: theme.fontMono,
          formatter: (value: number) => value.toExponential(0),
        },
        // Recessive grid: present enough to read a value against, never
        // competing with the data.
        splitLine: { lineStyle: { color: theme.grid, opacity: 0.5 } },
      },
      series: [
        {
          type: 'line',
          data,
          showSymbol: false,
          symbolSize: 8,
          lineStyle: { width: 2, color: theme.series[0] },
          itemStyle: { color: theme.series[0] },
          emphasis: { focus: 'series' },
          markLine: marks.length
            ? {
                silent: true,
                symbol: 'none',
                data: marks,
              }
            : undefined,
          markArea: cutoff
            ? {
                silent: true,
                itemStyle: { color: theme.status.critical, opacity: 0.07 },
                label: {
                  show: true,
                  formatter: 'no secure key',
                  color: theme.ink3,
                  fontSize: 10,
                  position: 'insideTop',
                },
                data: [[{ xAxis: cutoff }, { xAxis: lastDistance }]],
              }
            : undefined,
        },
      ],
    }
  }, [curve, sessionDistanceKm, theme])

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
          style={{ height: 184, width: '100%' }}
          opts={{ renderer: 'canvas', devicePixelRatio: 1 }}
          notMerge
        />
      </div>
      <figcaption className="sr-only">
        Simulated secure key rate against fibre distance, on a logarithmic scale,
        for an honest channel with no eavesdropper. It does not change when an
        attack is selected: the analytic channel model has no attacker in it.
        {curve.cutoffLowKm && curve.cutoffHighKm
          ? ` The link stops producing a secure key between ${curve.cutoffLowKm.value} and ${curve.cutoffHighKm.value} kilometres.`
          : ''}
        {sessionDistanceKm != null
          ? ` The session that was run is marked at ${sessionDistanceKm} kilometres.`
          : ''}
      </figcaption>
    </figure>
  )
}
