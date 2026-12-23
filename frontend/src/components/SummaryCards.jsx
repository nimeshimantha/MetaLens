import { CalendarDays, Camera, CheckCircle2, Copy, FileDigit, Fingerprint, ShieldAlert } from 'lucide-react'
import { useState } from 'react'

function formatBytes(bytes = 0) {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  const index = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1)
  return `${(bytes / 1024 ** index).toFixed(index ? 1 : 0)} ${units[index]}`
}

function firstValue(metadata, keys) {
  for (const category of Object.values(metadata || {})) {
    for (const key of keys) {
      const value = category?.[key]
      if (value !== undefined && value !== null && String(value).trim()) return value
    }
  }
  return null
}

export default function SummaryCards({ analysis }) {
  const [copied, setCopied] = useState(false)
  const fileInfo = analysis?.file_info || {}
  const metadata = analysis?.metadata || {}
  const sha256 = analysis?.hashes?.sha256 || 'Unavailable'
  const device = firstValue(metadata, ['Model', 'CameraModelName', 'Make']) || 'Not identified'
  const dateTaken = firstValue(metadata, ['DateTimeOriginal', 'CreateDate', 'DateTime']) || 'Not available'
  const dimensions = fileInfo.dimensions ? `${fileInfo.dimensions.width} × ${fileInfo.dimensions.height}` : 'Unknown'
  const warning = analysis?.forensics?.editing_software_detected
  const matched = analysis?.forensics?.matched_signatures || []

  const copyHash = async () => {
    if (!navigator.clipboard || !analysis?.hashes?.sha256) return
    await navigator.clipboard.writeText(sha256)
    setCopied(true)
    window.setTimeout(() => setCopied(false), 1600)
  }

  return (
    <div className="summary-grid">
      <div className="metric-card">
        <div className="metric-header"><span>Device / camera</span><Camera size={15} /></div>
        <p className="metric-value">{device}</p>
        <p className="metric-subtext">{fileInfo.format || 'Image'} · {fileInfo.mime_type || 'unknown MIME'}</p>
      </div>
      <div className="metric-card">
        <div className="metric-header"><span>Date taken</span><CalendarDays size={15} /></div>
        <p className="metric-value">{dateTaken}</p>
        <p className="metric-subtext">EXIF capture timestamp</p>
      </div>
      <div className="metric-card">
        <div className="metric-header"><span>Resolution / size</span><FileDigit size={15} /></div>
        <p className="metric-value">{dimensions}</p>
        <p className="metric-subtext">{formatBytes(fileInfo.size_bytes)}</p>
      </div>
      <div className="metric-card">
        <div className="metric-header"><span>SHA-256</span><Fingerprint size={15} /></div>
        <p className="metric-value mono" title={sha256}>{sha256 === 'Unavailable' ? sha256 : `${sha256.slice(0, 16)}…`}</p>
        <button type="button" className="copy-button" onClick={copyHash} disabled={sha256 === 'Unavailable'}>
          {copied ? <CheckCircle2 size={12} /> : <Copy size={12} />}
          {copied ? 'Copied' : 'Copy hash'}
        </button>
      </div>
      <div className="metric-card">
        <div className="metric-header"><span>Integrity signal</span><ShieldAlert size={15} /></div>
        <p className="metric-value">{warning ? 'Review needed' : 'No signatures found'}</p>
        <span className={`alert-badge${warning ? ' warning' : ''}`}>
          {warning ? <ShieldAlert size={12} /> : <CheckCircle2 size={12} />}
          {warning ? `${matched.length} match${matched.length === 1 ? '' : 'es'}` : 'Clean signal'}
        </span>
      </div>
    </div>
  )
}

