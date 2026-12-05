import argparse
from pathlib import Path
import sys

import numpy as np
from astropy.time import Time

SOLVER_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOLVER_ROOT))
from ttp import formatting, model, plotting, telescope

parser = argparse.ArgumentParser(description='Generate optimal slew paths with the TTP.')
parser.add_argument(
    '-f', '--folder', type=Path, default=SOLVER_ROOT / 'tutorial' / 'inputs.txt',
    help='Path to the inputs file. Defaults to the bundled tutorial.',
)
args = parser.parse_args()

print("Prepare schedule for the TTP.")
inputs_file = args.folder.resolve()
inputs = formatting.readInputs(inputs_file)
target_file = (inputs_file.parent / inputs['StarListFile']).resolve()
output_dir = (inputs_file.parent / inputs['SavePath']).resolve()
output_dir.mkdir(parents=True, exist_ok=True)
print(f"Output directory: {output_dir}")

current_day = str(inputs['StartNight'][:10])
tel = telescope.create_tel(inputs['Telescope'])
startObs = Time(inputs['StartNight'], format='isot')
endObs = Time(inputs['EndNight'], format='isot')
total_time = np.round((endObs.jd-startObs.jd)*24,3)
print("Time in Night for Observations: " + str(total_time) + " hours.")

targlist = formatting.theTTP(target_file, tel, startObs, endObs)
if not targlist:
    sys.exit('No targets were loaded from the star list.')

print("Solving optimal slew path.")
solution = model.TTPModel(targlist, output_dir)
if not solution.has_solution:
    sys.exit('No schedule was found.')

print("Solution found.")
print("Writing star list.")
star_list_path = output_dir / f'ObserveOrder_{current_day}.txt'
plotting.writeStarList(solution.plotly, startObs, current_day, star_list_path)
if not solution.schedule['Starname']:
    print('No observations were scheduled.')
    sys.exit(0)

print("Plotting the 2D path.")
plotting.plot_path_2D(solution, outputdir=output_dir)
print("Generating the Night Plan plots")
plotting.nightPlan(solution.plotly, current_day, outputdir=output_dir)
print("Producing animated slewpath.")
plotting.animate_telescope(solution, outputdir=output_dir, animationStep=120)
print()
print()
print("Done. Clear skies!")
