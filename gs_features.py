"""Additive GRAMSURAKSHA calibration, proposed-location and alert acknowledgement services."""
import json, sqlite3
from datetime import datetime, timezone

LOCATIONS = [
("Sriperumbudur","Chennai surrounding"),("Kundrathur","Chennai surrounding"),("Walajabad","Chennai surrounding"),("Uthiramerur","Chennai surrounding"),("Acharapakkam","Chennai surrounding"),("Chithamur","Chennai surrounding"),("Thiruporur","Chennai surrounding"),("Thirukalukundram","Chennai surrounding"),("Minjur","Chennai surrounding"),("Gummidipoondi","Chennai surrounding"),
("Villianur","Puducherry and Karaikal"),("Ariyankuppam","Puducherry and Karaikal"),("Bahour","Puducherry and Karaikal"),("Nettapakkam","Puducherry and Karaikal"),("Mannadipet","Puducherry and Karaikal"),("Thirubuvanai","Puducherry and Karaikal"),("Karaikal","Puducherry and Karaikal"),("Neravy","Puducherry and Karaikal"),
("Timiri","Northern Tamil Nadu"),("K.V. Kuppam","Northern Tamil Nadu"),("Jawadhu Hills","Northern Tamil Nadu"),("Tiruttani","Northern Tamil Nadu"),("Poondi","Northern Tamil Nadu"),("Kadambathur","Northern Tamil Nadu"),("Pallipet","Northern Tamil Nadu"),("R.K. Pet","Northern Tamil Nadu"),
("Thuraiyur","Central Tamil Nadu"),("Andimadam","Central Tamil Nadu"),("Sendurai","Central Tamil Nadu"),("Thirumanur","Central Tamil Nadu"),("Alathur","Central Tamil Nadu"),("Thogaimalai","Central Tamil Nadu"),("Thiruvarankulam","Central Tamil Nadu"),("Thiruvadanai","Central Tamil Nadu"),
("Annur","Western Tamil Nadu"),("Sulur","Western Tamil Nadu"),("Sultanpet","Western Tamil Nadu"),("Karamadai","Western Tamil Nadu"),("Thondamuthur","Western Tamil Nadu"),("Anaimalai","Western Tamil Nadu"),
("Nanguneri","Southern Tamil Nadu"),("Thiruchuli","Southern Tamil Nadu"),("Melaneelithanallur","Southern Tamil Nadu"),("Kalvarayan Hills","Southern Tamil Nadu"),("Thirupathur (Sivagangai)","Southern Tamil Nadu"),("Thiruppuvanam","Southern Tamil Nadu"),("Kovilpatti","Southern Tamil Nadu"),("Vilathikulam","Southern Tamil Nadu"),("Ottapidaram","Southern Tamil Nadu"),("Alangulam","Southern Tamil Nadu")]

def init(con):
    con.executescript("""
    CREATE TABLE IF NOT EXISTS gs_calibration(device_id TEXT PRIMARY KEY, settings TEXT NOT NULL, updated_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS gs_locations(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE, region TEXT NOT NULL,
      district TEXT, administrative_classification TEXT, latitude REAL, longitude REAL, device_id TEXT,
      classification TEXT NOT NULL DEFAULT 'proposed', created_at TEXT NOT NULL);
    """)
    cols={r[1] for r in con.execute("PRAGMA table_info(gs_alerts)")}
    if "ack_at" not in cols: con.execute("ALTER TABLE gs_alerts ADD COLUMN ack_at TEXT")
    if "ack_by" not in cols: con.execute("ALTER TABLE gs_alerts ADD COLUMN ack_by TEXT")
    ts=datetime.now(timezone.utc).isoformat(timespec="seconds")
    for name,region in LOCATIONS:
        con.execute("INSERT OR IGNORE INTO gs_locations(name,region,classification,created_at) VALUES(?,?,?,?)",(name,region,"proposed",ts))
    con.commit()

def calibration_get(con, device):
    init(con)
    r=con.execute("SELECT settings,updated_at FROM gs_calibration WHERE device_id=?",(device,)).fetchone()
    return {"device_id":device,"settings":json.loads(r[0]) if r else None,"updated_at":r[1] if r else None}

def calibration_put(con, device, settings):
    if not device or len(device)>100 or not isinstance(settings,dict): raise ValueError("device_id and settings object are required")
    water=settings.get("water",{}); soil=settings.get("soil",{}); dht=settings.get("dht11",{})
    if not isinstance(dht,dict): raise ValueError("dht11 calibration must be an object")
    for group, keys in ((water,("empty_raw","full_raw","max_depth_cm")),(soil,("dry_raw","wet_raw"))):
        if not isinstance(group,dict): raise ValueError("calibration groups must be objects")
        for k in keys:
            v=group.get(k)
            if isinstance(v,bool) or not isinstance(v,(int,float)): raise ValueError(k+" must be numeric")
            if k.endswith("_raw") and not 0<=v<=1023: raise ValueError(k+" must be between 0 and 1023")
            if k=="max_depth_cm" and not 0.1<=v<=1000: raise ValueError("max_depth_cm must be between 0.1 and 1000")
    if water["empty_raw"]==water["full_raw"] or soil["dry_raw"]==soil["wet_raw"]: raise ValueError("raw calibration endpoints must differ")
    for k,lo,hi in (("temperature_offset_c",-10,10),("humidity_offset_pct",-30,30)):
        v=dht.get(k,0)
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not lo<=v<=hi: raise ValueError(k+" outside allowed range")
    clean={"water":{k:float(water[k]) for k in ("empty_raw","full_raw","max_depth_cm")},
           "soil":{k:float(soil[k]) for k in ("dry_raw","wet_raw")},
           "dht11":{"temperature_offset_c":float(dht.get("temperature_offset_c",0)),"humidity_offset_pct":float(dht.get("humidity_offset_pct",0))}}
    ts=datetime.now(timezone.utc).isoformat(timespec="seconds")
    init(con); con.execute("INSERT INTO gs_calibration(device_id,settings,updated_at) VALUES(?,?,?) ON CONFLICT(device_id) DO UPDATE SET settings=excluded.settings,updated_at=excluded.updated_at",(device,json.dumps(clean),ts)); con.commit()
    return {"device_id":device,"settings":clean,"updated_at":ts}

def calibration_delete(con, device):
    init(con); con.execute("DELETE FROM gs_calibration WHERE device_id=?",(device,)); con.commit()

def locations(con):
    init(con); rows=[]
    for r in con.execute("SELECT * FROM gs_locations ORDER BY region,name"):
        d=dict(r); d["status"]="NO LIVE SENSOR CONNECTED"; d["classification"]="PROPOSED LOCATION"
        if d["device_id"]:
            dev=con.execute("SELECT last_seen FROM gs_devices WHERE id=?",(d["device_id"],)).fetchone()
            if dev and dev[0]:
                try:
                    age=(datetime.now(timezone.utc)-datetime.fromisoformat(dev[0])).total_seconds()
                    if age<=120: d["status"]="LIVE DEVICE REGISTERED"
                    else: d["status"]="OFFLINE"
                except Exception: d["status"]="OFFLINE"
        rows.append(d)
    return rows

def assign_location(con, location_id, device_id):
    init(con)
    if not con.execute("SELECT 1 FROM gs_devices WHERE id=?",(device_id,)).fetchone(): raise ValueError("device is not registered")
    cur=con.execute("UPDATE gs_locations SET device_id=? WHERE id=?",(device_id,location_id))
    if not cur.rowcount: raise ValueError("location not found")
    con.commit()

def acknowledge(con, alert_id, actor):
    init(con)
    if not actor: raise ValueError("acknowledging user is required")
    row=con.execute("SELECT id,ack_at FROM gs_alerts WHERE id=?",(alert_id,)).fetchone()
    if not row: raise ValueError("alert not found")
    if row["ack_at"]: return {"ok":True,"already_acknowledged":True}
    ts=datetime.now(timezone.utc).isoformat(timespec="seconds")
    con.execute("UPDATE gs_alerts SET ack_at=?,ack_by=? WHERE id=?",(ts,actor,alert_id)); con.commit()
    return {"ok":True,"ack_at":ts,"ack_by":actor}


def apply_calibration(con, clean, device_id):
    """Convert raw ADC readings only when valid saved calibration exists."""
    init(con)
    row=con.execute("SELECT settings FROM gs_calibration WHERE device_id=?",(device_id,)).fetchone()
    out=dict(clean)
    if out.get("temperature_c") is not None: out.setdefault("raw_temperature_c",out["temperature_c"])
    if out.get("humidity_pct") is not None: out.setdefault("raw_humidity_pct",out["humidity_pct"])
    if not row: return out
    s=json.loads(row[0])
    if out.get("water_raw") is not None:
        w=s["water"]; frac=(out["water_raw"]-w["empty_raw"])/(w["full_raw"]-w["empty_raw"])
        out["water_level_cm"]=max(0.0,min(1.0,frac))*w["max_depth_cm"]
    if out.get("soil_raw") is not None:
        v=s["soil"]; frac=(v["dry_raw"]-out["soil_raw"])/(v["dry_raw"]-v["wet_raw"])
        out["soil_moisture_pct"]=max(0.0,min(1.0,frac))*100.0
    if out.get("temperature_c") is not None:
        out["raw_temperature_c"]=out["temperature_c"]
        out["temperature_c"]+=s["dht11"]["temperature_offset_c"]
    if out.get("humidity_pct") is not None:
        out["raw_humidity_pct"]=out["humidity_pct"]
        out["humidity_pct"]=max(0.0,min(100.0,out["humidity_pct"]+s["dht11"]["humidity_offset_pct"]))
    return out
