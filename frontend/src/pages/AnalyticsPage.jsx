import React, { useCallback, useEffect, useState } from 'react'
import {
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Grid2 as Grid,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from '@mui/material'
import RefreshIcon from '@mui/icons-material/Refresh'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { extractErrorMessage, transitApi } from '../api/client'
import { ErrorBanner, LoadingState, PageHeader } from '../components/PageState'
import { GLASS_CARD_SX } from '../theme'

export default function AnalyticsPage() {
  const [demandSummary, setDemandSummary] = useState(null)
  const [forecastData, setForecastData] = useState(null)
  const [runs, setRuns] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [ds, fc, allocRuns] = await Promise.all([
        transitApi.getDemandSummary(),
        transitApi.getForecastDemand({ horizon_intervals: 8 }),
        transitApi.getAllocationRuns({ limit: 15 }),
      ])
      setDemandSummary(ds)
      setForecastData(fc)
      setRuns(allocRuns)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  return (
    <Box>
      <PageHeader
        title="Performance Analytics"
        subtitle="Model accuracy benchmarks, top passenger hubs, and historical fleet optimization runs."
        action={
          <Button variant="outlined" startIcon={<RefreshIcon />} onClick={load} disabled={loading}>
            Refresh
          </Button>
        }
      />

      <ErrorBanner error={error} onRetry={load} />
      {loading && !demandSummary && <LoadingState message="Loading analytics..." />}

      {demandSummary && forecastData && (
        <>
          <Grid container spacing={2.5} sx={{ mb: 3 }}>
            <Grid size={{ xs: 12, lg: 6 }}>
              <Card sx={GLASS_CARD_SX}>
                <CardContent>
                  <Typography variant="h6" gutterBottom>
                    ML Model Benchmarks (Temporal Holdout)
                  </Typography>
                  <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 2 }}>
                    Lower MAE and RMSE indicate higher demand forecasting accuracy
                  </Typography>
                  <Box sx={{ height: 280 }}>
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={forecastData.benchmarks}>
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                        <XAxis dataKey="algorithm" stroke="#94a3b8" fontSize={12} />
                        <YAxis stroke="#94a3b8" fontSize={12} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: 'rgba(15,23,42,0.92)',
                            border: '1px solid rgba(148,163,184,0.25)',
                            borderRadius: 10,
                          }}
                        />
                        <Legend />
                        <Bar dataKey="mae" name="MAE" fill="#38bdf8" radius={[6, 6, 0, 0]} />
                        <Bar dataKey="rmse" name="RMSE" fill="#a78bfa" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </Box>
                </CardContent>
              </Card>
            </Grid>

            <Grid size={{ xs: 12, lg: 6 }}>
              <Card sx={GLASS_CARD_SX}>
                <CardContent>
                  <Typography variant="h6" gutterBottom>
                    Top 10 Busiest Transit Stops
                  </Typography>
                  <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 2 }}>
                    Total recorded passenger boardings across {demandSummary.total_records.toLocaleString()} intervals
                  </Typography>
                  <Box sx={{ height: 280 }}>
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={demandSummary.top_stops}>
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                        <XAxis dataKey="stop_code" stroke="#94a3b8" fontSize={11} />
                        <YAxis stroke="#94a3b8" fontSize={12} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: 'rgba(15,23,42,0.92)',
                            border: '1px solid rgba(148,163,184,0.25)',
                            borderRadius: 10,
                          }}
                        />
                        <Bar dataKey="total_boardings" name="Total Boardings" fill="#34d399" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </Box>
                </CardContent>
              </Card>
            </Grid>
          </Grid>

          <Card sx={GLASS_CARD_SX}>
            <CardContent>
              <Typography variant="h6" sx={{ mb: 1.5 }}>
                Recent Fleet Allocation Runs
              </Typography>
              <TableContainer>
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>Run Name</TableCell>
                      <TableCell>Solver</TableCell>
                      <TableCell>Status</TableCell>
                      <TableCell align="right">Baseline Unmet</TableCell>
                      <TableCell align="right">Optimized Unmet</TableCell>
                      <TableCell align="right">Solve Time</TableCell>
                      <TableCell align="center">Applied</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {runs.map(run => (
                      <TableRow key={run.id}>
                        <TableCell>
                          <strong>{run.name}</strong>
                        </TableCell>
                        <TableCell>{run.solver_type}</TableCell>
                        <TableCell>
                          <Chip size="small" label={run.status} variant="outlined" />
                        </TableCell>
                        <TableCell align="right">
                          {run.objective_baseline !== null ? `${run.objective_baseline} pax` : '—'}
                        </TableCell>
                        <TableCell align="right">
                          {run.objective_optimized !== null ? `${run.objective_optimized} pax` : '—'}
                        </TableCell>
                        <TableCell align="right">{run.solve_time_sec}s</TableCell>
                        <TableCell align="center">
                          {run.is_applied ? <Chip size="small" color="success" label="Active" /> : '—'}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            </CardContent>
          </Card>
        </>
      )}
    </Box>
  )
}
