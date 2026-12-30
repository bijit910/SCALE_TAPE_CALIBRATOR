"""Saving calibration records, without hardware:  python3 test_save.py"""
import csv
import glob
import tempfile
from types import SimpleNamespace

import scale_tape_emc_UI as app


def rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def reading(sl_no, std, duc):
    return {"sl_no": sl_no, "std_reading": std, "duc_reading": duc}


with tempfile.TemporaryDirectory() as app.LOG_DIR:
    serial_no = SimpleNamespace(get=lambda: serial_no.text)
    fake = SimpleNamespace(fields=[{"label": "Sl. No.:", "var": serial_no}],
                           reading_data=[reading(1, "10", "10.1")])
    save = lambda: app.StepperControlApp.save_data(fake)

    serial_no.text = "ST/01 4"
    save()
    assert fake.reading_data == []

    serial_no.text = "BBB"
    fake.reading_data.append(reading(1, "20", "20.2"))
    save()

    first, = glob.glob(app.LOG_DIR + "/readings_ST_01_4_*.csv")
    second, = glob.glob(app.LOG_DIR + "/readings_BBB_*.csv")
    assert [r["std_reading"] for r in rows(first)] == ["10"]
    assert [r["std_reading"] for r in rows(second)] == ["20"]    # not the first one's
    main = rows(app.LOG_DIR + "/calibration_data.csv")
    assert [r["Sl. No.:"] for r in main] == ["ST/01 4", "BBB"]
print("all saving tests passed")
