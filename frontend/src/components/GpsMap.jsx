import { ExternalLink, MapPin, Navigation } from 'lucide-react'
import { MapContainer, Marker, Popup, TileLayer, useMap } from 'react-leaflet'
import L from 'leaflet'
import { useEffect } from 'react'

const markerIcon = L.divIcon({
  className: 'metalens-marker',
  html: '<span style="display:block;width:16px;height:16px;border:3px solid #071012;border-radius:50%;background:#5eead4;box-shadow:0 0 0 5px rgba(94,234,212,.22),0 0 18px rgba(94,234,212,.9)"></span>',
  iconSize: [16, 16],
  iconAnchor: [8, 8],
})

function Recenter({ position }) {
  const map = useMap()
  useEffect(() => {
    map.setView(position, 13, { animate: false })
  }, [map, position])
  return null
}

export default function GpsMap({ gps }) {
  const hasCoordinates = Number.isFinite(gps?.latitude) && Number.isFinite(gps?.longitude)
  if (!hasCoordinates) {
    return (
      <div className="empty-state">
        <div><MapPin size={28} /><strong>No GPS data found</strong><p>This image did not expose usable latitude and longitude metadata. The absence of GPS is not evidence of image manipulation.</p></div>
      </div>
    )
  }

  const position = [gps.latitude, gps.longitude]
  return (
    <div>
      <div className="content-heading">
        <div><div className="section-kicker">Geospatial evidence</div><h3>Capture location</h3></div>
        <span className="status-pill"><span className="status-dot" /> GPS coordinates recovered</span>
      </div>
      <div className="map-layout">
        <div className="map-box">
          <MapContainer center={position} zoom={13} scrollWheelZoom={false}>
            <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
            <Recenter position={position} />
            <Marker position={position} icon={markerIcon}><Popup>Image capture location</Popup></Marker>
          </MapContainer>
        </div>
        <aside className="map-aside">
          <h4>Location details</h4>
          <div className="coordinate-block">
            <div className="coordinate-label">Latitude / longitude</div>
            <div className="coordinate-value">{gps.latitude.toFixed(6)}, {gps.longitude.toFixed(6)}</div>
          </div>
          <p className="address-block">{gps.address || 'Reverse geocoding did not return an address.'}</p>
          <div className="link-list">
            {gps.maps_link && <a className="text-link" href={gps.maps_link} target="_blank" rel="noreferrer"><Navigation size={12} style={{ verticalAlign: 'middle', marginRight: 4 }} />Google Maps</a>}
            {gps.osm_link && <a className="text-link" href={gps.osm_link} target="_blank" rel="noreferrer"><ExternalLink size={12} style={{ verticalAlign: 'middle', marginRight: 4 }} />OpenStreetMap</a>}
          </div>
        </aside>
      </div>
    </div>
  )
}

