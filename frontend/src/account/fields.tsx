import { useState } from 'react'
import { Button, InputAdornment, TextField, Typography } from '@mui/material'
export function PasswordField({ name, label, value, onChange, error, disabled, creation = false }: {
  name: string; label: string; value: string; onChange: (value: string) => void; error?: string; disabled: boolean; creation?: boolean
}) {
  const [visible, setVisible] = useState(false)
  const [caps, setCaps] = useState(false)
  return <>
    <TextField fullWidth id={name} name={name} label={label} type={visible ? 'text' : 'password'} value={value} disabled={disabled} error={!!error}
      helperText={error || (creation ? '15–128 characters. Spaces and paste are welcome.' : ' ')} autoComplete={creation ? 'new-password' : 'current-password'}
      onChange={e => onChange(e.target.value)} onKeyUp={e => setCaps(e.getModifierState('CapsLock'))} onKeyDown={e => setCaps(e.getModifierState('CapsLock'))}
      slotProps={{ htmlInput: { 'aria-invalid': !!error }, input: { endAdornment: <InputAdornment position="end"><Button size="small" disabled={disabled} aria-label={`${visible ? 'Hide' : 'Show'} ${label.toLowerCase()}`} aria-pressed={visible} onMouseDown={e => e.preventDefault()} onClick={() => setVisible(v => !v)}>{visible ? 'Hide' : 'Show'}</Button></InputAdornment> } }} />
    {!creation && caps && <Typography variant="caption" role="status">Caps Lock is on.</Typography>}
  </>
}
