import json
import gs_core
import gs_features

def _db(tmp_path):
    con=gs_core.connect(str(tmp_path/"features.db"))
    gs_features.init(con)
    return con

def test_registry_has_50_proposed_locations(tmp_path):
    con=_db(tmp_path)
    rows=gs_features.locations(con)
    assert len(rows)==50
    assert all(x["classification"]=="PROPOSED LOCATION" for x in rows)
    assert all(x["latitude"] is None and x["longitude"] is None for x in rows)
    con.close()

def test_calibration_persists_and_derives_values(tmp_path):
    con=_db(tmp_path)
    gs_core.register_device(con,"UNO1","Uno","arduino-uno","")
    settings={"water":{"empty_raw":800,"full_raw":200,"max_depth_cm":30},
              "soil":{"dry_raw":800,"wet_raw":300},
              "dht11":{"temperature_offset_c":1.5,"humidity_offset_pct":-2}}
    gs_features.calibration_put(con,"UNO1",settings)
    got=gs_features.calibration_get(con,"UNO1")
    assert got["settings"]["water"]["max_depth_cm"]==30
    out=gs_features.apply_calibration(con,{"water_raw":500,"soil_raw":550,"temperature_c":30,"humidity_pct":60},"UNO1")
    assert out["water_level_cm"]==15
    assert out["soil_moisture_pct"]==50
    assert out["raw_temperature_c"]==30 and out["temperature_c"]==31.5
    assert out["raw_humidity_pct"]==60 and out["humidity_pct"]==58
    con.close()

def test_calibration_rejects_equal_endpoints(tmp_path):
    con=_db(tmp_path)
    bad={"water":{"empty_raw":500,"full_raw":500,"max_depth_cm":30},
         "soil":{"dry_raw":800,"wet_raw":300},"dht11":{}}
    try:
        gs_features.calibration_put(con,"UNO1",bad)
        assert False, "expected validation error"
    except ValueError:
        pass
    con.close()

def test_acknowledgement_is_persistent(tmp_path):
    con=_db(tmp_path)
    cur=con.execute("INSERT INTO gs_alerts(ts,device_id,level,message,sent,detail) VALUES(?,?,?,?,?,?)",
                    ("2026-01-01T00:00:00+00:00","UNO1","warning","test",0,"dry run"))
    con.commit()
    result=gs_features.acknowledge(con,cur.lastrowid,"operator")
    assert result["ok"] and result["ack_by"]=="operator"
    again=gs_features.acknowledge(con,cur.lastrowid,"operator")
    assert again["already_acknowledged"]
    con.close()
