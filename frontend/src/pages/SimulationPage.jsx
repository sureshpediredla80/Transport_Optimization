import React, { useCallback, useEffect, useState } from 'react'
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  FormControl,
  FormControlLabel,
  Grid2 as Grid,
  InputLabel,
  MenuItem,
  Select,
  Slider,
  Switch,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from '@mui/material'
import PlayArrowIcon from '@mui/icons-material/PlayArrow'
import ScienceIcon from '@mui/icons-material/Science'
import WarningAmberIcon from '@mui/icons-material/WarningAmber'
import AccessTimeIcon from '@mui/icons-material/AccessTime'
import SpeedIcon from '@mui/icons-material/Speed'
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
import GlassStatCard from '../components/GlassStatCard'
import { ErrorBanner, LoadingState, PageHeader } from '../components/PageState'
import { GLASS_CARD_SX } from '../theme'

export default function SimulationPage() {
  const [presets, setPresets] = useState([])
  const [peakPeriod, setPeakPeriod] = useState('morning_peak')
  const [demandMult, setDemandMult] = useState(1.2)
  const [busCount, setBusCount] = useState(22)
  const [reallocate, setReallocate] = useState(true)
  const [sim, setSim] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const runSim = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [presetList, res] = await Promise.all([
        presets.length ? Promise.resolve(presets) : transitApi.getSimulationPresets(),
        transitApi.runSimulation({
          peak_period: peakPeriod,
          global_demand_multiplier: demandMult,
          available_bus_count: busCount,
          trigger_reallocation: reallocate,
          save_session: true,
        }),
      ])
      if (!presets.length) setPresets(presetList)
      setSim(res)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [peakPeriod, demandMult, busCount, reallocate, presets])

  useEffect(() => {
    runSim()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <Box>
      <PageHeader
        title="Demand & Fleet Simulation"
        subtitle="Test peak periods, demand surges, and fleet size changes before deploying to operations."
        action={
          <Button variant="contained" startIcon={<PlayArrowIcon />} onClick={runSim} disabled={loading}>
            {loading ? 'Simulating...' : 'Run Simulation'}
          </Button>
        }
      />

      {/* Explicit Simulated vs Actual Notice */}
      <Alert
        severity="info"
        icon={<ScienceIcon />}
        sx={{
          mb: 2.5,
          background: 'rgba(56, 189, 248, 0.12)',
          border: '1px solid rgba(56, 189, 248, 0.35)',
        }}
      >
        <strong>SIMULATED SCENARIO OUTPUT:</strong> Values below are simulated under your chosen peak period &amp;
        operator overrides, shown alongside <em>Actual Historical Avg</em> from SQLite for comparison.
      </Alert>

      {/* Operator Controls */}
      <Card sx={{ ...GLASS_CARD_SX, mb: 3 }}>
        <CardContent sx={{ display: 'flex', flexWrap: 'wrap', gap: 3.5, alignItems: 'center' }}>
          <FormControl size="small" sx={{ minWidth: 220 }}>
            <InputLabel>Peak Period</InputLabel>
            <Select value={peakPeriod} label="Peak Period" onChange={e => setPeakPeriod(e.target.value)}>
              {(presets.length
                ? presets
                : [
                    { key: 'morning_peak', label: 'Morning Peak (08:00–10:00)' },
                    { key: 'afternoon_peak', label: 'Afternoon Peak (12:30–14:30)' },
                    { key: 'evening_peak', label: 'Evening Peak (18:00–20:00)' },
                    { key: 'off_peak', label: 'Off-Peak Midday (11:00–12:00)' },
                  ]
              ).map(p => (
                <MenuItem key={p.key} value={p.key}>
                  {p.label}
                </MenuItem>
              ))}
            </Select>
          </FormControl>

          <Box sx={{ width: 200 }}>
            <Typography variant="caption" color="text.secondary">
              Passenger Demand Multiplier: <strong>{demandMult.toFixed(1)}×</strong>
            </Typography>
            <Slider
              size="small"
              value={demandMult}
              min={0.5}
              max={2.5}
              step={0.1}
              onChange={(_, v) => setDemandMult(v)}
            />
          </Box>

          <Box sx={{ width: 200 }}>
            <Typography variant="caption" color="text.secondary">
              Available Buses: <strong>{busCount}</strong>
            </Typography>
            <Slider
              size="small"
              value={busCount}
              min={6}
              max={36}
              step={1}
              onChange={(_, v) => setBusCount(v)}
            />
          </Box>

          <FormControlLabel
            control={<Switch checked={reallocate} onChange={e => setReallocate(e.target.checked)} />}
            label="Auto-Reallocate (OR-Tools)"
          />
        </CardContent>
      </Card>

      <ErrorBanner error={error} onRetry={runSim} />
      {loading && !sim && <LoadingState message="Running stochastic demand simulation..." />}

      {sim && (
        <>
          {sim.overcrowded_routes_detected.length > 0 && (
            <Alert severity="warning" sx={{ mb: 2.5 }}>
              <strong>{sim.overcrowded_routes_detected.length} Overcrowded Route(s) Detected</strong> in original
              allocation: {sim.overcrowded_routes_detected.map(r => r.route_code).join(', ')}
            </Alert>
          )}

          <Grid container spacing={2.25} sx={{ mb: 3 }}>
            <Grid size={{ xs: 12, sm: 6, md: 3 }}>
              <GlassStatCard
                title="Simulated Demand"
                value={`${sim.original_allocation.summary.total_simulated_demand_pax} pax`}
                subtitle={`${sim.peak_label} · ${sim.data_classification}`}
                icon={ScienceIcon}
                accent="#38bdf8"
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, md: 3 }}>
              <GlassStatCard
                title="Bus Utilization"
                value={`${(sim.optimized_allocation || sim.original_allocation).summary.bus_utilization_pct}%`}
                subtitle={`Original: ${sim.original_allocation.summary.bus_utilization_pct}%`}
                icon={SpeedIcon}
                accent="#34d399"
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, md: 3 }}>
              <GlassStatCard
                title="Est. Wait Time"
                value={`${(sim.optimized_allocation || sim.original_allocation).summary.avg_wait_min} min`}
                subtitle={`Original: ${sim.original_allocation.summary.avg_wait_min} min`}
                icon={AccessTimeIcon}
                accent="#a78bfa"
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, md: 3 }}>
              <GlassStatCard
                title="Unmet Demand"
                value={`${(sim.optimized_allocation || sim.original_allocation).summary.unmet_demand_pax} pax`}
                subtitle={`Original: ${sim.original_allocation.summary.unmet_demand_pax} pax`}
                icon={WarningAmberIcon}
                accent="#fbbf24"
              />
            </Grid>
          </Grid>

          {sim.optimized_allocation && (
            <Card sx={{ ...GLASS_CARD_SX, mb: 3 }}>
              <CardContent>
                <Typography variant="h6" gutterBottom>
                  Original vs. Optimized Simulation (Wait Time &amp; Utilization)
                </Typography>
                <Box sx={{ height: 280 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={sim.original_allocation.routes.map((orig, i) => ({
                        route_code: orig.route_code,
                        orig_wait: orig.est_wait_min,
                        opt_wait: sim.optimized_allocation.routes[i]?.est_wait_min ?? orig.est_wait_min,
                      }))}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                      <XAxis dataKey="route_code" stroke="#94a3b8" fontSize={12} />
                      <YAxis stroke="#94a3b8" fontSize={12} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: 'rgba(15,23,42,0.92)',
                          border: '1px solid rgba(148,163,184,0.25)',
                          borderRadius: 10,
                        }}
                      />
                      <Legend />
                      <Bar dataKey="orig_wait" name="Original Wait (min)" fill="#f87171" radius={[6, 6, 0, 0]} />
                      <Bar dataKey="opt_wait" name="Optimized Wait (min)" fill="#34d399" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </Box>
              </CardContent>
            </Card>
          )}

          <Card sx={GLASS_CARD_SX}>
            <CardContent>
              <Typography variant="h6" sx={{ mb: 1.5 }}>
                Simulated vs. Actual Historical Route Breakdown
              </Typography>
              <TableContainer>
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>Route</TableCell>
                      <TableCell align="right">Actual Hist. Avg</TableCell>
                      <TableCell align="right">Simulated Demand</TableCell>
                      <TableCell align="right">Allocated Buses</TableCell>
                      <TableCell align="right">Utilization</TableCell>
                      <TableCell align="right">Est. Wait</TableCell>
                      <TableCell align="center">Status</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {(sim.optimized_allocation || sim.original_allocation).routes.map(r => (
                      <TableRow key={r.route_code}>
                        <TableCell>
                          <strong>{r.route_code}</strong> — {r.route_name}
                        </TableCell>
                        <TableCell align="right">{r.actual_historical_avg_pax} pax</TableCell>
                        <TableCell align="right">
                          <strong>{r.simulated_demand_pax} pax</strong>
                        </TableCell>
                        <TableCell align="right">{r.allocated_buses}</TableCell>
                        <TableCell align="right">{r.bus_utilization_pct}%</TableCell>
                        <TableCell align="right">{r.est_wait_min} min</TableCell>
                        <TableCell align="center">
                          <Chip
                            size="small"
                            color={r.overcrowded ? 'error' : 'success'}
                            label={r.overcrowded ? 'Overcrowded' : 'Balanced'}
                          />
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
