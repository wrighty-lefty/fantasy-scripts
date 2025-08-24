import csv
import random
from collections import defaultdict

INPUT_CSV = '../input/darien.csv'

def read_league(filename):
	managers = []
	team_names = []
	divisions = defaultdict(list)
	rivals = {}
	manager_to_team = {}
	with open(filename, newline='') as csvfile:
		reader = csv.DictReader(csvfile)
		# Normalize fieldnames to strip whitespace
		reader.fieldnames = [fn.strip() for fn in reader.fieldnames]
		for row in reader:
			# Normalize keys in row
			row = {k.strip(): (v.strip() if v else '') for k, v in row.items()}
			manager = row['Manager']
			team = row['Team Name']
			div = row['Division']
			rival_manager = row.get('Rival', '')
			managers.append(manager)
			team_names.append(team)
			divisions[div].append(team)
			manager_to_team[manager] = team
			# Rival is stored as team name
			rivals[team] = rival_manager  # temporarily store as manager, will map to team below
	# Convert rivals to use team names
	for team, rival_manager in list(rivals.items()):
		rivals[team] = manager_to_team.get(rival_manager, rival_manager)
	return team_names, divisions, rivals

def round_robin(teams):
	# Industry-standard round robin for even n (circle method, counterclockwise rotation)
	n = len(teams)
	if n % 2 != 0:
		raise ValueError("Number of teams must be even for full round robin without byes.")
	team_list = list(teams)
	random.shuffle(team_list)
	schedule = []
	# Split into two halves
	half = n // 2
	left = team_list[:half]
	right = team_list[half:][::-1]
	for rnd in range(n-1):
		week = []
		for i in range(half):
			week.append((left[i], right[i]))
		schedule.append(week)
		# Rotate counterclockwise: keep left[0] fixed, move right[0] to left[1], left[-1] to right[-1], shift others
		if n > 2:
			left_insert = right.pop(0)
			right.append(left.pop(-1))
			left.insert(1, left_insert)
	return schedule

def generate_round_robin_with_fixed_week(teams, rivalry_pairs, num_weeks=11, rivalry_week=6, max_attempts=200):
	"""
	Generate round-robin schedule for `num_weeks` (should be n-1) ensuring `rivalry_pairs` are placed in `rivalry_week` (0-indexed).
	Greedy with retries: for each non-rivalry week, pick unused pairs that don't conflict within the week.
	"""
	n = len(teams)
	if n % 2 != 0:
		raise ValueError("Number of teams must be even for full round robin without byes.")

	# Normalize rivalry pairs and ensure they form a perfect matching covering all teams
	riv_pairs = []
	used_teams = set()
	for a, b in rivalry_pairs:
		if not a or not b:
			continue
		if a in used_teams or b in used_teams:
			# overlapping rivalry definitions; skip for safety
			continue
		riv_pairs.append((a, b))
		used_teams.add(a); used_teams.add(b)

	if len(used_teams) != n:
		# Rival pairs don't cover all teams; fall back to building rounds without fixed matching
		# Use canonical round_robin and rotate a random round into rivalry_week
		base = round_robin(teams)
		# pick a random round to be rivalry week (best-effort)
		r = random.randrange(len(base))
		rotated = [base[(i - (rivalry_week - r)) % len(base)] for i in range(len(base))]
		return rotated[:num_weeks]

	# Build initial team_list so that for k in [0..n/2-1], team_list[k] vs team_list[n-1-k] == riv_pairs[k]
	pairs = riv_pairs[:]
	random.shuffle(pairs)
	team_list = [None] * n
	half = n // 2
	for i, (a, b) in enumerate(pairs):
		team_list[i] = a
		team_list[n - 1 - i] = b

	# Circle method to generate rounds (rivalry in round 0)
	rounds = []
	tl = team_list[:]
	for rnd in range(n - 1):
		week = []
		for i in range(half):
			week.append((tl[i], tl[n - 1 - i]))
		rounds.append(week)
		# rotate: keep first fixed, rotate the rest clockwise
		tl = [tl[0]] + [tl[-1]] + tl[1:-1]

	# rotate rounds so round 0 (rivalry) is at rivalry_week
	total_rounds = len(rounds)
	rotated = [rounds[(i - rivalry_week) % total_rounds] for i in range(total_rounds)]
	return rotated[:num_weeks]

def assign_rivalry_week(schedule, rivals, week_num):
	# Place all rival matchups in the specified week by swapping matches so every week keeps full slots
	# Build unique rivalry pairs (unordered)
	seen = set()
	rival_pairs = []
	for t1, t2 in rivals.items():
		pair = tuple(sorted((t1, t2)))
		if t1 == '' or t2 == '':
			continue
		if pair in seen:
			continue
		seen.add(pair)
		rival_pairs.append((pair[0], pair[1]))

	# Ensure week exists
	if week_num < 0 or week_num >= len(schedule):
		raise IndexError("week_num out of range")

	target_week = schedule[week_num]
	# For each rivalry pair, if not already in target_week, find its current week and swap with a match in target_week
	for a, b in rival_pairs:
		# If already scheduled in target_week, skip
		if any((a == x and b == y) or (a == y and b == x) for (x, y) in target_week):
			continue
		# Find the week where (a,b) currently is
		orig_week_idx = None
		for i, w in enumerate(schedule):
			if any((a == x and b == y) or (a == y and b == x) for (x, y) in w):
				orig_week_idx = i
				break
		if orig_week_idx is None:
			# pair not found in schedule (maybe missing rival), skip
			continue
		# If orig_week is the same as target, nothing to do
		if orig_week_idx == week_num:
			continue
		# Find a match in target_week to swap that won't create duplicate teams in orig_week
		swap_idx = None
		for j, (c, d) in enumerate(target_week):
			# ensure c and d are not the same as a or b
			if c in (a, b) or d in (a, b):
				continue
			# In orig_week, replacing (a,b) with (c,d) is safe because c and d are not playing in orig_week
			swap_idx = j
			break
		if swap_idx is None:
			# As a fallback, try to find any week to swap with orig_week's match
			continue
		# Perform swap
		# remove pair from orig_week, add the chosen target match
		orig_week = schedule[orig_week_idx]
		# find index of the a-b match in orig_week
		for k, (x, y) in enumerate(orig_week):
			if (x == a and y == b) or (x == b and y == a):
				orig_match_idx = k
				break
		else:
			continue
		# swap
		target_match = target_week[swap_idx]
		target_week[swap_idx] = (a, b)
		orig_week[orig_match_idx] = target_match

	# write back modified target_week
	schedule[week_num] = target_week
	return schedule

def get_division_games(divisions):
	# For each division, get all pairs
	div_games = []
	for div, members in divisions.items():
		games = []
		for i in range(len(members)):
			for j in range(i+1, len(members)):
				games.append((members[i], members[j]))
		div_games.append(games)
	return div_games

def assign_division_weeks(divisions, week_start, week_end, prev_week_matchups):
	# Each division should produce 3 rounds (for 4 teams): 2 matches per round.
	weeks_count = week_end - week_start + 1
	if weeks_count != 3:
		raise ValueError("assign_division_weeks currently supports exactly 3 weeks (12-14).")

	div_names = list(divisions.keys())
	# Validate divisions sizes
	for div, members in divisions.items():
		if len(members) != 4:
			raise ValueError(f"Division {div} must have exactly 4 teams; found {len(members)}")

	max_attempts = 200
	from itertools import permutations, product

	for attempt in range(max_attempts):
		# For each division, optionally shuffle member order slightly to get different round orders across attempts
		per_div_rounds = {}
		for div in div_names:
			members = list(divisions[div])
			if attempt > 0:
				random.shuffle(members)
			rounds = round_robin(members)  # returns 3 rounds each with 2 matches
			per_div_rounds[div] = rounds

		# Try all permutations of assigning rounds to the three weeks for each division
		perm_indices = list(permutations(range(3)))
		# iterate over cartesian product of permutations for each division
		for combo in product(perm_indices, repeat=len(div_names)):
			# build weeks
			weeks = [[] for _ in range(weeks_count)]
			valid = True
			for div_idx, div in enumerate(div_names):
				perm = combo[div_idx]
				rounds = per_div_rounds[div]
				for w in range(weeks_count):
					weeks[w].extend(rounds[perm[w]])
			# Now weeks[w] contains 6 matches each if no errors
			# Check no duplicate teams within a week
			for w in range(weeks_count):
				teams_in_week = set()
				for a, b in weeks[w]:
					if a in teams_in_week or b in teams_in_week:
						valid = False
						break
					teams_in_week.add(a); teams_in_week.add(b)
				if not valid:
					break
			if not valid:
				continue
			# Check week12 (index 0) does not include any matchup from prev_week_matchups
			week12_pairs = set(tuple(sorted(m)) for m in weeks[0])
			if week12_pairs & prev_week_matchups:
				continue
			# Success
			return weeks

	raise RuntimeError("Unable to assign divisional weeks without conflicts after multiple attempts")

def print_schedule(schedule):
	for i, week in enumerate(schedule):
		print(f"Week {i+1}:")
		for m in week:
			print(f"  {m[0]} vs {m[1]}")
		print()

def main():
	team_names, divisions, rivals = read_league(INPUT_CSV)
	# Build rivalry pairs (using team names)
	rivalry_pairs = []
	seen = set()
	for team, rival in rivals.items():
		if not rival:
			continue
		pair = tuple(sorted((team, rival)))
		if pair in seen:
			continue
		seen.add(pair)
		rivalry_pairs.append((pair[0], pair[1]))

	# Weeks 1-11: round robin with rivalry week fixed to week 7 (index 6)
	rr_sched = generate_round_robin_with_fixed_week(team_names, rivalry_pairs, num_weeks=11, rivalry_week=6)

	# Weeks 12-14: division games
	week11_matchups = set(tuple(sorted(m)) for m in rr_sched[10])
	div_weeks = assign_division_weeks(divisions, 11, 13, week11_matchups)

	# Combine all weeks
	full_sched = rr_sched + div_weeks
	print_schedule(full_sched)

if __name__ == "__main__":
	main()
