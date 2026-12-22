import React, { useCallback, useEffect, useState } from 'react'
import {
  Alert,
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
  Slider,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from '@mui/material'
import PlayArrowIcon from '@mui/icons-material/PlayArrow'
import CheckCircleIcon from '@mui/icons-material/CheckCircle'
import HubIcon from '@mui/icons-material/Hub'
import TrendingDownIcon from '@mui/icons-material/TrendingDown'
import AccessTimeIcon from '@mui/icons-material/AccessTime'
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

export default function FleetAllocationPage() {
  const [windowStart, setWindowStart] = useState(480)
  const [surgeMult, setSurgeMult] = useState(1.0)
  const [minBuses, setMinBuses] = useState(1)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [appliedMsg, setAppliedMsg] = useState(null)
  const [error, setError] = useState(null)

  const runOptimize = useCallback(async () => {
    setLoading(true)
    setError(null)
    setAppliedMsg(null)
    try {
      const res = await transitApi.optimizeFleet({
        window_start_min: windowStart,
        demand_multiplier: { '*': surgeMult },
        min_buses_per_active_route: minBuses,
        save_run: true,
      })
      setResult(res)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [windowStart, surgeMult, minBuses])

  useEffect(() => {
    runOptimize()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const handleApply = async () => {
    if (!result?.run_id) return
    try {
      await transitApi.applyOptimizationRun(result.run_id)
      setAppliedMsg(`Optimization Run #${result.run_id} marked as active fleet plan.`)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  return (
    <Box>
      <PageHeader
        title="Dynamic Bus Fleet Allocation"
        subtitle="Google OR-Tools CP-SAT solver matching bus capacities to predicted route demand."
        action={
          <>
            <FormControl size="small" sx={{ minWidth: 160 }}>
              <InputLabel>Time Window</InputLabel>
              <Select value={windowStart} label="Time Window" onChange={e => setWindowStart(e.target.value)}>
                <MenuItem value={480}>08:00 (Morning Peak)</MenuItem>
                <MenuItem value={780}>13:00 (Afternoon)</MenuItem>
                <MenuItem value={1080}>18:00 (Evening Peak)</MenuItem>
              </Select>
            </FormControl>

            <Button variant="contained" startIcon={<PlayArrowIcon />} onClick={runOptimize} disabled={loading}>
              {loading ? 'Solving...' : 'Optimize Fleet'}
            </Button>

            {result?.run_id && (
              <Button variant="outlined" color="success" startIcon={<CheckCircleIcon />} onClick={handleApply}>
                Apply Plan
              </Button>
            )}
          </>
        }
      />

      {/* Quick Control Bar */}
      <Card sx={{ ...GLASS_CARD_SX, mb: 3 }}>
        <CardContent sx={{ display: 'flex', flexWrap: 'wrap', gap: 4, alignItems: 'center' }}>
          <Box sx={{ width: 220 }}>
            <Typography variant="caption" color="text.secondary">
              Demand Multiplier: <strong>{surgeMult.toFixed(1)}×</strong>
            </Typography>
            <Slider
              size="small"
              value={surgeMult}
              min={0.6}
              max={2.5}
              step={0.1}
              onChange={(_, v) => setSurgeMult(v)}
            />
          </Box>
          <Box sx={{ width: 220 }}>
            <Typography variant="caption" color="text.secondary">
              Min Buses / Active Route: <strong>{minBuses}</strong> (4+ triggers fallback)
            </Typography>
            <Slider
              size="small"
              value={minBuses}
              min={1}
              max={5}
              step={1}
              marks
              onChange={(_, v) => setMinBuses(v)}
            />
          </Box>
        </CardContent>
      </Card>

      <ErrorBanner error={error} onRetry={runOptimize} />
      {appliedMsg && (
        <Alert severity="success" sx={{ mb: 2 }}>
          {appliedMsg}
        </Alert>
      )}
      {loading && !result && <LoadingState message="Solving fleet allocation with Google OR-Tools..." />}

      {result && (
        <>
          {result.used_fallback && (
            <Alert severity="warning" sx={{ mb: 2.5 }}>
              Fallback Strategy Activated: {result.fallback_reason}
            </Alert>
          )}

          <Grid container spacing={2.25} sx={{ mb: 3 }}>
            <Grid size={{ xs: 12, sm: 6, md: 3 }}>
              <GlassStatCard
                title="Solver Status"
                value={result.status.toUpperCase()}
                subtitle={`Solved in ${result.solve_time_sec}s · ${result.total_allocated_buses}/${result.total_available_buses} buses`}
                icon={HubIcon}
                accent={result.used_fallback ? '#fbbf24' : '#34d399'}
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, md: 3 }}>
              <GlassStatCard
                title="Unmet Demand"
                value={`${result.optimized_metrics.unmet_demand_pax} pax`}
                subtitle={`Existing baseline: ${result.existing_metrics.unmet_demand_pax} pax`}
                icon={TrendingDownIcon}
                accent="#38bdf8"
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, md: 3 }}>
              <GlassStatCard
                title="Avg Wait Time"
                value={`${result.optimized_metrics.avg_wait_min} min`}
                subtitle={`Existing baseline: ${result.existing_metrics.avg_wait_min} min`}
                icon={AccessTimeIcon}
                accent="#a78bfa"
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, md: 3 }}>
              <GlassStatCard
                title="Constraint Check"
                value={result.validation?.feasible ? 'FEASIBLE' : 'VIOLATION'}
                subtitle="Single route per bus · Fleet limits respected"
                icon={CheckCircleIcon}
                accent={result.validation?.feasible ? '#34d399' : '#f87171'}
              />
            </Grid>
          </Grid>

          {/* Allocation Comparison Chart */}
          <Card sx={{ ...GLASS_CARD_SX, mb: 3 }}>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Bus Allocation Comparison (Existing vs. Optimized)
              </Typography>
              <Box sx={{ height: 300 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={result.route_allocations}>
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
                    <Bar dataKey="existing_buses" name="Existing Buses" fill="#64748b" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="optimized_buses" name="Optimized Buses" fill="#38bdf8" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </Box>
            </CardContent>
          </Card>

          {/* Route Table */}
          <Card sx={GLASS_CARD_SX}>
            <CardContent>
              <Typography variant="h6" sx={{ mb: 1.5 }}>
                Route-Level Allocation &amp; Trade-Offs
              </Typography>
              <TableContainer>
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>Route</TableCell>
                      <TableCell align="right">Predicted Demand</TableCell>
                      <TableCell align="right">Existing Buses</TableCell>
                      <TableCell align="right">Optimized Buses</TableCell>
                      <TableCell align="right">Capacity</TableCell>
                      <TableCell align="right">Avg Wait</TableCell>
                      <TableCell>Decision Reason</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {result.route_allocations.map(r => (
                      <TableRow key={r.route_code}>
                        <TableCell>
                          <strong>{r.route_code}</strong>
                          <Typography variant="caption" display="block" color="text.secondary">
                            {r.route_name}
                          </Typography>
                        </TableCell>
                        <TableCell align="right">{r.predicted_demand_pax} pax</TableCell>
                        <TableCell align="right">{r.existing_buses}</TableCell>
                        <TableCell align="right">
                          <Chip
                            size="small"
                            color={r.optimized_buses > r.existing_buses ? 'primary' : 'default'}
                            label={`${r.optimized_buses} (${r.headway_min}m hw)`}
                          />
                        </TableCell>
                        <TableCell align="right">{r.optimized_capacity} seats</TableCell>
                        <TableCell align="right">{r.optimized_avg_wait_min} min</TableCell>
                        <TableCell>
                          <Typography variant="caption" display="block">
                            {r.reason}
                          </Typography>
                          <Typography variant="caption" color="warning.main">
                            {r.tradeoff}
                          </Typography>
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
