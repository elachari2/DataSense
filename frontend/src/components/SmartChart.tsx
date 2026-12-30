import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { VisualizationSpec } from '../types/api';

const SERIES_COLORS = ['#4f46e5', '#0d9488', '#d97706', '#e11d48', '#2563eb', '#7c3aed'];

function formatValue(val: unknown): string {
  if (typeof val === 'number') {
    if (Number.isInteger(val)) {
      return val.toLocaleString('fr-FR');
    }
    return val.toLocaleString('fr-FR', { maximumFractionDigits: 2 });
  }
  return String(val ?? '—');
}

interface SmartChartProps {
  spec: VisualizationSpec | null | undefined;
}

export function SmartChart({ spec }: SmartChartProps) {
  if (!spec || spec.type === 'none' || spec.type === 'table') {
    return null;
  }

  if (spec.type === 'kpi' && spec.kpis.length > 0) {
    return (
      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {spec.kpis.map((kpi) => (
          <div
            key={kpi.column}
            className="rounded-xl border border-indigo-100 bg-gradient-to-br from-indigo-50/80 to-white p-4 shadow-2xs"
          >
            <div className="text-xs font-medium text-indigo-700">{kpi.label}</div>
            <div className="mt-1.5 text-2xl font-bold tracking-tight text-slate-900">
              {formatValue(kpi.value)}
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (!spec.data || spec.data.length === 0) {
    return null;
  }

  const labelFor = (col: string) => spec.column_labels?.[col] || col;
  const xKey = spec.x_column || '';
  const yKeys = spec.y_columns || [];

  return (
    <div className="mt-4 rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
      {spec.title && (
        <div className="mb-1 text-sm font-semibold text-slate-900">{spec.title}</div>
      )}
      {spec.description && (
        <p className="mb-4 text-xs text-slate-500">{spec.description}</p>
      )}

      <div className="h-72 w-full">
        <ResponsiveContainer width="100%" height="100%">
          {spec.type === 'line' && xKey && yKeys.length > 0 ? (
            <LineChart data={spec.data} margin={{ top: 8, right: 16, left: 4, bottom: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey={xKey} tick={{ fontSize: 11, fill: '#475569' }} />
              <YAxis tick={{ fontSize: 11, fill: '#475569' }} />
              <Tooltip />
              {yKeys.length > 1 && <Legend />}
              {yKeys.map((yk, idx) => (
                <Line
                  key={yk}
                  type="monotone"
                  dataKey={yk}
                  name={labelFor(yk)}
                  stroke={SERIES_COLORS[idx % SERIES_COLORS.length]}
                  strokeWidth={2.5}
                  dot={{ r: 3 }}
                />
              ))}
            </LineChart>
          ) : (spec.type === 'bar' || spec.type === 'grouped_bar') && xKey && yKeys.length > 0 ? (
            <BarChart data={spec.data} margin={{ top: 8, right: 16, left: 4, bottom: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey={xKey} tick={{ fontSize: 11, fill: '#475569' }} />
              <YAxis tick={{ fontSize: 11, fill: '#475569' }} />
              <Tooltip />
              {yKeys.length > 1 && <Legend />}
              {yKeys.map((yk, idx) => (
                <Bar
                  key={yk}
                  dataKey={yk}
                  name={labelFor(yk)}
                  fill={SERIES_COLORS[idx % SERIES_COLORS.length]}
                  radius={[6, 6, 0, 0]}
                />
              ))}
            </BarChart>
          ) : spec.type === 'donut' && xKey && yKeys[0] ? (
            <PieChart>
              <Pie
                data={spec.data}
                dataKey={yKeys[0]}
                nameKey={xKey}
                cx="50%"
                cy="50%"
                innerRadius={58}
                outerRadius={92}
                paddingAngle={3}
              >
                {spec.data.map((_, idx) => (
                  <Cell key={idx} fill={SERIES_COLORS[idx % SERIES_COLORS.length]} />
                ))}
              </Pie>
              <Tooltip />
              <Legend />
            </PieChart>
          ) : spec.type === 'scatter' && xKey && yKeys[0] ? (
            <ScatterChart margin={{ top: 8, right: 16, left: 4, bottom: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis
                type="number"
                dataKey={xKey}
                name={labelFor(xKey)}
                tick={{ fontSize: 11, fill: '#475569' }}
              />
              <YAxis
                type="number"
                dataKey={yKeys[0]}
                name={labelFor(yKeys[0])}
                tick={{ fontSize: 11, fill: '#475569' }}
              />
              <Tooltip cursor={{ strokeDasharray: '3 3' }} />
              <Scatter
                name={`${labelFor(yKeys[0])} vs ${labelFor(xKey)}`}
                data={spec.data}
                fill={SERIES_COLORS[0]}
              />
            </ScatterChart>
          ) : (
            <BarChart data={spec.data}>
              <XAxis dataKey={xKey} />
              <YAxis />
              <Tooltip />
            </BarChart>
          )}
        </ResponsiveContainer>
      </div>
    </div>
  );
}
