# Weather alert CAP 1.2, VTEC, MeteoAlarm, and DWD ZIP parsing recipes

Standalone pure-Python (`stdlib`: `xml.etree.ElementTree`, `re`, `zipfile`, `io`) recipes for decoding OASIS CAP 1.2 XML alerts, NOAA NWS P-VTEC and H-VTEC strings (including `000000T0000Z` open endpoints and 2024–2025 Hazard Simplification transitions), EUMETNET MeteoAlarm Atom snapshots with cancellation-by-removal reconciliation, and DWD `COMMUNEUNION_CELLS_STAT` CAP ZIP bundles. See [official alert routes](alert-sources.md) for verified live payloads and endpoints.

## 1. OASIS CAP 1.2 XML parser (`<effective>`/`<expires>` omission guard)

In real CAP feeds (including MeteoAlarm and DWD), `<effective>` and `<expires>` can be omitted while `<onset>` carries start validity. Preserve omitted XML tags as `None` instead of fabricating end times, and use `valid_start = onset or effective or sent` for ordering.

```python
import xml.etree.ElementTree as ET

CAP_NS = "urn:oasis:names:tc:emergency:cap:1.2"


def _cap_tag(name):
    return f"{{{CAP_NS}}}{name}"


def _find_text(parent, tag, ns=CAP_NS):
    candidates = [f"{{{ns}}}{tag}"] if ns else []
    candidates.append(tag)
    for path in candidates:
        el = parent.find(path)
        if el is not None:
            return el.text.strip() if el.text else None
    for child in parent:
        local = child.tag.split("}", 1)[-1] if "}" in child.tag else child.tag
        if local == tag:
            return child.text.strip() if child.text else None
    return None


def _kv_pairs(parent, container_tag, ns=CAP_NS):
    out = {}
    elems = parent.findall(f"{{{ns}}}{container_tag}") if ns else []
    if not elems:
        elems = parent.findall(container_tag)
    for item in elems:
        k = _find_text(item, "valueName", ns=ns)
        v = _find_text(item, "value", ns=ns)
        if k is not None:
            out.setdefault(k, []).append(v)
    return out


def parse_cap_xml(xml_input):
    """Parse OASIS CAP 1.2 XML (bytes or str) into structured header, infos, parameters, and areas."""
    root = ET.fromstring(xml_input)
    ns = CAP_NS
    if root.tag.startswith("{"):
        ns = root.tag[1:].split("}", 1)[0]

    sent = _find_text(root, "sent", ns=ns)
    infos = []
    info_elems = root.findall(f"{{{ns}}}info") or root.findall("info")
    for info in info_elems:
        onset = _find_text(info, "onset", ns=ns)
        effective = _find_text(info, "effective", ns=ns)
        expires = _find_text(info, "expires", ns=ns)
        areas = []
        for area in (info.findall(f"{{{ns}}}area") or info.findall("area")):
            polys = [p.text.strip() for p in (area.findall(f"{{{ns}}}polygon") or area.findall("polygon")) if p.text]
            areas.append({
                "areaDesc": _find_text(area, "areaDesc", ns=ns),
                "polygons": polys,
                "geocodes": _kv_pairs(area, "geocode", ns=ns),
            })
        infos.append({
            "language": _find_text(info, "language", ns=ns),
            "event": _find_text(info, "event", ns=ns),
            "severity": _find_text(info, "severity", ns=ns),
            "urgency": _find_text(info, "urgency", ns=ns),
            "certainty": _find_text(info, "certainty", ns=ns),
            "effective": effective,
            "onset": onset,
            "expires": expires,
            "valid_start_fallback": onset or effective or sent,
            "parameters": _kv_pairs(info, "parameter", ns=ns),
            "areas": areas,
        })

    return {
        "identifier": _find_text(root, "identifier", ns=ns),
        "sender": _find_text(root, "sender", ns=ns),
        "sent": sent,
        "status": _find_text(root, "status", ns=ns),
        "msgType": _find_text(root, "msgType", ns=ns),
        "references": _find_text(root, "references", ns=ns),
        "infos": infos,
    }
```

## 2. P-VTEC and H-VTEC regex parsers (with 2024–2025 Hazard Simplification mapping)

NOAA P-VTEC (`/k.aaa.cccc.pp.s.####.begin-end/`) uses `000000T0000Z` for open start (already in effect) or indefinite/until-further-notice end (common in hydrological flood warnings paired with H-VTEC `/NWSLI.S.IC.begin.crest.end.FR/`).

```python
import re
from datetime import datetime, timezone

PVTEC_RE = re.compile(
    r"/(?P<k>[OTEX])\.(?P<action>[A-Z]{3})\.(?P<office>[A-Z0-9]{4})\."
    r"(?P<phen>[A-Z]{2})\.(?P<sig>[A-Z])\.(?P<etn>\d{4})\."
    r"(?P<begin>\d{6}T\d{4}Z)-(?P<end>\d{6}T\d{4}Z)/"
)

HVTEC_RE = re.compile(
    r"/(?P<nwsli>[A-Z0-9]{5})\.(?P<severity>[N0123U])\.(?P<cause>[A-Z]{2})\."
    r"(?P<begin>\d{6}T\d{4}Z)\.(?P<crest>\d{6}T\d{4}Z)\.(?P<end>\d{6}T\d{4}Z)\."
    r"(?P<record>[A-Z]{2})/"
)

VTEC_ACTIONS = {
    "NEW": "New event",
    "CON": "Continued",
    "EXT": "Extended in time",
    "EXA": "Extended in area",
    "EXB": "Extended in time and area",
    "CAN": "Cancelled",
    "EXP": "Expired",
    "UPG": "Upgraded",
    "COR": "Correction",
}

HAZARD_SIMP_MAP = {
    ("WC", "W"): "EC.W (Extreme Cold Warning, post-2024)",
    ("WC", "Y"): "CW.Y (Cold Weather Advisory, post-2024)",
    ("EH", "W"): "XH.W (Extreme Heat Warning, post-2024)",
}


def _decode_vtec_stamp(token):
    if token == "000000T0000Z":
        return None
    dt = datetime.strptime(token, "%y%m%dT%H%MZ").replace(tzinfo=timezone.utc)
    return dt.isoformat().replace("+00:00", "Z")


def parse_pvtec(text):
    """Extract and decode all P-VTEC strings from bulletin text or CAP parameters."""
    results = []
    for m in PVTEC_RE.finditer(text):
        phen_sig = (m.group("phen"), m.group("sig"))
        results.append({
            "raw": m.group(0),
            "product_class": m.group("k"),
            "action": m.group("action"),
            "action_meaning": VTEC_ACTIONS.get(m.group("action"), "Unknown"),
            "office": m.group("office"),
            "phenomenon": m.group("phen"),
            "significance": m.group("sig"),
            "phen_sig": f"{m.group('phen')}.{m.group('sig')}",
            "etn": int(m.group("etn")),
            "begin_utc": _decode_vtec_stamp(m.group("begin")),
            "end_utc": _decode_vtec_stamp(m.group("end")),
            "open_begin": m.group("begin") == "000000T0000Z",
            "indefinite_end": m.group("end") == "000000T0000Z",
            "legacy_hazard_simp_note": HAZARD_SIMP_MAP.get(phen_sig),
        })
    return results


def parse_hvtec(text):
    """Extract and decode H-VTEC hydrological point-gauge strings."""
    results = []
    for m in HVTEC_RE.finditer(text):
        results.append({
            "raw": m.group(0),
            "nwsli": m.group("nwsli"),
            "flood_severity": m.group("severity"),
            "immediate_cause": m.group("cause"),
            "begin_utc": _decode_vtec_stamp(m.group("begin")),
            "crest_utc": _decode_vtec_stamp(m.group("crest")),
            "end_utc": _decode_vtec_stamp(m.group("end")),
            "flood_record_status": m.group("record"),
        })
    return results
```

## 3. MeteoAlarm Atom parser & cancellation-by-removal reconciler

MeteoAlarm drops withdrawn or expired warnings from subsequent Atom snapshots rather than retaining `msgType="Cancel"` alerts, so compare successive snapshot identifier sets cleanly.

```python
ATOM_NS = "http://www.w3.org/2005/Atom"


def parse_meteoalarm_atom(atom_xml):
    """Parse EUMETNET MeteoAlarm Atom entries with CAP attributes and CAP XML links."""
    root = ET.fromstring(atom_xml)
    entries = []
    for entry in root.findall(f"{{{ATOM_NS}}}entry"):
        cap_href = None
        for link in entry.findall(f"{{{ATOM_NS}}}link"):
            if link.attrib.get("type") == "application/cap+xml":
                cap_href = link.attrib.get("href")
                break
        geocodes = _kv_pairs(entry, "geocode", ns=CAP_NS)
        entries.append({
            "id": _find_text(entry, "id", ns=ATOM_NS),
            "title": _find_text(entry, "title", ns=ATOM_NS),
            "updated": _find_text(entry, "updated", ns=ATOM_NS),
            "cap_event": _find_text(entry, "event", ns=CAP_NS),
            "cap_severity": _find_text(entry, "severity", ns=CAP_NS),
            "cap_onset": _find_text(entry, "onset", ns=CAP_NS),
            "cap_expires": _find_text(entry, "expires", ns=CAP_NS),
            "geocodes": geocodes,
            "cap_url": cap_href,
        })
    return entries


def reconcile_meteoalarm_snapshots(prev_ids, curr_ids):
    """Track added, persisted, and removed/cancelled MeteoAlarm alert IDs across polls."""
    p = set(prev_ids)
    c = set(curr_ids)
    return {
        "added": sorted(c - p),
        "persisted": sorted(p & c),
        "removed_or_cancelled": sorted(p - c),
    }
```

## 4. DWD `COMMUNEUNION_CELLS_STAT` CAP ZIP bundle parser

```python
import io
import zipfile


def parse_dwd_cap_zip(zip_bytes):
    """Read all CAP XML files inside a DWD COMMUNEUNION_CELLS_STAT ZIP bundle in memory."""
    alerts = []
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        for member in sorted(zf.namelist()):
            if not member.lower().endswith((".xml", ".cap")):
                continue
            parsed = parse_cap_xml(zf.read(member))
            parsed["zip_member"] = member
            alerts.append(parsed)
    return alerts
```

## 5. Executed synthetic verification demo

```python
def run_alert_self_checks():
    # 1. NWS CAP 1.2 XML + P-VTEC + H-VTEC
    nws_cap = """<?xml version="1.0" encoding="UTF-8"?>
    <alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
      <identifier>urn:oid:2.49.0.1.840.0.phfo.sc.0047</identifier>
      <sender>w-nws.webmaster@noaa.gov</sender>
      <sent>2026-12-08T03:42:00-10:00</sent>
      <status>Actual</status>
      <msgType>Alert</msgType>
      <info>
        <language>en-US</language>
        <event>Small Craft Advisory</event>
        <urgency>Expected</urgency>
        <severity>Minor</severity>
        <certainty>Likely</certainty>
        <onset>2026-12-08T03:42:00-10:00</onset>
        <expires>2026-12-08T16:45:00-10:00</expires>
        <parameter><valueName>VTEC</valueName><value>/O.CON.PHFO.SC.Y.0047.000000T0000Z-261209T0400Z/</value></parameter>
        <area>
          <areaDesc>Kaiwi Channel</areaDesc>
          <geocode><valueName>UGC</valueName><value>PHZ118</value></geocode>
        </area>
      </info>
    </alert>"""
    cap_parsed = parse_cap_xml(nws_cap)
    assert cap_parsed["infos"][0]["effective"] is None
    assert cap_parsed["infos"][0]["areas"][0]["geocodes"]["UGC"] == ["PHZ118"]

    pv = parse_pvtec(cap_parsed["infos"][0]["parameters"]["VTEC"][0])
    assert pv[0]["phen_sig"] == "SC.Y" and pv[0]["etn"] == 47
    assert pv[0]["open_begin"] is True and pv[0]["end_utc"] == "2026-12-09T04:00:00Z"

    # Legacy cold code check + H-VTEC check
    pv_cold = parse_pvtec("/O.NEW.KFGF.WC.W.0001.240113T0000Z-240114T1800Z/")
    assert "EC.W" in pv_cold[0]["legacy_hazard_simp_note"]
    hv = parse_hvtec("/COCF1.3.ER.261102T1745Z.261121T1700Z.000000T0000Z.UU/")
    assert hv[0]["nwsli"] == "COCF1" and hv[0]["flood_severity"] == "3" and hv[0]["end_utc"] is None

    # 2. MeteoAlarm Atom + cancellation-by-removal reconciliation
    atom_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom" xmlns:cap="urn:oasis:names:tc:emergency:cap:1.2">
      <entry>
        <id>urn:oid:2.49.0.1.276.0.dwd.100</id>
        <title>Official Warning of Black Ice</title>
        <updated>2026-12-08T08:00:00+01:00</updated>
        <link type="application/cap+xml" href="https://feeds.meteoalarm.org/api/v1/warnings/feeds-germany/100"/>
        <cap:event>black ice</cap:event>
        <cap:severity>Severe</cap:severity>
        <cap:onset>2026-12-08T08:00:00+01:00</cap:onset>
        <cap:expires>2026-12-08T13:38:00+01:00</cap:expires>
        <cap:geocode><cap:valueName>EMMA_ID</cap:valueName><cap:value>DE372</cap:value></cap:geocode>
      </entry>
    </feed>"""
    atom_entries = parse_meteoalarm_atom(atom_xml)
    assert atom_entries[0]["cap_event"] == "black ice"
    assert atom_entries[0]["geocodes"]["EMMA_ID"] == ["DE372"]
    diff = reconcile_meteoalarm_snapshots(
        ["urn:oid:2.49.0.1.276.0.dwd.099", "urn:oid:2.49.0.1.276.0.dwd.100"],
        [e["id"] for e in atom_entries],
    )
    assert diff["removed_or_cancelled"] == ["urn:oid:2.49.0.1.276.0.dwd.099"]

    # 3. DWD COMMUNEUNION_CELLS_STAT in-memory ZIP with German umlaut & WARNCELLID
    dwd_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
      <identifier>2.49.0.0.276.0.DWD.PVW.1733631960</identifier>
      <sender>opendata@dwd.de</sender>
      <sent>2026-12-08T05:26:00+01:00</sent>
      <status>Actual</status>
      <msgType>Update</msgType>
      <info>
        <language>de-DE</language>
        <event>BÖEN</event>
        <severity>Minor</severity>
        <urgency>Immediate</urgency>
        <certainty>Observed</certainty>
        <onset>2026-12-08T05:26:00+01:00</onset>
        <area>
          <areaDesc>Stadt Flensburg</areaDesc>
          <geocode><valueName>WARNCELLID</valueName><value>501000008</value></geocode>
        </area>
      </info>
    </alert>""".encode("utf-8")
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Z_CAP_C_EDZW_501000008.xml", dwd_xml)
    dwd_alerts = parse_dwd_cap_zip(zbuf.getvalue())
    assert dwd_alerts[0]["infos"][0]["event"] == "BÖEN"
    assert dwd_alerts[0]["infos"][0]["expires"] is None
    assert dwd_alerts[0]["infos"][0]["areas"][0]["geocodes"]["WARNCELLID"] == ["501000008"]
    return {
        "pvtec_phen_sig": pv[0]["phen_sig"],
        "hvtec_nwsli": hv[0]["nwsli"],
        "meteoalarm_removed": len(diff["removed_or_cancelled"]),
        "dwd_event": dwd_alerts[0]["infos"][0]["event"],
        "dwd_warncell": dwd_alerts[0]["infos"][0]["areas"][0]["geocodes"]["WARNCELLID"][0],
    }


if __name__ == "__main__":
    print(run_alert_self_checks())
```

Verified local execution output (`Python 3.14.0`, synthetic fixtures): `{'pvtec_phen_sig': 'SC.Y', 'hvtec_nwsli': 'COCF1', 'meteoalarm_removed': 1, 'dwd_event': 'BÖEN', 'dwd_warncell': '501000008'}`, confirming CAP 1.2 XML omission handling, P-VTEC/H-VTEC `000000T0000Z` open endpoints, MeteoAlarm removal diffs, and in-memory DWD ZIP UTF-8 decoding.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| CAP 1.2 XML parser & omitted-tag fallback | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| P-VTEC & H-VTEC regex parsers | Documented (syntax + fixture verified) | Local Python 3.14, December 10, 2026 |
| MeteoAlarm Atom + DWD CAP ZIP parsers | Documented (in-memory fixture verified) | Local Python 3.14, December 10, 2026 |
| Live NWS / MeteoAlarm / DWD / ECCC / IEM VTEC feeds | Documented (Dec 8–9 checks preserved in sibling ref) | See [alert sources](alert-sources.md) |
