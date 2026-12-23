import { Search } from 'lucide-react'
import { useMemo, useState } from 'react'

const CATEGORIES = ['All', 'EXIF', 'IPTC', 'XMP', 'ICC', 'GPS', 'MakerNotes', 'Composite', 'Raw']

function displayValue(value) {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

export default function MetadataTable({ metadata = {} }) {
  const [category, setCategory] = useState('All')
  const [query, setQuery] = useState('')

  const rows = useMemo(() => {
    const selected = category === 'All' ? Object.keys(metadata) : [category]
    const search = query.trim().toLowerCase()
    return selected.flatMap((group) => Object.entries(metadata[group] || {}).map(([key, value]) => ({ group, key, value })))
      .filter(({ group, key, value }) => !search || `${group} ${key} ${displayValue(value)}`.toLowerCase().includes(search))
  }, [category, metadata, query])

  return (
    <div>
      <div className="content-heading">
        <div>
          <div className="section-kicker">Evidence register</div>
          <h3>All metadata</h3>
        </div>
        <label className="search-field">
          <Search size={14} />
          <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search tags or values" aria-label="Search metadata" />
        </label>
      </div>
      <div className="category-pills" aria-label="Metadata categories">
        {CATEGORIES.map((item) => (
          <button type="button" key={item} className={`category-pill${category === item ? ' active' : ''}`} onClick={() => setCategory(item)}>
            {item}
          </button>
        ))}
      </div>
      {rows.length ? (
        <div className="metadata-table-wrap">
          <table className="metadata-table">
            <thead><tr><th>Category</th><th>Tag</th><th>Value</th></tr></thead>
            <tbody>
              {rows.map(({ group, key, value }) => (
                <tr key={`${group}-${key}`}><td>{group}</td><td>{key}</td><td>{displayValue(value)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="empty-state">
          <div><Search size={25} /><strong>No metadata matches</strong><p>Try another tag, value, or category. Some images simply contain very little embedded metadata.</p></div>
        </div>
      )}
    </div>
  )
}

