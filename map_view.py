"""
map_view.py
-----------
Leaflet tabanlı interaktif harita.
- Kendi İHA pozisyonu (mavi uçak ikonu, yön rotasyonu)
- Rakip İHA'lar (kırmızı ikon, takım numarası etiketi)
- HSS (Hava Savunma Sistemi) tehlike çemberleri
- QR koordinat işaretleyicisi
"""

import json

from PyQt5.QtCore import QUrl
from PyQt5.QtWebEngineWidgets import QWebEngineView

_MAP_HTML = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  html, body { margin:0; padding:0; background:#0b0d11; }
  #map { height:100vh; width:100%; }
</style>
</head>
<body>
<div id="map"></div>
<script>
// ── Harita init ───────────────────────────────────────────────
var map = L.map('map', {zoomControl:true}).setView([39.9, 32.8], 13);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
  attribution: 'OSM', maxZoom: 19
}).addTo(map);

// ── SVG ikon fabrikası ────────────────────────────────────────
function makeIcon(color, label, angle) {
  var svg = '<svg viewBox="0 0 24 24" width="28" height="28" xmlns="http://www.w3.org/2000/svg">'
    + '<path d="M12 2L4.5 20.5l7.5-3 7.5 3Z" fill="' + color + '" stroke="#000" stroke-width="0.5"/>'
    + '</svg>';
  return L.divIcon({
    className: '',
    html: '<div style="transform:rotate(' + angle + 'deg);transform-origin:center;">'
        + svg
        + '<div style="position:absolute;top:-16px;left:16px;background:' + color
        + ';color:#000;font-size:10px;font-weight:bold;'
        + 'padding:1px 4px;border-radius:3px;white-space:nowrap;">' + label + '</div>'
        + '</div>',
    iconSize: [28, 28],
    iconAnchor: [14, 14]
  });
}

// ── Kendi marker ─────────────────────────────────────────────
var myMarker = null;
var myPath   = [];
var myPolyline = L.polyline([], {color:'#00e5ff', weight:1.5, opacity:0.6}).addTo(map);

function updateMyPos(lat, lon, hdg) {
  if (!lat || !lon) return;
  var icon = makeIcon('#00e5ff', 'BİZ', hdg);
  if (!myMarker) {
    myMarker = L.marker([lat, lon], {icon: icon}).addTo(map);
    map.setView([lat, lon], map.getZoom());
  } else {
    myMarker.setLatLng([lat, lon]);
    myMarker.setIcon(icon);
  }
  myPath.push([lat, lon]);
  if (myPath.length > 500) myPath.shift();
  myPolyline.setLatLngs(myPath);
}

// ── Rakip markerlar ───────────────────────────────────────────
var rivals = {};

function updateRival(id, lat, lon, hdg) {
  var icon = makeIcon('#ff1744', 'T' + id, hdg);
  if (rivals[id]) {
    rivals[id].setLatLng([lat, lon]);
    rivals[id].setIcon(icon);
  } else {
    rivals[id] = L.marker([lat, lon], {icon: icon}).addTo(map);
  }
}

function clearRivals(activeIds) {
  for (var id in rivals) {
    if (activeIds.indexOf(parseInt(id)) === -1) {
      map.removeLayer(rivals[id]);
      delete rivals[id];
    }
  }
}

// ── HSS çemberleri ────────────────────────────────────────────
var hssLayers = [];

function updateHSSZones(list) {
  hssLayers.forEach(function(l) { map.removeLayer(l); });
  hssLayers = [];
  list.forEach(function(z) {
    var lat = z.hssEnlem || z.hss_enlem;
    var lon = z.hssBoylam || z.hss_boylam;
    var r   = z.hssYaricap || z.hss_yaricap || 50;
    if (!lat || !lon) return;
    var c = L.circle([lat, lon], {
      radius: r,
      color: '#ff0000', fillColor: '#ff000044',
      weight: 2, fillOpacity: 0.25
    }).addTo(map);
    var lbl = L.marker([lat, lon], {
      icon: L.divIcon({
        html: '<div style="color:#ff4444;font-size:11px;font-weight:bold;background:rgba(0,0,0,0.6);padding:2px 5px;border-radius:3px;">HSS ' + (z.id !== undefined ? z.id : '') + '</div>',
        className: '', iconAnchor: [20, 10]
      })
    }).addTo(map);
    hssLayers.push(c, lbl);
  });
}

// ── QR marker ────────────────────────────────────────────────
var qrMarker = null;

function updateQRMarker(lat, lon) {
  var icon = L.divIcon({
    html: '<div style="background:#ffeb3b;color:#000;font-size:11px;font-weight:bold;'
        + 'padding:3px 7px;border-radius:4px;border:2px solid #f57f17;">QR</div>',
    className: '', iconAnchor: [15, 12]
  });
  if (!qrMarker) {
    qrMarker = L.marker([lat, lon], {icon: icon}).addTo(map);
  } else {
    qrMarker.setLatLng([lat, lon]);
    qrMarker.setIcon(icon);
  }
}

// ── Harita merkezi kilitle ────────────────────────────────────
var followMode = true;
map.on('dragstart', function() { followMode = false; });

function setFollow(val) { followMode = val; }
</script>
</body>
</html>"""


class MapView(QWebEngineView):

    def __init__(self):
        super().__init__()
        self.setHtml(_MAP_HTML)
        self._ready = False
        self.loadFinished.connect(lambda ok: setattr(self, '_ready', ok))

    def _js(self, code: str):
        if self._ready:
            self.page().runJavaScript(code)

    # ── Public API ───────────────────────────────────────────

    def update_positions(self, my_telem: dict, rivals: list):
        """
        my_telem: {"lat": float, "lon": float, "hdg": float}
        rivals:   [{"takim_numarasi": int, "iha_enlem": float,
                    "iha_boylam": float, "iha_yonelme": float}, ...]
        """
        try:
            lat = my_telem.get("lat", 0)
            lon = my_telem.get("lon", 0)
            hdg = my_telem.get("hdg", my_telem.get("heading", 0))
            if lat or lon:
                self._js(f"updateMyPos({lat}, {lon}, {hdg})")

            active_ids = []
            for uav in rivals:
                tid  = uav.get("takim_numarasi")
                rlat = uav.get("iha_enlem", 0)
                rlon = uav.get("iha_boylam", 0)
                rhdg = uav.get("iha_yonelme", 0)
                if tid and (rlat or rlon):
                    self._js(f"updateRival({tid}, {rlat}, {rlon}, {rhdg})")
                    active_ids.append(tid)

            self._js(f"clearRivals({json.dumps(active_ids)})")
        except Exception as e:
            print(f"[MAP] update_positions hatası: {e}")

    def update_hss_zones(self, hss_list: list):
        try:
            self._js(f"updateHSSZones({json.dumps(hss_list)})")
        except Exception as e:
            print(f"[MAP] update_hss_zones hatası: {e}")

    def update_qr_marker(self, lat: float, lon: float):
        try:
            self._js(f"updateQRMarker({lat}, {lon})")
        except Exception as e:
            print(f"[MAP] update_qr_marker hatası: {e}")