import { CheckCircle2, Download, FileDown, FileJson, FileSpreadsheet, LoaderCircle, ShieldCheck } from 'lucide-react'
import { useState } from 'react'

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export default function ExportActions({ analysis, onStrip, onReport }) {
  const [stripLoading, setStripLoading] = useState(false)
  const [reportLoading, setReportLoading] = useState('')
  const [message, setMessage] = useState('')

  const handleStrip = async () => {
    setStripLoading(true)
    setMessage('')
    try {
      const { blob, filename } = await onStrip()
      downloadBlob(blob, filename)
      setMessage('Sanitized image ready.')
    } catch (error) {
      setMessage(error.message)
    } finally {
      setStripLoading(false)
    }
  }

  const handleReport = async (format) => {
    setReportLoading(format)
    setMessage('')
    try {
      const { blob, filename } = await onReport(format)
      downloadBlob(blob, filename)
      setMessage(`${format.toUpperCase()} report ready.`)
    } catch (error) {
      setMessage(error.message)
    } finally {
      setReportLoading('')
    }
  }

  return (
    <div>
      <div className="content-heading">
        <div><div className="section-kicker">Privacy controls</div><h3>Sanitize & export evidence</h3></div>
        {message && <span className="status-pill"><CheckCircle2 size={13} /> {message}</span>}
      </div>
      <div className="privacy-layout">
        <section className="privacy-card">
          <h4>Remove embedded metadata</h4>
          <p>Re-encodes the uploaded image without EXIF, IPTC, XMP, ICC profiles, comments, or other metadata fields. Your original file is not modified.</p>
          <button type="button" className="action-button" onClick={handleStrip} disabled={stripLoading}>
            {stripLoading ? <LoaderCircle size={14} className="spinner" /> : <ShieldCheck size={14} />}
            {stripLoading ? 'Sanitizing…' : 'Download sanitized image'}
          </button>
          <div className="privacy-facts">
            <div className="privacy-fact"><CheckCircle2 size={14} /> Fresh output bytes are generated per request</div>
            <div className="privacy-fact"><CheckCircle2 size={14} /> Input is capped at 20 MB</div>
          </div>
        </section>
        <section className="privacy-card">
          <h4>Export forensic report</h4>
          <p>Save the current structured analysis with file details, hashes, GPS context, signatures, and a metadata inventory.</p>
          <div className="export-buttons">
            <button type="button" className="action-button" onClick={() => handleReport('pdf')} disabled={Boolean(reportLoading)}>
              {reportLoading === 'pdf' ? <LoaderCircle size={14} className="spinner" /> : <FileDown size={14} />} PDF
            </button>
            <button type="button" className="action-button secondary" onClick={() => handleReport('json')} disabled={Boolean(reportLoading)}>
              {reportLoading === 'json' ? <LoaderCircle size={14} className="spinner" /> : <FileJson size={14} />} JSON
            </button>
            <button type="button" className="action-button secondary" onClick={() => handleReport('csv')} disabled={Boolean(reportLoading)}>
              {reportLoading === 'csv' ? <LoaderCircle size={14} className="spinner" /> : <FileSpreadsheet size={14} />} CSV
            </button>
          </div>
          <div className="privacy-facts"><div className="privacy-fact"><Download size={14} /> Exports are generated from this analysis snapshot</div></div>
        </section>
      </div>
    </div>
  )
}

