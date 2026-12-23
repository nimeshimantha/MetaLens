import { Image as ImageIcon, ScanSearch } from 'lucide-react'

export default function ElaViewer({ originalUrl, forensics }) {
  const elaUrl = forensics?.ela_base64 ? `data:image/jpeg;base64,${forensics.ela_base64}` : null
  const thumbnailUrl = forensics?.thumbnail_base64 ? `data:image/jpeg;base64,${forensics.thumbnail_base64}` : null
  const signatures = forensics?.matched_signatures || []

  return (
    <div>
      <div className="content-heading">
        <div><div className="section-kicker">Pixel-level review</div><h3>Forensics / Error Level Analysis</h3></div>
        <span className="status-pill"><ScanSearch size={13} /> ELA render</span>
      </div>
      <div className="ela-layout">
        <section className="comparison-card">
          <h4>Original vs. recompression difference</h4>
          <div className="comparison-images">
            <div className="image-frame">
              <span className="image-label">Original</span>
              {originalUrl ? <img src={originalUrl} alt="Original uploaded image" /> : <ImageIcon size={26} color="#3d8077" />}
            </div>
            <div className="image-frame">
              <span className="image-label">ELA output</span>
              {elaUrl ? <img src={elaUrl} alt="Error level analysis visualization" /> : <div className="empty-state"><div><ScanSearch size={24} /><p>ELA was not available for this file.</p></div></div>}
            </div>
          </div>
          <p className="ela-note">ELA highlights areas with different JPEG recompression behavior. Treat it as an investigative aid, not standalone proof of editing.</p>
        </section>
        <div>
          <section className="thumbnail-card">
            <h4>Embedded EXIF thumbnail</h4>
            <div className="thumbnail-preview">
              {thumbnailUrl ? <img src={thumbnailUrl} alt="Embedded EXIF thumbnail" /> : <div className="empty-state"><div><ImageIcon size={23} /><p>No embedded thumbnail found.</p></div></div>}
            </div>
          </section>
          <section className="forensics-summary">
            <h4>Detected signatures</h4>
            {signatures.length ? (
              <div className="signature-list">{signatures.map((signature) => <span className="signature-tag" key={`${signature.name}-${signature.matched}`}>{signature.name}</span>)}</div>
            ) : <p className="ela-note">No known editing, AI, or provenance signatures were found in the available metadata.</p>}
          </section>
        </div>
      </div>
    </div>
  )
}

