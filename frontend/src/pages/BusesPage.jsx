import React, { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControl,
  IconButton,
  InputLabel,
  MenuItem,
  Select,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from '@mui/material'
import AddIcon from '@mui/icons-material/Add'
import DeleteIcon from '@mui/icons-material/Delete'
import SearchIcon from '@mui/icons-material/Search'
import { extractErrorMessage, transitApi } from '../api/client'
import { ErrorBanner, LoadingState, PageHeader } from '../components/PageState'
import { GLASS_CARD_SX } from '../theme'

const STATUS_COLOR = {
  active: 'success',
  reserve: 'info',
  maintenance: 'warning',
  breakdown: 'error',
}

export default function BusesPage() {
  const [buses, setBuses] = useState([])
  const [routes, setRoutes] = useState([])
  const [stops, setStops] = useState([])
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [typeFilter, setTypeFilter] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [openAdd, setOpenAdd] = useState(false)

  const [form, setForm] = useState({
    bus_code: '',
    vehicle_type: 'standard',
    capacity: 50,
    seated_capacity: 36,
    depot_stop_id: '',
    allowed_route_codes: [],
    status: 'active',
  })

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [b, r, s] = await Promise.all([
        transitApi.getBuses(),
        transitApi.getRoutes(),
        transitApi.getStops({ is_depot: true }),
      ])
      setBuses(b)
      setRoutes(r)
      setStops(s)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const filtered = useMemo(() => {
    return buses.filter(b => {
      if (statusFilter !== 'all' && b.status !== statusFilter) return false
      if (typeFilter !== 'all' && b.vehicle_type !== typeFilter) return false
      const q = search.trim().toLowerCase()
      if (!q) return true
      return (
        b.bus_code.toLowerCase().includes(q) ||
        (b.depot_stop_name || '').toLowerCase().includes(q)
      )
    })
  }, [buses, search, statusFilter, typeFilter])

  const handleStatusChange = async (bus, newStatus) => {
    try {
      await transitApi.patchBusStatus(bus.id, newStatus)
      await load()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleDelete = async bus => {
    try {
      await transitApi.deleteBus(bus.id)
      await load()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleCreate = async () => {
    try {
      await transitApi.createBus({
        bus_code: form.bus_code,
        vehicle_type: form.vehicle_type,
        capacity: Number(form.capacity),
        seated_capacity: Number(form.seated_capacity),
        depot_stop_id: form.depot_stop_id ? Number(form.depot_stop_id) : null,
        allowed_route_codes: form.allowed_route_codes,
        status: form.status,
      })
      setOpenAdd(false)
      setForm({
        bus_code: '',
        vehicle_type: 'standard',
        capacity: 50,
        seated_capacity: 36,
        depot_stop_id: '',
        allowed_route_codes: [],
        status: 'active',
      })
      await load()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  return (
    <Box>
      <PageHeader
        title="Bus Management"
        subtitle="Manage heterogeneous fleet vehicles, capacities, depot assignments, and operational status."
        action={
          <Button variant="contained" startIcon={<AddIcon />} onClick={() => setOpenAdd(true)}>
            Add Bus
          </Button>
        }
      />

      <ErrorBanner error={error} onRetry={load} />

      <Card sx={{ ...GLASS_CARD_SX, mb: 2.5 }}>
        <CardContent sx={{ display: 'flex', gap: 2, flexWrap: 'wrap', alignItems: 'center' }}>
          <TextField
            size="small"
            placeholder="Search bus code or depot..."
            value={search}
            onChange={e => setSearch(e.target.value)}
            InputProps={{ startAdornment: <SearchIcon fontSize="small" sx={{ mr: 1, color: 'text.secondary' }} /> }}
            sx={{ minWidth: 240 }}
          />
          <FormControl size="small" sx={{ minWidth: 150 }}>
            <InputLabel>Status</InputLabel>
            <Select value={statusFilter} label="Status" onChange={e => setStatusFilter(e.target.value)}>
              <MenuItem value="all">All Statuses</MenuItem>
              <MenuItem value="active">Active</MenuItem>
              <MenuItem value="reserve">Reserve</MenuItem>
              <MenuItem value="maintenance">Maintenance</MenuItem>
              <MenuItem value="breakdown">Breakdown</MenuItem>
            </Select>
          </FormControl>
          <FormControl size="small" sx={{ minWidth: 150 }}>
            <InputLabel>Vehicle Type</InputLabel>
            <Select value={typeFilter} label="Vehicle Type" onChange={e => setTypeFilter(e.target.value)}>
              <MenuItem value="all">All Types</MenuItem>
              <MenuItem value="standard">Standard Bus</MenuItem>
              <MenuItem value="ev_bus">Electric Bus</MenuItem>
              <MenuItem value="minibus">Minibus</MenuItem>
              <MenuItem value="shuttle">Shuttle</MenuItem>
            </Select>
          </FormControl>
        </CardContent>
      </Card>

      {loading && buses.length === 0 ? (
        <LoadingState />
      ) : (
        <Card sx={GLASS_CARD_SX}>
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Bus Code</TableCell>
                  <TableCell>Type</TableCell>
                  <TableCell align="right">Capacity</TableCell>
                  <TableCell>Home Depot</TableCell>
                  <TableCell>Allowed Routes</TableCell>
                  <TableCell align="right">Trips</TableCell>
                  <TableCell>Operational Status</TableCell>
                  <TableCell align="right">Delete</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {filtered.map(b => (
                  <TableRow key={b.id}>
                    <TableCell>
                      <strong>{b.bus_code}</strong>
                    </TableCell>
                    <TableCell>
                      <Chip size="small" variant="outlined" label={b.vehicle_type} />
                    </TableCell>
                    <TableCell align="right">
                      {b.capacity} ({b.seated_capacity} seated)
                    </TableCell>
                    <TableCell>
                      <Typography variant="caption">{b.depot_stop_name || 'Unassigned'}</Typography>
                    </TableCell>
                    <TableCell>
                      <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
                        {b.allowed_route_codes.map(rc => (
                          <Chip key={rc} size="small" label={rc} />
                        ))}
                      </Box>
                    </TableCell>
                    <TableCell align="right">{b.scheduled_trips_count}</TableCell>
                    <TableCell>
                      <Select
                        size="small"
                        value={b.status}
                        onChange={e => handleStatusChange(b, e.target.value)}
                        sx={{ minWidth: 130, fontSize: '0.8rem' }}
                        renderValue={val => (
                          <Chip size="small" color={STATUS_COLOR[val] || 'default'} label={val} />
                        )}
                      >
                        <MenuItem value="active">active</MenuItem>
                        <MenuItem value="reserve">reserve</MenuItem>
                        <MenuItem value="maintenance">maintenance</MenuItem>
                        <MenuItem value="breakdown">breakdown</MenuItem>
                      </Select>
                    </TableCell>
                    <TableCell align="right">
                      <IconButton size="small" color="error" onClick={() => handleDelete(b)} aria-label="Delete bus">
                        <DeleteIcon fontSize="small" />
                      </IconButton>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        </Card>
      )}

      <Dialog open={openAdd} onClose={() => setOpenAdd(false)} maxWidth="sm" fullWidth>
        <DialogTitle>Register New Bus</DialogTitle>
        <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
          <TextField
            label="Bus Code"
            placeholder="e.g. BUS-EV-12"
            value={form.bus_code}
            onChange={e => setForm(f => ({ ...f, bus_code: e.target.value }))}
            fullWidth
          />
          <FormControl fullWidth>
            <InputLabel>Vehicle Type</InputLabel>
            <Select
              value={form.vehicle_type}
              label="Vehicle Type"
              onChange={e => setForm(f => ({ ...f, vehicle_type: e.target.value }))}
            >
              <MenuItem value="standard">Standard Bus</MenuItem>
              <MenuItem value="ev_bus">Electric Bus</MenuItem>
              <MenuItem value="minibus">Minibus</MenuItem>
              <MenuItem value="shuttle">Shuttle</MenuItem>
            </Select>
          </FormControl>
          <Box sx={{ display: 'flex', gap: 2 }}>
            <TextField
              label="Total Capacity"
              type="number"
              value={form.capacity}
              onChange={e => setForm(f => ({ ...f, capacity: e.target.value }))}
              fullWidth
            />
            <TextField
              label="Seated Capacity"
              type="number"
              value={form.seated_capacity}
              onChange={e => setForm(f => ({ ...f, seated_capacity: e.target.value }))}
              fullWidth
            />
          </Box>
          <FormControl fullWidth>
            <InputLabel>Home Depot</InputLabel>
            <Select
              value={form.depot_stop_id}
              label="Home Depot"
              onChange={e => setForm(f => ({ ...f, depot_stop_id: e.target.value }))}
            >
              <MenuItem value="">None</MenuItem>
              {stops.map(s => (
                <MenuItem key={s.id} value={s.id}>
                  {s.stop_code} — {s.name}
                </MenuItem>
              ))}
            </Select>
          </FormControl>
          <FormControl fullWidth>
            <InputLabel>Allowed Routes</InputLabel>
            <Select
              multiple
              value={form.allowed_route_codes}
              label="Allowed Routes"
              onChange={e => setForm(f => ({ ...f, allowed_route_codes: e.target.value }))}
            >
              {routes.map(r => (
                <MenuItem key={r.id} value={r.route_code}>
                  {r.route_code} — {r.name}
                </MenuItem>
              ))}
            </Select>
          </FormControl>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpenAdd(false)}>Cancel</Button>
          <Button variant="contained" onClick={handleCreate} disabled={!form.bus_code}>
            Save Bus
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
