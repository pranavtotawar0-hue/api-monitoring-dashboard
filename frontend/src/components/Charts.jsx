import {
  Bar, BarChart, CartesianGrid, Legend, Line, LineChart,
  ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { formatMs, formatTime } from '../format.js'

const BLUE = '#257de0'
const ORANGE = '#f47230'
const RED = '#dc3c3d'
const GRID = '#e3e8ee'
const INK = '#52616f'

const axis = { stroke: INK, fontSize: 12, tickLine: false }

function timeLabel(hours) {
  return (value) =>
    new Date(value).toLocaleString([], hours > 24
      ? { day: 'numeric', month: 'short' }
      : { hour: '2-digit', minute: '2-digit' })
}

function Chart({ title, children }) {
  return (
    <figure>
      <figcaption>{title}</figcaption>
      <ResponsiveContainer width="100%" height={220}>{children}</ResponsiveContainer>
    </figure>
  )
}

const legendText = (text) => <span style={{ color: INK }}>{text}</span>

export function LatencyChart({ series, hours, limit }) {
  const highest = Math.max(0, ...series.map((point) => point.p95_latency_ms ?? 0))
  // With a single point there is no line to draw, so dots are shown instead
  const dots = series.filter((point) => point.total_checks > 0).length < 12

  return (
    <Chart title="Response time (ms)">
      <LineChart data={series} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="time" tickFormatter={timeLabel(hours)} minTickGap={48} {...axis} />
        <YAxis width={52} axisLine={false} {...axis} />
        <Tooltip labelFormatter={formatTime} formatter={(value) => formatMs(value)} />
        <Legend formatter={legendText} />
        {/* Drawing a far-away limit would flatten the lines, so only show it when close */}
        {highest > limit * 0.5 && (
          <ReferenceLine y={limit} stroke={INK} strokeDasharray="4 4"
            label={{ value: `Limit ${limit} ms`, position: 'insideTopLeft', fontSize: 12, fill: INK }} />
        )}
        <Line name="Average" dataKey="average_latency_ms" stroke={BLUE} strokeWidth={2}
          dot={dots} isAnimationActive={false} />
        <Line name="P95" dataKey="p95_latency_ms" stroke={ORANGE} strokeWidth={2}
          dot={dots} isAnimationActive={false} />
      </LineChart>
    </Chart>
  )
}

export function ChecksChart({ series, hours }) {
  return (
    <Chart title="Checks: successful and failed">
      <BarChart data={series} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="time" tickFormatter={timeLabel(hours)} minTickGap={48} {...axis} />
        <YAxis width={52} allowDecimals={false} axisLine={false} {...axis} />
        <Tooltip labelFormatter={formatTime} cursor={{ fill: '#eef2f6' }} />
        <Legend formatter={legendText} />
        <Bar name="Successful" dataKey="successful" stackId="checks" fill={BLUE} isAnimationActive={false} />
        <Bar name="Failed" dataKey="failed" stackId="checks" fill={RED} isAnimationActive={false} />
      </BarChart>
    </Chart>
  )
}
