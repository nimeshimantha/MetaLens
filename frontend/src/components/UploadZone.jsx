import { AlertCircle, FileImage, LoaderCircle, UploadCloud } from 'lucide-react'
import { useRef, useState } from 'react'

const MAX_SIZE = 20 * 1024 * 1024
const ACCEPTED_EXTENSIONS = ['.jpg', '.jpeg', '.png', '.webp', '.tif', '.tiff', '.heic']

function validateFile(file) {
  if (!file) return 'Choose an image to continue.'
  const name = file.name.toLowerCase()
  if (!ACCEPTED_EXTENSIONS.some((extension) => name.endsWith(extension))) {
    return 'Unsupported format. Use JPG, PNG, WEBP, TIFF, or HEIC.'
  }
  if (file.size > MAX_SIZE) {
    return 'This image is larger than the 20 MB limit.'
  }
  return null
}

export default function UploadZone({ onFile, loading, error }) {
  const inputRef = useRef(null)
  const [dragging, setDragging] = useState(false)

  const acceptFile = (file) => {
    const validationError = validateFile(file)
    if (validationError) {
      onFile(null, validationError)
      return
    }
    onFile(file, null)
  }

  const handleDrop = (event) => {
    event.preventDefault()
    setDragging(false)
    acceptFile(event.dataTransfer.files?.[0])
  }

  return (
    <section className="panel upload-panel">
      <div
        className={`upload-zone${dragging ? ' dragging' : ''}`}
        onDragEnter={(event) => { event.preventDefault(); setDragging(true) }}
        onDragOver={(event) => event.preventDefault()}
        onDragLeave={(event) => {
          if (event.currentTarget === event.target) setDragging(false)
        }}
        onDrop={handleDrop}
        onClick={() => !loading && inputRef.current?.click()}
        role="button"
        tabIndex={0}
        onKeyDown={(event) => {
          if ((event.key === 'Enter' || event.key === ' ') && !loading) inputRef.current?.click()
        }}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".jpg,.jpeg,.png,.webp,.tif,.tiff,.heic,image/jpeg,image/png,image/webp,image/tiff,image/heic"
          hidden
          onChange={(event) => acceptFile(event.target.files?.[0])}
        />
        <div className="upload-content">
          <div className="upload-icon">
            {loading ? <LoaderCircle size={25} className="spinner" /> : <UploadCloud size={25} />}
          </div>
          {loading ? (
            <div className="loading-state"><LoaderCircle size={15} className="spinner" /> Running forensic analysis…</div>
          ) : (
            <>
              <h3>Drop an image here to begin</h3>
              <p>Inspect metadata, locate capture coordinates, and surface editing or AI provenance signals.</p>
              <button type="button" className="upload-browse" onClick={(event) => { event.stopPropagation(); inputRef.current?.click() }}>
                Browse files
              </button>
            </>
          )}
          <div className="upload-constraints">
            <span><FileImage size={11} style={{ verticalAlign: 'middle', marginRight: 4 }} /> JPG / PNG / WEBP / TIFF / HEIC</span>
            <span>MAX 20 MB</span>
            <span>LOCAL-FIRST PROCESSING</span>
          </div>
        </div>
      </div>
      {error && (
        <div className="error-banner" role="alert">
          <AlertCircle size={15} />
          <span>{error}</span>
        </div>
      )}
    </section>
  )
}

