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
  Switch,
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

export default function RoutesPage() {
  const [routes, setRoutes] = useState([])
  const [stops, setStops] = useState([])
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [openAdd, setOpenAdd] = useState(false)

  const [form, setForm] = useState({
    route_code: '',
    name: '',
    color_hex: '#38bdf8',
    min_headway_min: 8,
    max_headway_min: 25,
    selectedStopCodes: [],
  })

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [r, s] = await Promise.all([transitApi.getRoutes(), transitApi.getStops()])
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
    return routes.filter(r => {
      if (statusFilter === 'active' && !r.is_active) return false
      if (statusFilter === 'inactive' && r.is_active) return false
      const q = search.trim().toLowerCase()
      if (!q) return true
      return r.route_code.toLowerCase().includes(q) || r.name.toLowerCase().includes(q)
    })
  }, [routes, search, statusFilter])

  const handleToggleActive = async route => {
    try {
      await transitApi.updateRoute(route.id, { is_active: !route.is_active })
      await load()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleDelete = async route => {
    try {
      await transitApi.deleteRoute(route.id)
      await load()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleCreate = async () => {
    try {
      await transitApi.createRoute({
        route_code: form.route_code,
        name: form.name,
        color_hex: form.color_hex,
        min_headway_min: Number(form.min_headway_min),
        max_headway_min: Number(form.max_headway_min),
        stops: form.selectedStopCodes.map((code, idx) => ({ stop_code: code, seq: idx })),
      })
      setOpenAdd(false)
      setForm({
        route_code: '',
        name: '',
        color_hex: '#38bdf8',
        min_headway_min: 8,
        max_headway_min: 25,
        selectedStopCodes: [],
      })
      await load()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  return (
    <Box>
      <PageHeader
        title="Route Management"
        subtitle="Manage transit corridors, ordered stops, and Haversine road distances."
        action={
          <Button variant="contained" startIcon={<AddIcon />} onClick={() => setOpenAdd(true)}>
            Add Route
          </Button>
        }
      />

      <ErrorBanner error={error} onRetry={load} />

      <Card sx={{ ...GLASS_CARD_SX, mb: 2.5 }}>
        <CardContent sx={{ display: 'flex', gap: 2, flexWrap: 'wrap', alignItems: 'center' }}>
          <TextField
            size="small"
            placeholder="Search route code or name..."
            value={search}
            onChange={e => setSearch(e.target.value)}
            InputProps={{ startAdornment: <SearchIcon fontSize="small" sx={{ mr: 1, color: 'text.secondary' }} /> }}
            sx={{ minWidth: 260 }}
          />
          <FormControl size="small" sx={{ minWidth: 150 }}>
            <InputLabel>Status</InputLabel>
            <Select value={statusFilter} label="Status" onChange={e => setStatusFilter(e.target.value)}>
              <MenuItem value="all">All Routes</MenuItem>
              <MenuItem value="active">Active Only</MenuItem>
              <MenuItem value="inactive">Inactive Only</MenuItem>
            </Select>
          </FormControl>
        </CardContent>
      </Card>

      {loading && routes.length === 0 ? (
        <LoadingState />
      ) : (
        <Card sx={GLASS_CARD_SX}>
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Code</TableCell>
                  <TableCell>Route Name</TableCell>
                  <TableCell align="right">Stops</TableCell>
                  <TableCell align="right">Distance</TableCell>
                  <TableCell align="right">Duration</TableCell>
                  <TableCell align="right">Headway</TableCell>
                  <TableCell align="right">Buses</TableCell>
                  <TableCell align="center">Active</TableCell>
                  <TableCell align="right">Actions</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {filtered.map(r => (
                  <TableRow key={r.id}>
                    <TableCell>
                      <Chip
                        size="small"
                        label={r.route_code}
                        sx={{ background: `${r.color_hex}33`, border: `1px solid ${r.color_hex}`, fontWeight: 700 }}
                      />
                    </TableCell>
                    <TableCell>
                      <Typography variant="body2" fontWeight={600}>
                        {r.name}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {r.stops.map(s => s.stop_code).join(' → ')}
                      </Typography>
                    </TableCell>
                    <TableCell align="right">{r.stop_count}</TableCell>
                    <TableCell align="right">{r.total_distance_km} km</TableCell>
                    <TableCell align="right">{r.total_duration_min} min</TableCell>
                    <TableCell align="right">
                      {r.min_headway_min}–{r.max_headway_min}m
                    </TableCell>
                    <TableCell align="right">{r.assigned_bus_count}</TableCell>
                    <TableCell align="center">
                      <Switch size="small" checked={r.is_active} onChange={() => handleToggleActive(r)} />
                    </TableCell>
                    <TableCell align="right">
                      <IconButton size="small" color="error" onClick={() => handleDelete(r)} aria-label="Delete route">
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
        <DialogTitle>Create New Route</DialogTitle>
        <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '12px !important' }}>
          <TextField
            label="Route Code"
            placeholder="e.g. R7"
            value={form.route_code}
            onChange={e => setForm(f => ({ ...f, route_code: e.target.value }))}
            fullWidth
          />
          <TextField
            label="Route Name"
            placeholder="e.g. Tech Park Express"
            value={form.name}
            onChange={e => setForm(f => ({ ...f, name: e.target.value }))}
            fullWidth
          />
          <Box sx={{ display: 'flex', gap: 2 }}>
            <TextField
              label="Min Headway (min)"
              type="number"
              value={form.min_headway_min}
              onChange={e => setForm(f => ({ ...f, min_headway_min: e.target.value }))}
              fullWidth
            />
            <TextField
              label="Max Headway (min)"
              type="number"
              value={form.max_headway_min}
              onChange={e => setForm(f => ({ ...f, max_headway_min: e.target.value }))}
              fullWidth
            />
          </Box>
          <FormControl fullWidth>
            <InputLabel>Ordered Stops (select at least 2)</InputLabel>
            <Select
              multiple
              value={form.selectedStopCodes}
              label="Ordered Stops (select at least 2)"
              onChange={e => setForm(f => ({ ...f, selectedStopCodes: e.target.value }))}
            >
              {stops.map(s => (
                <MenuItem key={s.id} value={s.stop_code}>
                  {s.stop_code} — {s.name}
                </MenuItem>
              ))}
            </Select>
          </FormControl>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpenAdd(false)}>Cancel</Button>
          <Button
            variant="contained"
            onClick={handleCreate}
            disabled={!form.route_code || !form.name || form.selectedStopCodes.length < 2}
          >
            Save Route
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
