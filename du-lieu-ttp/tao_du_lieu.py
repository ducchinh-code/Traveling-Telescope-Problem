"""Build the Keck I scheduling tables from the archived tutorial and NASA TOI rows."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta
from itertools import pairwise
import json
from pathlib import Path
import re

import astropy.units as u
from astropy.coordinates import AltAz, EarthLocation, SkyCoord
from astropy.time import Time
from astropy.utils import iers
import numpy as np


ROOT = Path(__file__).resolve().parent
SOURCES = ROOT / "nguon"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def write_csv(filename, rows):
    with (ROOT / filename).open("w", encoding="utf-8", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def parse_utc(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def format_utc(start, offset_seconds):
    instant = start + timedelta(seconds=float(offset_seconds))
    return instant.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def extract_reference_trace(html_path):
    html = html_path.read_text(encoding="utf-8")
    plot_call = list(re.finditer(r"Plotly\.newPlot\(\s*", html))[-1]
    data_start = html.index("[{", plot_call.end())
    traces, length = json.JSONDecoder().raw_decode(html[data_start:])
    layout_text = html[data_start + length:].lstrip().removeprefix(",").lstrip()
    layout, _ = json.JSONDecoder().raw_decode(layout_text)
    trace, = traces
    exposures = [
        [shape["x0"], shape["x1"]]
        for shape in layout["shapes"]
        if shape.get("fillcolor") == "red" and shape["x0"] >= 0
    ]
    compact = {key: trace[key] for key in ("x", "y", "customdata", "hovertemplate")}
    compact["exposure_rectangles"] = exposures
    (SOURCES / "NightPlan_trace.json").write_text(
        json.dumps(compact, indent=2) + "\n", encoding="utf-8"
    )


def load_targets(config):
    toi_by_prefix = defaultdict(list)
    nasa_rows = read_csv(SOURCES / "NASA_TOI.csv")
    for row in nasa_rows:
        toi_by_prefix[int(row["toipfx"])].append(row)
    assert len(nasa_rows) == len({row["toi"] for row in nasa_rows})

    targets = []
    for row in read_csv(SOURCES / "TKStargets.csv"):
        star_id = row["Starname"]
        prefix = int(star_id.removeprefix("TOI-"))
        nasa = toi_by_prefix[prefix]
        tic_id, = {item["tid"] for item in nasa}
        tmag, = {item["st_tmag"] for item in nasa}
        exposures = int(row["Exposures Per Visit"])
        exposure_seconds = int(row["Exposure Time"])
        readout_seconds = (exposures - 1) * config["readout_between_exposures_s"]
        duration = exposures * exposure_seconds + readout_seconds
        pc_tois = sorted(item["toi"] for item in nasa if item["tfopwg_disp"] == "PC")
        targets.append({
            "star_id": star_id,
            "ra_icrs_deg": row["RA"],
            "dec_icrs_deg": row["Dec"],
            "exposure_s": exposure_seconds,
            "exposures_per_visit": exposures,
            "visit_duration_s": duration,
            "visits_requested": int(row["Visits In Night"]),
            "min_cadence_s": int(row["Intra_Night_Cadence"]) * 3600,
            "original_priority": int(row["Priority"]),
            "nasa_toi_prefix": prefix,
            "nasa_tic_id": tic_id,
            "nasa_tess_mag": tmag,
            "nasa_toi_count": len(nasa),
            "nasa_pc_count": len(pc_tois),
            "has_nasa_pc": int(bool(pc_tois)),
            "nasa_pc_tois": "|".join(pc_tois),
        })
    assert len(targets) == len({target["star_id"] for target in targets})
    assert set(toi_by_prefix) == {target["nasa_toi_prefix"] for target in targets}
    assert len(targets) == len({target["nasa_tic_id"] for target in targets})
    return targets


def get_reference_schedule(targets, start, blackout_start_s, restart_s):
    target_by_id = {target["star_id"]: target for target in targets}
    trace = json.loads((SOURCES / "NightPlan_trace.json").read_text(encoding="utf-8"))
    raw_order = read_csv(SOURCES / "ObserveOrder_2024-02-11.txt")
    events = sorted(zip(trace["x"], trace["y"], trace["customdata"], strict=True))
    rectangles = sorted(trace["exposure_rectangles"])
    occurrences = Counter()
    schedule = []
    for sequence, (event, rectangle, raw) in enumerate(
        zip(events, rectangles, raw_order, strict=True), start=1
    ):
        midpoint, star_id, details = event
        first_available, last_available, exposure_min, shots, duration_min = details
        begin_min, end_min = rectangle
        begin_s, end_s = round(begin_min * 60, 3), round(end_min * 60, 3)
        target = target_by_id[star_id]
        assert abs((begin_min + end_min) / 2 - midpoint) < 1e-7
        assert abs(end_s - begin_s - target["visit_duration_s"]) < 1e-6
        assert abs(duration_min * 60 - target["visit_duration_s"]) < 1e-6
        assert shots == target["exposures_per_visit"]
        assert abs(exposure_min * 60 - target["exposure_s"]) < 1e-6
        assert raw["Target"] == star_id
        assert raw["StartExposure"] == format_utc(start, begin_s)[11:16]
        occurrences[star_id] += 1
        assert occurrences[star_id] <= target["visits_requested"]
        if end_s <= blackout_start_s:
            status = "completed_before_stop"
        elif begin_s < blackout_start_s:
            status = "interrupted_at_stop"
        elif begin_s < restart_s:
            status = "starts_during_stop"
        else:
            status = "planned_after_restart"
        schedule.append({
            "sequence": sequence,
            "visit_id": f"{star_id}_{occurrences[star_id]}",
            "star_id": star_id,
            "start_s": begin_s,
            "end_s": end_s,
            "start_utc": format_utc(start, begin_s),
            "end_utc": format_utc(start, end_s),
            "visit_duration_s": target["visit_duration_s"],
            "plot_first_available_min": first_available,
            "plot_last_available_min": last_available,
            "weather_status": status,
        })
    assert all(a["end_s"] <= b["start_s"] for a, b in pairwise(schedule))
    return schedule


def positions(targets, config, start, offsets):
    location = EarthLocation.from_geodetic(
        lon=config["site_longitude_deg_east"] * u.deg,
        lat=config["site_latitude_deg"] * u.deg,
        height=config["site_elevation_m"] * u.m,
    )
    targets_icrs = SkyCoord(
        ra=np.array([float(target["ra_icrs_deg"]) for target in targets])[:, None] * u.deg,
        dec=np.array([float(target["dec_icrs_deg"]) for target in targets])[:, None] * u.deg,
        frame="icrs",
    )
    horizon_frame = AltAz(
        obstime=Time(start) + np.array(offsets) * u.s,
        location=location,
        pressure=0 * u.hPa,
    )
    local_coords = targets_icrs.transform_to(horizon_frame)
    return local_coords.alt.deg, local_coords.az.deg


def observation_windows(targets, config, start, horizon, restart_s):
    sample_s = config["visibility_sample_s"]
    offsets = np.arange(0, horizon + 1, sample_s)
    assert offsets[-1] == horizon
    alt, az = positions(targets, config, start, offsets)
    deck_left, deck_right = config["deck_azimuth_limits_deg"]
    minimum = np.where(
        (az > deck_left) & (az < deck_right),
        config["deck_min_altitude_deg"],
        config["normal_min_altitude_deg"],
    )
    visible = (alt > minimum) & (alt < config["max_altitude_deg"])

    windows = []
    for target, visibility in zip(targets, visible, strict=True):
        cuts = np.flatnonzero(np.diff(np.r_[False, visibility, False]))
        for window_number, (left, right) in enumerate(cuts.reshape(-1, 2), start=1):
            open_s = int(offsets[left])
            close_s = int(offsets[right - 1])
            latest_start_s = close_s - target["visit_duration_s"]
            if latest_start_s < open_s:
                continue
            restart_open_s = max(restart_s, open_s)
            windows.append({
                "star_id": target["star_id"],
                "window_no": window_number,
                "window_open_s": open_s,
                "window_close_s": close_s,
                "window_open_utc": format_utc(start, open_s),
                "window_close_utc": format_utc(start, close_s),
                "latest_start_s": latest_start_s,
                "restart_earliest_start_s": (
                    restart_open_s if restart_open_s <= latest_start_s else ""
                ),
            })
    return windows


def slew_times(targets, config, start):
    rows = []
    boundaries = config["slew_period_boundaries_s"]
    step = config["slew_sample_s"]
    for period, (left, right) in enumerate(pairwise(boundaries), start=1):
        offsets = list(range(left, right, step)) + [right]
        alt, az = positions(targets, config, start, offsets)
        az = (az - config["azimuth_wrap_deg"]) % 360
        max_alt_delta = np.max(np.abs(alt[:, None, :] - alt[None, :, :]), axis=-1)
        max_az_delta = np.max(np.abs(az[:, None, :] - az[None, :, :]), axis=-1)
        axis_delta = np.maximum(max_az_delta, max_alt_delta)
        seconds = np.ceil(axis_delta / config["slew_rate_deg_per_s"] * 100) / 100
        for origin_index, origin in enumerate(targets):
            for dest_index, destination in enumerate(targets):
                rows.append({
                    "period": period,
                    "period_start_s": left,
                    "period_end_s": right,
                    "from_star_id": origin["star_id"],
                    "to_star_id": destination["star_id"],
                    "slew_s": seconds[origin_index, dest_index],
                })
    return rows


def requested_visits(targets, schedule, windows):
    reference_by_visit = {row["visit_id"]: row for row in schedule}
    completed_by_star = {
        row["star_id"]: row["end_s"]
        for row in schedule if row["weather_status"] == "completed_before_stop"
    }
    latest_starts = {
        window["star_id"]: window["latest_start_s"]
        for window in windows if window["restart_earliest_start_s"] != ""
    }

    requests = []
    for target in targets:
        star_id = target["star_id"]
        prior_end = completed_by_star.get(star_id)
        duration = target["visit_duration_s"]
        cadence = target["min_cadence_s"]
        for number in range(1, target["visits_requested"] + 1):
            visit_id = f"{star_id}_{number}"
            reference = reference_by_visit.get(visit_id, {})
            status = reference.get("weather_status", "unplanned")
            completed = status == "completed_before_stop"
            cadence_floor_s = ""
            if cadence and prior_end is not None and not completed:
                cadence_floor_s = round(prior_end + cadence - duration, 3)
            latest_start = latest_starts.get(star_id, -1)
            fits = latest_start >= 0 and (
                cadence_floor_s == "" or latest_start >= cadence_floor_s
            )
            requests.append({
                "visit_id": visit_id,
                "star_id": star_id,
                "visit_no": number,
                "visit_duration_s": duration,
                "min_cadence_s": cadence,
                "has_nasa_pc": target["has_nasa_pc"],
                "new_pc_star_after_restart": int(
                    target["has_nasa_pc"] and prior_end is None
                ),
                "reference_sequence": reference.get("sequence", ""),
                "weather_status": status,
                "fixed_completed_before_stop": int(completed),
                "can_start_after_restart_individually": int(not completed and fits),
                "earliest_start_by_fixed_cadence_s": cadence_floor_s,
            })
    return requests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--night-plan-html", type=Path)
    args = parser.parse_args()
    if args.night_plan_html:
        extract_reference_trace(args.night_plan_html)

    iers.conf.auto_download = False
    config = json.loads((ROOT / "tham_so.json").read_text(encoding="utf-8"))
    start = parse_utc(config["night_start_utc"])
    end = parse_utc(config["night_end_utc"])
    horizon = int((end - start).total_seconds())
    assert config["slew_period_boundaries_s"][-1] == horizon
    weather = config["weather_scenario"]
    blackout_start_s = int((parse_utc(weather["interruption_start_utc"]) - start).total_seconds())
    restart_s = int((parse_utc(weather["restart_utc"]) - start).total_seconds())
    assert 0 < blackout_start_s < restart_s < horizon

    targets = load_targets(config)
    schedule = get_reference_schedule(targets, start, blackout_start_s, restart_s)
    windows = observation_windows(targets, config, start, horizon, restart_s)
    requests = requested_visits(targets, schedule, windows)
    slews = slew_times(targets, config, start)
    assert len(requests) == sum(target["visits_requested"] for target in targets)
    assert len({row["visit_id"] for row in requests}) == len(requests)
    assert schedule[-1]["end_s"] <= horizon
    assert any(
        row["star_id"] == weather["restart_pointing_star_id"]
        and row["window_open_s"] <= restart_s <= row["window_close_s"]
        for row in windows
    ), "The assumed restart pointing lies outside the prepared windows."

    write_csv("muc_tieu.csv", targets)
    write_csv("luot_quan_sat.csv", requests)
    write_csv("lich_tham_chieu.csv", schedule)
    write_csv("cua_so_quan_sat.csv", windows)
    write_csv("thoi_gian_xoay_kinh.csv", slews)

    statuses = Counter(row["weather_status"] for row in requests)
    print("Stars, visits, reference visits:", len(targets), len(requests), len(schedule))
    print("Weather status:", dict(statuses))
    print("Windows, stars with windows:", len(windows), len({r["star_id"] for r in windows}))
    print("Slews:", len(slews))
    print("Individually feasible after restart:", sum(
        row["can_start_after_restart_individually"] for row in requests
    ))


if __name__ == "__main__":
    main()
