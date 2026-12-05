from collections import defaultdict
from pathlib import Path

import numpy as np
from astropy.time import Time, TimeDelta

from .optimizer import TIME_TOLERANCE, solve_route


class TTPModel:
    """Build and solve the observation schedule for a list of targets.

    The time limit is in seconds and the relative optimality gap is a fraction.
    The solver may return a feasible schedule at the time limit.
    """

    def __init__(self, stars, outputdir, runtime=300, optgap=0.01):
        if not stars:
            raise ValueError("At least one target is required to build a telescope schedule.")
        self.stars = stars
        self.observatory = stars[0].observatory
        self.nightstarts = stars[0].nightstarts
        self.nightends = stars[0].nightends
        self.outputdir = outputdir
        self.runtime = runtime
        self.optgap = optgap
        self.result = None
        self.create_nodes()
        self.compute_tau_slew()
        self.solve()

    def create_nodes(self):
        """Represent each requested visit as a node with bounds in minutes."""
        self.dur = round((self.nightends - self.nightstarts).to_value("min"), 8)
        if self.dur <= 0:
            raise ValueError("The observing interval must end after it starts.")
        self.N = sum(star.visits for star in self.stars) + 2
        self.te = np.zeros(self.N)
        self.tl = np.full(self.N, self.dur)
        self.prios = np.zeros(self.N, dtype=int)
        self.tau_exp = np.zeros(self.N)
        self.tau_sep = np.zeros(self.N)
        self.node_to_star = {}
        self.multi_visit_ind = defaultdict(list)

        node = 1
        for index, star in enumerate(self.stars):
            nodes = range(node, node + star.visits)
            for visit in nodes:
                self.node_to_star[visit] = index
                # Scalar Julian dates lose a little precision when subtracted.
                # Keep sub-millisecond precision without dropping exact-fit visits.
                self.te[visit] = max(0, round((star.te - self.nightstarts.jd) * 1440, 5))
                self.tl[visit] = min(self.dur, round((star.tl - self.nightstarts.jd) * 1440, 5))
                self.prios[visit] = star.priority
                self.tau_exp[visit] = star.expwithreadout
                self.tau_sep[visit] = star.intra_night_cadence * 60
            if star.visits > 1:
                self.multi_visit_ind[index].extend(nodes)
            node += star.visits

    def _azimuth_in_wrap_frame(self, angle):
        wrap = self.observatory.wrapLimitAngle
        if not wrap:
            return angle
        adjusted = angle + (360 - wrap)
        return np.where(adjusted > 360, adjusted - 360, adjusted)

    def _slew_minutes(self, alt1, az1, alt2, az2):
        altitude_delta = np.abs(alt1 - alt2)
        azimuth_delta = np.abs(az1 - az2)
        if not self.observatory.wrapLimitAngle:
            azimuth_delta = np.minimum(azimuth_delta, 360 - azimuth_delta)
        return np.maximum(altitude_delta, azimuth_delta) / (60 * self.observatory.slewrate)

    def compute_tau_slew(self, cad=30):
        """Estimate the worst sampled slew for each pair and time slot."""
        self.M = self.observatory.nSlots
        self.w = np.linspace(0, self.dur, self.M + 1)
        self.tau_slew = np.zeros((self.N, self.N, self.M))
        if not self.node_to_star:
            return

        samples_per_slot = int(max(self.dur / (self.M * cad), 3))
        sample_minutes = np.linspace(
            self.w[:-1], self.w[1:], samples_per_slot, axis=-1
        ).reshape(-1)
        times = self.nightstarts + TimeDelta(sample_minutes * 60, format="sec")
        targets = [self.stars[index].target for index in self.node_to_star.values()]
        coords = self.observatory.observer.altaz(times, targets, grid_times_targets=True)
        altitude = coords.alt.deg
        azimuth = self._azimuth_in_wrap_frame(coords.az.deg)

        for slot in range(self.M):
            samples = slice(slot * samples_per_slot, (slot + 1) * samples_per_slot)
            alt = altitude[:, samples]
            az = azimuth[:, samples]
            slews = self._slew_minutes(alt[:, None, :], az[:, None, :], alt[None, :, :], az[None, :, :])
            self.tau_slew[1:-1, 1:-1, slot] = np.round(slews.max(axis=2), 3)

    @property
    def has_solution(self):
        return self.result is not None

    def solve(self):
        """Solve with HiGHS and prepare the schedule and statistics."""
        print(f"Solving TTP for {self.N - 2} exposures with HiGHS")
        self.result = solve_route(
            self.te + self.tau_exp, self.tl, self.tau_exp, self.prios, self.tau_sep,
            self.multi_visit_ind.values(), self.w, self.tau_slew,
            time_limit=self.runtime, gap=self.optgap,
        )
        if not self.has_solution:
            print("No feasible schedule was found within the solver limit.")
            return
        self._build_schedule()
        self.optimization_status()

    def _build_schedule(self):
        """Build the public schedule and the data used by all report writers."""
        nodes = np.asarray(self.result.visits, dtype=int)
        stars = [self.stars[self.node_to_star[node]] for node in nodes]
        names = [star.name for star in stars]
        stops = self.result.finish_times[nodes]
        starts = stops - self.tau_exp[nodes]
        self.num_scheduled = len(nodes)
        self.schedule = {
            "Order": list(range(self.num_scheduled)),
            "Starname": names,
            "Time": (self.nightstarts + TimeDelta(starts * 60, format="sec")).jd.tolist(),
        }
        self.plotly = {
            "Starname": names,
            "First Available": self.te[nodes],
            "Last Available": self.tl[nodes],
            "Start Exposure": starts,
            "Minutes the from Start of the Night": (starts + stops) / 2,
            "Stop Exposure": stops,
            "N_shots": np.asarray([star.shots for star in stars], dtype=int),
            "Exposure Time (min)": np.asarray([star.exptime for star in stars]),
            "Total Exp Time (min)": self.tau_exp[nodes],
            "Priority": self.prios[nodes].tolist(),
        }

        selected = set(nodes)
        missed = [self.stars[index] for node, index in self.node_to_star.items() if node not in selected]
        self.extras = {
            "Starname": [star.name for star in missed],
            "First Available": [Time(star.te, format="jd").isot[11:16] for star in missed],
            "Last Available": [Time(star.tl, format="jd").isot[11:16] for star in missed],
        }

        self.times = []
        self.az_path = []
        self.alt_path = []
        for star, start, stop in zip(stars, starts, stops):
            times = self.nightstarts + TimeDelta(np.asarray([start, stop]) * 60, format="sec")
            coords = self.observatory.observer.altaz(times, star.target)
            self.times.extend(times)
            self.az_path.extend(coords.az.deg)
            self.alt_path.extend(coords.alt.deg)

        self.estimated_slews = []
        self.real_slews = []
        for arc in self.result.arcs[1:-1]:
            self.estimated_slews.append(arc.slew)
            departed = self.result.finish_times[arc.origin]
            time = self.nightstarts + TimeDelta(departed * 60, format="sec")
            targets = [self.stars[self.node_to_star[node]].target for node in (arc.origin, arc.destination)]
            coords = self.observatory.observer.altaz(time, targets)
            alt = coords.alt.deg
            az = self._azimuth_in_wrap_frame(coords.az.deg)
            self.real_slews.append(np.round(self._slew_minutes(alt[0], az[0], alt[1], az[1]), 3))

    def optimization_status(self):
        """Write the solve status, objective bound and schedule utilization."""
        self.time_exposing = self.plotly["Total Exp Time (min)"].sum()
        self.time_slewing = sum(self.estimated_slews)
        self.time_idle = max(0, self.dur - self.time_exposing - self.time_slewing)
        self.solve_time = self.result.runtime
        eligible = (self.te + self.tau_exp <= self.tl + TIME_TOLERANCE)[1:-1]
        durations = np.sort(self.tau_exp[1:-1][eligible])
        self.obs_bound = int(np.searchsorted(durations.cumsum(), self.dur + TIME_TOLERANCE, side="right"))
        lines = [
            "Stats for TTP Solution",
            "------------------------------------",
            f"                  Solver: HiGHS ({self.result.status})",
            f"    Model ran for {self.solve_time:.2f} seconds",
            f"     Observations Requested: {self.N - 2}",
            f"     Observations Scheduled: {self.num_scheduled}",
            f" Maximum Observations Bound: {self.obs_bound}",
            "------------------------------------",
            f"           Objective Value: {self.result.objective:.4f}",
            f"           Objective Bound: {self.result.objective_bound:.4f}",
            f"             Optimality Gap: {self.result.gap:.2%}",
            "------------------------------------",
            f"   Observing Duration (min): {self.dur:.2f}",
            f"  Time Spent Exposing (min): {self.time_exposing:.2f}",
            f"      Time Spent Idle (min): {self.time_idle:.2f}",
            f"   Time Spent Slewing (min): {self.time_slewing:.2f}",
            "------------------------------------",
        ]
        report = "\n".join(lines)
        (Path(self.outputdir) / "TTPstatistics.txt").write_text(report + "\n", encoding="utf-8")
        print(report)
