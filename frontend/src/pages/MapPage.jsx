import React, { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Box,
  Card,
  CardContent,
  Chip,
  FormControl,
  FormControlLabel,
  InputLabel,
  MenuItem,
  Select,
  Switch,
  Typography,
} from '@mui/material'
import { CircleMarker, MapContainer, Polyline, Popup, TileLayer } from 'react-leaflet'
import { extractErrorMessage, transitApi } from '../api/client'
import { ErrorBanner, LoadingState, PageHeader } from '../components/PageState'
import { GLASS_CARD_SX } from '../theme'

export default function MapPage() {
  const [topology, setTopology] = useState(null)
  const [selectedRoute, setSelectedRoute] = useState('ALL')
  const [showDemandHeat, setShowDemandHeat] = useState(true)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await transitApi.getMapTopology()
      setTopology(data)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const visibleRoutes = useMemo(() => {
    if (!topology?.routes) return []
    if (selectedRoute === 'ALL') return topology.routes
    return topology.routes.filter(r => r.route_code === selectedRoute)
  }, [topology, selectedRoute])

  const maxStopDemand = useMemo(() => {
    if (!topology?.stops?.length) return 1
    return Math.max(1, ...topology.stops.map(s => s.avg_daily_boardings || 0))
  }, [topology])

  return (
    <Box>
      <PageHeader
        title="Interactive Transport Map"
        subtitle="OpenStreetMap view of active routes, transit hubs, depots, and stop-level passenger demand."
        action={
          <>
            <FormControl size="small" sx={{ minWidth: 200 }}>
              <InputLabel>Filter Route</InputLabel>
              <Select value={selectedRoute} label="Filter Route" onChange={e => setSelectedRoute(e.target.value)}>
                <MenuItem value="ALL">All Active Routes</MenuItem>
                {(topology?.routes || []).map(r => (
                  <MenuItem key={r.id} value={r.route_code}>
                    {r.route_code} — {r.name}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>
            <FormControlLabel
              control={<Switch checked={showDemandHeat} onChange={e => setShowDemandHeat(e.target.checked)} />}
              label="Demand Intensity"
            />
          </>
        }
      />

      <ErrorBanner error={error} onRetry={load} />
      {loading && !topology && <LoadingState message="Loading map topology..." />}

      {topology && (
        <Card sx={GLASS_CARD_SX}>
          <CardContent sx={{ p: 1.5 }}>
            <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', mb: 1.5, px: 0.5 }}>
              {topology.routes.map(r => (
                <Chip
                  key={r.id}
                  size="small"
                  label={`${r.route_code} (${r.total_distance_km} km)`}
                  onClick={() => setSelectedRoute(prev => (prev === r.route_code ? 'ALL' : r.route_code))}
                  sx={{
                    background: selectedRoute === r.route_code ? `${r.color_hex}28` : 'rgba(255,255,255,0.75)',
                    border: `1px solid ${r.color_hex}`,
                    color: 'text.primary',
                    fontWeight: 600,
                    cursor: 'pointer',
                  }}
                />
              ))}
            </Box>

            <Box sx={{ height: 540, width: '100%', borderRadius: 2.5, overflow: 'hidden' }}>
              <MapContainer center={topology.center} zoom={12} style={{ height: '100%', width: '100%' }}>
                <TileLayer
                  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                  attribution="&copy; OpenStreetMap contributors"
                />

                {visibleRoutes.map(r => (
                  <Polyline
                    key={r.id}
                    positions={r.stops.map(s => [s.latitude, s.longitude])}
                    pathOptions={{ color: r.color_hex || '#38bdf8', weight: 4.5, opacity: 0.85 }}
                  >
                    <Popup>
                      <strong>
                        {r.route_code}: {r.name}
                      </strong>
                      <br />
                      Distance: {r.total_distance_km} km · Duration: {r.total_duration_min} min
                    </Popup>
                  </Polyline>
                ))}

                {topology.stops.map(s => {
                  const ratio = (s.avg_daily_boardings || 0) / maxStopDemand
                  const radius = showDemandHeat ? 6 + ratio * 12 : s.is_depot ? 9 : 6
                  const fill = s.is_depot ? '#fbbf24' : ratio > 0.65 ? '#f87171' : '#38bdf8'
                  return (
                    <CircleMarker
                      key={s.id}
                      center={[s.latitude, s.longitude]}
                      radius={radius}
                      pathOptions={{ color: '#fff', weight: 1.5, fillColor: fill, fillOpacity: 0.85 }}
                    >
                      <Popup>
                        <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                          {s.name} ({s.stop_code})
                        </Typography>
                        <Typography variant="caption" display="block">
                          Zone: {s.zone_type} {s.is_depot ? '· Home Depot' : ''}
                        </Typography>
                        <Typography variant="caption" display="block">
                          Avg Daily Boardings: <strong>{s.avg_daily_boardings} pax</strong>
                        </Typography>
                      </Popup>
                    </CircleMarker>
                  )
                })}
              </MapContainer>
            </Box>
          </CardContent>
        </Card>
      )}
    </Box>
  )
}
