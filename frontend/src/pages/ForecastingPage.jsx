import React, { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  FormControl,
  Grid2 as Grid,
  InputLabel,
  MenuItem,
  Select,
  Typography,
} from '@mui/material'
import AutoAwesomeIcon from '@mui/icons-material/AutoAwesome'
import PsychologyIcon from '@mui/icons-material/Psychology'
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline'
import SpeedIcon from '@mui/icons-material/Speed'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  Legend,
} from 'recharts'
import { extractErrorMessage, transitApi } from '../api/client'
import GlassStatCard from '../components/GlassStatCard'
import { ErrorBanner, LoadingState, PageHeader } from '../components/PageState'
import { GLASS_CARD_SX } from '../theme'

export default function ForecastingPage() {
  const [routes, setRoutes] = useState([])
  const [routeFilter, setRouteFilter] = useState('ALL')
  const [horizon, setHorizon] = useState(16)
  const [weather, setWeather] = useState('clear')
  const [algorithm, setAlgorithm] = useState('auto')
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [training, setTraining] = useState(false)
  const [error, setError] = useState(null)

  const loadForecast = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [routeList, forecast] = await Promise.all([
        transitApi.getRoutes({ is_active: true }),
        transitApi.getForecastDemand({
          route_code: routeFilter === 'ALL' ? undefined : routeFilter,
          horizon_intervals: horizon,
          weather_code: weather,
        }),
      ])
      setRoutes(routeList)
      setData(forecast)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [routeFilter, horizon, weather])

  useEffect(() => {
    loadForecast()
  }, [loadForecast])

  const handleTrain = async () => {
    setTraining(true)
    setError(null)
    try {
      await transitApi.trainForecast({ algorithm, test_frac: 0.2, random_state: 42 })
      await loadForecast()
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setTraining(false)
    }
  }

  // Aggregate predicted demand by time window across selected route(s)
  const forecastSeries = useMemo(() => {
    if (!data?.predictions) return []
    const byWin = {}
    for (const p of data.predictions) {
      if (!byWin[p.window_label]) {
        byWin[p.window_label] = {
          window_label: p.window_label,
          predicted: 0,
          p10: 0,
          p90: 0,
        }
      }
      byWin[p.window_label].predicted += p.predicted_boardings
      byWin[p.window_label].p10 += p.p10_boardings
      byWin[p.window_label].p90 += p.p90_boardings
    }
    return Object.values(byWin).map(r => ({
      ...r,
      predicted: Math.round(r.predicted * 10) / 10,
      p10: Math.round(r.p10 * 10) / 10,
      p90: Math.round(r.p90 * 10) / 10,
    }))
  }, [data])

  // Aggregate held-out Actual vs Predicted by window
  const actualVsPredSeries = useMemo(() => {
    if (!data?.actual_vs_predicted) return []
    const byWin = {}
    for (const row of data.actual_vs_predicted) {
      const key = `${row.service_date.slice(5)} ${row.window_label}`
      if (!byWin[key]) {
        byWin[key] = { label: key, actual: 0, predicted: 0 }
      }
      byWin[key].actual += row.actual_boardings
      byWin[key].predicted += row.predicted_boardings
    }
    return Object.values(byWin)
      .slice(0, 32)
      .map(r => ({
        ...r,
        actual: Math.round(r.actual * 10) / 10,
        predicted: Math.round(r.predicted * 10) / 10,
      }))
  }, [data])

  return (
    <Box>
      <PageHeader
        title="Passenger Demand Forecasting"
        subtitle="Scikit-learn regression trained on temporal, weather, and historical lag features."
        action={
          <>
            <FormControl size="small" sx={{ minWidth: 140 }}>
              <InputLabel>Route</InputLabel>
              <Select value={routeFilter} label="Route" onChange={e => setRouteFilter(e.target.value)}>
                <MenuItem value="ALL">All Routes</MenuItem>
                {routes.map(r => (
                  <MenuItem key={r.id} value={r.route_code}>
                    {r.route_code} — {r.name}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>

            <FormControl size="small" sx={{ minWidth: 130 }}>
              <InputLabel>Horizon</InputLabel>
              <Select value={horizon} label="Horizon" onChange={e => setHorizon(e.target.value)}>
                <MenuItem value={8}>4 Hours (8)</MenuItem>
                <MenuItem value={16}>8 Hours (16)</MenuItem>
                <MenuItem value={32}>16 Hours (32)</MenuItem>
              </Select>
            </FormControl>

            <FormControl size="small" sx={{ minWidth: 120 }}>
              <InputLabel>Weather</InputLabel>
              <Select value={weather} label="Weather" onChange={e => setWeather(e.target.value)}>
                <MenuItem value="clear">Clear</MenuItem>
                <MenuItem value="rain">Rain</MenuItem>
                <MenuItem value="heavy_rain">Heavy Rain</MenuItem>
              </Select>
            </FormControl>

            <FormControl size="small" sx={{ minWidth: 140 }}>
              <InputLabel>Algorithm</InputLabel>
              <Select value={algorithm} label="Algorithm" onChange={e => setAlgorithm(e.target.value)}>
                <MenuItem value="auto">Auto (Best)</MenuItem>
                <MenuItem value="hist_gbr">HistGBR</MenuItem>
                <MenuItem value="random_forest">Random Forest</MenuItem>
                <MenuItem value="ridge">Ridge</MenuItem>
              </Select>
            </FormControl>

            <Button
              variant="contained"
              startIcon={<AutoAwesomeIcon />}
              onClick={handleTrain}
              disabled={training}
            >
              {training ? 'Training...' : 'Retrain Model'}
            </Button>
          </>
        }
      />

      <ErrorBanner error={error} onRetry={loadForecast} />
      {loading && !data && <LoadingState message="Loading ML demand forecasts..." />}

      {data && (
        <>
          <Grid container spacing={2.25} sx={{ mb: 3 }}>
            <Grid size={{ xs: 12, sm: 6, md: 3 }}>
              <GlassStatCard
                title="Active Model"
                value={data.model.algorithm}
                subtitle={`Data source: ${data.data_source_summary}`}
                icon={PsychologyIcon}
                accent="#a78bfa"
                badge={<Chip size="small" label="Saved" color="success" variant="outlined" />}
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, md: 3 }}>
              <GlassStatCard
                title="Holdout MAE"
                value={data.model.metrics.mae}
                subtitle="Mean Absolute Error (pax / stop-window)"
                icon={SpeedIcon}
                accent="#38bdf8"
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, md: 3 }}>
              <GlassStatCard
                title="Holdout RMSE"
                value={data.model.metrics.rmse}
                subtitle={`R² = ${data.model.metrics.r2} on ${data.model.n_test_rows} test rows`}
                icon={CheckCircleOutlineIcon}
                accent="#34d399"
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, md: 3 }}>
              <GlassStatCard
                title="Training Samples"
                value={data.model.n_train_rows.toLocaleString()}
                subtitle="Strict temporal 80/20 split (no leakage)"
                icon={AutoAwesomeIcon}
                accent="#fbbf24"
              />
            </Grid>
          </Grid>

          <Grid container spacing={2.5} sx={{ mb: 3 }}>
            <Grid size={{ xs: 12, lg: 6 }}>
              <Card sx={GLASS_CARD_SX}>
                <CardContent>
                  <Typography variant="h6" gutterBottom>
                    Next-Interval Demand Forecast (P10–P90 Band)
                  </Typography>
                  <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 2 }}>
                    Recursive 30-minute predictions using prior predicted counts as causal lag features
                  </Typography>
                  <Box sx={{ height: 300 }}>
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={forecastSeries}>
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                        <XAxis dataKey="window_label" stroke="#94a3b8" fontSize={12} />
                        <YAxis stroke="#94a3b8" fontSize={12} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: 'rgba(15,23,42,0.92)',
                            border: '1px solid rgba(148,163,184,0.25)',
                            borderRadius: 10,
                          }}
                        />
                        <Legend />
                        <Area
                          type="monotone"
                          dataKey="p90"
                          name="P90 Upper"
                          stroke="#6366f1"
                          fill="rgba(99,102,241,0.18)"
                        />
                        <Area
                          type="monotone"
                          dataKey="predicted"
                          name="Predicted Passengers"
                          stroke="#38bdf8"
                          strokeWidth={2.5}
                          fill="rgba(56,189,248,0.22)"
                        />
                        <Area
                          type="monotone"
                          dataKey="p10"
                          name="P10 Lower"
                          stroke="#34d399"
                          fill="rgba(52,211,153,0.1)"
                        />
                      </AreaChart>
                    </ResponsiveContainer>
                  </Box>
                </CardContent>
              </Card>
            </Grid>

            <Grid size={{ xs: 12, lg: 6 }}>
              <Card sx={GLASS_CARD_SX}>
                <CardContent>
                  <Typography variant="h6" gutterBottom>
                    Actual vs. Predicted Demand (Held-Out Test Dates)
                  </Typography>
                  <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 2 }}>
                    Unseen future test dates comparing recorded boardings against ML predictions
                  </Typography>
                  <Box sx={{ height: 300 }}>
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={actualVsPredSeries}>
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                        <XAxis dataKey="label" stroke="#94a3b8" fontSize={10} />
                        <YAxis stroke="#94a3b8" fontSize={12} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: 'rgba(15,23,42,0.92)',
                            border: '1px solid rgba(148,163,184,0.25)',
                            borderRadius: 10,
                          }}
                        />
                        <Legend />
                        <Line type="monotone" dataKey="actual" name="Actual" stroke="#34d399" strokeWidth={2.2} dot={false} />
                        <Line
                          type="monotone"
                          dataKey="predicted"
                          name="Predicted"
                          stroke="#fbbf24"
                          strokeWidth={2.2}
                          strokeDasharray="4 4"
                          dot={false}
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </Box>
                </CardContent>
              </Card>
            </Grid>
          </Grid>

          <Card sx={GLASS_CARD_SX}>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Top Feature Importances
              </Typography>
              <Box sx={{ height: 240 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.feature_importances.slice(0, 8)} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                    <XAxis type="number" stroke="#94a3b8" fontSize={12} />
                    <YAxis dataKey="feature" type="category" width={170} stroke="#94a3b8" fontSize={12} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'rgba(15,23,42,0.92)',
                        border: '1px solid rgba(148,163,184,0.25)',
                        borderRadius: 10,
                      }}
                    />
                    <Bar dataKey="importance" name="Relative Importance" fill="#a78bfa" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </Box>
            </CardContent>
          </Card>
        </>
      )}
    </Box>
  )
}
