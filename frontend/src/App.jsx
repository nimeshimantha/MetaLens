import { Activity, FileSearch, Fingerprint, LockKeyhole, MapPinned, ScanLine, ShieldCheck } from 'lucide-react'
import { useMemo, useState } from 'react'
import UploadZone from './components/UploadZone.jsx'
import SummaryCards from './components/SummaryCards.jsx'
import MetadataTable from './components/MetadataTable.jsx'
import GpsMap from './components/GpsMap.jsx'
import ElaViewer from './components/ElaViewer.jsx'
import ExportActions from './components/ExportActions.jsx'

const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')

const tabs = [
  { id: 'metadata', label: 'All Metadata', icon: FileSearch },
  { id: 'gps', label: 'GPS Map', icon: MapPinned },
  { id: 'forensics', label: 'Forensics / ELA', icon: ScanLine },
  { id: 'privacy', label: 'Privacy & Export', icon: LockKeyhole },
]

function getFilename(response, fallback) {
  const header = response.headers.get('content-disposition') || ''
  const match = header.match(/filename="?([^";]+)"?/) || header.match(/filename\*=UTF-8''([^;]+)/)
  return match?.[1] || fallback
}

export default function App() {
  const [file, setFile] = useState(null)
  const [previewUrl, setPreviewUrl] = useState('')
  const [analysis, setAnalysis] = useState(null)
  const [activeTab, setActiveTab] = useState('metadata')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const onFile = async (selectedFile, validationError) => {
    setError(validationError || '')
    if (!selectedFile) return
    setFile(selectedFile)
    setAnalysis(null)
    setActiveTab('metadata')
    const nextPreview = URL.createObjectURL(selectedFile)
    setPreviewUrl((previous) => {
      if (previous) URL.revokeObjectURL(previous)
      return nextPreview
    })
    setLoading(true)
    try {
      const formData = new FormData()
      formData.append('file', selectedFile)
      const response = await fetch(`${API_URL}/api/analyze`, { method: 'POST', body: formData })
      const payload = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(payload.detail || 'The API could not analyze this image.')
      setAnalysis(payload)
    } catch (requestError) {
      setError(requestError.message || 'Analysis failed. Check that the backend is running.')
    } finally {
      setLoading(false)
    }
  }

  const onStrip = async () => {
    if (!file) throw new Error('Choose an image first.')
    const formData = new FormData()
    formData.append('file', file)
    const response = await fetch(`${API_URL}/api/strip`, { method: 'POST', body: formData })
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}))
      throw new Error(payload.detail || 'Unable to strip metadata.')
    }
    return { blob: await response.blob(), filename: getFilename(response, `${file.name}-sanitized`) }
  }

  const onReport = async (format) => {
    if (!analysis) throw new Error('Run an analysis first.')
    const formData = new FormData()
    formData.append('analysis', JSON.stringify(analysis))
    formData.append('format', format)
    const response = await fetch(`${API_URL}/api/report`, { method: 'POST', body: formData })
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}))
      throw new Error(payload.detail || 'Unable to generate the report.')
    }
    return { blob: await response.blob(), filename: getFilename(response, `metalens-report.${format}`) }
  }

  const currentTab = useMemo(() => tabs.find((tab) => tab.id === activeTab), [activeTab])

  return (
    <main className="shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark"><Fingerprint size={22} /></div>
          <div><h1>MetaLens</h1><p>Image Metadata & Forensics Analyzer</p></div>
        </div>
        <div className="status-pill"><span className="status-dot" /> Analysis console online</div>
      </header>

      <section className="hero">
        <div>
          <div className="eyebrow">Digital evidence workspace / 01</div>
          <h2>See what an image <span>remembers.</span></h2>
          <p className="hero-copy">Expose capture context, hidden metadata, geolocation, and forensic signals in one focused workspace built for careful investigation.</p>
        </div>
        <div className="hero-aside">
          <div className="signal-chip"><Activity size={13} style={{ verticalAlign: 'middle', marginRight: 6 }} /> HASH VERIFIED</div>
          <div className="signal-chip"><LockKeyhole size={13} style={{ verticalAlign: 'middle', marginRight: 6 }} /> EPHEMERAL INPUT</div>
        </div>
      </section>

      <UploadZone onFile={onFile} loading={loading} error={error} />

      {analysis && (
        <>
          <SummaryCards analysis={analysis} />
          <section className="panel analysis-panel">
            <nav className="tab-row" aria-label="Analysis sections">
              {tabs.map(({ id, label, icon: Icon }) => (
                <button key={id} type="button" className={`tab-button${activeTab === id ? ' active' : ''}`} onClick={() => setActiveTab(id)}>
                  <Icon size={15} /> {label}
                </button>
              ))}
            </nav>
            <div className="tab-content">
              {currentTab?.id === 'metadata' && <MetadataTable metadata={analysis.metadata} />}
              {currentTab?.id === 'gps' && <GpsMap gps={analysis.gps} />}
              {currentTab?.id === 'forensics' && <ElaViewer originalUrl={previewUrl} forensics={analysis.forensics} />}
              {currentTab?.id === 'privacy' && <ExportActions analysis={analysis} onStrip={onStrip} onReport={onReport} />}
            </div>
          </section>
        </>
      )}

      {!analysis && !loading && !error && (
        <div className="footer-note"><ShieldCheck size={12} style={{ verticalAlign: 'middle', marginRight: 5 }} /> Files are analyzed in memory and never persisted by the API workflow.</div>
      )}
      <div className="footer-note">MetaLens / forensic context is probabilistic — preserve original evidence and interpret signals with care.</div>
    </main>
  )
}

