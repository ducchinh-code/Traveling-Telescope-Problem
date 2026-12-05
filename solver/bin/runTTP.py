import numpy as np
from astropy.time import Time
from pathlib import Path
import sys
import os

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ttp import formatting, model, plotting, telescope

# You must use the -f flag and point to the inputs file
import argparse
parser = argparse.ArgumentParser(description='Generate optimal slew paths with the TTP.')
parser.add_argument('-f','--folder', help='Path to the inputs file', default=None)
args = parser.parse_args()

print("Prepare schedule for the TTP.")
inputs = formatting.readInputs(args.folder)
if not os.path.isdir(inputs['SavePath']):
    os.mkdir(inputs['SavePath'])

current_day = str(inputs['StartNight'][:10])
tel = telescope.create_tel(inputs['Telescope'])
startObs = Time(inputs['StartNight'], format='isot')
endObs = Time(inputs['EndNight'], format='isot')
total_time = np.round((endObs.jd-startObs.jd)*24,3)
print("Time in Night for Observations: " + str(total_time) + " hours.")

targlist = formatting.theTTP(inputs['StarListFile'], tel, startObs, endObs)
if not targlist:
    sys.exit('No targets were loaded from the star list.')

print("Solving optimal slew path.")
solution = model.TTPModel(targlist, inputs['SavePath'])
if not solution.has_solution:
    sys.exit('No schedule was found.')

print("Solution found.")
print("Writing star list.")
star_list_path = os.path.join(inputs['SavePath'], f'ObserveOrder_{current_day}.txt')
plotting.writeStarList(solution.plotly, startObs, current_day, star_list_path)
if not solution.schedule['Starname']:
    print('No observations were scheduled.')
    sys.exit(0)

print("Plotting the 2D path.")
plotting.plot_path_2D(solution, outputdir=inputs['SavePath'])
print("Generating the Night Plan plots")
plotting.nightPlan(solution.plotly, current_day, outputdir=inputs['SavePath'])
print("Producing animated slewpath.")
plotting.animate_telescope(solution, outputdir=inputs['SavePath'], animationStep=120)
print()
print()
print("Done. Clear skies!")
