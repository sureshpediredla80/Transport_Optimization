import React, { useCallback, useEffect, useState } from 'react'
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Grid2 as Grid,
  Stack,
  Typography,
} from '@mui/material'
import RefreshIcon from '@mui/icons-material/Refresh'
import DirectionsBusIcon from '@mui/icons-material/DirectionsBus'
import AltRouteIcon from '@mui/icons-material/AltRoute'
import GroupsIcon from '@mui/icons-material/Groups'
import WarningAmberIcon from '@mui/icons-material/WarningAmber'
import AccessTimeIcon from '@mui/icons-material/AccessTime'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { extractErrorMessage, transitApi } from '../api/client'
import GlassStatCard from '../components/GlassStatCard'
import { ErrorBanner, LoadingState, PageHeader } from '../components/PageState'
import { GLASS_CARD_SX } from '../theme'

const SEV_COLOR = { high: 'error', medium: 'warning', low: 'info' }

export default function OverviewPage() {
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await transitApi.getDashboardStats()
      setStats(data)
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
        title="Overview Dashboard"
        subtitle="Live network summary, hourly passenger demand, and active operational alerts from SQLite."
        action={
          <Button variant="outlined" startIcon={<RefreshIcon />} onClick={load} disabled={loading}>
            Refresh
          </Button>
        }
      />

      <ErrorBanner error={error} onRetry={load} />
      {loading && !stats && <LoadingState />}

      {stats && (
        <>
          {stats.warnings?.length > 0 && (
            <Alert severity="warning" variant="outlined" sx={{ mb: 2.5, ...GLASS_CARD_SX }}>
              {stats.warnings.join(' · ')}
            </Alert>
          )}

          {/* KPI Summary Cards */}
          <Grid container spacing={2.25} sx={{ mb: 3 }}>
            <Grid size={{ xs: 12, sm: 6, lg: 2.4 }}>
              <GlassStatCard
                title="Active Fleet"
                value={`${stats.active_buses}/${stats.total_buses}`}
                subtitle={`${stats.total_fleet_capacity} total seats · ${stats.maintenance_buses} maint.`}
                icon={DirectionsBusIcon}
                accent="#38bdf8"
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, lg: 2.4 }}>
              <GlassStatCard
                title="Active Routes"
                value={stats.active_routes}
                subtitle={`${stats.total_stops} stops · ${stats.total_scheduled_trips} trips`}
                icon={AltRouteIcon}
                accent="#34d399"
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, lg: 2.4 }}>
              <GlassStatCard
                title="Avg Daily Riders"
                value={Math.round(stats.avg_daily_passengers).toLocaleString()}
                subtitle={`Latest day: ${Math.round(stats.latest_date_passengers).toLocaleString()} pax`}
                icon={GroupsIcon}
                accent="#a78bfa"
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, lg: 2.4 }}>
              <GlassStatCard
                title="Peak Hour"
                value={stats.peak_hour_label}
                subtitle={`Busiest corridor: ${stats.peak_route_code || '—'}`}
                icon={AccessTimeIcon}
                accent="#fbbf24"
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, lg: 2.4 }}>
              <GlassStatCard
                title="Active Alerts"
                value={stats.active_alerts_total}
                subtitle={`${stats.high_severity_alerts} high · ${stats.medium_severity_alerts} med`}
                icon={WarningAmberIcon}
                accent="#f87171"
              />
            </Grid>
          </Grid>

          {/* Charts */}
          <Grid container spacing={2.5} sx={{ mb: 3 }}>
            <Grid size={{ xs: 12, lg: 7 }}>
              <Card sx={GLASS_CARD_SX}>
                <CardContent>
                  <Typography variant="h6" gutterBottom>
                    Hourly Passenger Demand Profile
                  </Typography>
                  <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 2 }}>
                    Average boardings per 30-min interval across all recorded service days
                  </Typography>
                  <Box sx={{ height: 300 }}>
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={stats.hourly_demand}>
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                        <XAxis dataKey="hour_label" stroke="#94a3b8" fontSize={12} />
                        <YAxis stroke="#94a3b8" fontSize={12} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: 'rgba(15,23,42,0.92)',
                            border: '1px solid rgba(148,163,184,0.25)',
                            borderRadius: 10,
                          }}
                        />
                        <Line
                          type="monotone"
                          dataKey="avg_boardings"
                          name="Avg Boardings / Interval"
                          stroke="#38bdf8"
                          strokeWidth={3}
                          dot={{ r: 3 }}
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </Box>
                </CardContent>
              </Card>
            </Grid>

            <Grid size={{ xs: 12, lg: 5 }}>
              <Card sx={GLASS_CARD_SX}>
                <CardContent>
                  <Typography variant="h6" gutterBottom>
                    Route-Wise Daily Demand
                  </Typography>
                  <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 2 }}>
                    Average daily boardings per bus route
                  </Typography>
                  <Box sx={{ height: 300 }}>
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={stats.route_snapshots}>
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
                        <Bar dataKey="avg_daily_boardings" name="Avg Daily Riders" radius={[8, 8, 0, 0]}>
                          {stats.route_snapshots.map(r => (
                            <Cell key={r.route_code} fill={r.color_hex || '#38bdf8'} />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </Box>
                </CardContent>
              </Card>
            </Grid>
          </Grid>

          {/* Recent Alerts */}
          <Card sx={GLASS_CARD_SX}>
            <CardContent>
              <Typography variant="h6" sx={{ mb: 1.5 }}>
                Active Operational Alerts
              </Typography>
              {stats.recent_alerts.length === 0 ? (
                <Typography variant="body2" color="text.secondary">
                  No active alerts. All routes operating normally.
                </Typography>
              ) : (
                <Stack spacing={1.25}>
                  {stats.recent_alerts.map(a => (
                    <Box
                      key={a.id}
                      sx={{
                        p: 1.5,
                        borderRadius: 2,
                        background: 'rgba(15, 23, 42, 0.5)',
                        border: '1px solid rgba(148, 163, 184, 0.14)',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        gap: 2,
                        flexWrap: 'wrap',
                      }}
                    >
                      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
                        <Chip
                          size="small"
                          label={a.severity.toUpperCase()}
                          color={SEV_COLOR[a.severity] || 'default'}
                        />
                        <Typography variant="body2">{a.message}</Typography>
                      </Box>
                      <Box sx={{ display: 'flex', gap: 1 }}>
                        {a.route_code && <Chip size="small" variant="outlined" label={`Route ${a.route_code}`} />}
                        {a.stop_code && <Chip size="small" variant="outlined" label={a.stop_code} />}
                        {a.bus_code && <Chip size="small" variant="outlined" label={a.bus_code} />}
                      </Box>
                    </Box>
                  ))}
                </Stack>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </Box>
  )
}
